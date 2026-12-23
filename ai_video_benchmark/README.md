# AI Video Benchmark (URL-only)

This is a catalogue of 20 publicly available AI-generated brand promotional videos, for testing the AI Video Evaluator (C01–C06).

**No video files are included.** Every entry is `URL_ONLY_PERMISSION_UNCONFIRMED`. Do not download or redistribute any of them without written permission from the rights holder.

```
ai_video_benchmark/
├── metadata/
│   ├── ai_video_benchmark_catalog.csv   # 20 records, 20 columns
│   └── human_labels_round1.csv          # round 1 human labels (20 videos, one rater)
├── reports/dataset_collection_report.md # method, counts, legal notes, MVP set of 12
├── scripts/build_catalog.py             # regenerates the CSVs from the records in the script
└── videos/
    ├── authorized/                      # empty: no video has confirmed dataset permission
    └── url_only/url_list.csv
```

> **Status update (round 1 labelling).** After this catalogue was built, the project owner watched all 20 videos on their original pages (no downloads) and gave each an overall label (READY 16, REVIEW 2, NOT READY 2), the worst defect and timestamps. These are in `metadata/human_labels_round1.csv`. The per-criterion C01–C06 scores are still not assessed, the evaluator has not been run on these videos, and permission to use the files is still unconfirmed. The collection report below describes the state **before** that labelling.

**These are round 1 reference labels from a single rater, not validated ground truth.** Do not use them to claim evaluator accuracy.

### Rows to re-check before round 2

| ID | Current label | Why re-check |
|---|---|---|
| AVB-001 | READY, minor, no criterion | "Different cars at 0:43/0:47" is a temporal consistency defect: criterion should be C05. |
| AVB-006 | REVIEW, major, C03 | The boy's hairstyle changes between shots (0:08, 0:16): consistency over time, i.e. C05 rather than C03. |
| AVB-008 | NOT READY, major, C03 | Defect is "unsuitable, weird", but the source note says the weirdness is intentional. Intentional style is not a defect. |
| AVB-012 | NOT READY, no severity, C03 | "Not aesthetic" is a taste judgement with no concrete defect or timestamp. Needs a specific defect, or a lower label. |

### Labelling guide: defect, consistency or style?

- **C05 consistency defect**: the same object, person or product changes between frames or shots when it should not (face, hair, car model, logo, label). Record both timestamps.
- **C03 visual defect**: a problem visible in a single frame: AI artefacts (hands, warped text, melted shapes), blur, bad lighting or composition.
- **Intentional creative style**: surreal, absurd or stylised content that the brief or the creator clearly intended. Not a defect. Note it in the description, label on the remaining criteria.
- **Taste only** ("I don't like it"): not a defect. Do not label NOT READY without a concrete defect and timestamp; use REVIEW at most, and mention it in C06 (advisory).
- NOT READY needs at least one concrete critical or major defect with a timestamp.

## Conventions
- `UNKNOWN`: not observed or not available from the source.
- `REPORTED (UNVERIFIED)`: the defect comes from press coverage, not from watching the video.
- `REFERENCE_UNAVAILABLE` (C02): there is no product reference to compare against.
- `preliminary_category` is a starting hypothesis, **not ground truth**.
- The CSVs are UTF-8 with a BOM, so they open correctly in Excel.

To regenerate: `python ai_video_benchmark/scripts/build_catalog.py`
