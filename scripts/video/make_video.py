"""Assemble the promo video from a storyboard: real app clips/screens, optional
intro/end cards, burned-in captions, sidecar .srt, music (ducked under
voiceover), loudness-normalised for YouTube.

  launchkit.py video --project P [--storyboard video/storyboard.json] [--locale en-US]

Output: play-store-assets/video/promo.mp4 (+ promo.<locale>.srt)
H.264 High / yuv420p / 30 fps / AAC 48 kHz, -14 LUFS integrated, +faststart.
Only the features the user selected in launchkit-options.json are produced.

Storyboard (see templates/storyboard.example.json):
{ "transition": 0.4,
  "segments": [
    {"type": "card",  "src": "video/cards/intro.png", "duration": 2.0, "caption": "..."},
    {"type": "clip",  "src": "raw/clips/phone_onboarding.mp4", "start": 0.5, "end": 7, "caption": "...", "voiceover": "..."},
    {"type": "image", "src": "raw/phone/03_detail.png", "duration": 3, "caption": "..."},
    {"type": "card",  "src": "video/cards/end.png", "duration": 3} ] }
"""
from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "setup"))
from lkcommon import asset_dir, die, ffmpeg_bin, log, read_json  # noqa: E402
from options import wants  # noqa: E402

FPS = 30


def ff(args, cwd=None):
    cmd = [ffmpeg_bin("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", *map(str, args)]
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        die("ffmpeg failed:\n" + " ".join(cmd)[:1500] + "\n" + p.stderr[-3000:])


def duration(path: Path) -> float:
    p = subprocess.run([ffmpeg_bin("ffmpeg"), "-hide_banner", "-i", str(path)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", p.stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0


def loc_text(v, locale):
    if isinstance(v, dict):
        return v.get(locale or "", None) or v.get("default") or next(iter(v.values()), "")
    return v or ""


def render_captions(items, W, H, brand, out_dir: Path):
    """Render caption pills as transparent PNGs with Chromium (crisp, consistent fonts)."""
    from playwright.sync_api import sync_playwright
    out_dir.mkdir(parents=True, exist_ok=True)
    ch = int(H * 0.16)
    font = brand.get("font", "Inter")
    fsize = int(H * (0.045 if W > H else 0.03))
    paths = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": W, "height": ch})
        for key, text in items.items():
            doc = f"""<!doctype html><html><head><meta charset=utf-8>
<link href="https://fonts.googleapis.com/css2?family={font.replace(' ', '+')}:wght@700&display=block" rel="stylesheet">
<style>html,body{{margin:0;background:transparent;width:{W}px;height:{ch}px}}
body{{display:flex;align-items:center;justify-content:center;font-family:'{font}','Segoe UI',Roboto,Arial,sans-serif}}
span{{max-width:{int(W * 0.84)}px;text-align:center;font-weight:700;font-size:{fsize}px;line-height:1.25;color:#fff;
background:rgba(0,0,0,.62);padding:{fsize // 3}px {fsize // 1.4:.0f}px;border-radius:{fsize // 2}px}}</style></head>
<body><span>{html.escape(text)}</span></body></html>"""
            f = out_dir / f"cap_{key}.html"
            f.write_text(doc, encoding="utf-8")
            try:
                pg.goto(f.as_uri(), wait_until="networkidle", timeout=15000)
            except Exception:
                pg.goto(f.as_uri())
            pg.evaluate("document.fonts.ready")
            p = out_dir / f"cap_{key}.png"
            pg.screenshot(path=str(p), omit_background=True)
            paths[key] = p
        b.close()
    return paths, ch


def build_segment(seg, src: Path, dur: float, W: int, H: int, out: Path, cap_png: Path | None, cap_h: int):
    """Normalise one segment to WxH@30fps, real UI centred over a blurred copy (no black bars)."""
    typ = seg["type"]
    inputs = []
    if typ == "clip":
        # No input seek: screenrecord clips are VFR, and -ss would drop the frame that is still
        # on screen at `start`. fps fills the gaps first, then trim cuts the window (see chain).
        inputs += ["-i", src]
    else:
        inputs += ["-loop", "1", "-framerate", FPS, "-t", dur, "-i", src]
    if cap_png:
        inputs += ["-loop", "1", "-framerate", FPS, "-t", dur, "-i", cap_png]
    if typ == "card":
        chain = f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS}[v0]"
    else:
        fg_h = int(H * (0.80 if cap_png else 0.92)) // 2 * 2
        fg_w = int(W * 0.92) // 2 * 2
        fg_scale = f"scale={fg_w}:{fg_h}:force_original_aspect_ratio=decrease"
        if typ == "image" and seg.get("zoom", True):
            # compute the aspect-correct fitted size so zoompan never distorts the screenshot
            from PIL import Image
            with Image.open(src) as im:
                iw, ih = im.size
            k = min(fg_w / iw, fg_h / ih)
            dw, dh = int(iw * k) // 2 * 2, int(ih * k) // 2 * 2
            frames = int(dur * FPS)
            fg_scale = (f"scale={dw * 2}:{dh * 2},zoompan=z='min(1+0.04*on/{frames},1.04)':d=1:"
                        f"x='iw/2-(iw/zoom/2)':y='0':s={dw}x{dh}:fps={FPS}")
        chain = (
            # screenrecord output is VFR (no frames while the screen is still): hold the last
            # frame so every segment really lasts `dur`, otherwise the xfade chain truncates.
            f"[0:v]fps={FPS},trim=start={seg.get('start', 0) if typ == 'clip' else 0},setpts=PTS-STARTPTS,"
            f"tpad=stop_mode=clone:stop_duration={dur},split[a][b];"
            f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=40:2,"
            f"eq=brightness=-0.08:saturation=1.2[bg];"
            f"[b]{fg_scale},setsar=1[fg];"
            f"[bg][fg]overlay=(W-w)/2:{int(H * 0.04)}[v0]")
    if cap_png:
        chain += f";[v0][1:v]overlay=0:{H - cap_h - int(H * 0.02)}:shortest=1[v1]"
        last = "v1"
    else:
        last = "v0"
    chain += f";[{last}]format=yuv420p,trim=duration={dur},setpts=PTS-STARTPTS[out]"
    ff([*inputs, "-filter_complex", chain, "-map", "[out]", "-an", "-r", FPS,
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", out])


def srt_time(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True)
    ap.add_argument("--storyboard")
    ap.add_argument("--locale")
    a = ap.parse_args()
    ad = asset_dir(a.project)
    opts = read_json(ad / "launchkit-options.json")
    if not opts or opts.get("confirmed_by_user") is not True:
        die("launchkit-options.json missing/unconfirmed — run the options gate first")
    if not wants(opts, "assets.promo_video"):
        die("promo video not selected by the user — nothing to do")
    vo = opts.get("video", {})
    portrait = vo.get("orientation") == "portrait"
    W, H = (1080, 1920) if portrait else (1920, 1080)
    sb_path = Path(a.storyboard) if a.storyboard else ad / "video" / "storyboard.json"
    sb = read_json(sb_path)
    if not sb:
        die(f"storyboard not found: {sb_path}")
    design = read_json(ad / "design.json") or {}
    T = float(sb.get("transition", 0.4))
    work = ad / "video" / ".work"
    work.mkdir(parents=True, exist_ok=True)
    vo_man = (read_json(ad / "video" / "vo" / "manifest.json") or {}).get("segments", {}) \
        if wants(opts, "video.voiceover") else {}

    segs = []
    for i, s in enumerate(sb["segments"]):
        if s["type"] == "card" and "intro" in s.get("src", "") and not wants(opts, "video.intro_card"):
            continue
        if s["type"] == "card" and "end" in s.get("src", "") and not wants(opts, "video.end_card"):
            continue
        src = Path(s["src"]) if Path(s["src"]).is_absolute() else ad / s["src"]
        if not src.exists():
            die(f"segment {i} source missing: {src}")
        if s["type"] == "clip":
            end = s.get("end") or duration(src)
            dur = float(end) - float(s.get("start", 0))
        else:
            dur = float(s.get("duration", 3))
        v = vo_man.get(str(i))
        if v and v["duration"] + 0.4 > dur:
            if s["type"] == "clip":
                log(f"WARNING segment {i}: voiceover {v['duration']:.1f}s longer than clip {dur:.1f}s — shorten text")
            else:
                dur = v["duration"] + 0.4
        segs.append({**s, "_i": i, "_src": src, "_dur": dur, "_vo": v})

    caps = {}
    if wants(opts, "video.burned_in_captions") or wants(opts, "video.srt_subtitles"):
        for s in segs:
            t = loc_text(s.get("caption"), a.locale)
            if t:
                caps[str(s["_i"])] = t
    cap_png, cap_h = ({}, 0)
    if caps and wants(opts, "video.burned_in_captions"):
        cap_png, cap_h = render_captions(caps, W, H, design.get("brand", {}), work / "captions")

    parts, starts, t = [], [], 0.0
    for k, s in enumerate(segs):
        out = work / f"seg_{k:02d}.mp4"
        log(f"segment {k}: {s['type']} {s['_src'].name} {s['_dur']:.2f}s")
        build_segment(s, s["_src"], s["_dur"], W, H, out, cap_png.get(str(s["_i"])), cap_h)
        parts.append(out)
        starts.append(t)
        t += s["_dur"] - (T if k < len(segs) - 1 else 0)
    total = t
    if not (30 <= total <= 120):
        log(f"WARNING total length {total:.1f}s is outside the recommended 30-120 s")

    # ---- video chain with crossfades
    inputs, chain = [], ""
    for p in parts:
        inputs += ["-i", p]
    if len(parts) == 1:
        chain = "[0:v]copy[vout]"
    else:
        prev, acc = "[0:v]", segs[0]["_dur"]
        for k in range(1, len(parts)):
            off = acc - T
            label = f"[x{k}]" if k < len(parts) - 1 else "[vout]"
            chain += f"{prev}[{k}:v]xfade=transition=fade:duration={T}:offset={off:.3f}{label};"
            prev, acc = label, off + segs[k]["_dur"]
        chain = chain.rstrip(";")

    # ---- audio: voiceover (delayed to segment start) + music (ducked) -> loudnorm
    n_in = len(parts)
    a_labels, achain = [], ""
    for k, s in enumerate(segs):
        if s["_vo"]:
            inputs += ["-i", ad / s["_vo"]["file"]]
            d = int((starts[k] + 0.2) * 1000)
            achain += f";[{n_in}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={d}|{d}[vo{k}]"
            a_labels.append(f"[vo{k}]")
            n_in += 1
    music = ad / sb.get("music", "video/music.wav")
    use_music = wants(opts, "video.background_music") and music.exists()
    if wants(opts, "video.background_music") and not music.exists():
        die(f"music selected but {music} missing — run: launchkit.py music --out {music} --seconds {total + 1:.0f}")
    if a_labels:
        achain += f";{''.join(a_labels)}amix=inputs={len(a_labels)}:normalize=0,apad[voice]"
    if use_music:
        inputs += ["-i", music]
        mv = float(sb.get("music_volume", 0.30 if a_labels else 0.9))
        achain += f";[{n_in}:a]aresample=48000,volume={mv},atrim=0:{total:.3f},afade=t=out:st={max(0, total - 2):.3f}:d=2[mus]"
        n_in += 1
        if a_labels:
            achain += (";[voice]asplit[v1][v2];[mus][v1]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[duck];"
                       "[duck][v2]amix=inputs=2:normalize=0[amix]")
        else:
            achain += ";[mus]anull[amix]"
    elif a_labels:
        achain += ";[voice]anull[amix]"
    else:
        inputs += ["-f", "lavfi", "-t", f"{total:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        achain += f";[{n_in}:a]anull[amix]"
    achain += f";[amix]atrim=0:{total:.3f},loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[aout]"

    out = ad / "video" / ("promo.mp4" if not a.locale else f"promo.{a.locale}.mp4")
    ff([*inputs, "-filter_complex", chain + achain, "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
        "-r", FPS, "-g", FPS * 2, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart", "-t", f"{total:.3f}", out])
    log(f"wrote {out} ({total:.1f}s, {W}x{H})")

    if caps and wants(opts, "video.srt_subtitles"):
        srt = out.with_suffix(f".{a.locale or 'en'}.srt")
        lines = []
        for n, (k, s) in enumerate([(k, s) for k, s in enumerate(segs) if str(s["_i"]) in caps], 1):
            st = starts[k] + 0.1
            en = starts[k] + s["_dur"] - T - 0.05
            text = loc_text(s.get("voiceover"), a.locale) if s["_vo"] else caps[str(s["_i"])]
            lines += [str(n), f"{srt_time(st)} --> {srt_time(en)}", text, ""]
        srt.write_text("\n".join(lines), encoding="utf-8")
        log(f"wrote {srt} (upload to YouTube as subtitles/CC)")


if __name__ == "__main__":
    main()
