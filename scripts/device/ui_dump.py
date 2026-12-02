"""Let the agent "see" the device: saves a screenshot + UI hierarchy and prints a
compact list of on-screen elements with tap coordinates.

  launchkit.py ui --serial emulator-5554 --project P [--label home]

Open the saved PNG (image-capable agents) to judge visual quality: is this
screen populated, attractive, free of placeholder/debug data?
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from devlib import Device, record_capture  # noqa: E402
from lkcommon import asset_dir, read_json  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serial", required=True)
    ap.add_argument("--project", required=True)
    ap.add_argument("--label", default=time.strftime("ui_%H%M%S"))
    ap.add_argument("--all", action="store_true", help="list non-interactive nodes too")
    a = ap.parse_args()
    d = Device(a.serial)
    ad = asset_dir(a.project)
    out = ad / "raw" / "ui"
    png = d.screenshot(out / f"{a.label}.png")
    pkg = (read_json(ad / "app_profile.json") or {}).get("application_id")
    record_capture(ad, png, "ui", a.serial, pkg, d.version_code(pkg))
    xml = d.dump()
    (out / f"{a.label}.xml").write_text(xml, encoding="utf-8")
    w, h = d.size()
    print(f"screen {w}x{h}  screenshot: {png}")
    print(f"{'#':>3} {'kind':<14} {'center':<12} label")
    for i, n in enumerate(d.nodes(xml)):
        label = n["text"] or n["desc"] or n["id"].split("/")[-1]
        interesting = n["clickable"] or n["scrollable"] or n["editable"]
        if not (interesting or (a.all and label) or (n["text"] and len(n["text"]) < 60)):
            continue
        kind = ("edit" if n["editable"] else "scroll" if n["scrollable"] else "click" if n["clickable"] else "text")
        kind += f":{n['cls'][:8]}"
        print(f"{i:>3} {kind:<14} {str(n['center']):<12} {label[:70]!r}")


if __name__ == "__main__":
    main()
