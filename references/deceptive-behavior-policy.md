# Deceptive Behavior, Misrepresentation and Metadata: what gets listings rejected

**Last verified: 2026-12-02** (live snapshot). Re-fetch the sources in [scripts/policy/policy_sources.json](../scripts/policy/policy_sources.json) on every run and update this file if anything changed. Google makes the final decision, so never promise approval.

## Known rejection pattern
> "Deceptive Behavior policy: Violation of Deceptive Behavior policy. Your app misrepresents or does not accurately and clearly describe its functionality."

This notice has **two halves**, and the skill checks both:
1. **Misrepresents:** the copy or images claim something the build doesn't do, doesn't do for everyone, or does differently. Examples: a paid feature shown as free, "no ads" in an app with an ads SDK, screenshots from a newer or mocked-up version, a "coming soon" feature advertised as available.
2. **Doesn't accurately and clearly describe:** the reviewer can't tell what the app does from the listing. Examples: vague buzzwords, a description that's all mood and no function, a title or category that doesn't match the app, missing disclosures.

## Policy facts that drive the checks
| Policy | Source | What it requires |
|---|---|---|
| Deceptive Behavior | [9888077](https://support.google.com/googleplay/android-developer/answer/9888077) | Metadata must precisely reflect the app's functionality, with accurate descriptions and images in all parts of the metadata. No functionally impossible or "prank" claims (breathalyzer, insect repellent). Features that differ by region or device must be prominently stated. Features must be clear and documented in the listing (behavior transparency). "Official" needs the rights. No false government affiliation. |
| Misrepresentation | [9888689](https://support.google.com/googleplay/android-developer/answer/9888689) | Don't misrepresent the app's primary purpose or who owns it. |
| Impersonation | [9888374](https://support.google.com/googleplay/android-developer/answer/9888374) | No implied relationship or authorization with another brand, no look-alike names or icons. |
| Metadata | [9898842](https://support.google.com/googleplay/android-developer/answer/9898842) | Screenshots and video must reflect the actual app experience. No unattributed or anonymous testimonials. No performance or ranking claims, no comparisons with other apps. |
| Minimum functionality | [9898783](https://support.google.com/googleplay/android-developer/answer/9898783) | The app must work as described and provide a useful experience. |
| Ratings and reviews | [9898684](https://support.google.com/googleplay/android-developer/answer/9898684) | No incentives for ratings or reviews. |
| Intellectual property | [9899004](https://support.google.com/googleplay/android-developer/answer/9899004) | No other brands, trademarks or copyrighted material without rights. |
| AI-generated content | [14094294](https://support.google.com/googleplay/android-developer/answer/14094294) | AI features must be real and follow the AI content rules. Don't call something "AI" if it isn't. |

## How the skill enforces it
| Guardrail | File | Result |
|---|---|---|
| Claims ledger: each claim has code + real capture evidence and honest availability flags | `claims.json` | Unverified claim with no keep/drop decision: FAIL. Kept unverified: WARN in the review. |
| Copy trace: every sentence, caption, card and VO line maps to a claim | `copy-trace.json` | Unmapped, untraced or changed text: FAIL |
| Limited features name their limit in the same unit | `claimslib.LIMIT_WORDS` | Missing "Pro", "account", "internet" or "available in": FAIL |
| Beta or upcoming features advertised | claims `beta_or_upcoming` | FAIL |
| Contradictions with the code ("no ads" + ads SDK, "free" + billing, "we don't collect data" + analytics) | `deception.py` | FAIL, unless a written override justifies it |
| Missing disclosures (ads, IAP, account) | `deception.py` | FAIL |
| Impossible functions, testimonials, review incentives, comparisons | `deception.py` | FAIL |
| "Official", government, other brands | `deception.py` | FAIL unless `rights` records the user owns them |
| Absolute, medical, financial and "AI" claims without an AI SDK; vague buzzwords | `deception.py` | WARN; the user decides |
| Unclear lead: first 2 sentences under 25 words or not about the core claim; 3+ buzzwords | `deception.py` | FAIL |
| Screenshots and clips are unedited device captures of this build | `raw/capture-manifest.json` | Not logged or hash changed: FAIL. Other versionCode: WARN |
| User approves exactly the final copy | `policy-review.md` + `claims approve` | Missing or stale approval: FAIL |

## Rewrite examples
| Don't | Do | Why |
|---|---|---|
| Never miss a bill again | Get reminders before each bill is due | Absolute promise → concrete function |
| The ultimate AI-powered productivity revolution | Turn voice notes into to-do lists | Buzzwords → what it does. Say "AI" only if an AI model is really used. |
| Export to PDF, Excel and more (when export is Pro) | Pro: export to PDF and Excel | Paywalled features must be labelled |
| Sync everywhere | Sync across your devices (account required) | Account requirement must be stated |
| Live exchange rates | Live exchange rates (needs internet) | Online-only must be stated |
| 100% private, we never collect data (with analytics) | Usage statistics help us fix crashes. Your notes stay on your device. | Contradicts the analytics SDK |
| Completely free (with IAP) | Free to download. Optional Pro subscription unlocks backups. | Contradicts billing |
| Ad-free (with an ads SDK) | Contains ads. Pro removes them. | Contradicts the ads SDK |
| Official IRS tax calculator | Tax estimate calculator. Not affiliated with any government agency. | Implied government affiliation |
| Better than Todoist | Organise tasks by project and due date | No comparisons or other brands |
| "Life-changing!" (Sarah, NY) | (remove) | Unattributed testimonial |
| Rate 5 stars to unlock themes | (remove) | Review incentive |
| Battery booster / RAM cleaner / phone cooler | Shows which apps use the most battery | Functionally impossible claims |
| Coming soon: widgets | (remove until shipped) | Unreleased features can't be advertised |

## Images and video
- Only screenshots and clips from the submitted build, logged in `capture-manifest.json`. No mock-ups, no composited screens, no features from other versions.
- Each caption describes what's in **its** image. A caption about reminders goes on the reminders screen.
- Paid screens are shown as a subscriber sees them, and the caption says "Pro".
- Demo data must look realistic but can't imply things the app doesn't do, such as results it can't produce.
- The video's voiceover and captions go through the same claim trace as the listing.

## Before Gate 3, ask as a reviewer
1. If I install this fresh, without paying or signing in, what do I see? Does the listing say anything beyond that without a label?
2. Could I explain what this app does after reading only the first two sentences?
3. Does any word suggest an affiliation, a ranking, a guarantee, a medical or financial result, or an "AI" feature the code doesn't have?
4. Do the Data safety form, ads declaration and in-app products in Play Console match the listing's disclosures?
