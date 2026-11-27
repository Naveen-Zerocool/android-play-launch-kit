# Play metadata policy: what gets listings rejected

> Snapshot verified 2026-11-27 from the [Metadata policy](https://support.google.com/googleplay/android-developer/answer/9898842) and [Preview assets](https://support.google.com/googleplay/android-developer/answer/9866151) pages. Re-verify live each run.

## Hard "never" list: title, icon, short description, graphics, video
1. **Ranking, performance or awards claims.** Examples: "Best", "#1", "Top", "Top-rated", "Most popular", "App of the year", "Editor's Choice", "Million downloads", "Award-winning".
2. **Price or promotion.** Examples: "Free", "Sale", "Discount", "50% off", "Limited time", "Deal", "Bonus", "Coupon". Pricing goes in Play Console pricing, not in the metadata.
3. **Newness or time claims used as promotion.** Examples: "New", "Newest", "2026 edition", seasonal offers that go stale.
4. **Calls to action.** Examples: "Download now", "Install now", "Play now", "Try now", "Get it on…", "Rate us 5 stars".
5. **In the title or short description:** emojis, emoticons, repeated special characters (`!!`, `★★`, `||`), or ALL CAPS unless it's the actual brand.
6. **Keyword stuffing.** That means repetitive or unrelated keywords, lists of keywords, or competitor or other app names.
7. **Unattributed or anonymous testimonials.** Example: "This app changed my life!" with no attribution.
8. **Third-party names, logos or trademarks without permission.** This covers other apps, celebrities, brands and Google marks. No Google Play badges.
9. **Misleading symbols in the icon.** Examples: a fake notification dot, a download arrow.
10. **Content not suited to a general audience.** That means sexual content, profanity, graphic violence or drug use.
11. **Screenshots or video that don't reflect the real app.** That includes mockup features that don't exist and device hardware imagery.
12. **Misrepresentation and impersonation.** Never imply an affiliation with Google or another developer.

## Description rules
- It must accurately describe what the app does. Clear, well-written, and with no misleading claims.
- Excessive length, detail, odd formatting or repetition can by itself be a violation, so keep it succinct and scannable.
- Write natural language. Use each primary keyword 2–4 times in the full description, never as a list.
- Disclose material facts: ads, in-app purchases or subscriptions, account requirements, and AI-generated content features.
- Mentioning "free" in the full description is risky. State pricing facts neutrally instead, for example "Core features work without a subscription", and only if they're accurate.

## AI-generated content apps
If the app generates content with AI, the listing must not overclaim what it can do. The developer also needs in-app reporting for offensive AI output. Flag this for the user and check the current [Policy Center](https://play.google.com/about/developer-content-policy/) text.

## Declarations the agent can't make for the user
List these in the final checklist:
- The Data safety form.
- The content rating (IARC) questionnaire.
- The target audience.
- "Contains ads".
- The privacy policy URL.
- App access (test credentials for reviewers).
- Government, financial or health declarations where they apply.
- The account deletion URL, if the app has accounts.
- The News declaration, if the category is News & Magazines.
