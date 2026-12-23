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

## Conventions
- `UNKNOWN`: not observed or not available from the source.
- `REPORTED (UNVERIFIED)`: the defect comes from press coverage, not from watching the video.
- `REFERENCE_UNAVAILABLE` (C02): there is no product reference to compare against.
- `preliminary_category` is a starting hypothesis, **not ground truth**.
- The CSVs are UTF-8 with a BOM, so they open correctly in Excel.

To regenerate: `python ai_video_benchmark/scripts/build_catalog.py`
