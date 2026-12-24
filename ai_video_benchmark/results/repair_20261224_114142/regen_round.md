# Vòng tạo lại trên Dream (24/12/2026)

Hai ca lỗi ngữ nghĩa thật (chỉ tạo lại mới sửa được) được tạo lại trên Dream bằng đúng prompt mà hệ thống viết ở lần chạy `repair_20261224_114142`.

**Cách tạo:**
- mỗi ca một phiên mới trên Dream;
- Seedance 2.0, 9:16, 4 giây, 720p;
- đính kèm ảnh master `dataset/references/zyvo_master.png` (đúng ảnh dùng để chấm);
- mỗi ca 3.024 credit, gửi 1 lần.

Video tải về được đưa vào phiên sửa qua `POST /api/repairs/{id}/regenerated` và chấm bằng Claude Sonnet 5.5 + GPT-5.4-mini.

| Ca | Phiên sửa | Trước | Sau 1 lần tạo lại | Trạng thái phiên |
| --- | --- | --- | --- | --- |
| logo sai ("ZIVO" thay vì "ZYVO") | `r_20261224_114840_922854` | NOT READY (G6 trượt, G5 không chắc, C01 = 2,5) | **READY**, ready_score 84,4; G1–G7 đạt (G3 không đo vì brief không có chữ được duyệt); C01 = 5, C02 = 4, C03 = 4,5, C04 = 3,5, C05 = 4; hai model đồng thuận | `ready` |
| lon méo | `r_20261224_114904_41fd7c` | NOT READY (G6 trượt, C02 = 2) | **REVIEW**, ready_score 90; G1–G7 đạt; C01 = 5, C02 = 4,5, C03 = 5, C04 = 4, C05 = 4; hai model lệch nhau ở C04 (3 và 5) | `needs_human` |

Ở ca lon méo, sau bản tạo lại, pipeline thử thêm `deflicker`. Đúng lần chấm bản này, cả hai model đều báo "lỗi kết nối hoặc quá thời gian". Bản đó bị bỏ, đúng, nhưng lý do ghi là "không cải thiện", tức sai tên lỗi. Phiên này chạy trước bản sửa nên vẫn còn lý do cũ.

Sau lần này đã sửa trong `loop.py`:
- Khi phiên chấm thật mà không model nào trả lời, hệ thống chấm lại 1 lần.
- Nếu vẫn lỗi, vòng đó được đánh dấu `evaluation_error` với lý do "lỗi chấm", và phiên dừng mà giữ nguyên bản tốt nhất.
- Với video tạo lại tải lên, lần chấm lỗi không tính vào lượt tạo lại, và phiên tiếp tục chờ.

Toàn bộ nhật ký phiên: `regen_logo_job.json`, `regen_shape_job.json`.

## Kết luận người duyệt (ca lon méo, 24/12/2026)

**Chấp nhận.** Người dùng đã xem `zyvo_shape_regen.mp4`: lon đúng sản phẩm, không có chữ hay logo lạ, không thấy lỗi rõ bằng mắt.

Các điểm Claude ghi nhận được xem là quá chi tiết, người xem thông thường khó để ý:
- dải cam hơi mảnh hơn ảnh master;
- lon hơi đổi tỉ lệ khi zoom;
- nhấp nháy độ sáng nhẹ.

Video dừng ở REVIEW vì hai model lệch nhau ở C04 (Claude 3, OpenAI 5). Claude chấm thấp vì brief không có thông điệp hay lời kêu gọi hành động, không phải vì video có lỗi. Cả hai điểm đều đạt sàn C04 = 3.

**Bài học:**
- Brief nên có một dòng thông điệp, để C04 có căn cứ chấm.
- Mức chi tiết của model chấm cần được hiệu chỉnh theo người duyệt thật. Đây là việc của tập kiểm tra có người duyệt (đặc tả mục 7).

Nhật ký phiên (`regen_shape_job.json`) giữ nguyên trạng thái `needs_human`; kết luận duyệt ghi riêng ở đây.
