"""Manage play-store-assets/launchkit-options.json — the record of WHAT the user
asked to generate on this run. Every generator reads it and skips anything the
user did not select.

    launchkit.py options init  --project <android-project>   # fresh template (all "ASK")
    launchkit.py options check --project <android-project>   # fails if any answer is missing
    launchkit.py options show  --project <android-project>

Agent workflow: run `init`, ASK the user every question in the file, fill the
answers, set "confirmed_by_user": true, then run `check`. Re-ask on every run.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lkcommon import TEMPLATES_DIR, asset_dir, die, log, read_json, write_json  # noqa: E402

TEMPLATE = TEMPLATES_DIR / "launchkit-options.template.json"


def find_ask(obj, path=""):
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.startswith("_"):
                continue
            out += find_ask(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out += find_ask(v, f"{path}[{i}]")
    elif obj == "ASK":
        out.append(path)
    return out


def load(project) -> dict:
    p = asset_dir(project) / "launchkit-options.json"
    d = read_json(p)
    if d is None:
        die(f"{p} not found — run: launchkit.py options init --project {project}")
    return d


def wants(opts: dict, dotted: str) -> bool:
    """True only if the option is explicitly True (used by generators)."""
    cur = opts
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return False
        cur = cur[part]
    return cur is True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["init", "check", "show"])
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    out = asset_dir(a.project) / "launchkit-options.json"
    if a.action == "init":
        data = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        write_json(out, data)
        log(f"wrote {out}. Ask the user every 'ASK' question, fill answers, set confirmed_by_user=true.")
        return 0
    data = load(a.project)
    if a.action == "show":
        print(json.dumps(data, indent=2))
        return 0
    missing = find_ask(data)
    if missing or data.get("confirmed_by_user") is not True:
        print("Options NOT ready. Unanswered:", ", ".join(missing) or "(none)")
        if data.get("confirmed_by_user") is not True:
            print("confirmed_by_user must be true (user reviewed the selections).")
        return 1
    log("options complete and confirmed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
