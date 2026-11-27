# Optional tools: how to offer, ask and install

> Facts verified 2026-11-27 from [piper1-gpl](https://github.com/OHF-Voice/piper1-gpl), [its CLI docs](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/CLI.md), [piper-tts on PyPI](https://pypi.org/project/piper-tts/), [edge-tts on PyPI](https://pypi.org/project/edge-tts/) and [ffmpeg.org/download](https://ffmpeg.org/download.html).
> **Re-check these pages live before quoting a command to the user.** If anything differs, follow the live page and update this file.

Rules for every item below:
- Ask only when the item matters for what the user selected. Don't ask about voiceover when they didn't pick voiceover.
- Each install needs its own yes. A yes for one item doesn't cover another.
- After installing, re-run `launchkit.py doctor` and tell the user the result.

How to ask: in Claude Code use AskUserQuestion when it's available. Other agents use their own question tool or plain chat. The wording below works in either.

---

## 1. Voiceover (asked in Gate 2, step 5 of SKILL.md)

### 1a. Ask whether they want voiceover at all
> **Do you want a spoken voiceover in the promo video?**
> - **No voiceover**: music plus on-screen captions. Most store videos autoplay muted, so captions carry the message anyway.
> - **Offline voice (Piper), recommended**: free and runs entirely on your computer, so the script never leaves your machine. I'd install it into the skill's private Python environment (about 30–60 MB, plus about 60 MB per voice).
> - **Online voice (Microsoft Edge TTS)**: very natural voices, but **your narration script is sent to Microsoft's online text-to-speech service**. It's an unofficial client, so it can stop working without notice.

If the user picks **No**, set `"voiceover": false` and `"voiceover_engine": "none"` and move on.

### 1b. Piper: offline, recommended
`piper-tts` is the official PyPI package. It's GPL-3.0, needs Python 3.9 or newer, and has wheels for Windows, macOS (Intel and Apple Silicon) and Linux (x86-64 and ARM64). Nothing needs a system install.

1. **Pick a voice.** List the options with the command below, then suggest 2–3 that match the app's language and tone, for example `en_US-lessac-medium`, `en_US-amy-medium` or `en_GB-alan-medium`:
   ```
   <skill>/.venv/<Scripts|bin>/python -m piper.download_voices
   ```
   Ask:
   > Which voice should I use? Suggestions: en_US-lessac-medium (neutral), en_US-amy-medium (warm). OK to download it, about 60 MB?
2. **Install on yes:**
   ```
   python scripts/launchkit.py install --extras-only --piper --piper-voice en_US-lessac-medium
   ```
   Voices are saved to `<skill>/.voices/`.
3. **Use it:**
   ```
   python scripts/launchkit.py tts --project P --engine piper --voice en_US-lessac-medium
   ```
4. **License note for the user:** Piper is GPL software that runs as a separate tool. The audio it produces is theirs to use. Check the voice's model card for its dataset licence (shown in the voice list or on its Hugging Face page) before commercial use, and tell the user what it says.

### 1c. edge-tts: online, only with explicit consent
Ask this exact question. It must state the data flow:
> edge-tts sends the narration text below to **Microsoft's online text-to-speech service** to produce the audio. The text is your video script only: no code, no personal data. It's an unofficial client (LGPL-3.0), so Microsoft could change or block it at any time. **Do you agree to send the script to Microsoft for this?**

- On **yes**, install it:
  ```
  python scripts/launchkit.py install --extras-only --edge-tts
  ```
  List voices with:
  ```
  <venv python> -m edge_tts --list-voices
  ```
  Suggest 2–3 voices that fit, for example `en-US-AriaNeural` or `en-US-GuyNeural`, then run:
  ```
  python scripts/launchkit.py tts --project P --engine edge-tts --voice <name>
  ```
- On **no**, offer Piper. Never fall back to edge-tts silently.
- Make sure the script contains no personal data before sending it.

Record the choice in `launchkit-options.json` as `voiceover_engine` and `voiceover_language_voice`.

---

## 2. ffmpeg (asked only if needed)
The skill already works with **no system ffmpeg**: `launchkit.py install` adds `imageio-ffmpeg` to the `.venv`, a pip-packaged ffmpeg with H.264 and AAC. A system install is only worth suggesting when:
- `doctor` reports ffmpeg as missing even after install, or
- a video step fails with an encoder or filter error, or
- the user wants `ffprobe` or newer codecs.

Ask:
> Video encoding works with the bundled ffmpeg, but a system install is newer and adds `ffprobe`. Would you like the steps? It's optional.

On yes, open https://ffmpeg.org/download.html **live**. FFmpeg publishes only source code and links third-party builds. Give the current option for the user's OS:

| OS | Option listed on ffmpeg.org (verify live) | Typical command or step (verify live) |
|---|---|---|
| Windows | Builds from **gyan.dev** or **BtbN** (GitHub) | `winget install --id Gyan.FFmpeg -e` (check with `winget show Gyan.FFmpeg`), or download the gyan.dev "release full" zip and add its `bin` folder to PATH |
| macOS | Static builds from **evermeet.cx** | `brew install ffmpeg` if they use Homebrew (verify on https://formulae.brew.sh/formula/ffmpeg) |
| Linux | Distro packages (Debian, Ubuntu, Fedora via RPM Fusion) or BtbN static builds | `sudo apt install ffmpeg` / `sudo dnf install ffmpeg` (Fedora needs RPM Fusion) |

These are system installs, so **the user runs them**. Afterwards they should open a new terminal so PATH updates, then run `launchkit.py doctor`.

---

## 3. Other optional tools
| Tool | Ask when | How |
|---|---|---|
| bundletool | The user gives an `.aab` instead of letting the skill build an APK | Get the current release link from https://developer.android.com/tools/bundletool live. The user downloads the `.jar` to `~/.launchkit/` or sets `BUNDLETOOL_JAR` |
| Android SDK, emulator, system images, JDK | `doctor` shows them missing | See [emulator-setup.md](emulator-setup.md) |
