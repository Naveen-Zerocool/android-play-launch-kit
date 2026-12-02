"""Run a capture flow (JSON) on a device: navigate the real app, take store
screenshots, and record video clips.

  launchkit.py flow --project P --serial emulator-5554 --flow flows/phone.json [--device-tag phone]

Flow file format (see templates/flow.example.json):
{
  "package": "com.example.app",            # optional, defaults to app_profile.json
  "steps": [
    {"action": "launch", "clear_data": true},
    {"action": "wait", "seconds": 2},
    {"action": "wait_for", "text": "Get started", "timeout": 15},
    {"action": "tap", "text": "Get started"},          # or "id", "desc", or "x"/"y"; "exact": true; "index": n
    {"action": "type", "text": "Groceries"},
    {"action": "key", "key": "ENTER"},                 # BACK, HOME, ENTER, TAB ...
    {"action": "swipe", "direction": "up"},            # or "from": [x,y], "to": [x,y], "ms": 400
    {"action": "screenshot", "name": "01_home"},
    {"action": "record_start", "name": "clip_home", "max_seconds": 30},
    {"action": "record_stop"},
    {"action": "deeplink", "uri": "myapp://details/1"},
    {"action": "rotate", "to": "landscape"},           # portrait | landscape
    {"action": "dismiss_permission", "allow": true}    # taps Allow / Don't allow on system dialogs
  ]
}
Screenshots -> play-store-assets/raw/<device-tag>/<name>.png
Clips       -> play-store-assets/raw/clips/<device-tag>_<name>.mp4
Every capture is recorded (sha256, device, installed versionCode) in
raw/capture-manifest.json. The validator only accepts store images and video
built from these unedited captures.
On any failure the runner saves a debug screenshot + UI list and exits non-zero,
so the agent can inspect, fix the flow, and re-run.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from devlib import Device, record_capture  # noqa: E402
from lkcommon import asset_dir, die, log, read_json  # noqa: E402

ALLOW = ["Allow", "While using the app", "Only this time", "ALLOW", "Allow all"]
DENY = ["Don't allow", "Deny", "DENY", "Don’t allow"]


def locate(d: Device, st: dict, timeout: float = 10):
    t0 = time.time()
    while True:
        n = d.find(text=st.get("text"), id=st.get("id"), desc=st.get("desc"),
                   index=st.get("index", 0), exact=st.get("exact", False))
        if n or time.time() - t0 > timeout:
            return n
        time.sleep(0.7)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True)
    ap.add_argument("--serial", required=True)
    ap.add_argument("--flow", required=True)
    ap.add_argument("--device-tag", default="phone", help="phone | tablet7 | tablet10")
    a = ap.parse_args()
    flow = json.loads(Path(a.flow).read_text(encoding="utf-8-sig"))
    out = asset_dir(a.project) / "raw"
    pkg = flow.get("package") or (read_json(out.parent / "app_profile.json") or {}).get("application_id")
    d = Device(a.serial)
    w, h = d.size()
    vcode = d.version_code(pkg)
    log(f"capturing {pkg} versionCode={vcode}")

    def keep(p: Path):
        record_capture(out.parent, p, a.device_tag, a.serial, pkg, vcode)

    for i, st in enumerate(flow["steps"], 1):
        act = st["action"]
        log(f"step {i}: {json.dumps(st, ensure_ascii=False)}")
        try:
            if act == "launch":
                if not pkg:
                    raise RuntimeError("no package (set 'package' in flow)")
                if st.get("clear_data"):
                    d.sh(f"pm clear {pkg}", check=False)
                d.sh(f"monkey -p {pkg} -c android.intent.category.LAUNCHER 1", check=False)
                time.sleep(st.get("seconds", 3))
            elif act == "stop_app":
                d.sh(f"am force-stop {pkg}")
            elif act == "wait":
                time.sleep(float(st.get("seconds", 1)))
            elif act == "wait_for":
                if not locate(d, st, st.get("timeout", 15)):
                    raise RuntimeError(f"element not found: {st}")
            elif act == "tap":
                if "x" in st:
                    d.tap(st["x"], st["y"])
                else:
                    n = locate(d, st, st.get("timeout", 10))
                    if not n:
                        raise RuntimeError(f"element not found: {st}")
                    d.tap(*n["center"])
                time.sleep(st.get("after", 1.0))
            elif act == "type":
                if st.get("into"):
                    n = locate(d, {"text": st["into"]} if isinstance(st["into"], str) else st["into"])
                    if n:
                        d.tap(*n["center"]); time.sleep(0.5)
                d.type_text(st["text"])
                time.sleep(0.5)
            elif act == "key":
                d.key(st["key"]); time.sleep(st.get("after", 0.8))
            elif act == "swipe":
                if "from" in st:
                    (x1, y1), (x2, y2) = st["from"], st["to"]
                else:
                    cx, cy = w // 2, h // 2
                    dist = int(h * 0.35) if st["direction"] in ("up", "down") else int(w * 0.35)
                    x1, y1, x2, y2 = {
                        "up": (cx, cy + dist, cx, cy - dist), "down": (cx, cy - dist, cx, cy + dist),
                        "left": (cx + dist, cy, cx - dist, cy), "right": (cx - dist, cy, cx + dist, cy)}[st["direction"]]
                d.swipe(x1, y1, x2, y2, st.get("ms", 400)); time.sleep(st.get("after", 1.0))
            elif act == "screenshot":
                time.sleep(st.get("settle", 0.8))
                p = d.screenshot(out / a.device_tag / f"{st['name']}.png")
                keep(p)
                log(f"  saved {p}")
            elif act == "record_start":
                d._clip_name = st["name"]
                d.record_start(seconds=st.get("max_seconds", 60))
            elif act == "record_stop":
                p = d.record_stop(out / "clips" / f"{a.device_tag}_{d._clip_name}.mp4")
                keep(p)
                log(f"  saved {p}")
            elif act == "deeplink":
                d.sh(f"am start -W -a android.intent.action.VIEW -d '{st['uri']}' {pkg or ''}")
                time.sleep(st.get("after", 2))
            elif act == "rotate":
                d.sh("settings put system accelerometer_rotation 0")
                d.sh(f"settings put system user_rotation {1 if st['to'] == 'landscape' else 0}")
                time.sleep(1.5); w, h = d.size()
            elif act == "dismiss_permission":
                labels = ALLOW if st.get("allow", True) else DENY
                for lab in labels:
                    n = d.find(text=lab, exact=True)
                    if n:
                        d.tap(*n["center"]); time.sleep(1); break
            elif act == "shell":
                d.sh(st["cmd"], check=False)
            else:
                raise RuntimeError(f"unknown action {act}")
        except Exception as e:  # save debug context for the agent
            dbg = out / "ui" / f"FAILED_{a.device_tag}_step{i}"
            try:
                d.screenshot(dbg.with_suffix(".png"))
                visible = [(n["text"] or n["desc"] or n["id"])[:50] for n in d.nodes() if n["text"] or n["desc"]]
                dbg.with_suffix(".txt").write_text("\n".join(visible), encoding="utf-8")
            except Exception:
                pass
            die(f"step {i} failed: {e}\n  debug: {dbg}.png / .txt — inspect, fix flow, re-run")
    log("flow complete")


if __name__ == "__main__":
    main()
