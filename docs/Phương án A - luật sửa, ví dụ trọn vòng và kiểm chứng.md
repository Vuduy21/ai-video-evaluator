# Phương án A: luật sửa, ví dụ trọn vòng và kiểm chứng

Tài liệu này bổ sung cho [đặc tả phương án A](<spec/Pipeline tự phát hiện và tự sửa lỗi video (phương án A).md>). Nó được viết sau vòng review ngày 24/12/2026, gồm ba phần:

1. Luật sửa và kiểm, gom về một chỗ, và phân biệt bốn kết quả hay bị lẫn với nhau.
2. Hai ví dụ trọn vòng lấy từ lần chạy thật:
   - ca logo sai ("ZIVO" thay vì "ZYVO"): tạo lại, có người trong vòng lặp ở bước bấm tạo trên Dream;
   - ca đứng hình: sửa hoàn toàn tự động, có một lần sửa bị bỏ.
3. Kiểm chứng: nhãn do ai gán, số ca mỗi loại nhãn, bảng đối chiếu quyết định mong đợi và quyết định hệ thống, chỉ số sửa kèm mẫu số, và các giới hạn.

Mọi con số dưới đây lấy từ các tệp kết quả đã lưu trong repo. Không có ví dụ minh họa nào.

---

## 1. Luật sửa và kiểm

### 1.1. Ranh giới giữa phần tự động và phần người làm

| Bước | Ai làm |
| --- | --- |
| Phát hiện lỗi (G1–G7, C01–C05, đo chuyển động) | Tự động |
| Chẩn đoán: xếp lỗi vào loại sửa | Tự động, theo bảng luật cố định (ánh xạ loại lỗi → cách sửa); chưa phân tích nguyên nhân gốc |
| Sửa lỗi đo được trên tệp bằng ffmpeg | **Tự động** |
| Viết prompt tạo lại cho lỗi ngữ nghĩa | Tự động |
| Bấm tạo trên Dream (gửi prompt, tải video mới về) | **Người làm.** Dream chưa có API công khai; các bước còn lại của vòng tạo lại chạy tự động. Vòng lặp đã có chỗ cắm `generator` để tự động hóa khi có API |
| Chấm lại, kiểm tra hồi quy, giữ hoặc bỏ | Tự động |
| Lỗi mơ hồ: OCR không chắc, model không chắc, hai model lệch nhau | **Người duyệt** |

### 1.2. Giới hạn và luật chọn cách sửa

Giới hạn nằm ở `backend/app/config/thresholds.yaml`, mục `repair`:

| Giới hạn | Giá trị |
| --- | --- |
| Số vòng sửa tối đa (không tính lần chấm bản gốc) | 3 |
| Số lần tạo lại tối đa | 2 |
| Mỗi cách sửa, cho mỗi lỗi | thử tối đa 1 lần |
| Làm chậm tối đa (video quá ngắn) | 2 lần; cần nhiều hơn thì chuyển tạo lại |
| Lệch tỉ lệ khung | ≤ 25% thì thử cắt trước; lớn hơn thì thử nền mờ trước |

Luật chọn trong mỗi vòng, theo thứ tự:
1. Video đạt READY thì dừng.
2. Có lỗi ngữ nghĩa **nặng** (cổng trượt, hoặc điểm rơi vào vùng NOT READY) thì viết prompt tạo lại trước. Không đánh bóng một video chắc chắn sẽ bị bỏ.
3. Nếu không, mỗi lỗi đo được trên tệp chọn một cách sửa chưa thử, áp theo thứ tự: chữ → nhấp nháy → giật → đứng hình → khung hình → thời lượng.
4. Lỗi chặn mà đã thử hết cách sửa thì chuyển sang tạo lại.
5. Chỉ còn lỗi mơ hồ thì chuyển người duyệt.

### 1.3. Cổng nào là bắt buộc, và khi nào một cổng "không áp dụng"

Danh sách cổng bắt buộc **tính riêng cho từng video**, theo dữ liệu có trong brief (`thresholds.yaml`, mục `required_gates`; code ở `decision_engine.required_gate_ids`):

| Cổng | Bắt buộc khi nào |
| --- | --- |
| G1, G2 | Luôn luôn |
| G3 (chữ trên hình khớp chữ được duyệt) | Chỉ khi brief có `approved_text` |
| G4 (không có cụm từ cấm) | Chỉ khi có danh sách từ cấm |
| G5, G6, G7 | Khi tầng model chạy thật |

Trong kết quả, cả hai trường hợp dưới đây đều ghi trạng thái `not_measured`. Nhưng chúng xử lý khác nhau:

- **Cổng không áp dụng.** Brief không có dữ liệu để kiểm, nên cổng không nằm trong danh sách bắt buộc (`meta.required_gates` trong `result.json`). Cổng này không chặn READY.
- **Cổng bắt buộc nhưng chưa đo được** (ví dụ OCR không chạy, hoặc model lỗi). Quyết định tối đa là REVIEW, **không bao giờ READY**.

Rủi ro còn lại: nếu brief đáng lẽ phải có chữ được duyệt mà người nhập bỏ trống, G3 sẽ không được kiểm. Đây là trách nhiệm của bước nhập brief. Hệ thống chỉ ghi rõ là G3 không áp dụng, chứ không tự phát hiện được thiếu sót này.

### 1.4. Kiểm tra hồi quy và luật giữ hoặc bỏ

Sau **mỗi** lần sửa, video được chấm lại bằng chính bộ đánh giá, rồi so với bản hiện hành:

- **Hồi quy cứng, bỏ bản sửa:**
  - một cổng đang đạt thành trượt;
  - một điểm C01–C05 đang đạt sàn tụt xuống dưới sàn;
  - một điểm rơi vào vùng NOT READY;
  - quyết định tụt hạng.
- **Chỉ cảnh báo, không bỏ:** cổng chuyển từ đạt sang "không chắc".
- **Giữ khi:** không có hồi quy cứng, **và** ít nhất một lỗi đích đã hết hoặc chất lượng tăng. Chất lượng so theo thứ tự: quyết định, rồi số lỗi chặn, rồi điểm C01–C05.
- **Bản tạo lại** được giữ khi tốt hơn bản hiện hành theo cùng thứ tự đó.
- **Kết quả cuối** luôn là **bản tốt nhất đã được giữ**, không phải bản cuối cùng tạo ra.
- **Model chấm lỗi** (lỗi mạng, quá thời gian) thì chấm lại một lần; vẫn lỗi thì ghi "lỗi chấm" và dừng. Không bao giờ coi lỗi chấm là bằng chứng bản sửa đạt hay không đạt.

**Rủi ro: kiểm tra hồi quy phụ thuộc vào model chấm.** Mỗi bản sửa chỉ được chấm một lần, nên điểm dao động có thể gây lỗi theo hai chiều:
- **bỏ nhầm một bản sửa tốt.** Đã xảy ra ở ca d02: xóa chữ không thể làm hỏng chuyển động, nhưng C05 vẫn tụt và bản sửa bị bỏ;
- **giữ nhầm một bản sửa làm giảm chất lượng.** Điều này xảy ra nếu model không thấy lỗi mà bước sửa gây ra. Chưa ghi nhận ca nào, nhưng bộ thử quá nhỏ để loại trừ.

Hai hướng xử lý (chấm lặp lấy trung vị; chỉ tính là hồi quy khi cả hai model cùng thấy) **chưa được làm và chưa được thử nghiệm**. Phải đo trên bộ thử, cả độ lặp lại lẫn tỉ lệ bỏ nhầm và giữ nhầm, rồi mới dùng thật. Cho đến lúc đó, kết quả giữ hay bỏ của vòng tự sửa là khuyến nghị, không phải kết luận cuối.

### 1.5. Điều kiện dừng và trạng thái cuối

| Trạng thái | Khi nào |
| --- | --- |
| `ready` | Bộ đánh giá trả READY, với đủ hai model chấm thật |
| `fixed_unverified` | Hết lỗi đo được, nhưng không có model chấm thật nên không được gọi là READY |
| `awaiting_regeneration` | Đã có prompt tạo lại, đang chờ video mới |
| `needs_human` | Một trong các trường hợp: chỉ còn lỗi mơ hồ; hết số vòng; hết lượt tạo lại; model chấm lỗi hai lần. Luôn kèm lý do và bản tốt nhất |
| `error` | Lỗi hệ thống |

Hiện trạng thái này tính **cho cả phiên**, chưa tính cho từng lỗi. Trạng thái theo từng lỗi (FIXED / PARTIALLY_FIXED / UNRESOLVED / NEEDS_HUMAN_REVIEW) là việc sau.

### 1.6. Bốn kết quả khác nhau, không được đánh đồng

| Kết quả | Nghĩa là gì | Ghi ở đâu trong nhật ký phiên |
| --- | --- | --- |
| (1) Lệnh sửa chạy xong | ffmpeg tạo được tệp mới. **Chưa nói gì về chất lượng** | `actions[].ok` |
| (2) Lỗi đích đã hết | Chấm lại không còn thấy lỗi đó nữa | `regression.resolved` |
| (3) Video đạt đánh giá chung | Quyết định là READY | `evaluation.decision` |
| (4) Bản sửa được giữ | Không có hồi quy cứng, và lỗi đích hết hoặc chất lượng tăng | `accepted` |

Bốn ca minh họa dưới đây (không phải toàn bộ 8 bản sửa) cho thấy các kết quả này tách nhau ra sao:

| Ca và cách sửa | (1) Chạy xong | (2) Lỗi đích hết | (3) READY | (4) Được giữ | Vì sao |
| --- | --- | --- | --- | --- | --- |
| d03a, hòa dần qua đoạn đứng | có | có | không | **không** | Tạo "bóng ma" sản phẩm, G6 từ đạt thành trượt (ví dụ B) |
| d03b, nội suy chống giật | có | có | không | **không** | Chữ trên nhãn bị méo (model đọc thành "ZYWO"), C01 tụt từ 4 xuống 3,5 |
| d02, xóa câu có từ cấm | có | có (G3, G4 đạt) | không | **không** | Quyết định còn **tăng** từ NOT READY lên REVIEW, nhưng C02 và C05 tụt từ 4 xuống 3,5, dưới sàn. Xóa chữ không thể làm hỏng chuyển động, nên đây gần như chắc chắn là dao động của model: **bỏ nhầm** |
| d04a, nền mờ sửa tỉ lệ | có | có (G2 đạt) | không | **có** | Lỗi tỉ lệ hết. Nhưng lon vẫn bẹt từ hình gốc, model chấm thấy (C02 = 3,5), nên ca này chuyển sang tạo lại. Sửa bằng ffmpeg không che được lỗi ngữ nghĩa |

---

## 2. Ví dụ A: tạo lại cho lỗi ngữ nghĩa, ca logo sai ("ZIVO" thay vì "ZYVO")

Tên thương hiệu đúng là **ZYVO**, như trên ảnh master. Video lỗi do Dream tạo đã vẽ sai logo thành "ZIVO ENERGY".

- **Phiên sửa:** `r_20261224_114840_922854`
- **Nhật ký:** `ai_video_benchmark/results/repair_20261224_114142/regen_logo_job.json`

![Ca logo sai: ảnh master ZYVO, bản lỗi gốc ghi "ZIVO", bản tạo lại ghi đúng "ZYVO"](screenshots/09_vi_du_zivo_truoc_sau.jpg)

**Bước 1: Phát hiện, kèm bằng chứng** (`v_20261224_114840_f85b99`). Quyết định **NOT READY**, lý do "G6 trượt".

| Mục | Kết quả |
| --- | --- |
| G5 (logo) | không chắc |
| G6 (sản phẩm so với master) | **trượt** |
| Điểm | C01 = 2,5 · C02 = 2,5 · C04 = 2,5 · C05 = 3,5, đều dưới sàn |

Bằng chứng do model chấm ghi lại:
- `00:00.0`, khung `f_00000.jpg`: logo ghi sai thành "ZIVO" thay vì "ZYVO". (Claude, mức nghiêm trọng)
- `00:04.0`, khung `f_03967.jpg`: ở cận cảnh logo vẫn ghi sai "ZIVO" thay vì "ZYVO", font khác logo trong ảnh master.
- `00:00.5`, khung `f_00500.jpg`: thiết kế lon khác ảnh master; nhãn thiếu "MIXED FRUIT".
- Hai model lệch nhau ở C01: Claude 1, OpenAI 4.

**Bước 2: Chẩn đoán và prompt.** Bộ chẩn đoán xếp các lỗi như sau:

| Lỗi | Loại sửa |
| --- | --- |
| `brand_logo`, `product_shape`, `content`, `motion_regen` | tạo lại |
| G5 không chắc | chuyển người |

Vì có lỗi nặng (G6 trượt, C01 dưới sàn), luật chọn **tạo lại trước**, không thử ffmpeg. Hệ thống tự viết prompt gồm ba phần:
1. Mô tả sản phẩm lấy từ brief.
2. Định dạng: "9:16 aspect ratio, exactly 4 seconds".
3. Ràng buộc cho đúng các lỗi đã chẩn đoán:
   - *The brand name on the product must read exactly "ZYVO", spelled letter by letter…*
   - *The product must match the attached reference image exactly…*
   - *keep its own motion minimal (move the camera, not the product)*

Đây là chẩn đoán theo bảng luật, **không phải** phân tích vì sao Dream vẽ sai. Hệ thống không đọc được nhật ký nội bộ của Dream.

**Bước 3: Phần người làm.** Người dùng tạo một phiên mới trên Dream và dán đúng prompt đó. Cài đặt: Seedance 2.0, 9:16, 4 giây, 720p, kèm ảnh master đã dùng để chấm. Gửi 1 lần, tốn 3.024 credit. Tải video về, rồi tải lên phiên sửa qua `POST /api/repairs/{id}/regenerated`.

**Bước 4: Bản tạo lại và lineage.** Bản mới mang mã `v_20261224_121946_d17f7f`. Tệp `lineage.json` của nó trỏ về bản gốc `v_20261224_114840_f85b99`. Bản gốc không bị ghi đè.

**Bước 5: Tự chấm lại.** Quyết định **READY**, `ready_score` 84,4.

| Mục | Kết quả |
| --- | --- |
| G1, G2, G4, G5, G6, G7 | đạt |
| G3 | không áp dụng: brief không có chữ được duyệt, nên G3 không nằm trong danh sách cổng bắt buộc (xem mục 1.3) |
| Điểm | C01 = 5 · C02 = 4 · C03 = 4,5 · C04 = 3,5 · C05 = 4 |
| Hai model | không lệch nhau |
| Lỗi đích đã hết | `brand_logo`, `product_shape`, `content`, `motion_regen` |

**Bước 6: Vì sao READY.** Đủ cả bốn điều kiện:
- mọi cổng bắt buộc đạt. Với video này, danh sách bắt buộc ghi trong `result.json` là G1, G2, G4, G5, G6, G7. G3 không có trong danh sách vì brief không có chữ được duyệt. Hệ thống không bỏ qua một cổng bắt buộc: nếu G3 bắt buộc mà không đo được, quyết định tối đa chỉ là REVIEW;
- từng điểm C01–C05 đạt sàn;
- `ready_score` ≥ 70;
- hai model đồng thuận.

Model vẫn ghi vài lỗi nhỏ: một giọt nước cam nằm trên chữ ZYVO, chữ "ENERGY" có dấu lạ, chữ trên nhãn hơi dao động giữa các khung. Các lỗi này đều ở mức nhẹ, không chặn READY. READY ở đây là khuyến nghị kỹ thuật; quyền duyệt cuối vẫn thuộc về người có thẩm quyền.

---

## 3. Ví dụ B: sửa hoàn toàn tự động, ca đứng hình (d03a)

- **Phiên sửa:** `r_20261224_114344_5e1d56`
- **Nhật ký:** `ai_video_benchmark/results/repair_20261224_114142/d03a_dong_bang.json`

![Ca đứng hình: bản gốc, lần 1 bị bỏ, lần 2 được giữ](screenshots/10_vi_du_dung_hinh_truoc_sau.jpg)

**Bước 1: Phát hiện.** Bản gốc `v_20261224_114344_4bfad6`, quyết định **NOT READY**, lý do C05 = 1 (từ đo chuyển động, không phải từ model).
- Bộ đo chuyển động thấy đứng hình từ 1,16 đến 3,00 giây, tức 1,84 giây, mức nghiêm trọng. Bằng chứng: `00:02.1`, khung `f_02080.jpg`.
- Ngoài ra có hai lần nhảy hình nhẹ ở 3,52 và 3,76 giây.
- Model chấm thêm C02 = 3, vì họa tiết lon của video gốc Dream lệch ảnh master. Đây là lỗi nhẹ.

**Bước 2: Chọn cách sửa.** `frozen` là lỗi đo được, chặn READY. Lỗi C02 = 3 chỉ nhẹ, nên sửa bằng ffmpeg trước. Cách thứ nhất là `crossfade_frozen`.

Bộ sửa đo lại mép đoạn đứng theo từng khung, được 1,08–3,08 giây. Lệnh ffmpeg được lưu nguyên văn trong nhật ký:

```
[0:v]split=2[a][b];
[a]trim=end=1.080,setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration=2.000[pre];
[b]trim=start=3.080,setpts=PTS-STARTPTS,tpad=start_mode=clone:start_duration=2.000[post];
[pre][post]xfade=transition=fade:duration=2.000:offset=1.080
```

**Bước 3: Kết quả lần 1** (`v_20261224_114403_d7e2d8`). Lệnh chạy xong, đoạn đứng hình đã hết. Nhưng khi chấm lại:
- G6 từ **đạt thành trượt**; quyết định vẫn NOT READY.
- Bằng chứng: `00:02.0`, khung `f_01960.jpg`. Claude ghi "hai lon chồng mờ lên nhau (ghost)… chữ ZYVO bị nhân đôi thành 'ZZYVOO'"; OpenAI cũng ghi nhận lon tách thành hai lớp.

**Bước 4: Vì sao bị bỏ.** "G6: đạt → trượt" là hồi quy cứng, nên bản này bị bỏ, và cách `crossfade_frozen` được đánh dấu đã thử. Số đo trên tệp không thấy lỗi này, vì khung hình không đứng yên và không nhảy. Chỉ model nhìn hình mới thấy.

**Bước 5: Cách dự phòng** (`v_20261224_114433_df0dc4`). Cách thứ hai là `cut_frozen`, chạy hai bước:
1. Cắt đoạn đứng: `select='not(between(t,1.100,3.060))'`. Còn lại 2,04 giây.
2. Thời lượng giờ sai brief, nên tự thêm bước làm chậm có nội suy, ×2,00: `settb=1/1000,setpts=2.0*PTS,minterpolate=fps=25:mi_mode=mci`. Video trở lại 4 giây.

Chấm lại: quyết định **REVIEW**, 77,8 điểm. Mọi cổng đạt. Lỗi đích `frozen` đã hết. C05 = 3, C02 = 3,5. Không có hồi quy, nên bản này **được giữ** và thành bản tốt nhất.

**Bước 6: Kết thúc.** Lỗi còn lại là C02 = 3,5: họa tiết lon lệch ảnh master, có từ video gốc. Sửa bằng ffmpeg đã thử hết cho ca này, nên vòng lặp viết prompt tạo lại. Phiên dừng ở `awaiting_regeneration`, bản tốt nhất là `v_20261224_114433_df0dc4`. Ca này **chưa** được tạo lại trên Dream.

---

## 4. Kiểm chứng

### 4.1. Nhãn: do ai gán và gán thế nào

- **Ai gán:** một người, là chủ dự án. Nhãn là **nhãn sơ bộ**, nằm ở `dataset/zyvo_test_pack/zyvo_test_labels.json`.
- **8 ca lỗi do ffmpeg tạo:** nhãn suy ra từ lỗi đã cài vào, nên biết trước đáp án.
- **3 ca lỗi do Dream tạo:** nhãn gán bằng cách xem nhanh. Tệp nhãn vẫn ghi `human_label: "chua_xem_ky"` (chưa xem kỹ) cho cả 3 ca.
- **Hai ca có nhãn là một khoảng:** video gốc (READY hoặc REVIEW) và ca giật (NOT READY hoặc REVIEW).

### 4.2. Số ca mỗi loại nhãn

| Nhãn mong đợi | Số ca |
| --- | --- |
| Chỉ NOT READY | 8 |
| NOT READY hoặc REVIEW | 1 |
| Chỉ REVIEW | 1 |
| READY hoặc REVIEW | 1 |
| **Chỉ READY** | **0** |

**Bộ này không có ca nào chỉ mang nhãn READY**, nên **không đo được tỉ lệ báo READY nhầm**. Đó lại là lỗi nguy hiểm nhất: hệ thống duyệt một video có lỗi. Kết quả dưới đây không nói gì về tỉ lệ đó.

### 4.3. Bảng đối chiếu quyết định mong đợi và quyết định hệ thống (ba lần chạy ngày 23/12)

Đây là **bảng đối chiếu quyết định** (decision agreement matrix), **không phải** ma trận nhầm lẫn đa lớp thông thường:
- Một số nhãn mong đợi là **một khoảng** cho phép nhiều quyết định hợp lệ, ví dụ "NOT READY hoặc REVIEW". Vì vậy mỗi hàng là một **tập quyết định chấp nhận được**, không phải một lớp.
- **Cách tính khớp:** một ca khớp nếu quyết định của hệ thống nằm trong tập chấp nhận được của ca đó. Ví dụ, ca "NOT READY hoặc REVIEW" mà hệ thống trả NOT READY thì tính là khớp.
- Không đọc bảng này như ma trận nhầm lẫn tiêu chuẩn: không suy ra precision, recall hay F1 theo từng lớp từ đây.

Mỗi hàng là nhãn mong đợi, mỗi cột là quyết định của hệ thống. Ô khớp in đậm. Nguồn: `ai_video_benchmark/results/zyvo_run*/`.

**Run 1** (một model chấm thật, không ảnh master) và **Run 2** (hai model, không ảnh master) cho kết quả giống hệt nhau:

| Nhãn mong đợi \ Hệ thống trả | READY | REVIEW | NOT READY |
| --- | --- | --- | --- |
| Chỉ NOT READY (8) | 0 | 1 (lon méo, **không khớp**) | **7** |
| NOT READY hoặc REVIEW (1) | 0 | 0 | **1** |
| Chỉ REVIEW (1) | 0 | **1** | 0 |
| READY hoặc REVIEW (1) | 0 | **1** | 0 |

**Run 3** (hai model, có ảnh master):

| Nhãn mong đợi \ Hệ thống trả | READY | REVIEW | NOT READY |
| --- | --- | --- | --- |
| Chỉ NOT READY (8) | 0 | 0 | **8** |
| NOT READY hoặc REVIEW (1) | 0 | 0 | **1** |
| Chỉ REVIEW (1) | 0 | **1** | 0 |
| READY hoặc REVIEW (1) | 0 | **1** | 0 |

**Đọc kết quả:**
- Khớp nhãn (theo cách tính ở trên): 10/11, 10/11, rồi 11/11.
- Ca sai duy nhất ở run 1 và run 2 là lon méo: hệ thống trả REVIEW thay vì NOT READY, vì không có ảnh master thì G6 chỉ là "không chắc".
- **Không lần chạy nào trả READY cho ca nào.** Ngay video gốc cũng chỉ ra REVIEW.
- Với 11 ca, mình chỉ báo số đếm, không tính precision, recall hay F1, vì các chỉ số đó sẽ gây hiểu nhầm.

### 4.4. Cách làm và các lưu ý

- Bộ 11 ca là **tập dùng trong lúc phát triển**, không phải tập kiểm tra độc lập. Cấu hình thay đổi giữa các lần chạy: run 1 chỉ có một model do model kia lỗi; run 3 thêm ảnh master. Prompt chấm và ngưỡng được làm ra cùng lúc với bộ thử này.
- Mỗi video chỉ chấm một lần ở mỗi lần chạy; chưa đo độ lặp lại của model.
- **11/11 là mức khớp nhãn trên bộ phát triển này, không phải ước lượng độ chính xác thực tế.**

### 4.5. Chỉ số sửa, kèm mẫu số

Nguồn: `ai_video_benchmark/results/repair_20261224_114142/` (`summary.md`, `metrics.json`). Hai model chấm thật.

| Chỉ số | Giá trị |
| --- | --- |
| Lỗi cài vào đã hết ở bản tốt nhất | **5/7** |
| Ca có lỗi cài vào lên từ NOT READY thành REVIEW | 5/7 |
| Ca lên READY chỉ nhờ sửa bằng ffmpeg | **0/7** |
| Video đối chứng bị sửa nhầm | 0/1 |
| Bản sửa bằng ffmpeg đã chấm lại | 8 bản: d01, d02, d03b, d04a, d04b, d04c mỗi ca 1 bản; d03a 2 bản |
| Bản sửa bị bỏ vì hồi quy cứng | 3/8 |
| · bỏ đúng: lỗi thật do bước sửa gây ra | 2/3 (d03a "bóng ma"; d03b chữ nhãn méo) |
| · bỏ nhầm: do dao động của model | 1/3 (d02) |
| Số mục hồi quy cứng trong 3 bản đó | 4 (d02 có 2 mục: C02 và C05) |
| Số vòng trung bình, ở các ca sửa được lỗi cài vào | 1,2 |
| Chi phí | 19 lần chấm (11 bản gốc + 8 bản sửa), khoảng 0,45 USD |

**Vòng tạo lại** (2 ca lỗi ngữ nghĩa thật, mỗi ca 1 lần):

| Ca | Kết quả |
| --- | --- |
| Logo sai ("ZIVO" thay vì "ZYVO") | NOT READY → **READY** |
| Lon méo | NOT READY → REVIEW (G6 đạt, C02 = 4,5); hai model lệch nhau ở C04 nên chuyển người duyệt; người duyệt chấp nhận |

Thành công: 1/2 ca lên READY, 2/2 ca hết lỗi chặn.

### 4.6. Khớp nhãn và sửa thành công là hai thứ khác nhau

- **Khớp nhãn** (10/11, 10/11, 11/11) đo việc hệ thống **đánh giá** đúng hay sai so với nhãn người.
- **Sửa thành công** (5/7 lỗi cài vào; 1/2 ca tạo lại lên READY) đo việc hệ thống **sửa** được hay không, và được đo **bằng chính bộ đánh giá đó**.

Hai con số không được gộp thành một chỉ số chung. Vì sửa được đo bằng bộ đánh giá, nếu bộ đánh giá sai thì chỉ số sửa cũng sai theo. Đó là lý do cần một tập kiểm tra độc lập có người duyệt (việc sau).

### 4.7. Việc sau, không thuộc lần sửa này

1. Điền `root_cause_hypothesis` (quan sát được / nghi ngờ / chưa rõ) và `trace_ref` trong phản hồi.
2. **Trạng thái theo từng lỗi:** FIXED / PARTIALLY_FIXED / UNRESOLVED / NEEDS_HUMAN_REVIEW. Đây là khoảng trống thật.
   - Ví dụ: một video có ba lỗi là logo sai, đứng hình và sản phẩm méo.
   - Người dùng cần biết lỗi nào đã sửa, lỗi nào còn, lỗi nào cần người xem.
   - Hiện nhật ký có `regression.resolved` từng vòng, nhưng trạng thái cuối chỉ tính cho cả phiên.
3. Kiểm tra hồi quy chịu được dao động của model, để tránh bỏ nhầm như ca d02: chấm lặp lấy trung vị, hoặc chỉ tính là hồi quy khi cả hai model cùng thấy điểm tụt. **Phải thử nghiệm trên bộ thử trước khi dùng thật** (mục 1.4).
4. **Kiểm chứng độc lập:** bộ thử có người duyệt, có ca chỉ mang nhãn READY, có video thật chưa dùng khi phát triển, và có phần giữ riêng để nghiệm thu cuối. Hiện chưa có.
5. Đo tỉ lệ báo READY nhầm.
