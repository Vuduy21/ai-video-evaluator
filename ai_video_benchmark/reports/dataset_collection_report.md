# Dataset Collection Report — AI-Generated Brand Promotional Videos

Collection date: 2026-12-23 · Records: **20** (all URL-only) · Videos downloaded: **0**

## 1. Summary

| Item | Count |
|---|---|
| Candidate URLs checked via oEmbed | 29 |
| Verified and catalogued | 20 |
| Duplicate uploads removed | 3 (Liquid Death on YouTube, Adidas "Floral" on a second channel, a second Coca-Cola 2024 re-upload) |
| Dropped: could not verify | 5 (3 YouTube links refused oEmbed with 401/403, 1 Popeyes TikTok link returned no metadata, 1 System1 re-upload whose campaign year was unclear) |
| Dropped: wrong video | 1 (the link on Coca-Cola Australia's page pointed to "#RealMagic", not *Masterpiece*) |
| Not checked | Popeyes and Kalshi posts on X (no public oEmbed check was used) |
| Candidates with no URL found | 3 (Valentino DeVain 2025, Moncler × R/GA Veo film, McDonald's Netherlands Christmas 2025, which was pulled from YouTube) |
| `AUTHORIZED_FOR_DATASET` | 0 |
| `URL_ONLY_PERMISSION_UNCONFIRMED` | 20 |
| `EXCLUDED_LEGAL_OR_POLICY_RESTRICTION` | 0 catalogued (the uncatalogued candidates above are not counted) |

The target was 20–30 videos and the result is 20. I did not add videos that could not be verified just to reach a larger number.

> **Update (round 1 labelling, 2026-12-23).** This report describes the collection pass, before anyone watched the videos. Afterwards the project owner watched all 20 on their original pages (nothing downloaded) and labelled each one (after review corrections: READY 18, REVIEW 2, NOT READY 0), with the worst defect and timestamps. See `metadata/human_labels_round1.csv`. Still true: no files downloaded, permission unconfirmed, C01–C06 per-criterion scores not yet given, and the evaluator has not been run on these videos. Statements below such as "none was watched" refer to the collection pass only.

## 2. Method

1. **Discovery.** Web search for press-covered AI brand ads from 2022 to 2025, plus creator "AI spec ads" that name their tools.
2. **Verification.** Each URL was checked against the public YouTube and Vimeo **oEmbed** endpoints to confirm the title and the uploader. This step involved no scraping, no login and no downloading. Vimeo oEmbed also returns duration and upload date. YouTube oEmbed does not return either, so those fields stay `UNKNOWN`.
3. **Deduplication.** Duplicates were matched by identical title or creator across platforms. One upload was kept for each.
4. **Evidence of AI generation.** For each video I recorded *why* it counts as AI-generated: an official announcement, press coverage, or the creator's own title or description.
5. **Defects.** I did **not** watch the videos in this pass. The only defects recorded are ones reported in the press, and they are marked `REPORTED (UNVERIFIED)`. All C01–C06 scores are `NOT_ASSESSED`.

## 3. Composition

| Group | IDs | Notes |
|---|---|---|
| Official brand campaigns | AVB-001…007, 020 | Coca-Cola (2023, 2024 ×3, 2025), Toys"R"Us (Sora), Heinz |
| Brand-commissioned, creator upload | AVB-008 | Kalshi, Veo 3, aired during the NBA Finals |
| Mixed-media or AI-assisted | AVB-005, 010 | Coca-Cola *Masterpiece*, Under Armour |
| Unofficial spec ads that use real brands | AVB-009, 011–015, 017, 019 | Liquid Death, Lincoln, Burberry, Volvo, Adidas, Dunkin', Porsche, "Nike-style" |
| Fictional brands | AVB-016, 018 | Perfume ads |

Tools stated or reported in the sources: Sora, Veo 3, Runway Gen-3, Kling 2.6, Midjourney, Nano Banana Pro, Stable Diffusion and DALL-E 2. Industries covered: beverage, food and consumer goods, automotive, sportswear, luxury and fragrance, retail, and finance.

**Preliminary categories** (these are not ground truth): UNCLASSIFIED 14, Adversarial 4, Borderline 2. No video is labelled Excellent, Good or Poor, because none was watched. These labels need human review.

## 4. Permissions and legal

- Every video is `URL_ONLY_PERMISSION_UNCONFIRMED`. None of the sources found states a dataset or reuse licence. A public page or an enabled download button does not count as permission.
- **Nothing was downloaded.** The `videos/authorized/` folder is intentionally empty.
- Four items are **third-party re-uploads**: AVB-001…004 (Coca-Cola, uploaded by "LLLLITL"). AVB-010's uploader is not the reported director. Before use, replace these with official uploads.
- The nine unofficial spec ads use real trademarks without, as far as I found, brand involvement. They are fine for internal evaluation but not for redistribution.

## 5. Limitations and risks

- **No direct observation.** The resolution, aspect ratio, language, timestamps and C01–C06 fields are mostly `UNKNOWN` or `NOT_ASSESSED`.
- **Selection bias.** Press covers either controversies or showcases. Tool-vendor uploads such as AVB-018 are probably cherry-picked. The set has very few "ordinary" agent outputs, and those are what the evaluator will mostly see in production.
- **C02 is `REFERENCE_UNAVAILABLE` for every video.** There is no product reference or brief from the brands.
- **Small size.** Twenty videos are enough for a demo but not for validating thresholds. The design document asks for about 600 labelled videos, with at least 150 critical defects.
- **Unrecorded source.** For AVB-006, the claim of character inconsistency comes from press coverage at release, but this pass did not record the article link. A reviewer must confirm it.

## 6. Recommended MVP test set (12)

| # | ID | Why |
|---|---|---|
| 1 | AVB-001 | Coca-Cola 2024 with reported faces and vehicle consistency issues; a likely positive for C05 |
| 2 | AVB-003 | The same brief from a different studio; compares variance between agents |
| 3 | AVB-004 | The same brand one year later; tests whether the system detects improvement |
| 4 | AVB-006 | Sora film with reported character inconsistency; tests C01 and C05 |
| 5 | AVB-008 | Intentionally absurd style; checks for false positives |
| 6 | AVB-005 | Hybrid with mostly non-AI footage; checks for false positives |
| 7 | AVB-020 | Still-image montage; tests motion checks that do not apply |
| 8 | AVB-010 | Rights edge case; tests whether the system flags it for human review |
| 9 | AVB-011 | Rendering of a car logo; a direct C01 test |
| 10 | AVB-017 | Product silhouette; tests C02 once a reference image is supplied |
| 11 | AVB-012 | Luxury aesthetic; tests C03 and C06 |
| 12 | AVB-019 | The newest toolchain (Kling 2.6) |

The set covers official and unofficial ads, 5 or more tools, 6 industries, both reported-defect cases and the 4 adversarial cases. To run it through the evaluator, each video needs a local file with confirmed permission, or a licensed substitute, plus a written brief.

## 7. Next steps (human)

1. Overall labels, defects and timestamps are done (`metadata/human_labels_round1.csv`). Still to do: add C01–C06 scores, resolution and language for the 12 MVP videos, as new columns in that file.
2. Ask the brands or creators for written permission. Only then move files to `videos/authorized/` and change the permission field.
3. Replace re-uploads with official sources. Look for the Valentino and Moncler originals on the brands' own channels.
4. Add 10–20 "ordinary" outputs from your own agent. These are the most representative data, and you own their rights.

## Sources used

- NBC News, Coca-Cola AI holiday ad backlash: https://www.nbcnewyork.com/news/national-international/coca-cola-ai-generated-holiday-ad-backlash/6414259/
- Ads of the World, Holidays Are Coming (AI): https://adsoftheworld.com/campaigns/holidays-are-coming-ai-generated
- Tom's Guide, Coca-Cola 2025 AI ad: https://tomsguide.com/ai/ai-image-video/coca-cola-turns-to-ai-for-its-christmas-ad-in-2025-sparking-mixed-reactions
- 80.lv, Coca-Cola *Masterpiece* breakdown: https://80.lv/articles/breakdown-of-coca-cola-commercial-made-with-stable-diffusion-revealed
- NPR, Kalshi AI ad: https://www.npr.org/2025/06/23/nx-s1-5432712/ai-video-ad-kalshi-advertising-nba-finals
- The Drum, Heinz A.I. Ketchup: https://www.thedrum.com/news/2022/07/28/ad-the-day-what-happens-when-heinz-asks-ai-image-generator-draw-ketchup
- eWeek, Valentino AI backlash (no video URL found): https://www.eweek.com/news/valentino-ai-misfire/
