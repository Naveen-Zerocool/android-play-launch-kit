"""Emulator management for store captures.

Profiles force EXACT Play-recommended aspect ratios on the device itself
(9:16 / 16:9) via `wm size`, so raw screenshots already meet promotion
guidance with no stretching or padding.

  launchkit.py emulator list
  launchkit.py emulator images                               # installed system images
  launchkit.py emulator create --profile phone|tablet7|tablet10 [--name N] [--image "system-images;..."]
  launchkit.py emulator boot   --avd NAME [--port 5554] [--window]   # waits for full boot, prints serial
  launchkit.py emulator prep   --serial S --profile P [--orientation portrait|landscape]
                                   # applies wm size/density, demo-mode status bar, disables animations
  launchkit.py emulator reset  --serial S                     # undo prep
  launchkit.py emulator stop   --serial S
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lkcommon import IS_WIN, android_sdk, die, log, run, sdk_tool  # noqa: E402

# device-definition fallbacks (newest first) and the capture geometry we force
PROFILES = {
    "phone":    {"devices": ["pixel_8", "pixel_7", "pixel_6", "pixel_5", "pixel_4"],
                 "portrait": (1080, 1920), "landscape": (1920, 1080), "density": 420},
    "tablet7":  {"devices": ["Nexus 7 2013", "Nexus 7", "7in WSVGA (Tablet)"],
                 "portrait": (1080, 1920), "landscape": (1920, 1080), "density": 280},
    "tablet10": {"devices": ["pixel_tablet", "Nexus 10", "pixel_c", "10.1in WXGA (Tablet)"],
                 "portrait": (1440, 2560), "landscape": (2560, 1440), "density": 320},
}


def adb(serial, *args, check=True, timeout=120):
    return run([sdk_tool("adb"), "-s", serial, *args], check=check, timeout=timeout)


def shell(serial, cmd, check=True):
    return adb(serial, "shell", cmd, check=check).stdout.strip()


def installed_images():
    sdk = android_sdk()
    if not sdk or not (sdk / "system-images").is_dir():
        return []
    out = []
    for p in (sdk / "system-images").glob("*/*/*"):
        if (p / "system.img").exists() or (p / "source.properties").exists():
            out.append("system-images;" + ";".join(p.relative_to(sdk / "system-images").parts))
    def key(s):
        api = s.split(";")[1].replace("android-", "")
        num = float(re.sub(r"[^\d.]", "", api) or 0)
        return (num, "playstore" in s, "x86_64" in s or "arm64" in s)
    return sorted(out, key=key, reverse=True)


def best_image():
    import platform
    arch = "arm64-v8a" if platform.machine().lower() in ("arm64", "aarch64") else "x86_64"
    imgs = [i for i in installed_images() if i.endswith(arch) and "google_apis" in i and "ps16k" not in i]
    imgs = imgs or [i for i in installed_images() if i.endswith(arch)]
    return imgs[0] if imgs else None


def device_ids():
    r = run([sdk_tool("avdmanager"), "list", "device", "-c"], check=False)
    return [l.strip() for l in (r.stdout or "").splitlines() if l.strip()]


def list_avds():
    emu = sdk_tool("emulator")
    if not emu:
        die("emulator binary not found — run doctor")
    return [l.strip() for l in run([emu, "-list-avds"]).stdout.splitlines()
            if l.strip() and not l.startswith("INFO")]


def running():
    r = run([sdk_tool("adb"), "devices"], check=False)
    out = []
    for line in r.stdout.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            name = None
            if parts[0].startswith("emulator-"):
                n = run([sdk_tool("adb"), "-s", parts[0], "emu", "avd", "name"], check=False).stdout
                name = n.splitlines()[0].strip() if n else None
            out.append((parts[0], name))
    return out


def cmd_create(a):
    am = sdk_tool("avdmanager")
    if not am:
        die("avdmanager not found. AGENT: open https://developer.android.com/tools/sdkmanager LIVE and guide "
            "the user to install 'Android SDK Command-line Tools (latest)'.")
    image = a.image or best_image()
    if not image:
        die("no system image installed. AGENT: verify the current command at "
            "https://developer.android.com/tools/sdkmanager and ask the user to run e.g. "
            "sdkmanager \"system-images;android-<API>;google_apis;x86_64\" (needs their consent/licence).")
    prof = PROFILES[a.profile]
    ids = device_ids()
    dev = next((d for d in prof["devices"] if d in ids), None)
    if not dev:
        die(f"none of {prof['devices']} available in this avdmanager. Update cmdline-tools.")
    name = a.name or f"LaunchKit_{a.profile}"
    log(f"creating AVD {name}: device='{dev}' image={image}")
    p = subprocess.run([str(am), "create", "avd", "-n", name, "-k", image, "-d", dev, "--force"],
                       input="no\n", text=True, capture_output=True)
    if p.returncode != 0:
        die(p.stdout + p.stderr)
    cfg = Path(os.environ.get("ANDROID_AVD_HOME", Path.home() / ".android" / "avd")) / f"{name}.avd" / "config.ini"
    if cfg.exists():
        t = cfg.read_text(encoding="utf-8")
        for k, v in {"hw.keyboard": "yes", "hw.gpu.enabled": "yes", "hw.gpu.mode": "auto",
                     "disk.dataPartition.size": "6G", "hw.ramSize": "4096"}.items():
            t = re.sub(rf"^{re.escape(k)}=.*$", f"{k}={v}", t, flags=re.M) if re.search(rf"^{re.escape(k)}=", t, re.M) \
                else t + f"\n{k}={v}"
        cfg.write_text(t, encoding="utf-8")
    print(name)


def cmd_boot(a):
    for serial, name in running():
        if name == a.avd:
            log(f"{a.avd} already running as {serial}")
            print(serial)
            return
    port = a.port
    used = {s for s, _ in running()}
    while f"emulator-{port}" in used:
        port += 2
    serial = f"emulator-{port}"
    args = [str(sdk_tool("emulator")), "-avd", a.avd, "-port", str(port), "-no-boot-anim",
            "-no-audio", "-no-snapshot-save", "-gpu", "auto"]
    if not a.window:
        args.append("-no-window")
    logf = open(Path.home() / f".launchkit-emulator-{a.avd}.log", "w")
    kw = {"stdout": logf, "stderr": subprocess.STDOUT, "stdin": subprocess.DEVNULL}
    if IS_WIN:
        kw["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    subprocess.Popen(args, **kw)
    log(f"booting {a.avd} on {serial} (log: {logf.name})")
    run([sdk_tool("adb"), "-s", serial, "wait-for-device"], timeout=a.timeout)
    t0 = time.time()
    while time.time() - t0 < a.timeout:
        r = run([sdk_tool("adb"), "-s", serial, "shell", "getprop", "sys.boot_completed"], check=False)
        if r.stdout.strip() == "1":
            time.sleep(3)
            log("boot completed")
            print(serial)
            return
        time.sleep(3)
    die(f"boot timeout after {a.timeout}s — see {logf.name}")


def cmd_prep(a):
    s = a.serial
    prof = PROFILES[a.profile]
    w, h = prof[a.orientation]
    log(f"prep {s}: wm size {w}x{h} density {prof['density']} ({a.profile}, {a.orientation})")
    shell(s, f"wm size {w}x{h}")
    shell(s, f"wm density {prof['density']}")
    shell(s, "settings put system accelerometer_rotation 0")
    shell(s, "settings put system user_rotation 0")
    for k in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
        shell(s, f"settings put global {k} {'0' if a.no_animations else '1'}")
    demo_on(s)


def demo_on(s):
    shell(s, "settings put global sysui_demo_allowed 1")
    b = "am broadcast -a com.android.systemui.demo -e command"
    for c in ("enter", "clock -e hhmm 0941", "battery -e level 100 -e plugged false",
              "network -e wifi show -e level 4 -e fully true",
              "network -e mobile show -e datatype none -e level 4 -e fully true",
              "notifications -e visible false", "status -e volume hide -e bluetooth hide -e alarm hide"):
        shell(s, f"{b} {c}", check=False)
    log("demo mode on (clean status bar: 9:41, full battery/wifi/signal, no notifications)")


def cmd_reset(a):
    s = a.serial
    shell(s, "wm size reset")
    shell(s, "wm density reset")
    shell(s, "am broadcast -a com.android.systemui.demo -e command exit", check=False)
    for k in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
        shell(s, f"settings put global {k} 1")
    log("reset done")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("list")
    sp.add_parser("images")
    c = sp.add_parser("create"); c.add_argument("--profile", choices=PROFILES, required=True)
    c.add_argument("--name"); c.add_argument("--image")
    b = sp.add_parser("boot"); b.add_argument("--avd", required=True); b.add_argument("--port", type=int, default=5554)
    b.add_argument("--window", action="store_true", help="show emulator window (default headless)")
    b.add_argument("--timeout", type=int, default=600)
    p = sp.add_parser("prep"); p.add_argument("--serial", required=True)
    p.add_argument("--profile", choices=PROFILES, required=True)
    p.add_argument("--orientation", choices=["portrait", "landscape"], default="portrait")
    p.add_argument("--keep-animations", dest="no_animations", action="store_false",
                   help="keep animations (use while RECORDING video so motion looks natural)")
    r = sp.add_parser("reset"); r.add_argument("--serial", required=True)
    s = sp.add_parser("stop"); s.add_argument("--serial", required=True)
    a = ap.parse_args()
    if not sdk_tool("adb"):
        die("adb not found — run doctor and follow the live-verified SDK setup steps")
    if a.cmd == "list":
        print("AVDs:", *list_avds(), sep="\n  ")
        print("Running:", *[f"{s} ({n})" for s, n in running()] or ["none"], sep="\n  ")
        print("Profiles:", ", ".join(PROFILES))
    elif a.cmd == "images":
        print(*installed_images() or ["none"], sep="\n")
        print("best:", best_image())
    elif a.cmd == "create":
        cmd_create(a)
    elif a.cmd == "boot":
        cmd_boot(a)
    elif a.cmd == "prep":
        cmd_prep(a)
    elif a.cmd == "reset":
        cmd_reset(a)
    elif a.cmd == "stop":
        adb(a.serial, "emu", "kill", check=False)
        log(f"stopped {a.serial}")


if __name__ == "__main__":
    main()
