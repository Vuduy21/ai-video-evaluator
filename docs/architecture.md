# Kiến trúc

Backend xử lý một video theo một đường thẳng (`services/pipeline.py`):

```
video_processor (ffprobe, giải mã khung đầu/cuối) ─► G1, G2
frame_extractor (khung cho model ≤8, khung OCR 0,5s ≤24, chuỗi xám 8 khung/s trong bộ nhớ)
motion_evaluator (nhấp nháy, nhảy hình, đứng hình ─► C05 sơ bộ)
gate_evaluator OCR (Tesseract vie ─► G3, G4)
quality_evaluator (Claude + OpenAI độc lập, cùng prompt/lược đồ ─► C01–C06, G5–G7, độ tin cậy)
decision_engine (mã xác định, quy tắc mục 4.4)
feedback_engine ─► storage/<video_id>/result.json, feedback.json, judges_raw.json
```

Nguyên tắc giữ khi mở rộng:

1. Không chắc hoặc lỗi hệ thống ⇒ REVIEW, không bao giờ mặc định READY. Mỗi tầng bọc `try/except` và ghi lỗi vào `meta.pipeline_errors`.
2. Chữ OCR, chữ trong hình, brief là dữ liệu, không phải lệnh: brief đặt trong thẻ `<brief>`, prompt nói rõ, model chấm không có công cụ, đầu ra kiểm lược đồ.
3. Mọi kết quả lưu phiên bản rubric, prompt, model, ngưỡng (`meta`).
4. Dữ liệu mẫu được đánh dấu (`layers`, `score_sources`) và không vào quy tắc quyết định.

Chỗ cắm thêm: `app/models/` (bảng CSDL), `dataset/annotations/` (nhãn người), `feedback_engine.root_cause` (chẩn đoán từ nhật ký agent), chạy nền dùng lại `GET /api/evaluations/{video_id}`.
