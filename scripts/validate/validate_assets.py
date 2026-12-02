"""Validate generated assets + listing text against Google Play / YouTube rules.

  launchkit.py validate --project P [--strict]      (--strict turns warnings into failures)

Reads limits from scripts/validate/rules.json (keep that file in sync with
references/play-asset-specs.md after each live policy refresh).
Writes play-store-assets/validation-report.json; exits 1 on any FAIL.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "setup"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "claims"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lkcommon import asset_dir, ffmpeg_bin, read_json, write_json  # noqa: E402
from options import wants  # noqa: E402
import claimslib  # noqa: E402
import deception  # noqa: E402


def _sha256(p: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_provenance(r, ad: Path, units):
    """Store images/video must be built from unedited real captures of the submitted build."""
    man = read_json(ad / "raw" / "capture-manifest.json") or {"captures": []}
    by_path = {c["path"]: c for c in man.get("captures", [])}
    prof = read_json(ad / "app_profile.json") or {}
    want_vc = str(prof.get("version_code") or "")
    design = read_json(ad / "design.json") or {}
    sb = read_json(ad / "video" / "storyboard.json") or {}
    sources = []  # (where, src)
    for dev, items in (design.get("screenshots") or {}).items():
        for i, it in enumerate(items, 1):
            sources.append((f"screenshots.{dev}[{i}]", it.get("src")))
    for key in ("feature_graphic", "thumbnail"):
        for f in ("screenshot_1", "screenshot_2"):
            if design.get(key, {}).get(f):
                sources.append((f"{key}.{f}", design[key][f]))
    for i, s in enumerate(sb.get("segments", [])):
        if s.get("type") in ("clip", "image"):
            sources.append((f"video.segments[{i}]", s.get("src")))
    seen = set()
    for where, src in sources:
        if not src or (where, src) in seen:
            continue
        seen.add((where, src))
        p = ad / src
        c = by_path.get(Path(src).as_posix())
        if not c:
            r.fail(f"provenance:{where}", f"{src} is not a logged device capture — store visuals must be real, "
                                          "unedited captures (use `flow` / `ui`)")
        elif not p.exists() or _sha256(p) != c["sha256"]:
            r.fail(f"provenance:{where}", f"{src} was modified after capture (hash mismatch) — recapture it")
        elif want_vc and c.get("version_code") and str(c["version_code"]) != want_vc:
            r.warn(f"provenance:{where}", f"{src} captured from versionCode {c['version_code']}, "
                                          f"project is {want_vc} — recapture from the build you submit")
    # caption <-> what is on screen
    claims = claimslib.claim_index(read_json(ad / "claims.json") or {})
    trace = {u["location"]: u for u in (read_json(ad / "copy-trace.json") or {}).get("units", [])}
    for dev, items in (design.get("screenshots") or {}).items():
        for i, it in enumerate(items, 1):
            for loc, u in trace.items():
                if loc.startswith(f"screenshots.{dev}[{i}].caption") and u.get("claims"):
                    shown = any(it.get("src") in claims.get(cid, {}).get("evidence", {}).get("captures", [])
                                for cid in u["claims"])
                    if not shown:
                        r.warn(f"caption:{loc}", f"caption claims {u['claims']} but none lists {it.get('src')} "
                                                 "as evidence — make sure the caption matches what this shot shows")
    for i, s in enumerate(sb.get("segments", [])):
        u = trace.get(f"video.segments[{i}].caption")
        if u and u.get("claims") and s.get("type") in ("clip", "image") and not any(
                s.get("src") in claims.get(cid, {}).get("evidence", {}).get("captures", []) for cid in u["claims"]):
            r.warn(f"caption:video.segments[{i}]", f"caption claims {u['claims']} but none lists {s.get('src')} "
                                                   "as evidence — make sure the caption matches the scene")

RULES = json.loads((Path(__file__).with_name("rules.json")).read_text(encoding="utf-8"))
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️]")
STOP = set("""a an the and or of to in on for with your you is are be it this that as at by from our we can
all any more into its it's my me us will was were has have not no so if but do does than then also each
app apps""".split())


class Report:
    def __init__(self):
        self.items = []

    def add(self, level, where, msg):
        self.items.append({"level": level, "where": where, "msg": msg})

    def fail(self, w, m): self.add("FAIL", w, m)
    def warn(self, w, m): self.add("WARN", w, m)
    def ok(self, w, m): self.add("OK", w, m)


def img_info(p: Path):
    from PIL import Image
    with Image.open(p) as im:
        return {"w": im.size[0], "h": im.size[1], "mode": im.mode, "fmt": im.format,
                "alpha": im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info),
                "bytes": p.stat().st_size}


def check_image(r: Report, p: Path, spec: dict, label: str):
    i = img_info(p)
    where = f"{label}:{p.name}"
    if i["fmt"] not in spec.get("formats", ["PNG", "JPEG"]):
        r.fail(where, f"format {i['fmt']} not allowed ({spec.get('formats')})")
    if spec.get("no_alpha") and i["alpha"]:
        r.fail(where, "has alpha channel — must be JPEG or 24-bit PNG (no alpha)")
    if spec.get("require_alpha_ok") and i["mode"] not in ("RGBA", "RGB"):
        r.warn(where, f"mode {i['mode']}; Play expects 32-bit PNG")
    if "exact" in spec and (i["w"], i["h"]) != tuple(spec["exact"]):
        r.fail(where, f"size {i['w']}x{i['h']} must be exactly {spec['exact'][0]}x{spec['exact'][1]}")
    mn, mx = spec.get("min_side"), spec.get("max_side")
    if mn and min(i["w"], i["h"]) < mn:
        r.fail(where, f"shorter side {min(i['w'], i['h'])}px < {mn}px")
    if mx and max(i["w"], i["h"]) > mx:
        r.fail(where, f"longer side {max(i['w'], i['h'])}px > {mx}px")
    ar = max(i["w"], i["h"]) / min(i["w"], i["h"])
    if spec.get("max_aspect") and ar > spec["max_aspect"] + 1e-6:
        r.fail(where, f"aspect {ar:.2f} exceeds max {spec['max_aspect']}")
    if spec.get("target_aspect") and abs(ar - spec["target_aspect"]) > 0.02:
        r.warn(where, f"aspect {ar:.3f}; recommended {spec['target_aspect']:.3f} (16:9 / 9:16)")
    if spec.get("rec_min_side") and min(i["w"], i["h"]) < spec["rec_min_side"]:
        r.warn(where, f"shorter side < {spec['rec_min_side']}px — below promotion recommendation")
    if spec.get("max_bytes") and i["bytes"] > spec["max_bytes"]:
        r.fail(where, f"file {i['bytes'] / 1e6:.2f} MB > {spec['max_bytes'] / 1e6:.2f} MB")
    if spec.get("warn_bytes") and i["bytes"] > spec["warn_bytes"]:
        r.warn(where, f"file {i['bytes'] / 1e6:.2f} MB > {spec['warn_bytes'] / 1e6:.1f} MB (compat limit)")
    if not any(x["where"] == where and x["level"] == "FAIL" for x in r.items):
        r.ok(where, f"{i['w']}x{i['h']} {i['fmt']} {i['mode']} {i['bytes'] // 1024} KB")


def section(md: str, key: str):
    m = re.search(rf"<!--\s*LK:{key}\s*-->(.*?)<!--\s*/LK\s*-->", md, re.S)
    return m.group(1).strip() if m else None


def lint_text(r: Report, where: str, text: str, kind: str):
    low = text.lower()
    strict = kind in ("title", "short")
    for term in RULES["banned_terms_hard"] + RULES["banned_terms_context"]:
        if re.search(rf"(?<![\w-]){re.escape(term)}(?![\w-])", low):
            hard = term in RULES["banned_terms_hard"]
            if kind == "yt":
                r.warn(where, f"promo/ranking term '{term}' — avoid; this video is shown on your Play listing")
            elif hard or strict:
                r.fail(where, f"prohibited promo/ranking/price term: '{term}'")
            else:
                r.warn(where, f"'{term}' — fine only if descriptive (e.g. 'add a new task'), never as promotion")
    for cta in RULES["cta_phrases"]:
        if cta in low:
            (r.warn if kind == "yt" else r.fail)(where, f"call-to-action not allowed: '{cta}'")
    if kind in ("title", "short") and EMOJI.search(text):
        r.fail(where, "emoji/emoticon not allowed")
    if kind in ("title", "short") and re.search(r"([!?.*~#$%@&+=_\-|])\1", text):
        r.fail(where, "repeated special characters/punctuation")
    if kind == "short" and "\n" in text.strip():
        r.fail(where, "short description must be a single line")
    caps = [w for w in re.findall(r"\b[A-Z]{4,}\b", text) if w not in RULES.get("caps_allowlist", [])]
    if caps:
        r.warn(where, f"ALL-CAPS words {sorted(set(caps))[:6]} — allowed only if part of the brand")
    if kind == "full":
        words = [w for w in re.findall(r"[a-z][a-z'\-]+", low) if w not in STOP]
        if words:
            from collections import Counter
            limit = max(6, int(len(words) * 0.025))
            rep = [(w, c) for w, c in Counter(words).most_common(8) if c > limit]
            if rep:
                r.warn(where, f"possible keyword stuffing: {rep} (keep natural, < ~2.5% each)")
        if re.search(r"[\"“][^\"”]{10,}[\"”]\s*[-–—]\s*\w+", text):
            r.warn(where, "looks like a user testimonial — must be attributable, never anonymous")
        if EMOJI.search(text) and len(EMOJI.findall(text)) > 6:
            r.warn(where, "many emojis in full description — keep formatting clean")


def check_listing(r: Report, p: Path):
    if not p.exists():
        r.fail("listing", f"{p.name} missing")
        return
    md = p.read_text(encoding="utf-8-sig")
    lim = RULES["play_text"]
    for key, kind, mx in (("app_name", "title", lim["title_max"]), ("short_description", "short", lim["short_max"]),
                          ("full_description", "full", lim["full_max"])):
        t = section(md, key)
        if t is None:
            r.fail("listing", f"missing <!-- LK:{key} --> block")
            continue
        n = len(t)
        (r.fail if n > mx else r.ok)(f"listing:{key}", f"{n}/{mx} chars")
        if n == 0:
            r.fail(f"listing:{key}", "empty")
        lint_text(r, f"listing:{key}", t, kind)
    tags = section(md, "tags")
    if tags is not None:
        tl = [t.strip("-* ").strip() for t in re.split(r"[,\n]", tags) if t.strip("-* ").strip()]
        if len(tl) > RULES["play_text"]["tags_max"]:
            r.fail("listing:tags", f"{len(tl)} tags > max {RULES['play_text']['tags_max']}")
    cat = section(md, "category")
    if cat is not None:
        name = cat.splitlines()[0].strip("*# ").split("—")[0].split(" - ")[0].strip()
        if name not in RULES["categories"]["apps"] + RULES["categories"]["games"]:
            r.warn("listing:category", f"'{name}' is not an exact Play category name")


def check_youtube_md(r: Report, p: Path):
    if not p.exists():
        r.fail("youtube", f"{p.name} missing")
        return
    md = p.read_text(encoding="utf-8-sig")
    yt = RULES["youtube"]
    t = section(md, "yt_title")
    d = section(md, "yt_description")
    g = section(md, "yt_tags")
    for key, val, mx in (("yt_title", t, yt["title_max"]), ("yt_description", d, yt["description_max"])):
        if val is None:
            r.fail("youtube", f"missing <!-- LK:{key} --> block")
            continue
        (r.fail if len(val) > mx else r.ok)(f"youtube:{key}", f"{len(val)}/{mx} chars")
        if "<" in val or ">" in val:
            r.fail(f"youtube:{key}", "angle brackets < > are not allowed by YouTube")
        lint_text(r, f"youtube:{key}", val, "yt")
    if g is not None:
        tags = [x.strip() for x in g.replace("\n", ",").split(",") if x.strip()]
        total = len(",".join(tags))
        (r.fail if total > yt["tags_total_max"] else r.ok)("youtube:yt_tags", f"{len(tags)} tags, {total}/{yt['tags_total_max']} chars")


def check_video(r: Report, p: Path, opts):
    if not p.exists():
        r.fail("video", f"{p.name} missing")
        return
    out = subprocess.run([ffmpeg_bin("ffmpeg"), "-hide_banner", "-i", str(p)], capture_output=True, text=True,
                         encoding="utf-8", errors="replace").stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out)
    dur = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0
    v = RULES["video"]
    if not (v["min_seconds"] <= dur <= v["max_seconds"]):
        r.warn("video", f"duration {dur:.1f}s outside recommended {v['min_seconds']}-{v['max_seconds']}s")
    vm = re.search(r"Video: (\w+).*?, (\d{3,5})x(\d{3,5})", out)
    if vm:
        codec, w, h = vm[1], int(vm[2]), int(vm[3])
        if codec != "h264":
            r.warn("video", f"codec {codec}; H.264 recommended")
        if min(w, h) < 1080:
            r.warn("video", f"{w}x{h}; 1080p recommended")
        r.ok("video", f"{w}x{h} {codec} {dur:.1f}s")
    if "Audio:" not in out:
        r.warn("video", "no audio track")
    if wants(opts, "video.srt_subtitles") and not list(p.parent.glob("*.srt")):
        r.fail("video", "srt subtitles selected but no .srt found")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True)
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    ad = asset_dir(a.project)
    opts = read_json(ad / "launchkit-options.json") or {}
    r = Report()
    S = RULES["images"]

    for icon in [ad / "icon-512.png", ad / "raw" / "icon-512.png"]:
        if icon.exists():
            check_image(r, icon, S["icon"], "icon")
            break
    if wants(opts, "assets.feature_graphic"):
        fg = next((p for p in [ad / "feature-graphic.png", ad / "feature-graphic.jpg"] if p.exists()), None)
        check_image(r, fg, S["feature_graphic"], "feature") if fg else r.fail("feature", "feature graphic missing")
    for dev, key, spec in (("phone", "phone_screenshots", "phone"), ("tablet7", "tablet7_screenshots", "large_screen"),
                           ("tablet10", "tablet10_screenshots", "large_screen")):
        if not wants(opts, f"assets.{key}"):
            continue
        files = sorted([p for p in (ad / "screenshots" / dev).glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg")])
        sp = S[spec]
        if len(files) < sp["min_count"] or len(files) > sp["max_count"]:
            r.fail(dev, f"{len(files)} screenshots; allowed {sp['min_count']}-{sp['max_count']}")
        if len(files) < sp.get("rec_count", 0):
            r.warn(dev, f"{len(files)} screenshots; >= {sp['rec_count']} recommended for promotion eligibility")
        for f in files:
            check_image(r, f, sp, dev)
    if wants(opts, "assets.youtube_thumbnail"):
        th = next((p for p in [ad / "youtube-thumbnail.jpg", ad / "youtube-thumbnail.png"] if p.exists()), None)
        check_image(r, th, S["yt_thumbnail"], "thumbnail") if th else r.fail("thumbnail", "missing")
    if wants(opts, "assets.promo_video"):
        check_video(r, ad / "video" / "promo.mp4", opts)
    if wants(opts, "assets.play_listing_md"):
        check_listing(r, ad / "play-store-listing-details.md")
    if wants(opts, "assets.youtube_metadata_md"):
        check_youtube_md(r, ad / "youtube-metadata.md")

    # ---- accuracy: Deceptive Behavior / Misrepresentation protection
    units = claimslib.check(ad, r)
    deception.run(ad, r)
    check_provenance(r, ad, units)
    if opts.get("review_approved_by_user") is not True:
        r.fail("gate3", "policy-review.md not approved by the user yet — run `claims review`, show it, "
                        "and after their explicit OK run `claims approve`")
    elif opts.get("review_approved_copy") != claimslib.copy_fingerprint(ad):
        r.fail("gate3", "copy changed after the user approved policy-review.md — re-run `claims review` "
                        "and get approval again")

    fails = [i for i in r.items if i["level"] == "FAIL"]
    warns = [i for i in r.items if i["level"] == "WARN"]
    for i in r.items:
        print(f"{i['level']:<4} {i['where']:<38} {i['msg']}")
    write_json(ad / "validation-report.json", {"fails": len(fails), "warnings": len(warns), "items": r.items,
                                               "rules_verified": RULES.get("_last_verified")})
    print(f"\n{len(fails)} FAIL, {len(warns)} WARN  (rules last verified {RULES.get('_last_verified')})")
    return 1 if fails or (a.strict and warns) else 0


if __name__ == "__main__":
    sys.exit(main())
