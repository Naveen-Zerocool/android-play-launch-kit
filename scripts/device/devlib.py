"""Device helpers shared by ui_dump.py and flow_runner.py (adb + uiautomator)."""
from __future__ import annotations

import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lkcommon import die, run, sdk_tool  # noqa: E402

BOUNDS = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")
MANIFEST_NAME = "capture-manifest.json"


def sha256(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def record_capture(asset_dir: Path, file: Path, device: str, serial: str, package: str | None,
                   version_code: str | None):
    """Append a real device capture to raw/capture-manifest.json (provenance for the validator:
    store screenshots and video must be unedited captures of the submitted build)."""
    import json
    man_path = asset_dir / "raw" / MANIFEST_NAME
    man = json.loads(man_path.read_text(encoding="utf-8-sig")) if man_path.exists() else {"captures": []}
    rel = file.resolve().relative_to(asset_dir.resolve()).as_posix()
    man["captures"] = [c for c in man["captures"] if c["path"] != rel]
    man["captures"].append({"path": rel, "sha256": sha256(file), "device": device, "serial": serial,
                            "package": package, "version_code": version_code,
                            "time": time.strftime("%Y-%m-%dT%H:%M:%S")})
    man_path.parent.mkdir(parents=True, exist_ok=True)
    man_path.write_text(json.dumps(man, indent=2), encoding="utf-8")


class Device:
    def __init__(self, serial: str):
        self.serial = serial
        self.adb = sdk_tool("adb")
        if not self.adb:
            die("adb not found")
        self._rec = None

    def sh(self, cmd: str, check=True, timeout=60):
        return run([self.adb, "-s", self.serial, "shell", cmd], check=check, timeout=timeout).stdout

    def screenshot(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = subprocess.run([str(self.adb), "-s", self.serial, "exec-out", "screencap", "-p"],
                              capture_output=True, check=True).stdout
        if not data.startswith(b"\x89PNG"):
            die("screencap did not return a PNG (screen locked or secure FLAG_SECURE window?)")
        path.write_bytes(data)
        return path

    def dump(self) -> str:
        for _ in range(3):
            out = run([self.adb, "-s", self.serial, "exec-out", "uiautomator", "dump", "/dev/tty"],
                      check=False, timeout=60).stdout
            i = out.find("<?xml")
            j = out.rfind("</hierarchy>")
            if i >= 0 and j > i:
                return out[i:j + len("</hierarchy>")]
            self.sh("uiautomator dump /sdcard/lk_ui.xml", check=False)
            out = self.sh("cat /sdcard/lk_ui.xml", check=False)
            if "<hierarchy" in out:
                return out[out.find("<?xml"):]
            time.sleep(1)
        die("uiautomator dump failed (animating screen? try again after a wait)")

    def nodes(self, xml: str | None = None):
        root = ET.fromstring(xml or self.dump())
        out = []
        for n in root.iter("node"):
            m = BOUNDS.match(n.get("bounds", ""))
            if not m:
                continue
            x1, y1, x2, y2 = map(int, m.groups())
            out.append({
                "text": n.get("text", ""), "desc": n.get("content-desc", ""), "id": n.get("resource-id", ""),
                "cls": n.get("class", "").split(".")[-1], "clickable": n.get("clickable") == "true",
                "scrollable": n.get("scrollable") == "true", "editable": n.get("class", "").endswith("EditText"),
                "focused": n.get("focused") == "true", "pkg": n.get("package", ""),
                "bounds": (x1, y1, x2, y2), "center": ((x1 + x2) // 2, (y1 + y2) // 2),
            })
        return out

    def find(self, text=None, id=None, desc=None, index=0, exact=False):
        ns = self.nodes()
        def match(val, want):
            if want is None:
                return True
            return val == want if exact else want.lower() in val.lower()
        hits = [n for n in ns if match(n["text"], text) and match(n["id"], id) and match(n["desc"], desc)
                and (text or id or desc)]
        if not exact and text:
            ex = [n for n in hits if n["text"].lower() == text.lower()]
            hits = ex + [h for h in hits if h not in ex]
        return hits[index] if len(hits) > index else None

    def tap(self, x, y):
        self.sh(f"input tap {x} {y}")

    def type_text(self, s: str):
        esc = s.replace("\\", "\\\\").replace(" ", "%s")
        for ch in "\"'`$&|;<>()*~!?#":
            esc = esc.replace(ch, "\\" + ch)
        self.sh(f"input text {esc}")

    def key(self, k: str):
        self.sh(f"input keyevent {k if k.isdigit() else 'KEYCODE_' + k.upper()}")

    def swipe(self, x1, y1, x2, y2, ms=350):
        self.sh(f"input swipe {x1} {y1} {x2} {y2} {ms}")

    def version_code(self, package: str | None):
        if not package:
            return None
        out = self.sh(f"dumpsys package {package}", check=False)
        m = re.search(r"versionCode=(\d+)", out)
        return m.group(1) if m else None

    def size(self):
        out = self.sh("wm size")
        m = re.findall(r"(\d+)x(\d+)", out)
        w, h = map(int, m[-1])
        return w, h

    # ---- screen recording (max 180 s per Android limit)
    def record_start(self, remote="/sdcard/lk_rec.mp4", seconds=60, bitrate=12_000_000):
        if self._rec:
            die("recording already running")
        self._remote = remote
        self._rec = subprocess.Popen([str(self.adb), "-s", self.serial, "shell", "screenrecord",
                                      "--bit-rate", str(bitrate), "--time-limit", str(min(seconds, 180)), remote],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1.0)

    def record_stop(self, local: Path):
        if not self._rec:
            die("no recording running")
        self.sh("pkill -INT screenrecord", check=False)
        try:
            self._rec.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self._rec.kill()
        self._rec = None
        time.sleep(1.5)
        local.parent.mkdir(parents=True, exist_ok=True)
        run([self.adb, "-s", self.serial, "pull", self._remote, local], timeout=300)
        self.sh(f"rm {self._remote}", check=False)
        return local
