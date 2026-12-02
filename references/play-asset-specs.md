# Google Play and YouTube asset specs (snapshot)

> **Last verified: 2026-12-02.** Sources: [Preview assets](https://support.google.com/googleplay/android-developer/answer/9866151), [Metadata policy](https://support.google.com/googleplay/android-developer/answer/9898842), [Categories & tags](https://support.google.com/googleplay/android-developer/answer/9859673), [YouTube thumbnails](https://support.google.com/youtube/answer/72431).
> Re-verify these live on every run (see `scripts/policy/policy_sources.json`). If anything changed, update this file and `scripts/validate/rules.json` together.

Play's own wording: "Requirements" are mandatory, and a listing that fails them can be removed or suspended. Items marked "highly recommended" affect promotion eligibility, meaning featuring and the large-screen surfaces.

## Minimum to publish
- An app icon.
- A feature graphic.
- A short description.
- At least 2 screenshots across device types.

## App icon
- 512 × 512 px, 32-bit PNG (alpha is allowed), at most 1024 KB.
- It must be a higher-resolution version of the launcher icon, not a different design.
- No badges or text suggesting rank, price, a Play category, or anything misleading.

## Feature graphic
- Exactly 1024 × 500 px, JPEG or 24-bit PNG, with **no alpha**.
- Keep key elements away from the edges, because cutoff zones and UI overlays vary by surface. When a promo video is attached, Play can draw a play button in the center, so keep critical text out of the center band.
- Use vibrant colors. Avoid pure white, black or dark gray backgrounds.
- Avoid prominent branding that just repeats the icon.
- Alt text is at most 140 characters.

## Phone screenshots
- 2–8 screenshots, PNG or JPEG, **no alpha**, at most 8 MB each.
- Each side must be 320–3840 px, and the long side may be at most **2.3×** the short side.
- **Highly recommended:** at least 4 screenshots, 9:16 at 1080 × 1920 minimum or 16:9 at 1920 × 1080 minimum.
- Show actual in-app UI, with the UI featured in the first 3.
- Taglines may cover at most **20% of the image**.
- Use a clean status bar with full battery, Wi-Fi and signal (the emulator's demo mode handles this).
- Images must not be blurry, stretched, distorted, over-compressed or wrongly rotated.

## Large screens: 7" tablet, 10" tablet, Chromebook
- **At least 4 screenshots per device type**, up to 8.
- Each side 1080–7680 px, 16:9 landscape or 9:16 portrait.
- Exclude text that isn't part of the core app experience, because it can be cut off on some surfaces. This skill therefore ships tablet screenshots as raw real UI with no captions.

## Content guidelines for all graphics, video and text
- No words implying store performance, rank, awards, testimonials, price or promotion. Examples: "Best", "#1", "Top", "New", "Free", "Discount", "Sale", "Million Downloads".
- No calls to action such as "Download now", "Install now", "Play now" or "Try now".
- **No device imagery**, and no people holding devices unless the core use happens off-device. This skill uses frameless rounded screenshots for that reason.
- No Google Play or other store badges or icons.
- No third-party trademarks or characters without permission.
- No time-sensitive content.
- Localize text and graphics.
- No sexual content, profanity, graphic violence or drug use. Everything must suit a general audience.
- Screenshots and video must reflect the real app experience.

## Preview video (YouTube URL)
- Use a single video URL with no playlist, channel or timecode parameters.
- The video must be public or unlisted, **not** age-restricted, embeddable, and have **ads off** (monetization disabled).
- **Highly recommended:**
  - Show the real experience within the first 10 s.
  - At least 80% of the video should be the real UX.
  - Only the first 30 s autoplay, muted, so use captions.
  - No black bars.
  - Localize the video where possible.
- Recommended length is 30 s–2 min, landscape 16:9.

## Text limits
| Field | Limit |
|---|---|
| App name (title) | 30 chars, no emoji, no ALL CAPS unless it's the brand, no repeated special characters |
| Short description | 80 chars, single line, no emoji, no CTA or promo words, no caps for emphasis |
| Full description | 4000 chars, accurate, no keyword stuffing, no anonymous testimonials |
| Tags | up to 5, only the most obviously relevant |

## YouTube
- **Thumbnail:**
  - 16:9 aspect, minimum width 640 px, recommended 3840 × 2160, JPG or PNG.
  - Current maximum size is 50 MB. This skill keeps it at 2 MB or less for compatibility.
  - The account must be verified to upload custom thumbnails.
- **Text:** title at most 100 chars, description at most 5000 chars, tags at most 500 chars in total. Angle brackets `<` `>` aren't allowed.
- **Upload encoding:** H.264, yuv420p, 30 fps, AAC 48 kHz, +faststart.

## Play categories
- **Apps:** Art & Design, Auto & Vehicles, Beauty, Books & Reference, Business, Comics, Communications, Dating, Education, Entertainment, Events, Finance, Food & Drink, Health & Fitness, House & Home, Libraries & Demo, Lifestyle, Maps & Navigation, Medical, Music & Audio, News & Magazines (requires the News declaration), Parenting, Personalization, Photography, Productivity, Shopping, Social, Sports, Tools, Travel & Local, Video Players & Editors, Weather.
- **Games:** Action, Adventure, Arcade, Board, Card, Casino, Casual, Educational, Music, Puzzle, Racing, Role Playing, Simulation, Sports, Strategy, Trivia, Word.
