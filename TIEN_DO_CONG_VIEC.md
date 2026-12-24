# Tiến độ công việc

File này chia theo ngày, để người chấm biết rõ phần nào làm ngày nào:

- **[Phần 1: Ngày 23/12/2026](#phần-1-ngày-23122026-hệ-thống-đánh-giá-video-bản-đã-nộp)**: hệ thống **đánh giá** video. Đây là bản đã nộp, ghi lại đúng như lúc đó, chưa có gì của ngày 24/12.
- **[Phần 2: Ngày 24/12/2026](#phần-2-ngày-24122026-phương-án-a-tự-phát-hiện-và-tự-sửa-lỗi)**: thêm phương án A, **tự phát hiện và tự sửa** lỗi video, xây trên hệ thống của ngày 23/12.

| | Ngày 23/12 | Ngày 24/12 |
| --- | --- | --- |
| Câu hỏi trả lời | "Video có đạt không, lỗi ở đâu?" | "Sửa thế nào, và sửa xong có thật sự tốt hơn không?" |
| Đặc tả | [Đặc tả v1.1](<docs/spec/Hệ thống đánh giá video quảng bá thương hiệu do AI tạo (v1.1).md>) | [Đặc tả phương án A](<docs/spec/Pipeline tự phát hiện và tự sửa lỗi video (phương án A).md>) |
| Commit | `5899bfa` → `f701fca` | `21f66c0`, `fdede45`, `722641a`, cùng file này |
| Kết quả chính | Bộ ZYVO 11 ca: quyết định khớp nhãn người 11/11 | Sửa được 5/7 lỗi cài vào; ca logo sai lên READY sau 1 lần tạo lại |
| Số hàm test | 45 | 73 |

Muốn xem đúng mã nguồn lúc hết ngày 23/12: `git checkout f701fca`.

---

## Phần 1. Ngày 23/12/2026: hệ thống đánh giá video (bản đã nộp)

### 1.1. Đề bài và hướng làm

Đề bài: thiết kế và kiểm chứng một hệ thống đánh giá video quảng bá thương hiệu do AI tạo, sao cho:
- dự đoán được video nào đủ điều kiện công bố;
- giúp cải thiện agent tạo video.

Ngày 23/12 làm hai việc. Thứ nhất là viết đặc tả v1.1. Thứ hai là xây bản demo chạy từ đầu đến cuối: tải video và brief lên, hệ thống trả **READY**, **REVIEW** hoặc **NOT READY**, kèm bằng chứng và phản hồi có cấu trúc. Báo cáo PDF nộp riêng.

### 1.2. Hệ thống đánh giá

| Thành phần | Làm gì |
| --- | --- |
| G1, G2 (ffprobe, OpenCV) | Tệp phát được không; tỉ lệ, thời lượng, độ phân giải |
| G3, G4 (OCR Tesseract) | Chữ trên hình so với chữ được duyệt, so khớp từng ký tự; câu quảng cáo bị cấm |
| Đo chuyển động | Nhấp nháy, nhảy hình, đứng hình; mỗi sự kiện có mốc thời gian |
| Hai model chấm (Claude + OpenAI) | G5 logo, G6 sản phẩm so với ảnh master, G7 màu; chấm C01–C06 (1–5 điểm) |
| Bộ quyết định | READY chỉ khi mọi cổng bắt buộc đạt, từng điểm C01–C05 đạt sàn, `ready_score` ≥ 70 và hai model đồng thuận. C06 chỉ để tư vấn. Không chắc thì ra REVIEW |
| Phản hồi | Mỗi lỗi kèm khung hình, mốc thời gian, mức độ và gợi ý hành động cho agent (theo đặc tả v1.1 mục 7.3) |
| Giao diện | Một trang React: tải lên, quyết định, cổng, điểm, lỗi kèm khung bằng chứng |

### 1.3. Kiểm chứng trên bộ ZYVO

Bộ thử gồm 11 video 9:16 dài 4 giây của thương hiệu giả định ZYVO, kèm ảnh master:
- 8 video lỗi kỹ thuật do ffmpeg tạo từ một video gốc;
- 3 video lỗi do Dream tạo: logo sai ("ZIVO" thay vì "ZYVO"), lon méo, mặt người hơi lệch.

| Lần chạy | Cấu hình | Khớp nhãn người |
| --- | --- | --- |
| run 1 | 1 model chấm, không ảnh master | 10/11 |
| run 2 | 2 model, không ảnh master | 10/11 |
| run 3 | 2 model, có ảnh master | **11/11** |

Ảnh giao diện từ `01` đến `06` trong `docs/screenshots/` chụp ngày 23/12.

### 1.4. Giới hạn đã ghi nhận ngày 23/12

- Phản hồi mới **gợi ý hành động theo loại lỗi**, chưa chẩn đoán cách sửa, và chưa kiểm xem sửa xong có tốt hơn không. Trường `root_cause_hypothesis` ghi "chưa chẩn đoán".
- Chưa đo chi phí gọi model.
- Nhãn người mới có cho 11 video; ngưỡng chưa hiệu chỉnh; mỗi video chỉ chấm một lần.

Giới hạn thứ nhất chính là điểm xuất phát của phần việc ngày 24/12.

---

## Phần 2. Ngày 24/12/2026: phương án A, tự phát hiện và tự sửa lỗi

Đề ngày 24/12 cho chọn một trong hai phương án: A (pipeline tự sửa) hoặc B (benchmark model theo trường hợp sử dụng). **Đã chọn A**, vì A dùng lại trực tiếp hệ thống đánh giá của ngày 23/12 làm thước đo cho bước sửa.

Đặc tả đầy đủ: [Pipeline tự phát hiện và tự sửa lỗi video (phương án A)](<docs/spec/Pipeline tự phát hiện và tự sửa lỗi video (phương án A).md>).

### 2.1. Hệ thống làm thêm được gì

Vòng lặp 5 bước, chạy trên hệ thống của ngày 23/12:

1. **Đánh giá:** dùng nguyên bộ chấm của ngày 23/12.
2. **Chẩn đoán:** xếp mỗi lỗi vào một trong ba loại: sửa bằng ffmpeg, tạo lại, hoặc chuyển người duyệt.
3. **Sửa:**
   - Lỗi đo được trên tệp (chữ sai, từ cấm, đứng hình, giật, nhấp nháy, sai tỉ lệ, sai thời lượng) được sửa bằng ffmpeg.
   - Lỗi ngữ nghĩa (logo sai, sản phẩm méo) thì hệ thống viết prompt sửa để tạo lại video.
4. **Chấm lại:** bản sửa được chấm bằng chính bộ đánh giá.
5. **Kiểm tra hồi quy:** bản sửa làm hỏng thứ đang đạt thì bị bỏ.

Vòng lặp dừng khi video đạt READY, khi hết số vòng (tối đa 3) hoặc hết lượt tạo lại (tối đa 2), hoặc khi chuyển người duyệt. Kết thúc luôn trả về bản tốt nhất. Tệp gốc không bao giờ bị ghi đè.

### 2.2. Việc đã làm, theo thứ tự

1. Xây pipeline tự sửa, API và giao diện xem từng vòng sửa.
2. **Rà soát trước khi tốn tiền chạy thật,** tìm ra và sửa 6 lỗi, trong đó có:
   - bản sửa tệ hơn vẫn được giữ;
   - "bản tốt nhất" trỏ nhầm về bản gốc;
   - prompt hứa chèn chữ hậu kỳ, trong khi hệ thống chưa làm việc đó.
3. **Chạy thật lần 1:** mọi ca bị chuyển thẳng sang "tạo lại", vì luật "có lỗi phải tạo lại thì tạo lại trước". Kết quả giữ làm bằng chứng. Sau đó đổi luật: lỗi ngữ nghĩa **nặng** thì tạo lại trước, lỗi **nhẹ** thì sửa bằng ffmpeg trước.
4. **Chạy thật lần 2** (kết quả chính thức): 11 ca, hai model chấm thật, khoảng 0,45 USD.
5. **Tạo lại trên Dream** 2 ca lỗi ngữ nghĩa bằng đúng prompt hệ thống viết, kèm ảnh master, rồi tải video mới lên để chấm tiếp.
6. **Sửa lỗi phát hiện trong lúc chạy:** model chấm bị lỗi mạng nhưng bản sửa bị ghi lý do là "không cải thiện". Nay hệ thống chấm lại 1 lần; nếu vẫn lỗi thì ghi đúng là "lỗi chấm".
7. **Người duyệt xem video tạo lại** của ca lon méo và chấp nhận.

### 2.3. Kết quả sửa bằng ffmpeg (11 ca ZYVO, hai model chấm thật)

| Ca | Lỗi cài vào | Đã sửa? | Trước → sau |
| --- | --- | --- | --- |
| d00 | không có (đối chứng) | – | không bị đụng vào |
| d01 | chữ sai chính tả | có | NOT READY → REVIEW |
| d02 | cụm từ cấm | không: bản sửa bị bỏ nhầm do điểm model dao động | NOT READY |
| d03a | đứng hình 2 giây | có: cách thứ nhất bị bỏ (tạo "bóng ma" sản phẩm), cách dự phòng được giữ | NOT READY → REVIEW |
| d03b | giật | không: bản nội suy bị bỏ, đúng, vì làm méo chữ trên nhãn | NOT READY |
| d04a | sai tỉ lệ | có | NOT READY → REVIEW |
| d04b | quá ngắn | có | NOT READY → REVIEW |
| d04c | quá dài | có | NOT READY → REVIEW |

**Tổng hợp:**
- Sửa được 5/7 lỗi cài vào.
- 3/8 bản sửa bị bỏ vì hồi quy cứng: 2 bản có lỗi thật do bước sửa gây ra (d03a, d03b), 1 bản bỏ nhầm do dao động của model chấm (d02).
- Không có ca đối chứng nào bị sửa nhầm.

Sau bước này **chưa ca nào lên READY**. Lý do là video gốc của Dream vẽ lon lệch thiết kế so với ảnh master; lỗi đó chỉ tạo lại mới sửa được.

### 2.4. Kết quả tạo lại trên Dream (2 ca, mỗi ca 1 lần, mỗi lần 3.024 credit)

| Ca | Trước | Sau khi tạo lại |
| --- | --- | --- |
| Logo sai ("ZIVO" thay vì "ZYVO") | NOT READY | **READY**, 84,4 điểm, G1–G7 đạt, hai model đồng thuận |
| Lon méo | NOT READY (G6 trượt, C02 = 2) | REVIEW (G6 đạt, C02 = 4,5). Hai model lệch nhau ở C04 nên chuyển người duyệt; **người duyệt chấp nhận** |

### 2.5. Ba phát hiện

1. **Kiểm tra hồi quy bắt được lỗi do chính bước sửa gây ra,** những lỗi mà số đo trên tệp không thấy: nội suy làm méo chữ (d03b), hòa dần tạo "bóng ma" (d03a).
   - Chế độ chỉ dùng số đo báo sửa được 6/7, nhưng bỏ sót các lỗi này.
   - Vì vậy bước nghiệm thu phải có model nhìn hình.
2. **Kiểm tra hồi quy còn nhạy với dao động của model chấm** (ca d02). Phần này chưa sửa.
3. **Model chấm có thể khắt khe hơn người xem** (ca lon méo). Cần một tập video có người duyệt để hiệu chỉnh.

### 2.6. Thay đổi trong mã nguồn so với ngày 23/12

**Thêm mới:**

| Tệp | Nội dung |
| --- | --- |
| `backend/app/services/repair/diagnosis.py` | Bảng luật: từ lỗi đến cách sửa (ffmpeg / tạo lại / người duyệt) |
| `backend/app/services/repair/fixes.py` | Các cách sửa bằng ffmpeg: thay chữ, khử nhấp nháy, nội suy, hòa dần hoặc cắt đoạn đứng, cắt khung, nền mờ, phóng to, cắt bớt, làm chậm |
| `backend/app/services/repair/prompts.py` | Luật viết prompt tạo lại, ràng buộc cộng dồn qua các lần |
| `backend/app/services/repair/loop.py` | Vòng lặp, kiểm tra hồi quy, giữ bản tốt nhất, điều kiện dừng, xử lý model chấm lỗi |
| `backend/app/api/repairs.py` | API `POST /api/repairs`, `GET /api/repairs/{id}`, `POST /api/repairs/{id}/regenerated` |
| `frontend/src/components/RepairView.jsx` | Giao diện xem từng vòng sửa: video trước và sau, lý do giữ hoặc bỏ, prompt tạo lại |
| `backend/scripts/run_repair_pack.py` | Chạy pipeline trên 11 ca ZYVO (`--mock` để chạy không gọi model) |
| `backend/tests/test_repair.py` | 28 hàm test mới |
| `docs/spec/Pipeline tự phát hiện và tự sửa lỗi video (phương án A).md` | Đặc tả phương án A |
| `docs/screenshots/07_*.jpg`, `08_*.jpg` | Ảnh giao diện tự sửa |
| `ai_video_benchmark/results/repair_20261224_*/` | Kết quả hai lần chạy thật và vòng tạo lại |

**Sửa trong bộ đánh giá của ngày 23/12** (áp như nhau cho mọi video):
- `gate_evaluator.py`: lỗi G3/G4 nay có vị trí chữ (hộp bao) và khoảng thời gian, để bước sửa biết chữ nằm ở đâu. Thêm hai bộ lọc nhiễu OCR:
  - bỏ dòng có độ chắc dưới 30;
  - không đếm `_` là chữ cái.
- `thresholds.yaml`:
  - version đổi từ `2026-12-23` thành `2026-12-24`;
  - thêm `ocr_noise_conf: 30`;
  - thêm mục `repair` (3 vòng, 2 lần tạo lại, làm chậm tối đa 2 lần, ngưỡng lệch tỉ lệ 25%).
- `main.py`: gắn API tự sửa; trang health báo thêm có ffmpeg và font chữ hay không.
- Giao diện: hiện phần tự sửa dưới kết quả khi video chưa READY; ô tra cứu nhận cả mã phiên sửa `r_...`.

Chạy lại trên 11 video gốc sau các thay đổi này, quyết định vẫn khớp nhãn 11/11. Đặc tả v1.1 của ngày 23/12 không đổi.

### 2.7. Giới hạn của ngày 23/12 nay đã xử lý được những gì

| Giới hạn ngày 23/12 | Ngày 24/12 |
| --- | --- |
| Phản hồi chỉ gợi ý, chưa sửa, chưa kiểm sửa xong có tốt hơn không | Đã có chẩn đoán cách sửa, sửa thật, chấm lại và kiểm tra hồi quy. Vẫn chưa đọc nhật ký (trace) của agent |
| Chưa đo chi phí gọi model | Đã đo: khoảng 0,02 USD mỗi lần chấm (8 ảnh × 2 model) |
| Mỗi video chấm một lần, chưa đo độ lặp lại | Chưa xử lý. Ca d02 cho thấy đây là vấn đề thật |

### 2.8. Cách kiểm tra lại

```bash
cd backend && pytest                                   # 106 qua, 1 bỏ qua
python scripts/run_repair_pack.py --mock               # chạy 11 ca, không gọi model, không tốn tiền
python scripts/run_repair_pack.py                      # chạy thật (cần khóa API trong backend/.env, khoảng 0,45 USD)
```

**Xem kết quả có sẵn, không cần chạy:**
- Kết quả chính thức: `ai_video_benchmark/results/repair_20261224_114142/summary.md`.
- Vòng tạo lại và kết luận người duyệt: `regen_round.md`, cùng thư mục.
- Nhật ký đầy đủ từng ca: các tệp `.json`, cùng thư mục.
- Lần chạy đầu với luật cũ: `ai_video_benchmark/results/repair_20261224_110740/`.

### 2.9. Chưa làm, ghi rõ để không hứa quá

- **Kiểm tra hồi quy chưa chịu được dao động của model chấm.** Hướng xử lý: chấm lặp lấy trung vị, hoặc chỉ tính khi cả hai model cùng thấy điểm tụt.
- **Tạo lại có người trong vòng lặp:** vòng tạo lại đã chạy trọn (tự viết prompt, tự chấm lại); riêng bước bấm tạo trên Dream do người làm vì Dream chưa có API. Code đã có chỗ cắm hàm tạo video.
- **Chưa tự chèn lại chữ được duyệt** vào video tạo lại.
- **Kết quả mới đủ chứng minh cơ chế, chưa phải số thống kê.** Bộ thử có 11 ca; vòng tạo lại mới thử 2 ca, mỗi ca 1 lần.
- **Chưa có trạng thái theo từng lỗi** (FIXED / PARTIALLY_FIXED / UNRESOLVED / NEEDS_HUMAN_REVIEW), và hai trường `root_cause_hypothesis`, `trace_ref` vẫn để trống.
- **Chưa có tập kiểm tra độc lập:** cần ca chỉ mang nhãn READY, có người duyệt, có phần giữ riêng.
- **Chưa đo được tỉ lệ báo READY nhầm**, vì bộ thử hiện không có ca nào chỉ mang nhãn READY.

### 2.10. Sửa tài liệu sau review (24/12, chỉ sửa tài liệu)

Sau vòng review, mình sửa tài liệu theo yêu cầu của người review. Không đổi mã nguồn, không chạy model, không tốn chi phí.

- **Thêm bảng hiện trạng từng năng lực** ở đầu README. Mỗi dòng kèm bằng chứng và nói rõ phần nào chưa làm.
- **Thêm tài liệu mới** [Phương án A: luật sửa, ví dụ trọn vòng và kiểm chứng](<docs/Phương án A - luật sửa, ví dụ trọn vòng và kiểm chứng.md>), gồm:
  - luật sửa gom về một chỗ, phân biệt bốn kết quả: lệnh sửa chạy xong, lỗi đích đã hết, video đạt đánh giá chung, bản sửa được giữ;
  - ví dụ A: ca logo sai ("ZIVO" thay vì "ZYVO"), tạo lại, có người trong vòng lặp ở bước bấm tạo trên Dream;
  - ví dụ B: ca đứng hình, sửa tự động, lần 1 bị bỏ, lần 2 được giữ;
  - kiểm chứng: nhãn do ai gán, bảng đối chiếu quyết định mong đợi và quyết định hệ thống từng lần chạy, chỉ số sửa kèm mẫu số, và các giới hạn.
- **Thêm hai ảnh** trước và sau: `docs/screenshots/09_*.jpg`, `10_*.jpg`.
- **Sửa hai chỗ sai trong tài liệu đã đẩy lên:**
  - Bản gốc ca logo trước đây ghi "G5 trượt". Đúng là **G6 trượt, G5 không chắc, C01 = 2,5**.
  - Trước đây ghi "bắt được 4 lỗi do chính bước sửa gây ra", kể cả "nới khung không cứu được lon bị kéo méo". Đúng là **3/8 bản sửa bị bỏ**, với 4 mục hồi quy cứng. Trong đó 2 bản có lỗi thật do bước sửa gây ra (d03a, d03b); bản d02 (2 mục) bị bỏ nhầm do dao động của model. Bản nới khung ở d04a được **giữ** ở lần chạy chính thức, không phải hồi quy.
  - Đã sửa ở README, tệp này, đặc tả phương án A (mục tóm tắt, 6.3, 6.4) và `regen_round.md`.

**Vòng review thứ hai** (vẫn chỉ sửa tài liệu, trừ một chuỗi nhãn hiển thị trong `run_repair_pack.py`):
- Đổi tên "ma trận nhầm lẫn" thành **bảng đối chiếu quyết định**, vì nhãn mong đợi có thể là một khoảng. Đồng thời ghi rõ cách tính khớp.
- **Giải thích G3 trong ví dụ logo sai (ví dụ A).**
  - G3 chỉ bắt buộc khi brief có chữ được duyệt. Ở ca này G3 không áp dụng, nên không chặn READY.
  - Nếu một cổng bắt buộc mà không đo được, quyết định tối đa là REVIEW.
- **Nêu rõ rủi ro** kiểm tra hồi quy phụ thuộc vào model chấm: có thể bỏ nhầm bản tốt hoặc giữ nhầm bản kém. Các hướng xử lý phải thử nghiệm trước khi dùng thật.
- Ghi rõ tên thương hiệu đúng là **ZYVO**. Ca lỗi logo được gọi là ca logo sai ("ZIVO" thay vì "ZYVO"), vì video Dream vẽ sai logo thành "ZIVO ENERGY". Nhãn mô tả ca này trong `backend/scripts/run_repair_pack.py` đổi từ `logo sai 'ZIVO' (G5)` thành `logo sai 'ZIVO' thay vì 'ZYVO' (G5/G6)`. Đây chỉ là chữ hiển thị trong bảng kết quả, không đổi logic. Các tệp `summary.md` và `metrics.json` đã chạy trước đó được giữ nguyên làm bản ghi, nên vẫn còn nhãn cũ "(G5)". Nhãn này chưa chính xác: ở lần chạy thật, G6 trượt, còn G5 chỉ "không chắc".
- Giữ trong danh sách việc sau: trạng thái theo từng lỗi, và kiểm chứng độc lập (có ca chỉ mang nhãn READY, đo tỉ lệ báo READY nhầm).
