"""Installs ONLY low-risk, user-space dependencies into the skill's private .venv:
  * PyPI packages from requirements.txt (pillow, numpy, playwright, imageio-ffmpeg)
  * Playwright's Chromium build (official Playwright CDN, user cache dir)

Optional voiceover engines (ONLY after the user chose voiceover and agreed):
  --piper [--piper-voice en_US-lessac-medium ...]
        Offline TTS. Installs the official `piper-tts` package (PyPI, GPL-3.0) into the
        .venv and downloads the chosen voice model(s) into <skill>/.voices/.
        Narration never leaves the machine.
  --edge-tts
        ONLINE TTS. Installs `edge-tts` (PyPI, LGPL-3.0). It sends the narration
        text to Microsoft's online text-to-speech service.
  --extras-only
        Skip the base requirements and Chromium (use when adding a TTS engine later).

It never touches system packages, PATH, the Android SDK, or admin settings.

    python scripts/launchkit.py install
    python scripts/launchkit.py install --extras-only --piper --piper-voice en_US-lessac-medium
    python scripts/launchkit.py install --extras-only --edge-tts
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import venv
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lkcommon import SKILL_DIR, VENV_DIR, VOICES_DIR, log, venv_python  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--piper", action="store_true", help="install offline Piper TTS (ask user first)")
    ap.add_argument("--piper-voice", action="append", default=[],
                    help="Piper voice to download, e.g. en_US-lessac-medium (repeatable)")
    ap.add_argument("--edge-tts", action="store_true", help="install edge-tts (ONLINE; ask user first)")
    ap.add_argument("--extras-only", action="store_true", help="only install the requested TTS extras")
    a = ap.parse_args()

    if not venv_python().exists():
        log(f"creating venv at {VENV_DIR}")
        venv.EnvBuilder(with_pip=True, clear=False).create(VENV_DIR)
    py = str(venv_python())

    def pip(*args):
        base = [py, "-m", "pip", "install", "--disable-pip-version-check", "-q", *args]
        if subprocess.call(base) == 0:
            return
        # Antivirus HTTPS scanning / corporate proxies install a custom root CA in the OS
        # store; Python's bundled certifi doesn't know it. Retry using the OS trust store
        # (pip's 'truststore' feature — the default in newer pip). Certificates are still verified.
        log("retrying with the operating-system certificate store (pip truststore)")
        subprocess.check_call([*base[:4], "--use-feature=truststore", *base[4:]])

    if not a.extras_only:
        log("upgrading pip")
        pip("--upgrade", "pip")
        log("installing requirements.txt")
        pip("-r", str(SKILL_DIR / "requirements.txt"))

    if a.piper or a.piper_voice:
        log("installing piper-tts (offline voiceover, GPL-3.0) into the skill .venv")
        pip("piper-tts")
        VOICES_DIR.mkdir(parents=True, exist_ok=True)
        for v in a.piper_voice:
            log(f"downloading Piper voice '{v}' to {VOICES_DIR}")
            subprocess.check_call([py, "-m", "piper.download_voices", v, "--data-dir", str(VOICES_DIR)])
        if not a.piper_voice:
            log("no voice downloaded yet. List voices:  .venv python -m piper.download_voices ; then re-run "
                "with --extras-only --piper-voice <name>")

    if a.edge_tts:
        log("installing edge-tts (ONLINE voiceover: narration text is sent to Microsoft's TTS service)")
        pip("edge-tts")

    if not a.extras_only:
        log("installing Playwright Chromium (headless renderer)")
        subprocess.check_call([py, "-m", "playwright", "install", "chromium"])
    log("done. Run: python scripts/launchkit.py doctor")


if __name__ == "__main__":
    main()
