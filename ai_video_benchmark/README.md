# ai_video_benchmark

```
ai_video_benchmark/
├── prompts/video_generation_prompts.md   # prompt tạo video thử (thương hiệu giả định)
└── results/                              # kết quả chạy bộ ZYVO (backend/scripts/run_zyvo_pack.py)
    ├── zyvo_run1/                        # 1 model chấm
    ├── zyvo_run2/                        # 2 model chấm, không có ảnh master
    └── zyvo_run3_with_reference/         # 2 model chấm + ảnh master
```

Mỗi thư mục kết quả có một tệp JSON cho mỗi video và `summary.txt`. Tóm tắt kết quả nằm trong README chính.
