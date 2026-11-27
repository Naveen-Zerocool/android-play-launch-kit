"""Environment doctor: reports what is installed, what is missing, and where the
OFFICIAL install instructions live. The agent must open those URLs live and
summarise the current steps for the user — never paste install steps from memory.

    python scripts/launchkit.py doctor [--json]
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lkcommon import (VENV_DIR, VOICES_DIR, android_sdk, ffmpeg_bin, sdk_tool,  # noqa: E402,F401
                      venv_python)

OFFICIAL = {
    "python": "https://www.python.org/downloads/",
    "java": "https://developer.android.com/build/jdks",
    "android_sdk": "https://developer.android.com/studio",
    "cmdline_tools": "https://developer.android.com/tools/sdkmanager",
    "avdmanager": "https://developer.android.com/tools/avdmanager",
    "emulator": "https://developer.android.com/studio/run/emulator-commandline",
    "adb": "https://developer.android.com/tools/adb",
    "ffmpeg": "https://ffmpeg.org/download.html",
    "piper": "https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/CLI.md",
    "edge_tts": "https://pypi.org/project/edge-tts/",
    "bundletool": "https://developer.android.com/tools/bundletool",
}


def version(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30,
                           encoding="utf-8", errors="replace")
        out = (r.stdout or r.stderr).strip().splitlines()
        return out[0][:120] if out else "ok"
    except Exception:
        return None


def check():
    res = []

    def add(name, ok, detail, required, fix_key=None, auto=False):
        res.append({"name": name, "ok": bool(ok), "detail": detail or "",
                    "required": required, "official_docs": OFFICIAL.get(fix_key) if fix_key else None,
                    "auto_installable": auto})

    add("python>=3.9", sys.version_info >= (3, 9), sys.version.split()[0], True, "python")

    venv_ok = venv_python().exists()
    add("skill .venv", venv_ok, str(VENV_DIR) if venv_ok else "run: launchkit.py install", True, auto=True)

    py = str(venv_python()) if venv_ok else sys.executable
    for mod in ("PIL", "numpy", "playwright", "imageio_ffmpeg"):
        r = subprocess.run([py, "-c", f"import {mod}"], capture_output=True)
        add(f"py:{mod}", r.returncode == 0, "" if r.returncode == 0 else "run: launchkit.py install",
            mod != "imageio_ffmpeg", auto=True)

    # Playwright chromium present?
    r = subprocess.run([py, "-c", "from playwright.sync_api import sync_playwright\n"
                        "with sync_playwright() as p:\n b=p.chromium.launch(); b.close()"],
                       capture_output=True, text=True)
    add("playwright chromium", r.returncode == 0,
        "" if r.returncode == 0 else "run: launchkit.py install", True, auto=True)

    sys_ff = shutil.which("ffmpeg")
    r = subprocess.run([py, "-c", "import imageio_ffmpeg as i; print(i.get_ffmpeg_exe())"], capture_output=True, text=True)
    pip_ff = r.stdout.strip() if r.returncode == 0 else None
    if sys_ff:
        add("ffmpeg", True, f"system: {version([sys_ff, '-version'])}", True, "ffmpeg")
    elif pip_ff:
        add("ffmpeg", True, "using .venv fallback (imageio-ffmpeg) — works; a system ffmpeg is optional "
            "(see references/optional-tools.md)", True, "ffmpeg")
    else:
        add("ffmpeg", False, "missing — run: launchkit.py install (adds the pip fallback)", True, "ffmpeg", auto=True)
    fp = ffmpeg_bin("ffprobe")
    add("ffprobe", fp, version([fp, "-version"]) if fp else "missing (validator falls back to ffmpeg -i)",
        False, "ffmpeg")

    java = shutil.which("java")
    add("java (JDK 17+ for Gradle)", java, version([java, "-version"]) if java else "missing", True, "java")

    sdk = android_sdk()
    add("Android SDK", sdk, str(sdk) if sdk else "ANDROID_HOME not set / SDK not found", True, "android_sdk")
    for tool, key in (("adb", "adb"), ("emulator", "emulator"), ("avdmanager", "avdmanager"),
                      ("sdkmanager", "cmdline_tools")):
        p = sdk_tool(tool)
        add(tool, p, str(p) if p else "missing", True, key)

    if sdk:
        imgs = sorted(str(p.relative_to(sdk)).replace("\\", "/")
                      for p in (sdk / "system-images").glob("*/*/*") if p.is_dir()) \
            if (sdk / "system-images").is_dir() else []
        add("emulator system image", imgs, ", ".join(imgs[-6:]) if imgs else "none installed", True, "cmdline_tools")

    adb = sdk_tool("adb")
    if adb:
        r = subprocess.run([str(adb), "devices"], capture_output=True, text=True)
        devs = [l.split()[0] for l in r.stdout.splitlines()[1:] if l.strip().endswith("device")]
        add("connected devices", True, ", ".join(devs) if devs else "none running (ok)", False)

    r = subprocess.run([py, "-c", "import piper"], capture_output=True)
    voices = sorted(p.stem for p in VOICES_DIR.glob("*.onnx")) if VOICES_DIR.is_dir() else []
    if r.returncode == 0:
        detail = f"installed in .venv; voices: {', '.join(voices) or 'none — add with --piper-voice <name>'}"
    else:
        detail = ("not installed (only for voiceover). With consent: "
                  "launchkit.py install --extras-only --piper --piper-voice en_US-lessac-medium")
    add("piper TTS (optional, OFFLINE voiceover)", r.returncode == 0 and bool(voices), detail, False, "piper")
    r = subprocess.run([py, "-c", "import edge_tts"], capture_output=True)
    add("edge-tts (optional, ONLINE voiceover)", r.returncode == 0,
        "installed" if r.returncode == 0 else
        "not installed (sends text to Microsoft). Only with consent: launchkit.py install --extras-only --edge-tts",
        False, "edge_tts")
    bt = shutil.which("bundletool") or any((Path.home() / ".launchkit").glob("bundletool*.jar"))
    add("bundletool (only for AAB -> APK)", bt, "found" if bt else "not needed if building APK", False, "bundletool")
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    res = check()
    if a.json:
        print(json.dumps(res, indent=2))
        return 0 if all(r["ok"] for r in res if r["required"]) else 1
    print("\nandroid-play-launch-kit doctor\n" + "-" * 60)
    for r in res:
        mark = "OK " if r["ok"] else ("!! " if r["required"] else "-- ")
        print(f"{mark} {r['name']:<42} {r['detail']}")
    missing = [r for r in res if r["required"] and not r["ok"]]
    if missing:
        print("\nMissing required items:")
        for r in missing:
            if r["auto_installable"]:
                print(f"  * {r['name']}: run  python scripts/launchkit.py install")
            else:
                print(f"  * {r['name']}: user must install. AGENT: open {r['official_docs']} LIVE, "
                      f"read the current steps for this OS, and give them to the user.")
        return 1
    print("\nAll required tools present.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
