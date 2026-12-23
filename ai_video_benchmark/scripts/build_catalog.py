"""Build the benchmark metadata CSVs from the records below.

Every title / uploader was checked on 2026-12-23 via the public YouTube or Vimeo
oEmbed endpoint (no video was downloaded). Fields that were not observed are
written as UNKNOWN; defects come only from press reports and are marked
UNVERIFIED. Run: python ai_video_benchmark/scripts/build_catalog.py
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATE = "2026-12-23"
URL_ONLY = "URL_ONLY_PERMISSION_UNCONFIRMED"
LICENSE_UNK = "Standard platform license (YouTube/Vimeo ToS); no dataset license found"
NOT_OBS = "Not observed by collector (video not watched in this pass)"

# Fields: id, title, platform, url, creator, tool, duration, aspect, industry, language,
#         evidence, category, defects, timestamps, notes
R = [
    ("AVB-001", "Coca-Cola - Secret Santa (AI-Generated Christmas Ad 2024)", "YouTube",
     "https://youtu.be/IQWUKWM2JrQ",
     "Brand: Coca-Cola; studio per Ads of the World: Secret Level. Uploader: LLLLITL (third-party re-upload, not the brand channel)",
     "UNCONFIRMED per variant (press reports name several generative video tools)", "UNKNOWN", "UNKNOWN",
     "Beverage", "UNKNOWN",
     "Coca-Cola publicly announced the 2024 'Holidays Are Coming' remake was made with AI studios (NBC News; Ads of the World campaign page)",
     "Borderline",
     "REPORTED (UNVERIFIED): press/public criticism of the 2024 AI ads, e.g. uncanny human faces and inconsistent truck appearance. Not observed by collector.",
     "UNKNOWN",
     "Third-party re-upload. Replace with an official Coca-Cola upload before use. Category is preliminary, based only on reported criticism."),
    ("AVB-002", "Coca-Cola - Unexpected Santa (AI-Generated Christmas Ad 2024)", "YouTube",
     "https://youtu.be/E3-J0MwvBSI",
     "Brand: Coca-Cola; studio per Ads of the World: Wild Card. Uploader: LLLLITL (third-party re-upload)",
     "UNCONFIRMED", "UNKNOWN", "UNKNOWN", "Beverage", "UNKNOWN",
     "Same 2024 AI campaign (Ads of the World lists three AI variants)",
     "UNCLASSIFIED", "UNKNOWN (no variant-specific reports found)", "UNKNOWN",
     "Third-party re-upload. Useful for comparing 3 studios on the same brief."),
    ("AVB-003", "Coca-Cola - Silver Santa (AI-Generated Christmas Ad 2024)", "YouTube",
     "https://youtu.be/mlVkTA_JGVg",
     "Brand: Coca-Cola; studio per Ads of the World: Silverside AI. Uploader: LLLLITL (third-party re-upload)",
     "UNCONFIRMED", "UNKNOWN", "UNKNOWN", "Beverage", "UNKNOWN",
     "Same 2024 AI campaign", "UNCLASSIFIED", "UNKNOWN (no variant-specific reports found)", "UNKNOWN",
     "Third-party re-upload."),
    ("AVB-004", "Coca-Cola - Holidays Are Coming (AI-Generated 2025 Christmas Ad)", "YouTube",
     "https://www.youtube.com/watch?v=dwex5VgfQtw",
     "Brand: Coca-Cola; studios reported: Secret Level, Silverside AI. Uploader: LLLLITL (third-party re-upload)",
     "UNCONFIRMED", "UNKNOWN", "UNKNOWN", "Beverage", "UNKNOWN",
     "2025 follow-up AI ad released Nov 2025, reported by Tom's Guide / Creative Bloq",
     "UNCLASSIFIED",
     "REPORTED (UNVERIFIED): mixed reception / criticism in press; no specific defect recorded.", "UNKNOWN",
     "Third-party re-upload. Same brand two years apart: useful to see whether agent output improves."),
    ("AVB-005", "Coca-Cola® Masterpiece", "YouTube",
     "https://www.youtube.com/watch?v=VGa1imApfdg",
     "Brand: Coca-Cola (official channel @Coca-Cola); agencies reported: Blitzworks, Electric Theatre Collective",
     "Stable Diffusion (partial) + CGI/live action - extent disputed", "UNKNOWN", "UNKNOWN", "Beverage", "UNKNOWN",
     "Press (80.lv, Creative Bloq) reports Stable Diffusion used alongside traditional VFX; a team member said it was only used for some frames/strokes",
     "Adversarial",
     "None reported", "N/A",
     "Hybrid AI-assisted production: tests whether the evaluator copes with mostly non-generative footage. Official brand upload."),
    ("AVB-006", "The Origin of Toys\u201dR\u201dUs: Brand Film", "YouTube",
     "https://www.youtube.com/watch?v=ywxFszydgqY",
     "Brand: Toys\"R\"Us; agency: Native Foreign. Uploader: Toys R Us South Africa (regional brand channel)",
     "OpenAI Sora (announced) + corrective VFX", "UNKNOWN", "UNKNOWN", "Retail / Toys", "UNKNOWN",
     "Toys\"R\"Us and Native Foreign announced the film as made with Sora (June 2024)",
     "Borderline",
     "REPORTED (UNVERIFIED): press criticism at release of inconsistent appearance of the main character across shots. Source link to be recorded by reviewer.",
     "UNKNOWN",
     "Character-consistency case (relevant to C01/C05). Category preliminary."),
    ("AVB-007", "The Origin of Toys\u201cR\u201dUs: Brand Film Teaser | Toys\"R\"Us", "YouTube",
     "https://www.youtube.com/watch?v=F_WfIzYGlg4",
     "Brand: Toys\"R\"Us (official channel @toysrus)", "OpenAI Sora (announced campaign)", "UNKNOWN", "UNKNOWN",
     "Retail / Toys", "UNKNOWN", "Teaser of the Sora brand film (AVB-006)",
     "UNCLASSIFIED", "UNKNOWN", "UNKNOWN",
     "Same campaign as AVB-006; short cut. Official upload."),
    ("AVB-008", "Disney approved our insane AI Kalshi ad to run during the NBA Finals \U0001F923", "YouTube",
     "https://www.youtube.com/watch?v=-QMftwmyW-A",
     "Brand: Kalshi; creator: PJ Accetturo (channel 'PJ Ace')", "Google Veo 3 (+ Gemini for prompts)",
     "UNKNOWN", "UNKNOWN", "Finance / Prediction markets", "English (reported)",
     "NPR (2025-06-23): made with Veo 3, ~300-400 generations for 15 usable clips, aired during NBA Finals Game 3",
     "Adversarial",
     "None specific reported; style is deliberately absurd/chaotic", "UNKNOWN",
     "Tests whether intentional surreal content is wrongly flagged as defects. Gambling/finance category: check policy (G4-style) rules."),
    ("AVB-009", "Liquid Death Commercial - Pulled Over", "Vimeo",
     "https://vimeo.com/1120130334",
     "Creator: Too Short For Modeling (unofficial spec, not commissioned by Liquid Death as far as found)",
     "Google Veo 3 (stated in YouTube title of same video)", "62", "16:9 (from oEmbed player size, unconfirmed)",
     "Beverage", "UNKNOWN", "Creator labels it 'a VEO3 spec commercial'",
     "UNCLASSIFIED", "UNKNOWN", "UNKNOWN",
     "Unofficial use of a real brand. Duplicate upload: https://www.youtube.com/watch?v=bNwwqsU6-f4 (same creator)."),
    ("AVB-010", "Under Armour - Forever Is Made Now", "Vimeo",
     "https://vimeo.com/921824342",
     "Brand: Under Armour; director reported: Wes Walker. Uploader: Mykyta Bereg (not the director)",
     "AI-assisted mixed media - tools unconfirmed", "60", "16:9 (from oEmbed player size, unconfirmed)",
     "Sportswear", "UNKNOWN",
     "Press in 2024 described it as an AI-assisted ad; controversy over reused footage",
     "Adversarial", "REPORTED (UNVERIFIED): reuse of other creators' footage (rights issue, not visual defect)", "N/A",
     "Rights/attribution edge case. Uploader is not the director: provenance must be checked."),
    ("AVB-011", "AI Generated Car Commercial / Runway Gen 3 / LINCOLN Spec Ad", "YouTube",
     "https://www.youtube.com/watch?v=7AN4D3iN7BA",
     "Creator: Jeremy Haccoun (unofficial spec)", "Runway Gen-3 (title)", "UNKNOWN", "UNKNOWN",
     "Automotive", "UNKNOWN", "Title states Runway Gen 3",
     "UNCLASSIFIED",
     "UNVERIFIED: earlier search noted logos were replaced in post - not confirmed", "UNKNOWN",
     "Logo rendering is a direct C01 test."),
    ("AVB-012", "BURBERRY / Burberry Hero - Spec Adv / AI Commercial / 2025 Rework", "Vimeo",
     "https://vimeo.com/934568765",
     "Creator: Niccolo Valentino (unofficial spec)",
     "Midjourney, Kling, Runway, After Effects (per uploader description - verify)", "36",
     "16:9 (from oEmbed player size, unconfirmed)", "Luxury fashion / Fragrance", "UNKNOWN",
     "Title: 'AI Commercial'", "UNCLASSIFIED", "UNKNOWN", "UNKNOWN",
     "Luxury aesthetics; '2025 Rework' means content changed after 2024 upload date."),
    ("AVB-013", "Volvo - For Life // AI generated spec commercial", "YouTube",
     "https://www.youtube.com/watch?v=TLxpfN23fGA",
     "Creator: L\u00e1szl\u00f3 Ga\u00e1l (unofficial spec)", "Runway Gen-3 (reported - verify)", "UNKNOWN", "UNKNOWN",
     "Automotive", "UNKNOWN", "Title: 'AI generated spec commercial'", "UNCLASSIFIED", "UNKNOWN", "UNKNOWN",
     "Second automotive case to compare with AVB-011."),
    ("AVB-014", "\"Floral\" by ADIDAS - AI Spec AD", "YouTube",
     "https://www.youtube.com/watch?v=T_mFRACsIcc",
     "Creator: Blair Vermette (unofficial spec)", "UNKNOWN", "UNKNOWN", "UNKNOWN", "Sportswear", "UNKNOWN",
     "Title: 'AI Spec AD'", "UNCLASSIFIED", "UNKNOWN", "UNKNOWN",
     "Duplicate with same title on channel RabbitHole: https://www.youtube.com/watch?v=VfKDzZybjiA (kept one)."),
    ("AVB-015", "Dunkin' AI generated Ad - Runway Gen-3", "YouTube",
     "https://www.youtube.com/watch?v=Wcv9WMcINhE",
     "Creator: Cinematic Synth (unofficial spec)", "Runway Gen-3 (title)", "UNKNOWN", "UNKNOWN",
     "Food & Beverage", "UNKNOWN", "Title states AI generated / Runway Gen-3",
     "UNCLASSIFIED", "UNKNOWN", "UNKNOWN", "Food/product close-ups (C02 if a product reference is supplied)."),
    ("AVB-016", "AI-Generated Perfume Ad - A Scent-sational Journey, Enchanting Aroma", "YouTube",
     "https://www.youtube.com/watch?v=U_7WkP4MHew",
     "Creator: Meet Aina (no real brand identified)", "UNKNOWN", "UNKNOWN", "UNKNOWN", "Fragrance", "UNKNOWN",
     "Title: 'AI-Generated'", "UNCLASSIFIED", "UNKNOWN", "UNKNOWN",
     "No real brand: C01 can only be judged against a made-up brief."),
    ("AVB-017", "A Groundbreaking Porsche 911 Spec Ad - All Created Using AI Tools", "YouTube",
     "https://www.youtube.com/watch?v=_VXsn5dry84",
     "Creator: Komodo X (unofficial spec)", "UNKNOWN (title says 'AI tools')", "UNKNOWN", "UNKNOWN",
     "Automotive", "UNKNOWN", "Title: 'All Created Using AI Tools'", "UNCLASSIFIED", "UNKNOWN", "UNKNOWN",
     "Product shape accuracy (911 silhouette) is a good C02 test if a reference image is supplied."),
    ("AVB-018", "Lum\u00e9 Perfume | AI generated Spec Commercial", "YouTube",
     "https://www.youtube.com/watch?v=lbcJ90OeyCU",
     "Creator/uploader: LTX_io (fictional brand 'Lum\u00e9')", "UNKNOWN (uploader is LTX; tool not confirmed)",
     "UNKNOWN", "UNKNOWN", "Fragrance", "UNKNOWN", "Title: 'AI generated Spec Commercial'",
     "UNCLASSIFIED", "UNKNOWN", "UNKNOWN", "Likely tool-vendor showcase: may be cherry-picked (selection bias)."),
    ("AVB-019", "AI Nike-Style Commercial (Nano Banana Pro + Kling 2.6)", "YouTube",
     "https://www.youtube.com/watch?v=ZFcbyTLuJM4",
     "Creator: FRMWRKD-EXPLAINED (unofficial, 'Nike-style')", "Nano Banana Pro + Kling 2.6 (title)",
     "UNKNOWN", "UNKNOWN", "Sportswear", "UNKNOWN", "Title names the AI tools",
     "UNCLASSIFIED", "UNKNOWN", "UNKNOWN", "Recent toolchain (late 2025); 'style' imitation of a real brand."),
    ("AVB-020", "Heinz A.I. Ketchup", "YouTube",
     "https://www.youtube.com/watch?v=LFmpVy6eGXs",
     "Brand: Heinz (official channel @heinz); agency: Rethink (2022)", "DALL-E 2 (still images, edited into a video)",
     "UNKNOWN", "UNKNOWN", "Food / CPG", "UNKNOWN",
     "Campaign documented by The Drum, Clio Awards (Gold 2023), Cannes Lions",
     "Adversarial", "None reported", "N/A",
     "Out-of-scope edge case: AI images, not AI motion - motion (C05) checks may not apply."),
]

CAT_COLS = ["video_id", "title", "source_platform", "original_url", "creator_or_brand", "ai_generation_tool",
            "duration_seconds", "resolution", "aspect_ratio", "industry", "language", "ai_generation_evidence",
            "preliminary_category", "potential_defects", "defect_timestamps", "evaluation_notes",
            "download_status", "license_or_permission", "dataset_usage_permission", "collection_date"]


def main():
    meta = ROOT / "metadata"
    with open(meta / "ai_video_benchmark_catalog.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(CAT_COLS)
        for r in R:
            vid, title, plat, url, creator, tool, dur, aspect, ind, lang, ev, cat, defects, ts, notes = r
            w.writerow([vid, title, plat, url, creator, tool, dur, "UNKNOWN", aspect, ind, lang, ev, cat,
                        defects, ts, notes, "URL_ONLY", LICENSE_UNK, URL_ONLY, DATE])

    with open(meta / "video_evaluation_notes.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["video_id", "C01_brand_identity", "C02_product_accuracy", "C03_visual_quality",
                    "C04_content_message", "C05_motion", "C06_communication_advisory",
                    "observation_basis", "human_review_required"])
        for r in R:
            vid, defects = r[0], r[12]
            c05 = "NOT_ASSESSED"
            if defects.startswith("REPORTED") and ("inconsistent" in defects or "uncanny" in defects):
                c05 = "NOT_ASSESSED; press reports possible consistency issue (UNVERIFIED)"
            if vid == "AVB-020":
                c05 = "MAY_NOT_APPLY (still-image montage)"
            w.writerow([vid, "NOT_ASSESSED", "REFERENCE_UNAVAILABLE", "NOT_ASSESSED", "NOT_ASSESSED", c05,
                        "NOT_ASSESSED", NOT_OBS + "; metadata from oEmbed + cited press only",
                        "Yes: watch video, fill scores/timestamps, confirm permission"])

    with open(ROOT / "videos" / "url_only" / "url_list.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["video_id", "original_url", "dataset_usage_permission"])
        for r in R:
            w.writerow([r[0], r[3], URL_ONLY])
    print(f"wrote {len(R)} records")


if __name__ == "__main__":
    main()
