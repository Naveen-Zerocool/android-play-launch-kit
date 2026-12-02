"""Claims ledger + copy trace: every user-facing sentence must map to a real, evidenced
feature of the submitted build (Google Play Deceptive Behavior policy: metadata must
"precisely reflect the app's functionality" in "all parts of the metadata").

Files (inside play-store-assets/):
  claims.json      — the ledger: what the app really does, with code + capture evidence
  copy-trace.json  — every copy unit (sentence, caption, VO line...) -> claim IDs
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lkcommon import read_json  # noqa: E402

LK_BLOCK = re.compile(r"<!--\s*LK:(\w+)\s*-->(.*?)<!--\s*/LK\s*-->", re.S)
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")
BULLET = re.compile(r"^\s*(?:[•\-*–·]|\d+[.)])\s*")
WHOLE_BLOCKS = {"app_name", "short_description", "yt_title", "tags", "yt_tags", "category"}
SKIP_BLOCKS = {"category"}  # category is checked separately, not a claim

# words that must appear near a limited feature so the limit is disclosed
LIMIT_WORDS = {
    "paywalled": r"\b(pro|premium|plus|subscription|subscribe|in-app purchase|paid|upgrade|unlock)\b",
    "requires_account": r"\b(account|sign[ -]?in|log[ -]?in|sign[ -]?up|register)\b",
    "online_only": r"\b(internet|online|connection|network)\b",
    "regions_or_devices": r"\b(available in|only in|supported|regions?|countries|country|devices?|requires)\b",
}


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def sha1(s: str) -> str:
    return hashlib.sha1(norm(s).encode("utf-8")).hexdigest()[:16]


def loc_values(v, base):
    """design/storyboard text may be a string or {locale: text}."""
    if isinstance(v, dict):
        for k, t in v.items():
            if isinstance(t, str) and t.strip():
                yield f"{base}@{k}", t
    elif isinstance(v, str) and v.strip():
        yield base, v


def split_units(text: str):
    for line in text.splitlines():
        line = BULLET.sub("", line).strip()
        if not line:
            continue
        for s in SENT_SPLIT.split(line):
            if s.strip():
                yield s.strip()


def md_units(path: Path, prefix: str):
    if not path.exists():
        return
    md = path.read_text(encoding="utf-8-sig")
    for key, body in LK_BLOCK.findall(md):
        if key in SKIP_BLOCKS:
            continue
        body = body.strip()
        if key in WHOLE_BLOCKS:
            yield f"{prefix}:{key}", norm(body)
            continue
        for i, s in enumerate(split_units(body), 1):
            yield f"{prefix}:{key}#{i}", s


def collect_units(ad: Path):
    """Return [{location, text, sha1}] for every piece of user-facing copy."""
    units = []

    def add(loc, text):
        units.append({"location": loc, "text": norm(text), "sha1": sha1(text)})

    for loc, t in md_units(ad / "play-store-listing-details.md", "listing"):
        add(loc, t)
    for p in sorted(ad.glob("listing-*.md")):
        for loc, t in md_units(p, p.stem):
            add(loc, t)
    for loc, t in md_units(ad / "youtube-metadata.md", "youtube"):
        add(loc, t)
    d = read_json(ad / "design.json") or {}
    for key in ("feature_graphic", "thumbnail"):
        for f in ("headline", "subline"):
            for loc, t in loc_values(d.get(key, {}).get(f), f"{key}.{f}"):
                add(loc, t)
    for dev, items in (d.get("screenshots") or {}).items():
        for i, it in enumerate(items, 1):
            for f in ("caption", "sub"):
                for loc, t in loc_values(it.get(f), f"screenshots.{dev}[{i}].{f}"):
                    add(loc, t)
    for name, c in (d.get("cards") or {}).items():
        for f in ("headline", "subline"):
            for loc, t in loc_values(c.get(f), f"cards.{name}.{f}"):
                add(loc, t)
    sb = read_json(ad / "video" / "storyboard.json") or {}
    for i, s in enumerate(sb.get("segments", [])):
        for f in ("caption", "voiceover"):
            for loc, t in loc_values(s.get(f), f"video.segments[{i}].{f}"):
                add(loc, t)
    return units


def copy_fingerprint(ad: Path) -> str:
    """Hash of all current copy — Gate 3 approval is tied to exactly this text."""
    h = hashlib.sha1()
    for u in collect_units(ad):
        h.update(f"{u['location']}={u['sha1']};".encode())
    return h.hexdigest()[:16]


def extract(ad: Path):
    """Write/merge copy-trace.json. Keeps existing mappings for unchanged units."""
    old = {u["location"]: u for u in (read_json(ad / "copy-trace.json") or {}).get("units", [])}
    out, new, stale = [], 0, 0
    for u in collect_units(ad):
        prev = old.get(u["location"])
        if prev and prev.get("sha1") == u["sha1"]:
            out.append({**u, "claims": prev.get("claims", []), "non_claim": prev.get("non_claim", False)})
        else:
            stale += bool(prev)
            new += not prev
            out.append({**u, "claims": [], "non_claim": False})
    return {"_help": "Map every unit to claim IDs from claims.json, or set non_claim=true for neutral text "
                     "(headings, support email, chapter labels). Re-run `claims extract` after editing copy.",
            "units": out}, new, stale


def claim_index(claims_doc: dict):
    return {c["id"]: c for c in claims_doc.get("claims", [])}


def evidence_ok(ad: Path, c: dict, manifest: dict):
    ev = c.get("evidence", {})
    caps = ev.get("captures", [])
    known = {m["path"] for m in manifest.get("captures", [])}
    missing = [p for p in caps if not (ad / p).exists()]
    unlogged = [p for p in caps if p not in known]
    return bool(ev.get("code")) and bool(caps) and not missing and not unlogged, missing, unlogged


def check(ad: Path, report):
    """Add FAIL/WARN items to `report` (needs .fail/.warn/.ok). Returns the trace units."""
    claims_doc = read_json(ad / "claims.json")
    if not claims_doc:
        report.fail("claims", "claims.json missing — build the claims ledger (see SKILL.md step 3)")
        return []
    claims = claim_index(claims_doc)
    manifest = read_json(ad / "raw" / "capture-manifest.json") or {"captures": []}
    if not any(c.get("kind") == "core" for c in claims.values()):
        report.fail("claims", "no 'core' claim — the ledger must state the app's primary purpose")

    # --- ledger integrity
    for cid, c in claims.items():
        ok, missing, unlogged = evidence_ok(ad, c, manifest)
        st, dec = c.get("status"), c.get("user_decision")
        if st == "verified" and not ok:
            why = []
            if not c.get("evidence", {}).get("code"):
                why.append("no code reference")
            if not c.get("evidence", {}).get("captures"):
                why.append("no capture")
            if missing:
                why.append(f"missing files {missing}")
            if unlogged:
                why.append(f"not real device captures {unlogged}")
            report.fail(f"claim:{cid}", f"marked verified but evidence incomplete: {', '.join(why)}")
        if st != "verified" and dec not in ("keep", "drop"):
            report.fail(f"claim:{cid}", f"unverified claim '{c.get('text', '')[:60]}' needs a user decision "
                                        "(user_decision: keep | drop)")
        if dec == "keep" and st != "verified" and not c.get("decision_note"):
            report.fail(f"claim:{cid}", "kept unverified claim needs a decision_note explaining why it is true")

    # --- trace coverage
    trace = read_json(ad / "copy-trace.json")
    if not trace:
        report.fail("copy-trace", "copy-trace.json missing — run: launchkit.py claims extract --project P")
        return []
    traced = {u["location"]: u for u in trace.get("units", [])}
    units = collect_units(ad)
    used_by_full = set()
    for u in units:
        t = traced.get(u["location"])
        where = f"copy:{u['location']}"
        if not t:
            report.fail(where, f"not in copy-trace — re-run `claims extract`: \"{u['text'][:60]}\"")
            continue
        if t.get("sha1") != u["sha1"]:
            report.fail(where, f"text changed since it was traced — re-run `claims extract` and re-map: "
                               f"\"{u['text'][:60]}\"")
            continue
        ids = t.get("claims", [])
        if not ids and not t.get("non_claim"):
            report.fail(where, f"not mapped to any claim (or mark non_claim): \"{u['text'][:60]}\"")
            continue
        for cid in ids:
            c = claims.get(cid)
            if not c:
                report.fail(where, f"references unknown claim {cid}")
                continue
            if c.get("user_decision") == "drop":
                report.fail(where, f"uses claim {cid} that the user DROPPED — remove this text")
            elif c.get("status") != "verified" and c.get("user_decision") == "keep":
                report.warn(where, f"relies on unverified claim {cid} (kept by user: {c.get('decision_note', '')[:60]})")
            av = c.get("availability", {})
            if av.get("beta_or_upcoming"):
                report.fail(where, f"claim {cid} is beta/upcoming — must not be advertised as available")
            if not u["location"].endswith(("tags", "yt_tags")):
                for key, rx in LIMIT_WORDS.items():
                    if av.get(key) and not re.search(rx, u["text"], re.I):
                        report.fail(where, f"claim {cid} is {key.replace('_', ' ')} but this text doesn't say so "
                                           f"(e.g. add 'Pro', 'requires account', 'needs internet')")
            if u["location"].startswith("listing:full_description"):
                used_by_full.add(cid)
        if u["location"] == "listing:short_description" and not any(
                claims.get(i, {}).get("kind") == "core" for i in ids):
            report.fail(where, "short description must describe a 'core' claim (the app's primary purpose)")
    # Behavior transparency: verified features documented in the full description
    for cid, c in claims.items():
        if c.get("kind") in ("core", "feature") and c.get("user_decision") != "drop" and cid not in used_by_full:
            if any(u["location"].startswith("listing:") for u in units):
                report.warn(f"claim:{cid}", "feature not described in the full description "
                                            "(Play: features should be documented in the listing)")
    if units:
        report.ok("copy-trace", f"{len(units)} copy units traced against {len(claims)} claims")
    return units
