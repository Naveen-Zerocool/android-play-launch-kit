"""Deceptive Behavior / Misrepresentation / Impersonation linter.

Checks ALL user-facing copy (listing, YouTube, captions, cards, video captions and VO)
against (a) what the code actually contains (app_profile.json) and (b) wording patterns
Google cites in policy examples. Lexicons live in rules.json -> "deceptive".

Overrides: claims.json may carry
  "overrides": [{"check": "ads_contradiction", "justification": "..."}]   -> FAIL becomes WARN
  "rights":    {"official": "...", "brands": {"Google Drive": "export integration, no affiliation implied"}}
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "claims"))
from claimslib import collect_units  # noqa: E402
from lkcommon import read_json  # noqa: E402

RULES = json.loads((Path(__file__).with_name("rules.json")).read_text(encoding="utf-8"))
D = RULES["deceptive"]
STOP = set(D["stopwords"])


def detect(profile: dict):
    deps = " ".join(profile.get("dependencies", [])).lower()
    hints = " ".join(h["hint"] for h in profile.get("policy_and_data_safety_hints", [])).lower()
    strings = " ".join(" ".join(v.values()) for v in (profile.get("strings") or {}).values()).lower()
    blob = deps + " " + hints

    def any_of(keys, text=blob):
        return any(k in text for k in keys)

    return {
        "billing": any_of(D["sdk_markers"]["billing"]),
        "ads": any_of(D["sdk_markers"]["ads"]) or any(h["type"] == "ads" for h in profile.get("policy_and_data_safety_hints", [])),
        "analytics": any_of(D["sdk_markers"]["analytics"]),
        "ai": any_of(D["sdk_markers"]["ai"]),
        "login": any_of(D["sdk_markers"]["login"]) or bool(re.search(r"\b(sign in|log in|login|sign up)\b", strings)),
    }


def rx_any(patterns, text):
    for p in patterns:
        m = re.search(p, text, re.I)
        if m:
            return m.group(0)
    return None


def run(ad: Path, report):
    profile = read_json(ad / "app_profile.json") or {}
    claims_doc = read_json(ad / "claims.json") or {}
    overrides = {o["check"]: o.get("justification", "") for o in claims_doc.get("overrides", [])
                 if o.get("justification")}
    rights = claims_doc.get("rights", {}) or {}
    brand_ok = {b.lower() for b in (rights.get("brands") or {})}
    has = detect(profile)
    units = collect_units(ad)

    def hard(check, where, msg):
        if check in overrides:
            report.warn(where, f"{msg} — OVERRIDDEN by user: {overrides[check][:80]}")
        else:
            report.fail(where, msg)

    for u in units:
        t, where = u["text"], f"copy:{u['location']}"
        low = t.lower()
        if has["ads"] and (m := rx_any(D["contradictions"]["no_ads"], low)):
            hard("ads_contradiction", where, f"says '{m}' but an ads SDK is in the app")
        if has["billing"] and (m := rx_any(D["contradictions"]["no_payments"], low)):
            hard("billing_contradiction", where, f"says '{m}' but Play Billing (in-app purchases) is in the app")
        if has["analytics"] and (m := rx_any(D["contradictions"]["no_data"], low)):
            hard("privacy_contradiction", where, f"says '{m}' but analytics/crash-reporting SDKs collect data")
        if not has["ai"] and (m := rx_any(D["ai_terms"], low)):
            report.warn(where, f"mentions '{m}' but no AI/ML library was detected — make sure the claim is real")
        if (m := rx_any(D["affiliation_terms"], low)) and not rights.get("official"):
            hard("affiliation", where, f"'{m}' implies official/government/partner status — not allowed without "
                                       "rights (record them in claims.json rights.official)")
        for b in D["brands"]:
            if re.search(rf"(?<!\w){re.escape(b)}(?!\w)", low) and b not in brand_ok:
                hard("brand:" + b, where, f"mentions third-party brand '{b}' — remove, or record why it is an "
                                          "accurate, non-affiliated integration in claims.json rights.brands")
        if m := rx_any(D["comparisons"], low):
            report.fail(where, f"comparison with other apps/brands ('{m}') — not allowed in metadata")
        if m := rx_any(D["impossible"], low):
            report.fail(where, f"'{m}' — a phone app can't do this; Play rejects functionally impossible claims")
        if m := rx_any(D["testimonials_and_incentives"], t):
            report.fail(where, f"testimonial/rating/review-incentive pattern ('{m[:40]}')")
        if m := rx_any(D["absolute_medical_financial"], low):
            report.warn(where, f"'{m}' is an absolute/medical/financial claim — keep only if literally true and "
                               "evidenced; user must approve in the policy review")
        vague = [w for w in D["vague_buzzwords"] if re.search(rf"\b{re.escape(w)}\b", low)]
        if vague:
            report.warn(where, f"vague wording {vague} — say concretely what the feature does")

    # ---- disclosures + clarity (full description)
    full_units = [u for u in units if u["location"].startswith("listing:full_description#")]
    full = " ".join(u["text"] for u in full_units)
    if full_units:
        for flag, key in (("billing", "billing"), ("ads", "ads"), ("login", "account")):
            if has[flag] and not re.search(D["disclosures"][key], full, re.I):
                hard(f"disclosure_{key}", "listing:full_description",
                     f"app has {key} ({flag} detected in code) but the full description never discloses it")
        lead = " ".join(u["text"] for u in full_units[:2])
        words = re.findall(r"[A-Za-z][A-Za-z'\-]+", lead)
        core_terms = set()
        for c in claims_doc.get("claims", []):
            if c.get("kind") == "core":
                core_terms |= {w.lower()[:5] for w in re.findall(r"[A-Za-z]{4,}", c.get("text", ""))
                               if w.lower() not in STOP}
        lead_terms = {w.lower()[:5] for w in words if len(w) >= 4}
        if len(words) < D["clarity"]["lead_min_words"]:
            report.fail("listing:full_description", f"opening is too thin ({len(words)} words in the first 2 "
                        f"sentences; need >= {D['clarity']['lead_min_words']}) — say plainly what the app does")
        if core_terms and not (core_terms & lead_terms):
            report.fail("listing:full_description", "first 2 sentences don't describe the app's core purpose "
                        "(no overlap with the 'core' claim) — Play: describe functionality accurately and clearly")
        buzz = sum(len(re.findall(rf"\b{re.escape(w)}\b", full.lower())) for w in D["vague_buzzwords"])
        if buzz >= D["clarity"]["max_buzzwords"]:
            report.fail("listing:full_description", f"{buzz} vague marketing words — replace with concrete features")

    # ---- title vs in-app name
    title = next((u["text"] for u in units if u["location"] == "listing:app_name"), None)
    app_name = profile.get("app_name")
    if title and app_name and app_name.lower() not in title.lower():
        report.warn("listing:app_name", f"store title doesn't contain the in-app name '{app_name}' — a mismatch "
                                        "can look like misrepresentation; confirm with the user")
    # ---- category rationale
    md = ad / "play-store-listing-details.md"
    if md.exists() and "<!-- LK:category -->" in md.read_text(encoding="utf-8-sig") \
            and "**Why:**" not in md.read_text(encoding="utf-8-sig"):
        report.warn("listing:category", "category has no **Why:** rationale tying it to the core claim")
    return has
