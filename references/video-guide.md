# Promo video guide

## Structure: 30–60 s recommended, 120 s maximum
| Time | Segment | Rule |
|---|---|---|
| 0–2 s | Optional intro card: app name and a one-line benefit | Keep it short; real UI must start by 10 s |
| 2–10 s | **Hook**: the single most valuable flow, live footage | The first 30 s autoplay muted on Play, so captions must tell the story |
| 10–45 s | 3–5 feature beats, 5–9 s each, one benefit caption per beat | Real screen recordings; at least 80% of the runtime is app UI |
| last 3 s | End card: icon, name, benefit line | **No** "Download now", no store badges, no price |

## Capture tips
- Record with animations **on**: run `emulator prep --keep-animations`. Turn animations off only for still screenshots.
- Record one clip per feature, 6–15 s each. Screenrecord stops at 180 s.
- Use seeded, realistic demo data. No real personal data, no lorem ipsum, no third-party brands.
- Phone clips are portrait. In a landscape video they're centered over a blurred copy of themselves, so there are no black bars. Tablet landscape clips fill the frame.

## Captions and subtitles
- Use one short caption per segment, 7 words or fewer, sentence case. Burn them in so they work while the video autoplays muted.
- The `.srt` file uses the voiceover text when there is narration, otherwise the caption text. Upload it to YouTube as subtitles.

## Audio
- **Music:** `make_music.py` synthesizes it locally, so it's royalty-free with no Content ID claims. Claims would add ads, and an ad-free video is a Play requirement.
- **Voiceover** is optional:
  - Engines: Piper (offline, recommended) or edge-tts (online, sends the script text to Microsoft). Use edge-tts only with the user's consent.
  - Write the script at about 2.3 words per second.
  - Music is ducked automatically under the voice.
- Final loudness is −14 LUFS integrated with a −1.5 dBTP true peak, which suits YouTube.

## YouTube upload checklist, for the user
1. Set visibility to **Public or Unlisted**. Don't use Private, since Play can't show it.
2. Turn **monetization off** and make sure there are no ads.
3. Set "Made for kids" truthfully and make sure the video is **not age-restricted**.
4. Allow embedding. It's under Show more → License → Allow embedding.
5. Upload the `.srt` under Subtitles. Upload the custom thumbnail, which needs a verified account.
6. Copy the plain video URL, `https://www.youtube.com/watch?v=ID`, with no timestamps or playlist. Paste it in Play Console → Store presence → Main store listing → Video.
