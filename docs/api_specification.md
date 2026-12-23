# Đặc tả API

Tất cả dưới tiền tố `/api`, trả JSON. Trang tài liệu tự sinh: `/docs`.

| Phương thức và đường dẫn | Việc làm | Thành công |
| --- | --- | --- |
| `POST /api/videos` | Tải lên (multipart): `video`, `reference` (ảnh master, tùy chọn), `brief` (chuỗi JSON) | 201, `{"video_id": "..."}` |
| `POST /api/evaluations` | Chạy đánh giá, thân: `{"video_id": "...", "judges": ["claude", "openai"], "mock": false}` | 200, kết quả đầy đủ |
| `GET /api/evaluations/{video_id}` | Đọc kết quả đã lưu | 200 |
| `GET /api/feedback/{video_id}` | Phản hồi có cấu trúc | 200 |
| `GET /api/frames/{video_id}/{tên_ảnh}` | Ảnh khung bằng chứng (`f_<ms>.jpg`) | 200, image/jpeg |
| `GET /api/health` | Tầng nào chạy thật | 200 |

Lỗi: 400 tệp không phải video (theo đuôi tệp); 404 không có `video_id`; 413 quá `MAX_UPLOAD_MB`; 422 brief sai định dạng. Lỗi trong lúc đánh giá không trả 500: tầng lỗi ghi “không đo được”, quyết định rơi về REVIEW.

## Brief

```json
{
  "aspect_ratio": "9:16",
  "duration_seconds": 5,
  "duration_tolerance_seconds": 0.5,
  "min_resolution": [720, 1280],
  "approved_text": ["GOM NHO", "Giao hang toan quoc"],
  "has_audio": false,
  "product_name": "Binh gom men xanh",
  "message": "(tùy chọn)",
  "allow_static": false,
  "agent_version": "playbook-v7"
}
```

Bắt buộc: `aspect_ratio`, `duration_seconds`.

## Kết quả đánh giá (các trường chính)

`video_id`, `decision`, `decision_reason`, `gates[]` (`id`, `status` ∈ pass|fail|uncertain|not_measured, `required`, `measured`, `note`), `scores` (C01–C06, 1–5), `score_sources` (judges|motion|mock), `rank_score`, `rank_score_uses_mock`, `issues[]` (`category`, `criterion`, `gate`, `severity`, `timestamp`, `evidence`, `description`, `source`), `confidence`, `disagreements`, `layers` (gates/ocr/motion/judges: real|mock|skipped), `motion` (sự kiện + số đo), `frames`, `video_meta`, `meta` (phiên bản rubric, prompt, model, ngưỡng, lỗi tầng, thời gian chạy).
