# AI Video Benchmark (URL-only)

This is a catalogue of 20 publicly available AI-generated brand promotional videos, for testing the AI Video Evaluator (C01–C06).

**No video files are included.** Every entry is `URL_ONLY_PERMISSION_UNCONFIRMED`. Do not download or redistribute any of them without written permission from the rights holder.

```
ai_video_benchmark/
├── metadata/
│   ├── ai_video_benchmark_catalog.csv   # 20 records, 20 columns
│   └── video_evaluation_notes.csv       # C01–C06 per video (NOT_ASSESSED until a human watches it)
├── reports/dataset_collection_report.md # method, counts, legal notes, MVP set of 12
├── scripts/build_catalog.py             # regenerates the CSVs from the records in the script
└── videos/
    ├── authorized/                      # empty: no video has confirmed dataset permission
    └── url_only/url_list.csv
```

## Conventions
- `UNKNOWN`: not observed or not available from the source.
- `REPORTED (UNVERIFIED)`: the defect comes from press coverage, not from watching the video.
- `REFERENCE_UNAVAILABLE` (C02): there is no product reference to compare against.
- `preliminary_category` is a starting hypothesis, **not ground truth**.
- The CSVs are UTF-8 with a BOM, so they open correctly in Excel.

To regenerate: `python ai_video_benchmark/scripts/build_catalog.py`
