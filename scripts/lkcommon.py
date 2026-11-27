"""Shared helpers for android-play-launch-kit scripts (stdlib only, so doctor works before install)."""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_DIR / "scripts"
TEMPLATES_DIR = SKILL_DIR / "templates"
GRAPHIC_TEMPLATES_DIR = SCRIPTS_DIR / "graphics" / "templates"
REFERENCES_DIR = SKILL_DIR / "references"
VENV_DIR = SKILL_DIR / ".venv"
VOICES_DIR = SKILL_DIR / ".voices"  # Piper voice models (downloaded on request)
IS_WIN = platform.system() == "Windows"
EXE = ".exe" if IS_WIN else ""

# Default output folder name inside the target Android project
ASSET_DIR_NAME = "play-store-assets"


def log(msg: str) -> None:
    print(f"[launchkit] {msg}", flush=True)


def die(msg: str, code: int = 1) -> None:
    print(f"[launchkit] ERROR: {msg}", file=sys.stderr, flush=True)
    sys.exit(code)


def venv_python() -> Path:
    return VENV_DIR / ("Scripts/python.exe" if IS_WIN else "bin/python")


def run(cmd, check=True, capture=True, timeout=None, env=None, cwd=None, text=True):
    """Run a command (list). Returns CompletedProcess."""
    cmd = [str(c) for c in cmd]
    try:
        return subprocess.run(
            cmd, check=check, capture_output=capture, timeout=timeout,
            env=env, cwd=cwd, text=text,
            encoding="utf-8" if text else None, errors="replace" if text else None,
        )
    except FileNotFoundError:
        die(f"command not found: {cmd[0]}")
    except subprocess.CalledProcessError as e:
        out = (e.stdout or "") + (e.stderr or "") if text else ""
        die(f"command failed ({e.returncode}): {' '.join(cmd)}\n{out[-4000:]}")


def read_json(path, default=None):
    p = Path(path)
    if not p.exists():
        return default
    # utf-8-sig: tolerate the BOM that Windows PowerShell's Set-Content/Out-File adds
    return json.loads(p.read_text(encoding="utf-8-sig"))


def write_json(path, data) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- Android SDK
def android_sdk() -> Path | None:
    for var in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        v = os.environ.get(var)
        if v and Path(v).is_dir():
            return Path(v)
    candidates = []
    home = Path.home()
    if IS_WIN:
        la = os.environ.get("LOCALAPPDATA")
        if la:
            candidates.append(Path(la) / "Android" / "Sdk")
    elif platform.system() == "Darwin":
        candidates.append(home / "Library" / "Android" / "sdk")
    else:
        candidates.append(home / "Android" / "Sdk")
    for c in candidates:
        if c.is_dir():
            return c
    return None


def sdk_tool(name: str) -> Path | None:
    """Locate adb / emulator / avdmanager / sdkmanager."""
    sdk = android_sdk()
    bat = ".bat" if IS_WIN else ""
    if sdk:
        if name == "adb":
            p = sdk / "platform-tools" / f"adb{EXE}"
            if p.exists():
                return p
        elif name == "emulator":
            p = sdk / "emulator" / f"emulator{EXE}"
            if p.exists():
                return p
        elif name in ("avdmanager", "sdkmanager"):
            ct = sdk / "cmdline-tools"
            dirs = []
            if ct.is_dir():
                dirs.append(ct / "latest" / "bin")
                dirs.append(ct / "bin")  # some installs unpack without 'latest'
                dirs += sorted((d / "bin" for d in ct.iterdir() if d.is_dir()), reverse=True)
            dirs.append(sdk / "tools" / "bin")
            for d in dirs:
                p = d / f"{name}{bat}"
                if p.exists():
                    return p
    w = shutil.which(name)
    return Path(w) if w else None


def ffmpeg_bin(name: str = "ffmpeg") -> str | None:
    """System ffmpeg/ffprobe first, then imageio-ffmpeg's bundled ffmpeg (no ffprobe there)."""
    w = shutil.which(name)
    if w:
        return w
    if name == "ffmpeg":
        try:
            import imageio_ffmpeg  # type: ignore
            return imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            return None
    return None


def asset_dir(project: str | Path) -> Path:
    d = Path(project).resolve() / ASSET_DIR_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d
