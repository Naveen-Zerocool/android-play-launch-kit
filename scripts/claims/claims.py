"""Claims ledger + copy trace (Deceptive Behavior protection).

  launchkit.py claims init    --project P   # create claims.json from the template (agent fills it from code)
  launchkit.py claims extract --project P   # collect every copy unit -> copy-trace.json (keeps old mappings)
  launchkit.py claims check   --project P   # ledger + trace + deception checks (also run by `validate`)
  launchkit.py claims review  --project P   # write policy-review.md for the self-review + Gate 3
  launchkit.py claims approve --project P   # ONLY after the user explicitly approved policy-review.md
                                            # (records approval for exactly the current copy)

Workflow: build claims.json while analysing the code (step 3) -> capture evidence (step 8)
-> write copy only from verified / user-kept claims -> extract -> map units -> check -> review.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "validate"))
from claimslib import check, claim_index, copy_fingerprint, extract  # noqa: E402
from lkcommon import TEMPLATES_DIR, asset_dir, log, read_json, write_json  # noqa: E402


class Collector:
    def __init__(self):
        self.items = []

    def fail(self, w, m): self.items.append(("FAIL", w, m))
    def warn(self, w, m): self.items.append(("WARN", w, m))
    def ok(self, w, m): self.items.append(("OK", w, m))


def run_checks(ad: Path):
    import deception
    r = Collector()
    check(ad, r)
    deception.run(ad, r)
    return r.items


def md_escape(s: str) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def review(ad: Path):
    items = run_checks(ad)
    claims = claim_index(read_json(ad / "claims.json") or {})
    trace = (read_json(ad / "copy-trace.json") or {}).get("units", [])
    tpl = (TEMPLATES_DIR / "policy-review.md.tmpl").read_text(encoding="utf-8")
    fails = [i for i in items if i[0] == "FAIL"]
    warns = [i for i in items if i[0] == "WARN"]

    ctab = ["| ID | Kind | Claim | Status | Evidence | Limits | User decision |", "|---|---|---|---|---|---|---|"]
    for cid, c in claims.items():
        ev = c.get("evidence", {})
        lim = ", ".join(k for k, v in (c.get("availability") or {}).items() if v) or "—"
        dec = c.get("user_decision") or "—"
        if c.get("decision_note"):
            dec += f": {c['decision_note']}"
        ctab.append(f"| {cid} | {c.get('kind')} | {md_escape(c.get('text', ''))} | {c.get('status')} | "
                    f"{md_escape(', '.join(ev.get('code', [])[:2]))}<br>{md_escape(', '.join(ev.get('captures', [])[:2]))} | "
                    f"{lim} | {md_escape(dec)} |")
    ttab = ["| Where | Text | Claims |", "|---|---|---|"]
    for u in trace:
        ttab.append(f"| {u['location']} | {md_escape(u['text'][:110])} | "
                    f"{'neutral' if u.get('non_claim') else ', '.join(u.get('claims', [])) or '**UNMAPPED**'} |")

    def lst(xs):
        return "\n".join(f"- **{lvl}** `{w}`: {md_escape(m)}" for lvl, w, m in xs) or "- none"

    out = (tpl.replace("{{DATE}}", time.strftime("%Y-%m-%d"))
              .replace("{{N_FAIL}}", str(len(fails))).replace("{{N_WARN}}", str(len(warns)))
              .replace("{{N_CLAIMS}}", str(len(claims))).replace("{{N_UNITS}}", str(len(trace)))
              .replace("{{CLAIMS_TABLE}}", "\n".join(ctab)).replace("{{TRACE_TABLE}}", "\n".join(ttab))
              .replace("{{FAILS}}", lst(fails)).replace("{{WARNS}}", lst(warns)))
    p = ad / "policy-review.md"
    p.write_text(out, encoding="utf-8")
    log(f"wrote {p}  ({len(fails)} FAIL, {len(warns)} WARN)")
    return 1 if fails else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["init", "extract", "check", "review", "approve"])
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    ad = asset_dir(a.project)
    if a.action == "init":
        dst = ad / "claims.json"
        if dst.exists():
            log(f"{dst} already exists — not overwritten")
            return 0
        shutil.copy(TEMPLATES_DIR / "claims.template.json", dst)
        log(f"wrote {dst}. Replace the example claims with real ones from the code.")
        return 0
    if a.action == "extract":
        doc, new, stale = extract(ad)
        write_json(ad / "copy-trace.json", doc)
        unmapped = sum(1 for u in doc["units"] if not u["claims"] and not u["non_claim"])
        log(f"copy-trace.json: {len(doc['units'])} units ({new} new, {stale} changed); {unmapped} need mapping")
        return 0
    if a.action == "check":
        items = run_checks(ad)
        for lvl, w, m in items:
            print(f"{lvl:<4} {w:<44} {m}")
        f = sum(1 for i in items if i[0] == "FAIL")
        print(f"\n{f} FAIL, {sum(1 for i in items if i[0] == 'WARN')} WARN")
        return 1 if f else 0
    if a.action == "approve":
        items = run_checks(ad)
        if any(i[0] == "FAIL" for i in items):
            log("cannot record approval: there are still FAILs — fix them and re-run `claims review` first")
            return 1
        opts_p = ad / "launchkit-options.json"
        opts = read_json(opts_p) or {}
        opts["review_approved_by_user"] = True
        opts["review_approved_copy"] = copy_fingerprint(ad)
        opts["review_approved_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        write_json(opts_p, opts)
        log("Gate 3 approval recorded for the current copy. Any later copy change requires a new review.")
        return 0
    return review(ad)


if __name__ == "__main__":
    sys.exit(main())
