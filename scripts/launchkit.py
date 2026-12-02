#!/usr/bin/env python3
"""android-play-launch-kit — single CLI entry point.

Usage:  python scripts/launchkit.py <command> [args...]
Run     python scripts/launchkit.py help      for the command list.

Every command automatically runs inside the skill's private .venv once
`install` has created it, so agents never need to activate anything.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lkcommon import SCRIPTS_DIR, venv_python  # noqa: E402

COMMANDS = {
    "doctor":   ("setup/doctor.py",              "Check every tool the skill needs and print fix steps"),
    "install":  ("setup/install.py",             "Create .venv, pip-install requirements, install Playwright Chromium"),
    "analyze":  ("analyze/analyze_project.py",   "Parse an Android project -> play-store-assets/app_profile.json"),
    "options":  ("setup/options.py",             "Write/validate launchkit-options.json (what the user wants generated)"),
    "emulator": ("device/emulator.py",           "List/create/boot/stop AVDs (phone, tablet7, tablet10), demo mode"),
    "build":    ("device/build_install.py",      "Build a fresh release APK/AAB and install it on a device"),
    "ui":       ("device/ui_dump.py",            "Dump current screen (XML + PNG + tappable element list)"),
    "flow":     ("device/flow_runner.py",        "Run a flow JSON: taps/types/swipes/screenshots/recordings"),
    "claims":   ("claims/claims.py",             "Claims ledger + copy trace + deception checks + policy review"),
    "render":   ("graphics/render.py",          "Render feature graphic / screenshots / thumbnail / cards"),
    "music":    ("audio/make_music.py",          "Synthesize royalty-free background music (WAV)"),
    "tts":      ("audio/tts.py",                 "Optional voiceover (Piper offline or edge-tts online)"),
    "video":    ("video/make_video.py",          "Assemble promo video (+captions, .srt, music, voiceover)"),
    "validate": ("validate/validate_assets.py",  "Validate all assets + listing text against Play/YouTube rules"),
}

NO_VENV = {"doctor", "install"}


def usage() -> None:
    print(__doc__)
    w = max(len(k) for k in COMMANDS)
    for k, (_, d) in COMMANDS.items():
        print(f"  {k.ljust(w)}  {d}")
    print("\nAdd --help after any command for its options.")


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] in ("help", "-h", "--help"):
        usage()
        return 0
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd not in COMMANDS:
        print(f"Unknown command: {cmd}\n")
        usage()
        return 2
    script = SCRIPTS_DIR / COMMANDS[cmd][0]
    py = sys.executable
    vp = venv_python()
    if cmd not in NO_VENV and vp.exists():
        py = str(vp)
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    return subprocess.call([py, str(script), *args], env=env)


if __name__ == "__main__":
    sys.exit(main())
