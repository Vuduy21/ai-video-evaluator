# AI Video Evaluator — demo

> 📅 **Tiến độ theo ngày:** [TIEN_DO_CONG_VIEC.md](TIEN_DO_CONG_VIEC.md). Phần 1: ngày 23/12, hệ thống đánh giá video (bản đã nộp). Phần 2: ngày 24/12, thêm phương án A, tự phát hiện và tự sửa lỗi.

📄 **Đặc tả hệ thống:** [Hệ thống đánh giá video quảng bá thương hiệu do AI tạo (v1.1)](<docs/spec/Hệ thống đánh giá video quảng bá thương hiệu do AI tạo (v1.1).md>)
📄 **Đặc tả phương án A (tự phát hiện và tự sửa lỗi):** [Pipeline tự phát hiện và tự sửa lỗi video (phương án A)](<docs/spec/Pipeline tự phát hiện và tự sửa lỗi video (phương án A).md>)

Demo luồng đánh giá video quảng bá do AI tạo, chạy từ đầu đến cuối: tải video và brief lên, hệ thống trả **READY**, **REVIEW** hoặc **NOT READY** kèm bằng chứng (khung hình có mốc thời gian) và phản hồi có cấu trúc.

Trên đó là **vòng tự sửa (phương án A)**: chẩn đoán lỗi, sửa bằng ffmpeg những lỗi sửa được, chấm lại bằng chính bộ đánh giá, bỏ bản sửa nếu làm hỏng thứ đang đạt; lỗi chỉ tạo lại mới sửa được thì hệ thống viết prompt sửa. Xem [mục Phương án A](#phương-án-a-tự-phát-hiện-và-tự-sửa-lỗi).

> Demo **không** chứng minh độ chính xác của bộ chấm. Mọi ngưỡng trong `backend/app/config/thresholds.yaml` là giá trị khởi đầu chưa hiệu chỉnh trên dữ liệu người.

## Hiện trạng từng năng lực

Bảng này nói rõ phần nào đã làm, phần nào chưa. Chi tiết luật sửa, hai ví dụ trọn vòng và số liệu kiểm chứng: [Phương án A: luật sửa, ví dụ trọn vòng và kiểm chứng](<docs/Phương án A - luật sửa, ví dụ trọn vòng và kiểm chứng.md>).

| Năng lực | Hiện trạng | Bằng chứng |
| --- | --- | --- |
| Phát hiện lỗi và thu bằng chứng (khung hình, mốc thời gian) | Đã làm | [ảnh 3](docs/screenshots/03_loi_kem_bang_chung.jpg), `ai_video_benchmark/results/zyvo_run3_with_reference/` |
| Chẩn đoán: chọn cách sửa cho từng lỗi | Đã làm theo bảng luật cố định (ánh xạ loại lỗi → cách sửa); **chưa** phân tích nguyên nhân gốc | `backend/app/services/repair/diagnosis.py`, [mục 1](<docs/Phương án A - luật sửa, ví dụ trọn vòng và kiểm chứng.md>) |
| Tự sửa lỗi đo được trên tệp (tỉ lệ, thời lượng, chữ, đứng hình, giật, nhấp nháy) | Đã làm và đã chạy thử thật | [ví dụ B](<docs/Phương án A - luật sửa, ví dụ trọn vòng và kiểm chứng.md>), `ai_video_benchmark/results/repair_20261224_114142/` |
| Tạo lại video cho lỗi ngữ nghĩa (logo sai, sản phẩm méo) | Đã làm và đã chạy trọn vòng: hệ thống tự viết prompt và tự chấm lại video mới; **riêng bước bấm tạo trên Dream do người làm** vì Dream chưa có API | [ví dụ A](<docs/Phương án A - luật sửa, ví dụ trọn vòng và kiểm chứng.md>), `regen_logo_job.json` |
| Tự chấm lại sau khi sửa, kiểm tra hồi quy | Đã làm và đã chạy thử thật; còn phụ thuộc vào độ ổn định của model chấm | [mục 1.4 và 1.6](<docs/Phương án A - luật sửa, ví dụ trọn vòng và kiểm chứng.md>) |
| Trạng thái theo từng lỗi (FIXED / PARTIALLY_FIXED / UNRESOLVED / NEEDS_HUMAN_REVIEW) | **Chưa làm.** Hiện trạng thái tính cho cả phiên | [mục 1.5 và 4.7](<docs/Phương án A - luật sửa, ví dụ trọn vòng và kiểm chứng.md>) |
| Trường nguyên nhân và truy vết (`root_cause_hypothesis`, `trace_ref`) trong phản hồi | **Chưa đủ:** hai trường này vẫn để trống | [ảnh 4](docs/screenshots/04_phan_hoi_cau_truc_cho_agent.jpg) |
| Khả năng tổng quát hóa sang video thật chưa gặp | **Chưa kiểm chứng.** Mới thử trên 11 ca của một sản phẩm, là tập phát triển, không phải tập kiểm tra độc lập | [mục 4](<docs/Phương án A - luật sửa, ví dụ trọn vòng và kiểm chứng.md>) |

## Ảnh minh họa

Chụp từ kết quả thật của bộ ZYVO (lần chạy 3: Claude + OpenAI + ảnh master), mở lại theo `video_id`. Cột trái là form tải lên, giữ giá trị mặc định nên không phải brief của video đang xem.

**1. Video sản phẩm bị méo → NOT READY.** Cổng G6 (khớp ảnh master) trượt ở cả hai model, C02 = 2.

![NOT READY - sản phẩm méo](docs/screenshots/02_not_ready_san_pham_meo.jpg)

**2. Mỗi lỗi kèm khung hình, mốc thời gian, mức độ, tiêu chí và model phát hiện.**

![Lỗi kèm bằng chứng](docs/screenshots/03_loi_kem_bang_chung.jpg)

**3. Phản hồi có cấu trúc và gợi ý hành động cho agent tạo video** (`suggested_action`, `verification`, `agent_version`): biết sửa gì và kiểm lại thế nào. Gợi ý lấy theo loại lỗi, chưa phải chẩn đoán nguyên nhân từ nhật ký agent (`root_cause_hypothesis` = “chưa chẩn đoán”, `trace_ref` = null).

![Phản hồi có cấu trúc](docs/screenshots/04_phan_hoi_cau_truc_cho_agent.jpg)

**4. Hai model chấm lệch nhau (C02: Claude 3, OpenAI 5) → REVIEW**, chuyển cho người xem thay vì tự quyết.

![REVIEW - model lệch nhau](docs/screenshots/05_review_hai_model_lech_nhau.jpg)

**5. Chữ trên hình sai so với chữ được duyệt (G3, OCR) và có câu quảng cáo bị cấm (G4) → NOT READY**, không cần đến model.

![NOT READY - OCR và từ cấm](docs/screenshots/06_not_ready_ocr_tu_cam.jpg)

<details><summary>Màn hình tải lên</summary>

![Giao diện tải lên](docs/screenshots/01_giao_dien_tai_len.jpg)

</details>

## Chạy nhanh

Yêu cầu: Python 3.11+, Node.js 18+, FFmpeg (gồm `ffprobe`) trong PATH. Tesseract với gói `vie` và khóa API là tùy chọn.

```bash
# Backend
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                 # Windows: copy .env.example .env  — rồi điền khóa nếu có
uvicorn app.main:app --reload --port 8000

# Giao diện (cửa sổ khác)
cd frontend
npm install
npm run dev                          # http://localhost:5173 ; /api được chuyển sang cổng 8000

# Kiểm thử
cd backend && pytest
```

Việc đầu tiên khi thấy kết quả lạ: mở `http://localhost:8000/api/health` để xem tầng nào đang chạy thật (ffprobe, Tesseract, khóa Claude, khóa OpenAI). Tài liệu API tự sinh: `http://localhost:8000/docs`.

## Video mẫu

```bash
cd backend
python scripts/make_samples.py       # dựng 11 video mẫu + brief vào dataset/videos/
python scripts/run_samples.py        # chạy cả bộ qua API, in quyết định so với kết quả mong đợi
```

Video mẫu là **video tổng hợp** (OpenCV + FFmpeg) để thử cổng kỹ thuật và đo chuyển động: sai tỉ lệ, sai độ dài, nhấp nháy, đứng hình, nhảy hình, thiếu âm thanh, tệp hỏng, chữ sai/từ cấm/chữ chỉ dẫn ẩn. Các ca cần nội dung thật (sản phẩm, logo, ca chống chỉ dẫn ẩn) phải thay bằng video AI tạo ra và ảnh master thật.

## Các tầng và chế độ

| Tầng | Thật khi | Nếu thiếu |
| --- | --- | --- |
| G1, G2 (ffprobe, OpenCV) | Có FFmpeg | — (bắt buộc) |
| Đo chuyển động | Luôn | — |
| G3, G4 (OCR) | Có Tesseract + gói `vie` | `not_measured`; vì bắt buộc khi brief có `approved_text`/danh sách từ cấm không trống, quyết định là REVIEW |
| Model chấm C01–C06, G5–G7 | Có khóa Claude và/hoặc OpenAI | Chạy điểm mẫu (`tests/fixtures/mock_judge.json`), giao diện hiện nhãn **DỮ LIỆU MẪU**, không bao giờ READY |

Chỉ một khóa: chạy một model thật, chỉ số đồng thuận 0,5, không thể READY. Hai model lệch hơn 1 điểm ở một nhóm: REVIEW.

**Lưu ý dữ liệu:** khi bật model thật, khung hình và ảnh master được gửi tới Anthropic/OpenAI. Chỉ dùng tài sản được phép gửi ra ngoài.

## Cấu trúc

```
backend/app/
  api/          videos.py · evaluations.py (gồm /frames) · feedback.py · repairs.py (phương án A)
  services/     video_processor → frame_extractor → gate_evaluator → motion_evaluator
                → quality_evaluator (judges/claude_judge.py, judges/openai_judge.py)
                → decision_engine → feedback_engine ; pipeline.py nối các bước, storage.py lưu tệp
                repair/: diagnosis.py (lỗi → cách sửa) · fixes.py (ffmpeg) · prompts.py (prompt tạo lại) · loop.py (vòng lặp)
  schemas/      Pydantic: Brief, EvaluateRequest, JudgeOutput
  prompts/      judge_v1.md
  config/       thresholds.yaml · banned_terms.txt · settings.py
backend/storage/<video_id>/   video, brief.json, frames/f_<ms>.jpg, result.json, judges_raw.json, feedback.json, lineage.json (bản sửa)
backend/storage/repairs/<repair_id>/   job.json (nhật ký phiên sửa), regen_prompt_<n>.txt
backend/tests/                pytest (bảng ca decision_engine, service, API, năm tình huống tầng model)
frontend/src/                 một trang React: tải lên, quyết định, cổng, điểm, lỗi + khung bằng chứng
```

## Các điểm demo tự quyết định (đặc tả v1.1 chưa quy định)

Đặc tả v1.1 (`docs/spec/`) không quy định chi tiết các điểm dưới đây. Chủ dự án đã duyệt cách làm này (23/12/2026); mỗi điểm nằm ở một chỗ dễ sửa:

1. **Sáu nhóm C01–C06 theo v1.1 mục 3.1**: C01 nhận diện thương hiệu, C02 độ chính xác sản phẩm, C03 chất lượng hình ảnh, C04 nội dung và thông điệp, C05 nhất quán thời gian và chuyển động, C06 hiệu quả truyền thông (chỉ tư vấn: không vào điều kiện quyết định nào). Điều kiện READY dùng `ready_score`, tính từ C01–C05 với trọng số chuẩn hóa lại; C06 thấp hay thiếu đều không chặn READY. `rank_score` (gồm C06, 10%) chỉ để xếp hạng và hiển thị.
2. **Phản hồi theo v1.1 mục 7.3** (`services/feedback_engine.py`): `decision` dạng `NOT_READY`, `eval_version`, `agent_version` (lấy từ trường `agent_version` của brief nếu có), mỗi lỗi có `root_cause_hypothesis` (“chưa chẩn đoán”), `trace_ref` (null), `suggested_action`, `verification`. Mức độ lỗi: `critical` / `major` / `minor`. Đây là **cơ chế phản hồi và gợi ý hành động** theo loại lỗi (bảng `SUGGESTED_ACTIONS`), chưa phải chẩn đoán nguyên nhân: demo chưa đọc nhật ký (trace) của agent. Chẩn đoán dựa trên trace (đặc tả mục 7.2) là bước phát triển tiếp theo.
3. **G5–G7 là cổng bắt buộc khi tầng model chạy thật** (`required_gates.when_judges_real`), để video có logo/sản phẩm sai mà hai model đồng ý không thể ra READY. Bỏ khỏi YAML nếu không muốn bắt buộc.
4. **Điểm mẫu không tham gia quy tắc quyết định**: ở chế độ mẫu, chỉ C05 từ đo chuyển động (thật) được dùng; điểm mẫu chỉ để hiển thị và được đánh dấu “MẪU”.
5. **Đo chuyển động**: “chuyển cảnh” mà nội dung trở lại như cũ ngay sau đó (chớp sáng) không được loại trừ, vì PySceneDetect hay nhận nhầm chớp sáng là chuyển cảnh. Một sự kiện “nhẹ” là lệch dưới 2 lần ngưỡng; một sự kiện nặng cho 3 điểm.
6. **G2 khi brief thiếu `min_resolution`**: phần đó `not_measured`, cổng vẫn `pass` nếu tỉ lệ và độ dài đạt (ghi chú trong kết quả). Brief thiếu sai số độ dài thì dùng `default_duration_tolerance_seconds`.
7. **Model chấm**: Claude mặc định `claude-opus-5-5`, effort `medium`, có bật fallback phía máy chủ khi bị từ chối vì chính sách an toàn; đổi bằng `ANTHROPIC_MODEL`. OpenAI phải tự đặt `OPENAI_MODEL`. Các lần chạy bộ ZYVO dùng `claude-sonnet-5-5` và `gpt-5.4-mini` để giảm chi phí.
8. **`judge_agreement` thay cho “độ tin cậy”**: `1 − (độ lệch điểm trung bình C01–C05 giữa hai model)/4`. Đây là chỉ số đồng thuận heuristic để chặn trường hợp hai model bất đồng, **chưa phải độ tin cậy đã hiệu chỉnh**: hai model đồng ý với nhau không có nghĩa là đúng với người duyệt. Ngưỡng 0,7 (`judge_agreement_min_ready`) chưa được kiểm chứng. Đặc tả yêu cầu độ tin cậy hiệu chỉnh trên nhãn người (Brier score, biểu đồ độ tin cậy), chưa làm trong demo.
9. **OCR phủ hết thời lượng**: khung OCR lấy mỗi `ocr_interval_seconds` (0,5 giây), tối đa `ocr_frames_max` (24). Video dài hơn thì giãn khoảng cách để vẫn đọc tới khung cuối, không cắt đuôi. Nếu khoảng thực tế vượt `ocr_max_interval_seconds` (1 giây, tức video dài hơn khoảng 23 giây), G3/G4 không được `pass` mà thành `uncertain` → REVIEW, vì chữ hiện ngắn có thể lọt. Khoảng thực tế ghi trong `measured.ocr_interval_s`.

**G3 so khớp từng ký tự (v1.1 mục 3.2)**, có chống nhiễu OCR:
- Chữ OCR chuẩn hóa NFC rồi phải trùng hẳn một mục duyệt, hoặc một dãy từ trọn của mục đó. Sai một chữ cái, một dấu thanh hay chữ hoa/thường (`ocr_case_sensitive`) là lỗi.
- Không tính dấu cách và dấu chấm thừa ở hai đầu dòng (`ocr_ignore_spaces`), vì OCR hay đọc sai các ký tự này.
- Một lỗi chỉ là `fail` khi đọc chắc (`ocr_low_confidence`) ở ít nhất `ocr_confirm_frames` khung, và cùng dòng đó không được đọc đúng ở nhiều khung hơn. Ngược lại là `uncertain` (REVIEW). Các lần đọc ra mảnh khác nhau của cùng một dòng được gộp lại.

Cài Tesseract trên Windows: `winget install UB-Mannheim.TesseractOCR`, rồi chép `vie.traineddata` (từ github.com/tesseract-ocr/tessdata) vào `C:\Program Files\Tesseract-OCR\tessdata`. Backend tự tìm `tesseract.exe` ở chỗ cài mặc định; nơi khác thì đặt `TESSERACT_CMD` trong `.env`.

## Đặc tả

[Hệ thống đánh giá video quảng bá thương hiệu do AI tạo (v1.1)](<docs/spec/Hệ thống đánh giá video quảng bá thương hiệu do AI tạo (v1.1).md>): đặc tả mà demo này hiện thực.

[Pipeline tự phát hiện và tự sửa lỗi video (phương án A)](<docs/spec/Pipeline tự phát hiện và tự sửa lỗi video (phương án A).md>): vòng tự sửa xây trên bộ đánh giá v1.1.

## Kết quả kiểm thử trên video thật (bộ ZYVO, 23/12/2026)

Bộ `dataset/zyvo_test_pack/` gồm 11 video 9:16 dài 4 giây của thương hiệu giả định ZYVO, ảnh master là `dataset/references/zyvo_master.png`:
- 8 video lỗi kỹ thuật do FFmpeg tạo từ một video gốc (`defects/`, cách tạo trong `make_defect_videos.sh`): chữ sai, câu quảng cáo bị cấm, đóng băng, giật, sai tỉ lệ, sai độ dài.
- 3 video lỗi do công cụ AI (Dream) tạo ra (`dream/`): logo sai ("ZIVO" thay vì "ZYVO"), lon bị méo, mặt người hơi lệch.

| Lần chạy | Cấu hình | Khớp nhãn người |
|---|---|---|
| `zyvo_run1` | 1 model chấm (GPT-5.4-mini; Claude lỗi do hết credit), không ảnh master | 10/11 |
| `zyvo_run2` | 2 model (Claude Sonnet 5.5 + GPT-5.4-mini), không ảnh master | 10/11 |
| `zyvo_run3_with_reference` | 2 model, có ảnh master | **11/11** |

- Không có ảnh master thì G6 luôn `uncertain`, nên không video nào ra READY được, và video lon méo chỉ ra REVIEW.
- Ở run 3, Claude phát hiện chính video gốc cũng có họa tiết lon khác ảnh master (hai dải cam thay vì một). GPT-mini không thấy, hệ thống ghi nhận bất đồng và giữ REVIEW.

Chạy lại: `cd backend && python scripts/run_zyvo_pack.py` (thêm `--mock` để không gọi API, `--no-reference` để bỏ ảnh master). Kết quả lưu vào `ai_video_benchmark/results/`.

`ai_video_benchmark/` gồm kết quả các lần chạy bộ ZYVO (`results/`) và bộ prompt tạo video thử (`prompts/`).

## Phương án A: tự phát hiện và tự sửa lỗi

Đặc tả: [Pipeline tự phát hiện và tự sửa lỗi video (phương án A)](<docs/spec/Pipeline tự phát hiện và tự sửa lỗi video (phương án A).md>).

```
đánh giá (v1.1) → chẩn đoán → sửa (ffmpeg) hoặc viết prompt tạo lại → chấm lại → kiểm tra hồi quy → lặp / dừng
```

- **Sửa cố định bằng ffmpeg:** tỉ lệ (`crop`, `pad_blur`), độ phân giải, thời lượng (`trim`, làm chậm có nội suy), chữ sai và từ cấm (xóa vùng chữ, viết lại đúng bản duyệt tại đúng chỗ), đứng hình, giật, nhấp nháy.
- **Tạo lại:** logo sai, sản phẩm méo, tạo tác hình ảnh. Hệ thống viết prompt sửa (ràng buộc cộng dồn, đính kèm ảnh master khi cần); người tạo trên Dream rồi tải video lên để chấm tiếp.
- **An toàn:** bản sửa bị bỏ nếu làm một cổng đang đạt thành trượt, kéo điểm xuống dưới sàn hoặc vào vùng NOT READY, hoặc làm quyết định tụt hạng. Có giới hạn 3 vòng và 2 lần tạo lại. Lỗi mơ hồ chuyển người. Không có model thật thì không bao giờ gọi là READY. Tệp gốc không bị ghi đè.

**Kết quả với model thật (24/12/2026, 11 ca ZYVO, khoảng 0,45 USD):** sửa được 5/7 lỗi cài vào (bản tốt nhất lên từ NOT READY thành REVIEW). 3/8 bản sửa bị bỏ vì hồi quy cứng: 2 bản có lỗi thật do bước sửa gây ra (nội suy làm méo chữ trên nhãn; hòa dần tạo "bóng ma" sản phẩm), 1 bản bị bỏ nhầm do dao động của model chấm (d02). 0 ca đối chứng bị sửa nhầm. Sau sửa cố định chưa ca nào lên READY, vì video gốc Dream vẽ lon lệch thiết kế so với ảnh master (chỉ tạo lại mới sửa được) và vì hai model chấm lệch nhau. Chi tiết và các giới hạn (kiểm tra hồi quy còn nhạy với dao động của model chấm): đặc tả mục 6.3. Kết quả: `ai_video_benchmark/results/repair_20261224_114142/`.

**Vòng tạo lại trên Dream (2 ca lỗi ngữ nghĩa thật, mỗi ca 1 lần tạo lại với prompt hệ thống viết và ảnh master):**
- ca logo sai ("ZIVO" thay vì "ZYVO"): từ NOT READY lên **READY** (84,4 điểm, G1–G7 đạt, hai model đồng thuận);
- ca lon méo: từ NOT READY (G6 trượt, C02 = 2) lên REVIEW (G6 đạt, C02 = 4,5), dừng chờ người duyệt vì hai model lệch nhau ở C04; người duyệt đã xem và chấp nhận.

Chi tiết: đặc tả mục 6.4. Hai ví dụ trọn vòng (ca logo và ca đứng hình), luật sửa và số liệu kiểm chứng: [tài liệu này](<docs/Phương án A - luật sửa, ví dụ trọn vòng và kiểm chứng.md>).

**6. Một phiên sửa thật (ca đứng hình):** bản gốc NOT READY. Lần sửa đầu (hòa dần qua đoạn đứng) bị bỏ vì G6 từ đạt thành trượt.

![Vòng tự sửa: các vòng, bản bị bỏ](docs/screenshots/07_tu_sua_cac_vong_va_ban_bi_bo.jpg)

**7. Cách dự phòng (cắt đoạn đứng + làm chậm) được giữ, lên REVIEW.** Phần lệch nhãn của Dream còn lại nên hệ thống viết prompt tạo lại, bám ảnh master.

![Bản dự phòng và prompt tạo lại](docs/screenshots/08_tu_sua_ban_du_phong_va_prompt_tao_lai.jpg)

Chạy:
- Giao diện: đánh giá một video, rồi bấm **Chạy vòng tự sửa** ngay dưới kết quả. Mở lại một phiên bằng `repair_id` ở ô tra cứu.
- API: `POST /api/repairs {"video_id": "...", "mock": false}`; `POST /api/repairs/{id}/regenerated` để tải video tạo lại.
- Bộ thử: `cd backend && python scripts/run_repair_pack.py` (thêm `--mock` để không gọi API, `--only=d01_chu_sai_chinh_ta,...` để chạy một phần).

## Giới hạn đã biết

- Nhãn người mới có cho 11 video ZYVO (một người chấm); chưa đo Precision/Escape Rate trên tập lớn; ngưỡng chưa hiệu chỉnh (cần ít nhất 10 video thật cho `flicker_k`, `jump_k`).
- Bộ ZYVO nhỏ và lỗi phần lớn được tạo có chủ đích (8/11 cắt từ cùng một video gốc), nên dễ bắt hơn lỗi tự nhiên.
- Mỗi video chấm một lần; kết quả model có nhiễu, chưa đo độ lặp lại.
- Model nhìn tối đa 8 khung nên có thể bỏ sót lỗi ngắn giữa hai khung.
- `judge_agreement` chỉ đo hai model có đồng ý với nhau không, chưa hiệu chỉnh với quyết định của người.
- Phản hồi chưa chẩn đoán nguyên nhân (chưa đọc trace của agent), mới gợi ý hành động theo loại lỗi.
- OCR tiếng Việt kém với chữ nghệ thuật, chữ nhỏ, nền phức tạp. OCR đọc nhầm nhất quán qua nhiều khung thì vẫn có thể chặn oan (ngưỡng OCR chưa hiệu chỉnh trên chữ thật).
- Đánh giá chạy đồng bộ, hợp với video vài giây đến vài chục giây.
- Chi phí gọi model đo được: khoảng 0,02 USD mỗi lần chấm (8 ảnh × 2 model, Claude Sonnet 5.5 + GPT-5.4-mini); vòng tự sửa tốn thêm một lần chấm cho mỗi bản sửa.
- Vòng tự sửa: luật chẩn đoán viết tay, chưa học từ dữ liệu; kiểm tra hồi quy còn nhạy với dao động của model chấm; model chấm lỗi mạng thì chấm lại 1 lần, vẫn lỗi thì dừng và ghi "lỗi chấm"; video tạo lại chưa được tự chèn lại chữ được duyệt; vòng tạo lại đã chạy trọn, riêng bước bấm tạo trên Dream do người làm (chưa có API).
