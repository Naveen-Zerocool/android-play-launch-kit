# android-play-launch-kit

An agent skill that turns an Android project into a complete Google Play launch kit, built from real screens of your app and checked against the **live** Play Store policy.

It works with **Claude Code** and any other coding agent (Codex, Cursor, Gemini CLI, Copilot and others). Everything runs through plain Python command-line scripts.

## What you get
| Output | Details |
|---|---|
| `feature-graphic.png` | 1024×500, 24-bit PNG with no alpha. Key content stays inside safe margins, with policy-safe text |
| `screenshots/phone/` | 2–8 shots of real UI from a fresh release build, 9:16 at 1080×1920, with an optional benefit caption band covering 20% of the image or less |
| `screenshots/tablet7/`, `screenshots/tablet10/` | 4–8 each, real UI at exact 16:9 or 9:16, with no extra text (Play warns that it gets cut off) |
| `video/promo.mp4` + `.srt` | 1080p H.264 with crossfades, real footage centered over a blurred fill (no black bars), burned-in captions, subtitles, locally generated royalty-free music, optional voiceover, and audio loudness tuned for YouTube |
| `youtube-thumbnail.jpg` | 3840×2160, 2 MB or less |
| `youtube-metadata.md` | Title, description with chapters, tags, and the upload settings Play requires (unlisted or public, ads off, embeddable) |
| `play-store-listing-details.md` | Search-optimized (ASO) app name and short description variants, full description, category with rationale, tags, keyword map, alt text, and a declaration checklist |
| `validation-report.json` | Automatic checks of every image, video and text field against Play and YouTube rules |
| `claims.json`, `copy-trace.json`, `policy-review.md` | The claims ledger (what the app really does, with code and capture evidence), the trace from every sentence and caption to a claim, and the review you approve before submitting |

You only get what you ask for: before generating anything, the agent asks which of these you want.

---

## How the skill works

### The big picture
The scripts do the precise, repeatable work: pixels, audio, encoding and checks. The agent does the judgment: understanding your app, driving the emulator, writing copy, and reviewing every output visually. Three approval steps keep you in control.

```mermaid
flowchart TD
    A["1. Environment check<br/>doctor / install"] --> B["2. Live policy refresh<br/>fetch official Play + YouTube pages"]
    B --> C["3. Analyze project<br/>manifest, gradle, strings, colors, screens"]
    C --> G1{{"Gate 1<br/>Agent explains its understanding<br/>You approve or correct"}}
    G1 --> G2{{"Gate 2<br/>You choose assets + features<br/>music, captions, voiceover..."}}
    G2 --> D["4. Emulators<br/>phone, 7-inch, 10-inch at exact store sizes, clean status bar"]
    D --> E["5. Fresh release build<br/>clean install on each device"]
    E --> F["6. Explore + capture<br/>agent navigates the real app, takes shots + clips"]
    F --> H["7. Render graphics<br/>feature graphic, screenshots, thumbnail"]
    F --> I["8. Build video<br/>storyboard, music, voiceover, captions"]
    H --> J["9. Write copy<br/>listing md + YouTube md"]
    I --> J
    J --> T["10. Trace copy to claims<br/>claims extract / check"]
    T --> G3{{"Gate 3<br/>Self-review as a Play reviewer<br/>You approve policy-review.md"}}
    G3 --> K["11. Validate<br/>fix every FAIL"]
    K --> L["12. Report + your manual checklist"]
```

### Step by step
1. **Environment check.** `doctor` lists every tool it needs, marked OK or missing. `install` sets up the Python packages and a headless Chromium inside a private `.venv`. For anything system-level, the agent opens the official install page **live** and gives you the current steps. It never installs system software itself.
2. **Live policy refresh.** The agent fetches the official Play and YouTube help pages listed in `scripts/policy/policy_sources.json`. It compares them with the stored rules (`references/*.md`, `scripts/validate/rules.json`), updates those files if anything changed, and tells you what changed.
3. **Project analysis.** `analyze` collects:
   - app name, package ID, versions and SDK levels;
   - permissions, activities and Compose screens;
   - brand colors, the icon source and translated strings;
   - SDK hints for Data safety and policy (billing, ads, analytics, AI).

   The agent then reads the actual code to understand what the app does, and builds `claims.json`: one entry per thing the app really does, with the file that implements it and flags for paid, account-only, internet-only, region-limited and beta features.
4. **Gate 1: understanding.** The agent writes `understanding-summary.md`: what the app is, who it's for, its features, the proposed category and keywords, the screens to capture, a video plan, its open questions, and the claims table. You decide whether to keep or drop any claim it couldn't prove. **Nothing is generated until you approve it.**
5. **Gate 2: what to generate.** You choose:
   - **assets:** which images, the video, the thumbnail and the copy files;
   - **screenshots:** how many, captions on or off, orientation;
   - **video:** music and its mood, burned-in captions, `.srt`, voiceover with engine and voice, intro and end cards, length;
   - **locales.**

   The answers are saved in `launchkit-options.json`, and every script refuses to run, or skips the item, if it wasn't chosen.
6. **Devices.** Phone, 7" and 10" emulators are created (or your existing ones reused) and resized to **exact** store geometry: 1080×1920, 1920×1080 or 2560×1440. Demo mode gives a clean status bar showing 9:41 with full battery and signal and no notifications.
7. **Fresh production build.** `gradlew clean assembleRelease`, then the old app is uninstalled and the new build installed. That way the captures show a true first run of the real release build. If release signing isn't set up, the agent asks you for a signed APK or AAB, or for permission to sign it for capture only.
8. **Explore and capture.** The agent "sees" the screen through `ui`, which saves a screenshot and a list of on-screen elements with tap coordinates. It writes a small JSON flow (tap, type, swipe, screenshot, record) and runs it with `flow`. It enters realistic demo data and retakes any shot that shows spinners, keyboards or placeholder content. Every capture is logged with its hash and the app's versionCode in `raw/capture-manifest.json`, and becomes evidence for the claims it shows.
9. **Graphics.** `render` fills HTML/CSS templates with your brand colors, captions and real screenshots, renders them in headless Chromium at exact pixel sizes, and removes transparency so they pass Play's checks. The agent looks at every image and iterates.
10. **Video.** The agent writes a storyboard: real UI within the first 10 s, at least 80% real footage, one short caption per scene, no calls to action. `music` synthesizes an original track in code. `tts` optionally adds narration. `video` assembles everything with ffmpeg: crossfades, captions, music lowered under the voice, loudness matched to YouTube, H.264 output.
11. **Copy.** Following `references/aso-seo-guide.md`, the agent writes the listing and YouTube metadata files, with character counts and keyword placement. It leaves placeholders for URLs it doesn't know, such as your Play link or privacy policy.
12. **Trace and review.** `claims extract` lists every sentence, caption, card and voiceover line; the agent maps each to a claim, and `claims check` fails on anything unmapped, contradicted by the code or missing a disclosure. `claims review` writes `policy-review.md`, which the agent checks as a Play reviewer (in a fresh-context subagent in Claude Code). **Gate 3:** you read it and approve, and `claims approve` records your approval for exactly that text.
13. **Validate and report.** `validate` checks dimensions, transparency, file sizes, counts, aspect ratios, video length and codec, character limits, prohibited words, calls to action, emoji and keyword stuffing, plus the claims, deception and capture-provenance checks and Gate 3. The agent fixes every failure, resets the emulators, and gives you a file index plus a checklist of what only you can do: YouTube settings, the Data safety form, content rating and similar declarations.

### How it stays policy-compliant
| Risk | What the skill does |
|---|---|
| Outdated rules | Fetches the official pages live on every run and updates the dated rule files |
| Misleading screenshots | Uses only real UI from the real release build, with no device frames or hardware imagery, as Play's guidelines require |
| Prohibited wording | The validator flags "best", "#1", "top", "free", "sale", "new" and similar promo words, calls to action like "download now", emoji, ALL CAPS and repeated keywords |
| Cut-off content | Safe margins on the feature graphic; caption band at 20% of the image or less; no captions on tablet shots |
| Video ads or Content ID claims | Music is synthesized locally, so there are no copyright claims that could put ads on the video. The checklist enforces ads off, embeddable, and public or unlisted |
| Wrong formats | Every image is flattened to JPEG or 24-bit PNG at exact sizes, then checked by the validator |

### How it prevents Deceptive Behavior rejections
Play rejects apps whose listing "misrepresents or does not accurately and clearly describe" what the app does. The skill treats that as two problems, overclaiming and vagueness, and blocks both before you submit:

| Problem | Guardrail |
|---|---|
| Claims the build can't back up | `claims.json` ledger. A claim is verified only with a code reference **and** a logged device capture. Anything unproven is shown to you to keep (with a reason) or drop |
| Copy drifting from the ledger | `copy-trace.json` maps every sentence, caption, card and voiceover line to a claim. Untraced, unmapped or edited-after-tracing text fails |
| Paid, account-only, online-only or region-limited features shown as universal | Copy that uses such a claim must say "Pro", "account required", "needs internet" or similar in the same sentence |
| Advertising beta or "coming soon" features | Fails |
| Contradicting the code | "No ads" with an ads SDK, "free" or "no subscription" with billing, "we don't collect data" with analytics: fail unless you record a written justification |
| Missing disclosures | Ads, in-app purchases and account needs detected in the code must be stated in the full description |
| Impossible claims, testimonials, review incentives, comparisons, "official", other brands | Fail (brands and "official" only pass if you record that you hold the rights) |
| Vague or unclear description | The first two sentences must say plainly what the app does (25+ words, about the core claim). Buzzword-heavy copy fails. Absolute, medical, financial and unbacked "AI" wording is flagged for you to decide |
| Edited or mocked-up screenshots | Every screenshot and clip must match a hash in `raw/capture-manifest.json`, taken from the device |
| Copy changed after you reviewed it | Your Gate 3 approval is tied to a fingerprint of the exact text. Any edit needs a new review |

Details and rewrite examples: [references/deceptive-behavior-policy.md](references/deceptive-behavior-policy.md). Google makes the final call, so the skill never promises approval, but the patterns behind this rejection are caught before you submit.

### Architecture
```
launchkit.py  ── one entry point; runs each command inside the skill's .venv
 ├─ setup/      doctor · install · options (gate 2 answers)
 ├─ analyze/    analyze_project → app_profile.json
 ├─ device/     emulator · build_install · ui_dump · flow_runner   (adb + uiautomator)
 ├─ graphics/   render + HTML/CSS templates                         (Playwright Chromium + Pillow)
 ├─ audio/      make_music (NumPy synth) · tts (Piper / edge-tts)
 ├─ video/      make_video                                          (ffmpeg)
 ├─ validate/   validate_assets + rules.json
 └─ policy/     policy_sources.json (official URLs re-checked each run)
SKILL.md        the workflow the agent follows (single source of truth)
AGENTS.md       pointer for non-Claude agents · CLAUDE.md imports AGENTS.md
references/     dated policy snapshot, ASO guide, video guide, setup guides, consent wording
templates/      options, design, storyboard, flow, and markdown templates
```

---

## Requirements

### You install these manually (one time)
| Tool | Why |
|---|---|
| **Python 3.9+** | Runs the skill |
| **JDK** (the version your project's Android Gradle Plugin needs, usually 17+) | Builds your release APK. Android Studio includes one |
| **Android SDK**: platform-tools, emulator, command-line tools, at least one system image | Emulators and capture. Install through Android Studio or the command-line tools |
| **Hardware acceleration** (WHPX on Windows, KVM on Linux, built into macOS) | Lets the emulator boot at a usable speed |

If any of these are missing, the agent gives you current, live-verified steps. See [references/emulator-setup.md](references/emulator-setup.md).

### The skill installs these (into `.venv`, no admin rights)
| Item | When |
|---|---|
| Pillow, NumPy, Playwright + Chromium, imageio-ffmpeg | Always (`launchkit.py install`) |
| **Piper** (offline voiceover) and the voice you pick | Only if you choose voiceover and agree |
| **edge-tts** (online voiceover) | Only if you explicitly agree that the script text is sent to Microsoft |

### Optional
- **System ffmpeg:** not needed, because the `.venv` includes a working ffmpeg. The agent offers the steps only if encoding fails or you want `ffprobe`.
- **bundletool:** only if you hand over an `.aab` instead of letting the skill build an APK.

[references/optional-tools.md](references/optional-tools.md) has the exact questions the agent asks before installing anything optional.

### Not software, but needed
- Internet access, for the policy check, fonts, and the first install.
- Release signing configured in your project, or a signed APK/AAB you provide.
- A verified YouTube account, which custom thumbnails require, and Play Console access. **You** do the uploads.

---

## Quick start
```powershell
# 1. set up the skill's private environment (once)
python scripts/launchkit.py install
python scripts/launchkit.py doctor
```
Then, in your Android project, ask your agent:
> *"Create Play Store launch assets for this app."*

The agent explains what it understood, asks what you want, and takes it from there.

## Install the skill
**Claude Code**, personal (all projects):
```powershell
Copy-Item -Recurse android-play-launch-kit "$HOME\.claude\skills\android-play-launch-kit"
```
On macOS or Linux: `cp -r android-play-launch-kit ~/.claude/skills/`.
For a single project, copy it to `<project>/.claude/skills/android-play-launch-kit/` instead. Claude Code finds it through `SKILL.md`.

**Other agents** (Codex, Cursor, Gemini CLI, Copilot and others): keep the folder anywhere, and add this line to the target project's `AGENTS.md` (or `GEMINI.md`, or `.cursor/rules`):
> For Google Play launch assets, read and follow `/abs/path/android-play-launch-kit/SKILL.md`.

`CLAUDE.md` imports `AGENTS.md`, so every agent sees the same instructions.

## Command reference
Run `python scripts/launchkit.py <command> --help` for any command's options.

| Command | What it does |
|---|---|
| `doctor` | Checks every tool and prints fixes |
| `install` | Sets up the `.venv`. Add `--extras-only --piper --piper-voice <v>` or `--extras-only --edge-tts` for voiceover |
| `analyze --project P` | Writes `app_profile.json` |
| `options init/check/show --project P` | The gate 2 answers |
| `emulator list/images/create/boot/prep/reset/stop` | Device management |
| `build --project P --serial S` | Fresh release build and clean install |
| `ui --project P --serial S` | Screenshot plus a tappable element list |
| `flow --project P --serial S --flow F` | Runs a capture flow |
| `render all/feature/screenshots/thumbnail/cards --project P` | Graphics |
| `music --out F --seconds N --mood M` | Royalty-free music |
| `tts --project P --engine piper/edge-tts --voice V` | Voiceover |
| `video --project P` | Promo video and `.srt` |
| `claims init/extract/check/review/approve --project P` | Claims ledger, copy trace, `policy-review.md`, and Gate 3 approval (only after you say "approved") |
| `validate --project P` | Checks everything, then writes `validation-report.json` |

## Output layout (inside your project)
```
play-store-assets/
  understanding-summary.md   launchkit-options.json   design.json   app_profile.json
  icon-512.png  feature-graphic.png  youtube-thumbnail.jpg
  screenshots/phone/01.png …  screenshots/tablet7/…  screenshots/tablet10/…
  video/promo.mp4  video/promo.en.srt  video/storyboard.json  video/music.wav
  play-store-listing-details.md  youtube-metadata.md  validation-report.json
  claims.json  copy-trace.json  policy-review.md
  raw/  flows/          # raw captures, clips, UI dumps, capture-manifest.json, capture flows
```

## Troubleshooting
| Symptom | Fix |
|---|---|
| `pip` fails with `CERTIFICATE_VERIFY_FAILED` | Usually antivirus HTTPS scanning or a corporate proxy. The installer retries automatically using your OS certificate store |
| Emulator won't boot or is very slow | Turn on hardware acceleration (see [references/emulator-setup.md](references/emulator-setup.md)). The boot log is at `~/.launchkit-emulator-<avd>.log` |
| Screenshots are black | The app uses `FLAG_SECURE` on that screen. The agent asks before using a capture-only build |
| Release APK is unsigned | Provide a signed APK or AAB, or allow capture-only debug signing. Never upload that build |
| Validator FAIL on wording | Rephrase: describe benefits, without ranking, price or promotion words and without calls to action |

## Tests
```
python tests/run_tests.py
```
Runs offline, with no emulator needed: project analysis, both approval gates, graphics rendering, music, video assembly, the voiceover consent checks, and the validator, including a negative test that has to fail.

## Safety
- Nothing is uploaded or published. You upload to YouTube and Play Console yourself.
- No binaries are bundled. Installs come only from PyPI and Playwright's official CDN, into the local `.venv`.
- The music is generated by code: no samples, so no copyright or Content ID risk.
- Voiceover is opt-in. Piper runs offline. edge-tts is online and runs only with your explicit consent, which the script enforces.
- Policy is re-verified live on every run, and the stored rules carry a "last verified" date.
- Nothing is promised to "never be rejected": the assets follow the current published guidelines, and the final say is Google's review.
