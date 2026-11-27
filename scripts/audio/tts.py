"""Optional voiceover. Runs ONLY if the user selected voiceover in launchkit-options.json.

  launchkit.py tts --project P --engine piper    --voice en_US-lessac-medium   (or a path to a .onnx)
  launchkit.py tts --project P --engine edge-tts --voice en-US-AriaNeural

Reads play-store-assets/video/storyboard.json, synthesizes every segment's
"voiceover" text to video/vo/NN.wav and writes video/vo/manifest.json with
durations (make_video.py stretches still segments to fit the narration).

Engines (see references/optional-tools.md for how to ask the user):
  piper    — fully offline. Install into the .venv with
             launchkit.py install --extras-only --piper --piper-voice <voice>
  edge-tts — ONLINE: the narration text is sent to Microsoft's TTS service.
             Only after the user explicitly agreed: launchkit.py install --extras-only --edge-tts
             List voices: .venv python -m edge_tts --list-voices
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "setup"))
from lkcommon import VOICES_DIR, asset_dir, die, ffmpeg_bin, log, read_json, write_json  # noqa: E402
from options import wants  # noqa: E402


def probe_duration(path: Path) -> float:
    r = subprocess.run([ffmpeg_bin("ffmpeg"), "-hide_banner", "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    if not m:
        return 0.0
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def piper_cmd(voice: str):
    """Piper from the skill .venv (pip 'piper-tts'); falls back to a standalone `piper` on PATH."""
    if subprocess.run([sys.executable, "-c", "import piper"], capture_output=True).returncode == 0:
        base = [sys.executable, "-m", "piper"]
    elif shutil.which("piper"):
        base = [shutil.which("piper")]
    else:
        die("Piper is not installed. With the user's consent run:\n"
            "  python scripts/launchkit.py install --extras-only --piper --piper-voice en_US-lessac-medium")
    if voice.endswith(".onnx"):
        if not Path(voice).exists():
            die(f"voice model not found: {voice}")
        return base + ["-m", voice]
    if not (VOICES_DIR / f"{voice}.onnx").exists():
        die(f"Piper voice '{voice}' not downloaded. Run:\n"
            f"  python scripts/launchkit.py install --extras-only --piper-voice {voice}")
    return base + ["-m", voice, "--data-dir", str(VOICES_DIR)]


def piper_say(text, voice, out: Path):
    # --input-file is the documented way to pass text (stdin isn't documented for the pip CLI)
    txt = out.with_suffix(".txt")
    txt.write_text(text, encoding="utf-8")
    p = subprocess.run([*piper_cmd(voice), "--input-file", str(txt), "-f", str(out)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    txt.unlink(missing_ok=True)
    if p.returncode != 0 or not out.exists():
        die(f"piper failed: {(p.stderr or p.stdout)[-1500:]}")


def edge_say(text, voice, out: Path):
    mp3 = out.with_suffix(".mp3")
    p = subprocess.run([sys.executable, "-m", "edge_tts", "--voice", voice, "--text", text,
                        "--write-media", str(mp3)], capture_output=True, text=True)
    if p.returncode != 0:
        die(f"edge-tts failed: {p.stderr[-1500:]}")
    subprocess.run([ffmpeg_bin("ffmpeg"), "-y", "-loglevel", "error", "-i", str(mp3), "-ar", "48000",
                    "-ac", "1", str(out)], check=True)
    mp3.unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True)
    ap.add_argument("--engine", choices=["piper", "edge-tts"], required=True)
    ap.add_argument("--voice", required=True, help="piper: .onnx model path; edge-tts: voice name")
    a = ap.parse_args()
    ad = asset_dir(a.project)
    opts = read_json(ad / "launchkit-options.json") or {}
    if not wants(opts, "video.voiceover"):
        die("voiceover was not selected by the user in launchkit-options.json — not generating")
    if a.engine == "edge-tts" and not wants(opts, "video.edge_tts_consent"):
        die("edge-tts sends the narration text to Microsoft's online service and the user has not consented "
            "(video.edge_tts_consent != true). Ask using references/optional-tools.md §1c, or use --engine piper.")
    sb = read_json(ad / "video" / "storyboard.json")
    if not sb:
        die("video/storyboard.json missing")
    vo_dir = ad / "video" / "vo"
    vo_dir.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for i, seg in enumerate(sb["segments"]):
        text = (seg.get("voiceover") or "").strip()
        if not text:
            continue
        out = vo_dir / f"{i:02d}.wav"
        (piper_say if a.engine == "piper" else edge_say)(text, a.voice, out)
        manifest[str(i)] = {"file": str(out.relative_to(ad)).replace("\\", "/"), "duration": probe_duration(out)}
        log(f"segment {i}: {manifest[str(i)]['duration']:.2f}s")
    write_json(vo_dir / "manifest.json", {"engine": a.engine, "voice": a.voice, "segments": manifest})
    log(f"wrote {vo_dir / 'manifest.json'}")


if __name__ == "__main__":
    main()
