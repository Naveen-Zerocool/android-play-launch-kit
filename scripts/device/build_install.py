"""Build a FRESH production (release) build and install it cleanly on a device.

  launchkit.py build --project P --serial emulator-5554                # gradle clean + assembleRelease, install
  launchkit.py build --project P --serial S --apk path/to/app-release.apk  # use a user-supplied signed APK
  launchkit.py build --project P --serial S --aab app-release.aab      # AAB -> universal APK via bundletool
  options: --skip-build (reuse last output), --no-clean, --grant-all (pre-grant runtime perms),
           --debug-sign-unsigned (ONLY with user consent: sign an unsigned release APK with the
           local debug key purely for on-device capture; never upload that APK)

The installed app is uninstalled first so captures show a true first-run experience.
"""
from __future__ import annotations

import argparse
import glob
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lkcommon import IS_WIN, android_sdk, asset_dir, die, log, read_json, run, sdk_tool  # noqa: E402


def gradle_build(root: Path, module: str, clean: bool, task: str):
    gw = root / ("gradlew.bat" if IS_WIN else "gradlew")
    if not gw.exists():
        die("no gradle wrapper (gradlew) in project root")
    if not IS_WIN:
        os.chmod(gw, 0o755)
    prefix = f":{module.replace(os.sep, ':').replace('/', ':')}:" if module not in (".", "") else ""
    tasks = (["clean"] if clean else []) + [f"{prefix}{task}"]
    log(f"gradle {' '.join(tasks)} (this can take several minutes)")
    run([gw, *tasks, "--console=plain"], cwd=root, timeout=3600)


def find_output(root: Path, module: str, kind: str):
    base = root / module / "build" / "outputs"
    pat = "apk/**/release/*.apk" if kind == "apk" else "bundle/**/*elease*/*.aab"
    files = sorted(glob.glob(str(base / pat), recursive=True), key=os.path.getmtime, reverse=True)
    return [Path(f) for f in files]


def apksigner():
    sdk = android_sdk()
    bts = sorted((sdk / "build-tools").iterdir(), reverse=True) if sdk and (sdk / "build-tools").is_dir() else []
    for b in bts:
        p = b / ("apksigner.bat" if IS_WIN else "apksigner")
        if p.exists():
            return p
    return None


def debug_sign(apk: Path) -> Path:
    ks = Path.home() / ".android" / "debug.keystore"
    signer = apksigner()
    if not ks.exists() or not signer:
        die("debug keystore or apksigner not found")
    out = apk.with_name(apk.stem.replace("-unsigned", "") + "-capture-debugsigned.apk")
    run([signer, "sign", "--ks", ks, "--ks-pass", "pass:android", "--key-pass", "pass:android",
         "--ks-key-alias", "androiddebugkey", "--out", out, apk])
    log(f"signed for capture only: {out}  (DO NOT upload this file)")
    return out


def aab_to_apk(aab: Path, serial: str) -> Path:
    jar = os.environ.get("BUNDLETOOL_JAR") or next(iter(glob.glob(str(Path.home() / ".launchkit" / "bundletool*.jar"))), None)
    if not jar:
        die("bundletool jar not found. AGENT: get the current release link from "
            "https://developer.android.com/tools/bundletool (official GitHub releases), ask the user to download it "
            "to ~/.launchkit/, or set BUNDLETOOL_JAR. Or build an APK instead (assembleRelease).")
    out = aab.with_suffix(".apks")
    run(["java", "-jar", jar, "build-apks", f"--bundle={aab}", f"--output={out}", "--mode=universal", "--overwrite"])
    import zipfile
    with zipfile.ZipFile(out) as z:
        z.extract("universal.apk", out.parent)
    return out.parent / "universal.apk"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True)
    ap.add_argument("--serial", required=True, help="device serial, or comma-separated list")
    ap.add_argument("--apk"); ap.add_argument("--aab")
    ap.add_argument("--task", default="assembleRelease")
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--no-clean", action="store_true")
    ap.add_argument("--grant-all", action="store_true")
    ap.add_argument("--debug-sign-unsigned", action="store_true")
    a = ap.parse_args()
    root = Path(a.project).resolve()
    prof = read_json(asset_dir(root) / "app_profile.json") or {}
    module = prof.get("app_module", "app")
    pkg = prof.get("application_id")

    if a.apk:
        apk = Path(a.apk)
    elif a.aab:
        apk = aab_to_apk(Path(a.aab), a.serial)
    else:
        if not a.skip_build:
            gradle_build(root, module, not a.no_clean, a.task)
        outs = find_output(root, module, "apk")
        if not outs:
            die("no release APK found under build/outputs/apk/**/release/")
        signed = [o for o in outs if "unsigned" not in o.name]
        if signed:
            apk = signed[0]
        elif a.debug_sign_unsigned:
            apk = debug_sign(outs[0])
        else:
            die(f"release APK is UNSIGNED ({outs[0].name}); release signing isn't configured. ASK THE USER: "
                "(a) give a signed release APK/AAB path, or (b) allow --debug-sign-unsigned for capture only.")
    if not apk.exists():
        die(f"APK not found: {apk}")
    adb = sdk_tool("adb")
    for serial in a.serial.split(","):
        if pkg:
            run([adb, "-s", serial, "uninstall", pkg], check=False)
        log(f"installing {apk.name} on {serial}")
        run([adb, "-s", serial, "install", *(["-g"] if a.grant_all else []), "-r", apk], timeout=600)
        if pkg:
            run([adb, "-s", serial, "shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"],
                check=False)
            log(f"launched {pkg} on {serial}")
    print(apk)


if __name__ == "__main__":
    main()
