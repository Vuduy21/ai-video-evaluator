# Pipeline tự phát hiện và tự sửa lỗi video quảng bá do AI tạo (phương án A)

Dec 24, 2026 · @duy · xây trên hệ thống đánh giá v1.1 ([đặc tả v1.1](Hệ%20thống%20đánh%20giá%20video%20quảng%20bá%20thương%20hiệu%20do%20AI%20tạo%20(v1.1).md))

## Tóm tắt

Pipeline nhận một video do AI tạo, tự tìm lỗi bằng hệ thống đánh giá v1.1, tự sửa những lỗi sửa được, chấm lại, và dừng khi video đạt READY hoặc khi phải giao cho người. Ba ý chính:

1. **Sửa đúng loại lỗi bằng đúng công cụ.** Lỗi đo được trên tệp (tỉ lệ, thời lượng, chữ sai, từ cấm, đứng hình, giật) được sửa thẳng bằng ffmpeg: rẻ, lặp lại được, kiểm lại được bằng số đo. Lỗi ngữ nghĩa (logo sai, sản phẩm méo, mặt hoặc tay biến dạng) chỉ sửa được bằng cách tạo lại. Hệ thống viết prompt sửa cho các lỗi này, không tự sửa bừa.
2. **Không làm hỏng thứ đang đạt.** Mọi bản sửa được chấm lại bằng chính bộ đánh giá. Bản nào làm một cổng đang đạt thành trượt, hoặc kéo một điểm đang đạt sàn xuống dưới sàn, đều bị bỏ.
3. **Biết khi nào dừng.** Có giới hạn số vòng và số lần tạo lại. Lỗi mơ hồ (OCR không chắc, hai model chấm lệch nhau) được chuyển cho người, không tự đoán. Khi chưa có model chấm thật, hệ thống không bao giờ gọi kết quả là READY.

| Điểm | Nội dung |
| --- | --- |
| Phát hiện | Dùng nguyên hệ thống đánh giá v1.1 (G1–G7, C01–C06), không viết bộ chấm thứ hai |
| Chẩn đoán | Bảng luật: lỗi sang loại sửa (cố định / tạo lại / người duyệt), kèm tham số (vùng chữ, mốc thời gian) |
| Sửa cố định | 9 cách sửa bằng ffmpeg, có thứ tự thử và cách dự phòng |
| Tạo lại | Prompt viết theo luật, ràng buộc cộng dồn qua các lần; tạo trên Dream hoặc qua API |
| An toàn | Kiểm tra hồi quy, giới hạn vòng, giữ bản tốt nhất, không ghi đè tệp gốc |
| Truy vết | Mỗi vòng lưu lệnh ffmpeg, prompt, điểm trước và sau, lý do giữ hoặc bỏ |
| Kiểm chứng | Bộ lỗi cài sẵn (biết đáp án) và lỗi thật từ Dream; chỉ số chính là tỉ lệ lọt lỗi |
| Kết quả (model thật) | Sửa được 5/7 lỗi cài vào; 3/8 bản sửa bị bỏ vì hồi quy cứng (2 bản có lỗi thật do bước sửa gây ra, 1 bản bỏ nhầm do dao động của model chấm); 0 ca đối chứng bị sửa nhầm. Vòng tạo lại trên Dream: ca logo sai ("ZIVO" thay vì "ZYVO") lên **READY**, ca lon méo từ NOT READY lên REVIEW (mục 6.4) |

Luật sửa gom về một chỗ, hai ví dụ trọn vòng và số liệu kiểm chứng (viết sau review 24/12): [Phương án A: luật sửa, ví dụ trọn vòng và kiểm chứng](<../Phương án A - luật sửa, ví dụ trọn vòng và kiểm chứng.md>).

## 1. Bài toán và phạm vi

Đề bài: xây pipeline tự phát hiện và tự sửa lỗi trong video do chính nó tạo ra.

Hệ thống đánh giá v1.1 đã trả lời câu "video này có đạt không, lỗi ở đâu". Phương án A thêm câu tiếp theo: **"sửa thế nào, và sửa xong có thật sự tốt hơn không"**. Đây cũng là phần v1.1 cố ý để trống (trường `root_cause_hypothesis` = "chưa chẩn đoán").

**Trong phạm vi:**
- Lỗi kỹ thuật và lỗi chữ: G1–G4.
- Lỗi chuyển động đo được: C05.
- Lỗi ngữ nghĩa do model chấm phát hiện: G5–G7, C01–C04 dưới sàn. Với nhóm này, pipeline viết prompt tạo lại và chấm bản mới.

**Ngoài phạm vi (ghi rõ để không hứa quá):**
- Không sửa nội dung bên trong khung hình bằng AI (inpainting logo, chỉnh mặt).
- Không tự gọi API tạo video của Dream: chưa có API công khai, nên bước bấm tạo trên Dream hiện do người làm; phần còn lại của vòng tạo lại (viết prompt, chấm lại) chạy tự động.
- C06 (hiệu quả truyền thông) chỉ để tư vấn, không là mục tiêu sửa.

## 2. Kiến trúc

```
Brief + video v0
   │
   ▼
[1] ĐÁNH GIÁ: hệ thống v1.1, chạy y nguyên trên mỗi bản (mỗi bản là một video_id riêng)
   │ READY → dừng
   ▼
[2] CHẨN ĐOÁN: result.json → danh sách lỗi {loại, cách sửa, chặn hay không, tham số}
   ▼
[3] LẬP KẾ HOẠCH:
   │   có lỗi phải tạo lại → viết prompt, chờ video mới (không đánh bóng video sắp bị bỏ)
   │   chỉ có lỗi sửa cố định → chọn cách chưa thử cho từng lỗi, xếp theo thứ tự áp dụng
   │   chỉ còn lỗi mơ hồ → chuyển người
   ▼
[4] SỬA: chuỗi lệnh ffmpeg (bước sau đọc tệp ra của bước trước) → video_id mới
   ▼
[5] CHẤM LẠI + KIỂM THOÁI LUI → giữ (bản hiện hành mới) hoặc bỏ (đánh dấu cách đã thử)
   │
   └── lặp lại [2]. Dừng khi READY, hết vòng, hết lần tạo lại, hoặc hết cách sửa
```

Mã nguồn nằm ở `backend/app/services/repair/`:
- `diagnosis.py`: bảng luật chẩn đoán.
- `fixes.py`: các cách sửa bằng ffmpeg.
- `prompts.py`: luật viết prompt tạo lại.
- `loop.py`: vòng lặp, kiểm tra hồi quy, nhật ký.

API: `POST /api/repairs`, `GET /api/repairs/{id}`, `POST /api/repairs/{id}/regenerated`. Giao diện hiển thị từng vòng kèm video trước và sau.

**Vì sao mỗi bản sửa là một video_id mới:** bộ đánh giá chạy y nguyên, không có nhánh code riêng cho bản sửa. Tệp gốc không bao giờ bị ghi đè. Mỗi bản có `lineage.json` trỏ về bản cha, nên dựng lại được cả cây sửa.

## 3. Chẩn đoán: lỗi nào sửa bằng cách nào

| Lỗi phát hiện | Nguồn | Loại sửa | Cách sửa (theo thứ tự thử) |
| --- | --- | --- | --- |
| Tệp không phát được | G1 | Tạo lại | xuất lại hoặc tạo lại |
| Sai tỉ lệ | G2 (ffprobe) | Cố định | `crop` cắt giữa, rồi `pad_blur` giữ trọn hình và thêm nền mờ. Lệch tỉ lệ > 25% thì thử `pad_blur` trước, vì cắt sẽ mất quá nhiều nội dung |
| Độ phân giải thấp | G2 | Cố định | `scale` (lanczos) |
| Quá dài | G2 | Cố định | `trim_start`, rồi `trim_center` |
| Quá ngắn, cần làm chậm ≤ 2 lần | G2 | Cố định | `slow_interpolate`: làm chậm có nội suy chuyển động, không lặp khung |
| Quá ngắn, cần làm chậm > 2 lần | G2 | Tạo lại | làm chậm nhiều sẽ lộ |
| Chữ sai chính tả | G3 (OCR) | Cố định | `replace_text`: xóa vùng chữ (delogo + dải nền), viết lại đúng bản duyệt tại đúng vị trí và thời điểm |
| Cụm từ cấm, chữ ngoài bản duyệt | G4 / G3 | Cố định | `replace_text` chỉ xóa. Câu có từ cấm không được "sửa chính tả" thành câu khác |
| Đứng hình | C05 (đo chuyển động) | Cố định | `crossfade_frozen` (hòa dần qua đoạn đứng, giữ thời lượng), rồi `cut_frozen` (cắt đoạn đứng và kéo lại thời lượng) |
| Giật do thiếu khung (≥ 3 cú nhảy) | C05 | Cố định | `dedup_interpolate`: đo số khung thật mỗi giây, nội suy lên fps gốc. Từ chối nếu video không thật sự thiếu khung |
| Nhấp nháy độ sáng | C05 | Cố định | `deflicker` |
| Nhảy hình lớn giữa video | C05 | Tạo lại | |
| Logo hoặc tên thương hiệu sai | G5, C01 | Tạo lại | prompt ghi đúng từng chữ cái, nhãn quay về camera |
| Sản phẩm sai hình dạng | G6, C02 | Tạo lại | đính kèm ảnh master; sản phẩm cứng, ít tự chuyển động (máy quay di chuyển, sản phẩm đứng yên) |
| Màu thương hiệu sai | G7 | Tạo lại | giữ màu theo ảnh master |
| Tạo tác hình ảnh (tay, mặt, chữ rác) | C03 | Tạo lại | cảnh trung, ít cử động, tay năm ngón |
| OCR không chắc | G3/G4 uncertain | Người duyệt | |
| Model chấm không chắc | G5–G7 uncertain | Người duyệt | |
| Hai model chấm lệch nhau | bất đồng | Người duyệt (không chặn) | |

**Thứ tự áp dụng trong một vòng:** chữ → nhấp nháy → giật → đứng hình → khung hình → thời lượng. Tọa độ và mốc thời gian của chữ đo trên hình gốc, nên phải sửa chữ trước khi khung hình hay thời lượng thay đổi. Thời lượng sửa cuối cùng vì các bước trước có thể làm đổi độ dài.

**Lỗi nặng phải tạo lại thì tạo lại trước; lỗi nhẹ thì sửa cố định trước.** Nếu video có lỗi ngữ nghĩa nặng (cổng trượt, điểm vào vùng NOT READY), sửa cố định trước là phí công, vì video đó sẽ bị bỏ. Nếu lỗi ngữ nghĩa chỉ nhẹ (dẫn tới REVIEW), sửa cố định trước, vì lỗi nhẹ hay do model chấm dao động. Luật này được sửa sau lần chạy thật đầu tiên (mục 6.3, phát hiện 1). Prompt tạo lại mang luôn các ràng buộc định dạng (tỉ lệ, thời lượng). Khi brief có chữ được duyệt, prompt dặn model "không vẽ chữ", vì chèn chữ bằng ffmpeg chắc hơn để model tự viết. Việc tự chèn lại chữ vào video tạo lại chưa làm (mục 7).

**Bảng này là luật viết tay, chưa học từ dữ liệu.** Nhật ký mỗi vòng ghi lại cách sửa nào đã thử và kết quả, để sau này đo tỉ lệ thành công theo từng luật và thay luật kém (mục 7).

## 4. Kiểm tra hồi quy và quyết định giữ hay bỏ

So kết quả chấm của bản sửa với bản hiện hành:

- **Hồi quy cứng (bỏ bản sửa):**
  - một cổng đang `pass` thành `fail`;
  - một điểm C01–C05 đang đạt sàn tụt xuống dưới sàn;
  - một điểm rơi vào vùng NOT READY mà trước đó chưa ở đó;
  - quyết định tụt hạng (REVIEW → NOT READY).
- **Cảnh báo (ghi lại, không bỏ):** cổng `pass` thành `uncertain` hoặc `not_measured`. OCR và model có dao động, bỏ bản sửa vì dao động sẽ làm vòng lặp kẹt.
- **Giữ khi:** không có hồi quy cứng, và ít nhất một lỗi đích đã hết hoặc chất lượng tổng thể tăng. Chất lượng so theo thứ tự: quyết định (NOT READY < REVIEW < READY), rồi số lỗi chặn, rồi điểm C01–C05.
- **Bản tạo lại** được giữ khi tốt hơn bản hiện hành theo cùng thứ tự đó.
- Kết thúc luôn trả **bản tốt nhất** trong các bản đã giữ, không phải bản cuối.

Ví dụ thật trong bộ thử: video 1:1 bị kéo méo. `pad_blur` đưa video về đúng 9:16 nên G2 đạt, nhưng lon vẫn bẹt vì hình gốc đã méo. Model chấm thật thấy lon "lùn, mập" so với ảnh master, nên vòng lặp không báo "đã sửa" mà chuyển sang tạo lại. Sửa cố định không được phép che lỗi ngữ nghĩa.

## 5. Điều kiện dừng và chống "lách bộ chấm"

**Điều kiện dừng:**
- Tối đa 3 vòng sửa và 2 lần tạo lại (`thresholds.yaml`, mục `repair`).
- Mỗi lỗi chỉ thử mỗi cách sửa một lần. Thử hết cách mà lỗi vẫn còn thì chuyển sang tạo lại; hết lần tạo lại thì chuyển người.

**Năm trạng thái kết thúc:**
- `ready`: bộ đánh giá trả READY, với đủ hai model thật.
- `fixed_unverified`: hết lỗi đo được nhưng model chấm chưa chạy thật, nên chưa được gọi là READY.
- `awaiting_regeneration`: có prompt sửa, đang chờ video mới.
- `needs_human`: kèm lý do và bản tốt nhất.
- `error`: lỗi hệ thống.

**Chống lách bộ chấm.** Một pipeline tự chấm tự sửa có xu hướng tối ưu theo điểm của chính nó. Các biện pháp hiện có:

1. Cách sửa chọn theo **loại lỗi**, không thử ngẫu nhiên đến khi điểm tăng.
2. Các cổng cứng (G1–G4, chuyển động) đo bằng ffprobe, OCR và số liệu khung hình, không bằng model, nên không "thuyết phục" được.
3. Câu có từ cấm chỉ được xóa, không được viết lại.
4. Lỗi mơ hồ chuyển người.
5. Bộ đánh giá không có nhánh riêng cho bản sửa.

**Còn thiếu, cần làm trước khi dùng thật:**
- Judge nghiệm thu cuối nên khác judge dùng trong vòng lặp.
- Cần một tập kiểm tra có người duyệt, đóng băng, để đo tỉ lệ lọt lỗi (mục 6).

**Thay đổi ở bộ đánh giá trong lúc làm phương án A, áp như nhau cho mọi video:**
- Thêm hộp bao và khoảng thời gian vào lỗi G3/G4, để biết chữ nằm ở đâu.
- Bỏ qua dòng OCR có độ chắc dưới 30 (`ocr_noise_conf`).
- Không đếm `_` là chữ cái.

Phát hiện ra hai điểm sau vì delogo để lại vệt nhòe mà OCR đọc thành ký tự rác với độ chắc 0–8. Đây là nhiễu, không phải chữ. thresholds đổi version thành `2026-12-24`.

## 6. Kiểm chứng

### 6.1. Bộ thử

- **Lỗi cài sẵn, biết đáp án:** 7 video tạo bằng ffmpeg từ một video ZYVO đạt chuẩn: chữ sai chính tả, cụm từ cấm, đứng hình 2 giây, giật (~3 khung/giây), sai tỉ lệ (kéo méo 1:1), quá ngắn 2 giây, quá dài 8 giây. Kèm 1 video đối chứng không lỗi, để đo việc **sửa nhầm**.
- **Lỗi thật từ Dream:** 3 video: logo sai ("ZIVO" thay vì "ZYVO"), lon méo, mặt hơi lệch (nhẹ). Đây là lỗi ngữ nghĩa, chỉ tạo lại mới sửa được.

Chạy: `python scripts/run_repair_pack.py [--mock]`. Kết quả nằm ở `ai_video_benchmark/results/repair_*/`, gồm nhật ký đầy đủ từng ca, `summary.md` và `metrics.json`.

### 6.2. Chỉ số

| Chỉ số | Ý nghĩa | Vì sao quan trọng |
| --- | --- | --- |
| **Tỉ lệ lọt lỗi** | hệ thống báo READY nhưng người xem vẫn thấy lỗi | quan trọng nhất: pipeline tự sửa dễ "tự cho mình qua" |
| Tỉ lệ sửa thành công | lỗi cài vào đã hết ở bản tốt nhất; và NOT READY → READY | sửa có tác dụng không |
| Sửa nhầm | video đối chứng bị đụng vào | sửa khi không cần là rủi ro |
| Hồi quy bắt được | bản sửa bị bỏ vì làm hỏng thứ đang đạt | cơ chế an toàn có hoạt động không |
| Chuyển tạo lại / chuyển người | tỉ lệ ca không tự sửa được | chi phí thật: credit và giờ người |
| Số vòng, thời gian, số lần gọi model mỗi video | | chi phí vận hành |

### 6.3. Kết quả với model thật (24/12/2026)

Claude Sonnet 5.5 + GPT-5.4-mini, kèm ảnh master. Khoảng 22 lần chấm, khoảng 0,45 USD, 9 phút. Kết quả đầy đủ: `ai_video_benchmark/results/repair_20261224_114142/`.

| Ca | Lỗi cài vào | Lỗi cài vào đã sửa? | Trước → sau (bản tốt nhất) | Diễn biến | Trạng thái cuối |
| --- | --- | --- | --- | --- | --- |
| d00 | không (đối chứng) | không áp dụng | REVIEW → REVIEW | không bị sửa | chờ tạo lại (lệch nhãn của Dream, C02 = 3) |
| d01 | chữ sai chính tả | ✅ | NOT READY → REVIEW | `replace_text` được giữ, hết lỗi chặn | chuyển người: hai model lệch nhau ở C02 (3 và 5) |
| d02 | cụm từ cấm | ❌ | NOT READY → NOT READY | bản xóa chữ bị bỏ: C02 và C05 tụt từ 4 xuống 3,5 | chờ tạo lại |
| d03a | đứng hình 2 giây | ✅ | NOT READY → REVIEW | `crossfade_frozen` bị bỏ (lon thành "bóng ma", G6 trượt); dự phòng `cut_frozen` + làm chậm được giữ | chờ tạo lại (C02) |
| d03b | giật | ❌ | NOT READY → NOT READY | `dedup_interpolate` bị bỏ: nội suy làm méo chữ trên nhãn (C01 tụt) | chờ tạo lại |
| d04a | sai tỉ lệ, kéo méo | ✅ | NOT READY → REVIEW | `pad_blur` được giữ; G2 đạt nhưng lon vẫn bẹt | chờ tạo lại (C02) |
| d04b | quá ngắn | ✅ | NOT READY → REVIEW | `slow_interpolate` được giữ | chờ tạo lại (C02) |
| d04c | quá dài | ✅ | NOT READY → REVIEW | `trim_start` được giữ | chuyển người (G6 không chắc) |
| logo | logo sai "ZIVO" thay vì "ZYVO" | không áp dụng | NOT READY | G6 trượt, C01 = 2,5 | chờ tạo lại, prompt ghi đúng "ZYVO" + ảnh master |
| shape | lon méo | không áp dụng | NOT READY | G6 trượt, C02 = 2 | chờ tạo lại |
| deform | mặt hơi lệch | không áp dụng | REVIEW | hai model lệch nhau ở C02, C04, C05 | chuyển người |

**Tóm tắt:**
- **Lỗi cài vào đã sửa: 5/7.** 2 ca còn lại bị chính cơ chế an toàn chặn.
- Bản sửa bị bỏ: 3/8, gồm 4 mục hồi quy cứng. Trong đó 2 bản có lỗi thật do bước sửa gây ra (d03a, d03b); 1 bản (d02, 2 mục C02 và C05) là bỏ nhầm do dao động của model chấm.
- Video đối chứng bị sửa nhầm: 0.
- Mỗi ca 1–2 vòng.
- **READY sau sửa cố định: 0**, vì hai lý do dưới đây. Sau vòng tạo lại trên Dream, ca logo lên READY (mục 6.4).

**Ba phát hiện:**

1. **Video gốc của bộ thử không sạch.** Dream đã vẽ lon lệch thiết kế so với ảnh master: dải cam bị tách đôi, lon lùn hơn. Người dùng đã xác nhận ảnh master đúng. Model chấm thấy lệch này ở hầu hết các ca (C02 = 3, lỗi nhẹ). Lỗi đó chỉ tạo lại mới sửa được, nên phần lớn ca dừng ở "chờ tạo lại" **sau khi** đã sửa xong lỗi cài vào.
   - Lần chạy đầu tiên dùng luật "có lỗi phải tạo lại thì tạo lại trước", nên không ca nào được thử sửa cố định (lưu ở `repair_20261224_110740`).
   - Từ đó sửa luật: chỉ ưu tiên tạo lại khi lỗi ngữ nghĩa là **lỗi nặng**, tức cổng trượt hoặc điểm vào vùng NOT READY.
2. **Kiểm tra hồi quy bắt được lỗi thật do chính bước sửa gây ra:**
   - nội suy chuyển động làm méo chữ trên nhãn (d03b, ở cả hai lần chạy);
   - hòa dần qua đoạn đứng hình tạo "bóng ma" sản phẩm (d03a).

   Ở d04a, bản nới khung (`pad_blur`) được **giữ** ở lần chạy này: lỗi tỉ lệ đã hết. Lon vẫn bẹt từ hình gốc (C02 = 3,5), nên ca này được chuyển sang tạo lại. Đó không phải hồi quy.
   
   Đây là các lỗi mà số đo trên tệp không thấy, chỉ model nhìn hình mới thấy.
3. **Kiểm tra hồi quy nhạy với dao động của model chấm.** Ở d02, việc xóa chữ không thể làm thay đổi chuyển động, nhưng C05 vẫn tụt từ 4 xuống 3,5 và bản sửa bị bỏ. Ở d04a, cùng cách `pad_blur` bị bỏ ở lần chạy đầu (C02 tụt từ 4 xuống 3,5) nhưng được giữ ở lần này (C02 tăng từ 3 lên 3,5). Hướng xử lý (chưa làm):
   - chấm lại 2–3 lần và lấy trung vị trước khi kết luận có hồi quy;
   - hoặc chỉ tính là hồi quy khi cả hai model cùng thấy điểm tụt;
   - hoặc khóa phạm vi: một cách sửa chỉ có thể ảnh hưởng tới một số tiêu chí (sửa chữ không thể làm hỏng chuyển động).

Với ca d01 và d04c, bản sửa không còn lỗi chặn nào. Chúng dừng ở REVIEW vì hai model lệch nhau, nên được chuyển người. Đây là quy tắc của bộ đánh giá v1.1 (không chắc thì REVIEW), không phải lỗi của bước sửa.

### 6.4. Vòng tạo lại trên Dream (24/12/2026)

Hai ca lỗi ngữ nghĩa thật được tạo lại trên Dream bằng đúng prompt hệ thống viết. Mỗi ca dùng một phiên mới, Seedance 2.0, 9:16, 4 giây, 720p, đính kèm ảnh master đã dùng để chấm, mỗi ca 3.024 credit. Video mới được tải lên phiên sửa qua `POST /api/repairs/{id}/regenerated` và chấm bằng hai model thật. Chi tiết: `ai_video_benchmark/results/repair_20261224_114142/regen_round.md`.

| Ca | Trước | Sau 1 lần tạo lại | Trạng thái phiên |
| --- | --- | --- | --- |
| logo sai ("ZIVO" thay vì "ZYVO") | NOT READY: G6 trượt, G5 không chắc, C01 = 2,5 | **READY**, 84,4 điểm: G1–G7 đạt, C01 = 5, C02 = 4, C03 = 4,5, C04 = 3,5, C05 = 4, hai model đồng thuận | `ready` |
| lon méo | NOT READY: G6 trượt, C02 = 2 | **REVIEW**, 90 điểm: G1–G7 đạt, C02 = 4,5; hai model lệch nhau ở C04 (3 và 5) | `needs_human`; **người duyệt chấp nhận** |

**Nhận xét:**
- **Ca lon méo được người duyệt chấp nhận.** Video dừng ở REVIEW vì hai model lệch nhau ở C04. Claude chấm 3 vì brief không có thông điệp hay lời kêu gọi hành động, không phải vì video có lỗi. Người duyệt xem video và thấy các điểm Claude ghi nhận (dải cam hơi mảnh, lon hơi đổi tỉ lệ khi zoom, nhấp nháy nhẹ) quá chi tiết so với cảm nhận của người xem thông thường. Từ đây rút ra hai việc:
  - Brief nên có một dòng thông điệp, để C04 có căn cứ chấm.
  - Mức chi tiết của model chấm cần hiệu chỉnh theo người duyệt thật (mục 7, ý 3).
- Đây là video đầu tiên đi trọn vòng: phát hiện, chẩn đoán, viết prompt, tạo lại, chấm lại, rồi lên READY. Prompt chỉ thêm ràng buộc cho đúng lỗi đã chẩn đoán (chữ "ZYVO" từng chữ cái, sản phẩm cứng không biến dạng, kèm ảnh master) và đã sửa được lỗi mà ffmpeg không sửa được.
- Ở ca lon méo, sau khi giữ bản tạo lại, pipeline thử thêm một bước khử nhấp nháy. Đúng lần chấm bản này, **cả hai model đều lỗi kết nối hoặc quá thời gian**. Bản đó bị bỏ, đúng, nhưng lý do lại ghi là "không cải thiện". Sau lần này đã sửa:
  - Khi phiên chấm thật mà không model nào trả lời, hệ thống chấm lại một lần.
  - Nếu vẫn lỗi, vòng đó được đánh dấu `evaluation_error` với lý do "lỗi chấm"; bản tốt nhất giữ nguyên và phiên dừng để chạy lại khi mạng ổn.
  - Với video tạo lại tải lên, lần chấm lỗi không bị tính vào lượt tạo lại và phiên vẫn chờ, để tải lại đúng video đó.
  - Có test cho cả ba đường này.

### 6.5. Chế độ mẫu (không gọi model)

Cùng bộ thử, chỉ dùng số đo trên tệp (G1–G4, chuyển động): **6/7** lỗi cài vào sửa được, 0 ca đối chứng bị sửa nhầm. Chế độ này không thấy được các hồi quy ở mục 6.3, vì chúng chỉ lộ ra khi model nhìn hình. Đó là lý do bước nghiệm thu phải có model nhìn hình chứ không chỉ số đo.

### 6.6. Giới hạn của kết quả

- 11 ca là bộ thử để chứng minh cơ chế, không đủ để kết luận thống kê. Theo đặc tả v1.1 mục 6, cần ≥ 150 video có lỗi để chứng minh tỉ lệ lọt lỗi ≤ 2%.
- Lỗi cài sẵn "sạch" hơn lỗi thật: một lỗi, một chỗ, biết trước. Lỗi thật thường chồng nhau.
- Bản sửa chưa được người xem duyệt. "Hết lỗi đo được" không đồng nghĩa với "người duyệt sẽ chấp nhận".
- Vòng tạo lại mới thử trên 2 ca, mỗi ca 1 lần. Một lần tạo lại thành công chưa nói được tỉ lệ thành công của prompt; video tạo lại có tính ngẫu nhiên.

## 7. Hướng phát triển

1. **Kiểm tra hồi quy chịu được dao động của model chấm:** chấm lặp và lấy trung vị, hoặc chỉ tính khi cả hai model cùng thấy điểm tụt, hoặc giới hạn tiêu chí mà mỗi cách sửa có thể ảnh hưởng (mục 6.3, phát hiện 3).
2. **Học bảng luật từ nhật ký:** đo tỉ lệ thành công theo từng (loại lỗi, cách sửa); cách nào thường bị bỏ thì hạ thứ tự hoặc loại.
3. **Judge nghiệm thu độc lập**, và tập kiểm tra có người duyệt để đo tỉ lệ lọt lỗi thật.
4. **Nối API tạo video:** `loop.start(..., generator=fn)` đã có chỗ cắm, nên khi có API, vòng tạo lại chạy tự động hoàn toàn trong ngân sách credit.
5. **Sửa cục bộ thay vì tạo lại cả video:** tạo lại riêng đoạn lỗi (ví dụ 1 giây quanh cú nhảy), hoặc chèn logo bằng lớp phủ hậu kỳ theo guideline.
6. **Chèn lại chữ được duyệt** vào video tạo lại bằng `replace_text`.
7. **Đưa phản hồi về agent:** cách sửa thành công lặp lại nhiều lần trở thành thay đổi playbook. Ví dụ, nếu luôn phải xóa chữ do model sinh, thì đổi playbook sang "không để model vẽ chữ". Đây là nối tiếp mục 7 của đặc tả v1.1.
