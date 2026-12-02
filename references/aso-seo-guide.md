# ASO / SEO playbook for Google Play

Google Play indexes the **title**, **short description** and **full description**. It doesn't use a hidden keyword field the way iOS does. It also uses developer name, category, tags, ratings, engagement and installs. Optimize for relevance and conversion, never by stuffing.

## 1. Keyword research (no paid tools needed)
1. **Seed terms.** Pull them from the code: feature names, screen titles, `strings.xml` labels, and the README. Add the problems users have, in their own words ("track expenses", not "ledger module").
2. **Expand.** Ask the user for 2–3 known competitor apps, but only to study their positioning. Never put competitor names in the metadata. If a browser or web tool is available, check Play search autocomplete for each seed term (type into play.google.com search) and note the suggestions.
3. **Score each term** from 1 to 5 on three things:
   - **relevance** to what the app actually does;
   - **intent**, meaning someone searching it wants this kind of app;
   - **competition**, where a lower number means more generic and harder to rank.

   Choose 1 primary, 2–3 secondary and 5–10 long-tail terms.
4. Record the result in the **keyword map** table in the listing md: keyword, where it's used, and why.

## 2. App name (at most 30 chars)
- The pattern is `Brand – Primary keyword phrase` or `Brand: Benefit`. For example "Plately – Meal Planner" uses 22 characters.
- The brand comes first and must stay readable. Don't make the name generic-only, because then it can't be trademarked or remembered.
- No promo words, emoji or ALL CAPS. Offer the user 3 variants with a character count for each.

## 3. Short description (at most 80 chars, a single line)
- Lead with the core benefit and the primary or secondary keyword, with natural wording. For example: "Plan weekly meals, save recipes and build shopping lists in one place".
- No CTA, emoji, promo words or caps for emphasis. Offer 3 variants with counts.

## 4. Full description (at most 4000 chars; aim for 1500–2800)
- **Paragraph 1:** the first 1–3 lines are what shows above "About this app", so make them count. Say what it is, who it's for, and the core benefit, with the primary keyword once.
- **Body:**
  - 4–6 feature blocks, each a short heading line followed by 1–2 sentences or 3–5 bullets.
  - Use plain-text bullets (•) and line breaks. Play shows a limited set of HTML, so don't depend on it.
  - Cover the long-tail terms naturally, using each primary keyword 2–4 times in total.
- **Disclosure section (mandatory):** ads, in-app purchases or subscriptions, permissions with the reason for each, offline support, and data handling. These must match the Data safety form.
- **Close:** support contact and privacy policy. "Questions or ideas? Email …" is fine. Don't write "rate us 5 stars".
- **Localization:** translate rather than just copying the English. Keywords differ by locale.

## 4a. Concrete over clever (Deceptive Behavior)
Play rejects listings that "misrepresent or do not accurately and clearly describe" the app. Rank and convert with **specific, true** wording:
- Name the actual function: "Scan receipts and sort expenses by category", not "Revolutionary AI-powered money magic".
- Promise only what a fresh install does. Prefer "Get reminders before each bill is due" to "Never miss a bill again".
- Label limits where you mention them: "Pro: export to PDF", "Sync across devices (account required)", "Live rates need an internet connection".
- No buzzwords standing in for function (seamless, powerful, ultimate, next-gen), no comparisons with other apps, no "official", no testimonials.
- Every sentence must map to a claim in `claims.json`. See [deceptive-behavior-policy.md](deceptive-behavior-policy.md).

## 5. Category and tags
- Pick the category whose top charts hold the apps users would compare yours to. Give one primary choice, one alternative, and a rationale for each.
- Pick up to 5 tags, only the most obviously relevant. Accessibility tags are allowed if they're true.

## 6. Conversion assets (affect ranking through install rate)
- Screenshot 1 carries the core value. The first 3 should show the primary UI. Write captions as concrete benefits a user can see in that screenshot ("Reminders before each bill is due"), not internal feature names ("Notification module") and not absolute promises ("Never miss a bill again").
- The feature graphic should have one headline of 5 words or fewer, vibrant colors, and no promo text.
- The video should show the real app within 10 s and be captioned, since autoplay is muted.

## 7. YouTube SEO for the promo video
- **Title, at most 100 chars:** `AppName – Primary keyword phrase | Android app`. Put the important part in the first 60 characters.
- **Description:**
  - Write the first 2 lines for search; they appear above the fold.
  - Then add chapters in the form `00:00 Intro`. The first chapter must start at 00:00, you need at least 3 chapters, and each must be at least 10 s long.
  - Add the Play Store link, but only once the user gives the real listing URL. Never invent it.
  - Finish with privacy and support links, then 3 hashtags at most.
- **Tags:** 10–20 in total, starting with the exact keyword, then variants, brand and category. Keep them to 500 chars in total, with no misleading or unrelated tags.
- Upload the `.srt` as captions. Set "Made for kids" to match the truth, and set the category to "Science & Technology" or whatever fits best.
- **Settings Play requires:** public or unlisted, embedding allowed, monetization off, and not age-restricted.
