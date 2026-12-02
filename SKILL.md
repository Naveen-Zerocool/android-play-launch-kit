---
name: android-play-launch-kit
description: Creates Google Play launch assets for an Android app project. It produces the feature graphic, phone, 7-inch and 10-inch tablet screenshots captured from a fresh release build on an emulator, and a YouTube promo video with captions, .srt subtitles, locally generated royalty-free music and optional voiceover. It also writes the YouTube thumbnail, the YouTube title/description/tags and a play-store-listing-details.md with ASO-optimized app name, short and full descriptions, category and tags. Everything is checked against the live Play Store policy. Use it when the user wants Play Store listing assets, store screenshots, a feature graphic, a promo video, ASO copy or "launch assets" for an Android app. It doesn't build iOS assets or upload anything.
---

# Android Play Launch Kit

You turn an Android project into a complete, **policy-compliant** Google Play launch kit. The scripts do the pixel and audio work. You do the thinking: understanding the app, driving the emulator, writing copy, and reviewing every output.

Throughout, `SKILL` means this skill's folder, `PROJECT` means the Android project root, and `LK` means `python SKILL/scripts/launchkit.py`. Run that from any directory, using absolute paths. All output goes to `PROJECT/play-store-assets/`.

## Non-negotiable rules
1. **Follow the live policy, not memory.** Refresh the policy (step 2) on every run. Never promise that the app "won't be rejected"; say the assets follow the current published guidelines.
2. **Two approval gates.** Generate nothing until the user has approved (a) your understanding of the app (step 4) and (b) the exact list of assets and features they want (step 5). Generate **only** what they selected. Ask again on every run.
3. **Use only real UI.** Screenshots and video come from the real release build on an emulator. Don't invent screens or features. No device frames or hardware imagery, no store badges, no other brands.
4. **Use no prohibited text anywhere:**
   - promo, ranking or price words: best, #1, top, new, free, sale, % off, million downloads;
   - calls to action: download now, install now, try now;
   - anonymous testimonials;
   - emoji, ALL CAPS or keyword stuffing in the title or short description.

   The full list is in [references/play-metadata-policy.md](references/play-metadata-policy.md).
5. **Install safely.** You may run `LK install`, which only creates a private venv from PyPI and installs Playwright Chromium. Optional voiceover engines go into that same venv, but only after the user says yes, using the wording in [references/optional-tools.md](references/optional-tools.md). For system software (Android SDK or Studio, system images, JDK, acceleration, a system ffmpeg), **fetch the official install page live**, give the user current steps with the URL and the date you checked, and wait. Never run admin or system installers yourself.
6. **Ask when unsure.** If confidence is low on anything (audience, a feature's status, signing, locales), ask. Don't guess.
7. **Never upload, publish or send anything.** The user uploads to YouTube and Play Console.
8. **Accuracy over persuasion (Deceptive Behavior policy).** Every claim in every title, description, caption, card, voiceover line and tag must be something a brand-new user can see in the submitted build. Paid, account-only, internet-only and region- or device-limited features must say so where they're mentioned. Never advertise beta or "coming soon" features. Never say "no ads", "free" or "we don't collect data" when the code says otherwise. Every copy unit traces to a claim in `claims.json`; anything unproven is shown to the user, who decides to keep or drop it. Read [references/deceptive-behavior-policy.md](references/deceptive-behavior-policy.md) before writing any copy.
9. **Three approval gates.** Gate 3 is the user's approval of `policy-review.md` for exactly the current copy. `validate` fails without it.

How to ask the user: in Claude Code use the AskUserQuestion tool when it's available, otherwise ask in chat. Other agents use their own question mechanism or plain chat. Wait for the answer.

## Workflow

### 1. Environment
```
LK doctor
LK install          # only if doctor reports venv/python packages/chromium missing
```
- If the Android SDK, emulator, a system image or Java is missing, open [references/emulator-setup.md](references/emulator-setup.md). Fetch the official pages it lists **live**, then give the user the current steps.
- ffmpeg needs no action when `doctor` shows the `.venv` fallback. Offer a system ffmpeg only in the cases listed in [references/optional-tools.md §2](references/optional-tools.md).
- Don't ask about Piper or edge-tts here. That happens in Gate 2, and only if the user wants voiceover.
- Re-run `doctor` until every required item shows OK.

### 2. Live policy refresh
- Fetch every URL in [scripts/policy/policy_sources.json](scripts/policy/policy_sources.json) with your web fetch or browser tool. Compare what you find against [references/play-asset-specs.md](references/play-asset-specs.md) and [scripts/validate/rules.json](scripts/validate/rules.json).
- If anything changed, update both files, including `_last_verified` and the "Last verified" line, and tell the user exactly what changed.
- If a fetch fails, say so and continue with the dated snapshot, clearly flagged as such.

### 3. Understand the app
```
LK analyze --project PROJECT        # -> play-store-assets/app_profile.json
```
Then actually read the code:
- the launcher activity and navigation graph;
- the main screens and view models;
- `strings.xml`;
- the README;
- billing and ads code;
- the permission usage.

Work out what the app does, who it's for, its features in priority order, monetization, data flows (for Data safety), brand colors, the icon source, and which screens show off its value.

Build the **claims ledger** while you read:
```
LK claims init --project PROJECT     # -> play-store-assets/claims.json (template with help text)
```
Replace the examples with real claims. Use one `core` claim for the primary purpose, plus `feature`, `benefit` and `disclosure` claims (ads, in-app purchases, account, data collection). For each claim:
- `evidence.code`: the file:line that implements it. Add `evidence.captures` in step 8.
- `availability`: mark `paywalled`, `requires_account`, `online_only`, `regions_or_devices` and `beta_or_upcoming` honestly, from the code, not from the README.
- `status`: `verified` only when both code and a logged capture prove it. Anything else stays `unverified` and needs the user's `keep` (with a `decision_note`) or `drop` at Gate 1.

`app_profile.json` flags billing, ads, analytics, AI and login SDKs. If one is present, add the matching `disclosure` claim. If the app really doesn't use it (for example, a dead dependency), record an `overrides` entry with a written justification.

### 4. Gate 1: confirm understanding
Fill [templates/understanding-summary.md.tmpl](templates/understanding-summary.md.tmpl) and save it as `play-store-assets/understanding-summary.md`. Include the **claims table**: ID, claim, status, and limits. Flag every unverified, paywalled, account-only, online-only, region-limited or beta claim. **Show the user the summary** and list your open questions. For each unverified claim, ask whether to keep it (and why it's true) or drop it, then record `user_decision` and `decision_note`. Ask: proceed, or what should change? Iterate until they approve.

### 5. Gate 2: choose what to generate
```
LK options init --project PROJECT
```
Ask the user every `"ASK"` item in `play-store-assets/launchkit-options.json`:
- **Assets:** feature graphic; phone, 7" and 10" screenshots; promo video; thumbnail; YouTube md; listing md.
- **Screenshots:** count, phone captions on or off, orientation.
- **Video:** background music and its mood, burned-in captions, `.srt` subtitles, voiceover with engine, language and voice, intro and end cards, length, orientation.
- **Locales.**

Group the questions sensibly, with at most 4 per prompt.

Voiceover follows [references/optional-tools.md §1](references/optional-tools.md) exactly:
1. Ask whether they want voiceover at all: none, offline Piper (recommended), or online edge-tts. Use that file's wording, which states that edge-tts sends the script to Microsoft.
2. For **Piper**: suggest 2–3 voices, ask, then run `LK install --extras-only --piper --piper-voice <voice>`. This installs into the `.venv` with no system install.
3. For **edge-tts**: ask the explicit data-consent question first. Only on a yes, run `LK install --extras-only --edge-tts`. On a no, offer Piper. Never fall back to edge-tts silently.
4. Run `LK doctor` to confirm the engine and voice are ready.

Write the answers into the JSON, set `"confirmed_by_user": true`, and run `LK options check --project PROJECT` until it passes. The scripts refuse to run without it, and they skip anything that wasn't selected.

### 6. Devices
Skip any device type the user didn't select. Use existing AVDs if `emulator list` shows suitable ones; otherwise create them:
```
LK emulator list
LK emulator create --profile phone      # also: tablet7, tablet10 (only those selected)
LK emulator boot --avd LaunchKit_phone  # prints serial, e.g. emulator-5554 (headless; --window to watch)
LK emulator prep --serial emulator-5554 --profile phone --orientation portrait
```
`prep` forces the exact 9:16 or 16:9 capture size, a clean demo-mode status bar (9:41, full battery and signal, no notifications) and no animations. Use `--keep-animations` while recording video. Boot devices one or two at a time if RAM is limited.

### 7. Fresh production build
```
LK build --project PROJECT --serial emulator-5554[,emulator-5556,...]
```
This runs `gradlew clean assembleRelease`, uninstalls the old app, installs the new build fresh and launches it. If release signing isn't configured, **ask the user** for one of:
- a signed APK or AAB (pass `--apk` or `--aab`; AAB needs bundletool, fetch its official page live);
- consent for `--debug-sign-unsigned`, which is for on-device capture only and must never be uploaded.

If the build fails, show the user the error. Don't modify their build config without asking.

### 8. Explore and capture
For each selected device:
1. Run `LK ui --serial S --project PROJECT --label <name>`. Read the element list and **look at the saved PNG**.
2. Navigate to the key screens from the approved plan. Write a flow JSON (format in [templates/flow.example.json](templates/flow.example.json)) at `play-store-assets/flows/<device>.json`, then run:
   ```
   LK flow --project PROJECT --serial S --flow play-store-assets/flows/phone.json --device-tag phone
   ```
3. If a step fails, the runner saves `raw/ui/FAILED_*.png` and `.txt`. Inspect them, fix the flow and re-run.
4. Seed realistic **demo data** through the UI: no real personal data, no lorem ipsum, no third-party brands, nothing offensive. Never capture empty states as hero shots.
5. Capture screenshots to `raw/<device>/`. Record video clips, 6–15 s per feature, to `raw/clips/`, using `--keep-animations` for recordings.
6. Review every capture visually. Retake any that show spinners, keyboards, dialogs, debug banners, cut-off text or placeholder data.
7. **Capture evidence for every claim.** `flow` and `ui` log each file in `raw/capture-manifest.json` with its sha256 and the installed versionCode. Add the capture paths to each claim's `evidence.captures`, then set `status: verified`. Never edit raw captures; the validator rejects any screenshot or clip whose hash no longer matches, or that wasn't logged from the device. Capture paid features in the state a buyer sees them, and say so in the copy.

Also produce `raw/icon-512.png`, a 512×512 32-bit PNG of at most 1 MB that is a higher-resolution version of the launcher icon:
- If `ic_launcher-playstore.png` exists, copy it.
- Otherwise upscale the best-quality launcher asset, or ask the user for it.

### 9. Graphics
Copy [templates/design.example.json](templates/design.example.json) to `play-store-assets/design.json` and fill it in:
- brand colors (vibrant, not pure white, black or dark gray);
- headline and captions: 6 words or fewer, concrete, no prohibited words. Each caption must describe what is visible in **its own** screenshot and come from a verified or kept claim whose evidence includes that capture;
- which raw screenshot goes in which slot, with the strongest value first and the first 3 showing core UI.

```
LK render all --project PROJECT     # or: feature | screenshots | thumbnail | cards ; --locale xx-YY
```
**Open and look at every output.** Check for text overflow, contrast, cut-off content, and the captions band staying within 20% of the image. Adjust `design.json` and re-render until it looks professionally designed. Phone shots get a caption band if the user selected captions. Tablet shots stay raw real UI, since Play warns that extra text gets cut off.

### 10. Promo video
Only if the user selected it.
1. Write `play-store-assets/video/storyboard.json` from [templates/storyboard.example.json](templates/storyboard.example.json), following [references/video-guide.md](references/video-guide.md):
   - real UI by 10 s, and at least 80% of the runtime is real UI;
   - 30–120 s;
   - one caption per segment, 7 words or fewer;
   - no CTA, badges or promo words.
2. If cards were selected, run `LK render cards --project PROJECT`.
3. If music was selected, run:
   ```
   LK music --out PROJECT/play-store-assets/video/music.wav --seconds <total+1> --mood <mood>
   ```
4. If voiceover was selected, run:
   ```
   LK tts --project PROJECT --engine piper --voice en_US-lessac-medium
   ```
   Or use `--engine edge-tts --voice en-US-AriaNeural`, only with the user's consent.
5. Assemble the video:
   ```
   LK video --project PROJECT
   ```
   It writes `video/promo.mp4` and `promo.<locale>.srt`.
6. Extract and look at a few frames to review it:
   ```
   ffmpeg -ss 5 -i promo.mp4 -frames:v 1 f.png
   ```
   Fix the storyboard and rebuild if anything is off.

### 11. Copy
Follow [references/aso-seo-guide.md](references/aso-seo-guide.md).
- **`play-store-assets/play-store-listing-details.md`**, from [templates/play-store-listing-details.md.tmpl](templates/play-store-listing-details.md.tmpl):
  - app name variants (30 chars or fewer) and short descriptions (80 chars or fewer), each with a character count;
  - the full description (4000 chars or fewer, natural keywords, with disclosures);
  - category with rationale and up to 5 tags;
  - the keyword map and alt text;
  - the declaration checklist.
- **`play-store-assets/youtube-metadata.md`**, from [templates/youtube-metadata.md.tmpl](templates/youtube-metadata.md.tmpl):
  - title (100 chars or fewer) and description (5000 or fewer) with chapters that match the real video timestamps;
  - tags (500 chars or fewer in total);
  - the upload settings table.

  Never invent URLs; leave placeholders for the Play URL, privacy policy and support contact unless the user provided them.

Keep the `<!-- LK:... -->` markers, because the validator reads them. Localize each selected locale. Translations go in `listing-<locale>.md`, and per-locale captions go in `design.json` and the storyboard.

Write copy **only from claims that are verified or kept by the user**:
- The first 2 sentences of the full description say plainly what the app does and who it's for, in at least 25 words, using the core claim's terms.
- Every verified core and feature claim appears in the full description.
- Disclosures (ads, in-app purchases or subscriptions, account, internet) are stated plainly in the full description.
- Limited features say their limit in the same sentence, for example "Pro: export to PDF".

### 12. Trace the copy
```
LK claims extract --project PROJECT   # -> copy-trace.json: every sentence, caption, card, VO line
```
Map each unit in `copy-trace.json` to its claim IDs, or set `non_claim: true` for neutral text (headings, support email, chapter labels). Then:
```
LK claims check --project PROJECT
```
Fix every FAIL: rewrite the copy, don't loosen the ledger. Whenever you edit copy, re-run `extract`, since changed units lose their mapping.

### 13. Self-review and Gate 3
```
LK claims review --project PROJECT    # -> policy-review.md
```
Do the **reviewer pass** in section 5 of `policy-review.md` as a Google Play reviewer who installs the build fresh. Ask, for each sentence and image: would a brand-new user see exactly this on first launch? Is anything paid, limited or unshipped and not labelled? Is any wording vaguer or bigger than the feature?
- In Claude Code, run it as a **fresh-context subagent** (Agent tool). Give it the paths to `policy-review.md`, `claims.json`, the listing and YouTube md files, `design.json`, the storyboard and the rendered images, plus [references/deceptive-behavior-policy.md](references/deceptive-behavior-policy.md). Ask for a list of problems, not edits. Fix what it finds.
- Other agents do the pass inline, re-reading the outputs as if seeing them for the first time.

Tick the checklist, write the reviewer notes, and re-run `claims review`. **Show the user `policy-review.md`**, especially the WARN list, and ask for approval. Only after they explicitly approve, run:
```
LK claims approve --project PROJECT
```
This records approval for exactly the current copy. Any later copy change needs a new review and approval.

### 14. Validate and report
```
LK validate --project PROJECT
```
- Fix every **FAIL**. That includes claims, trace, deception, provenance and Gate 3 failures.
- Fix WARNs too, or explain each remaining one to the user.
- Run `LK emulator reset --serial S` on each device, and stop the devices you started.

Final message to the user:
- An index of the generated files, grouped as Play Console uploads, YouTube upload, and copy files.
- The policy date checked and any policy changes found.
- The manual checklist only they can do:
  - the YouTube settings: public or unlisted, monetization off, embeddable, not age-restricted, upload the `.srt` and thumbnail;
  - pasting the video URL into Play;
  - the Data safety form, content rating, target audience, ads, app access and privacy policy declarations.
- Any warnings left and any assumptions you made.
- A reminder that the Data safety form, ads declaration and in-app products in Play Console must match the disclosures in the listing.

Never tell the user the app "won't be rejected". Say the assets were checked against the current published policy and that every claim is traced to the build.

## Script reference
`LK help` lists every command, and `LK <command> --help` shows its options. Commands: `doctor`, `install`, `analyze`, `options`, `emulator`, `build`, `ui`, `flow`, `render`, `music`, `tts`, `video`, `claims`, `validate`.

## Output layout
```
play-store-assets/
  app_profile.json  understanding-summary.md  launchkit-options.json  design.json
  icon-512.png*  feature-graphic.png  youtube-thumbnail.jpg
  screenshots/phone/01.png…  screenshots/tablet7/…  screenshots/tablet10/…
  video/promo.mp4  video/promo.en.srt  video/storyboard.json  video/music.wav  video/cards/
  play-store-listing-details.md  youtube-metadata.md  validation-report.json
  claims.json  copy-trace.json  policy-review.md
  raw/  (captures, clips, ui dumps, capture-manifest.json)   flows/
```
`*` is copied from `raw/icon-512.png` once you've verified it.
