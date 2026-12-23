# Rubric đánh giá

Theo đặc tả v1.1 mục 3.1. Nguồn chuẩn: `backend/app/prompts/judge_v1.md` và `backend/app/config/thresholds.yaml`.

| ID | Nhóm | Trọng số xếp hạng | Vai trò |
| --- | --- | --: | --- |
| C01 | Nhận diện thương hiệu | 20% | Sàn 4 |
| C02 | Độ chính xác sản phẩm | 20% | Sàn 4 |
| C03 | Chất lượng hình ảnh | 15% | Sàn 3 |
| C04 | Nội dung và thông điệp | 15% | Sàn 3 |
| C05 | Nhất quán thời gian, chuyển động | 20% | Sàn 4; = min(đo chuyển động, model) |
| C06 | Hiệu quả truyền thông | 10% | Chỉ tư vấn |

## Rubric (thang 1–5)
Mức chung: 5 = không thấy lỗi; 4 = lỗi rất nhỏ, không ảnh hưởng; 3 = lỗi thấy rõ nhưng còn dùng được; 2 = lỗi nghiêm trọng; 1 = hỏng hoặc sai hoàn toàn.

- **C01 – Nhận diện thương hiệu** (category `brand_identity`): logo đúng, không méo, không sai chữ; màu nhận diện đúng; font và phong cách đúng thương hiệu.
- **C02 – Độ chính xác sản phẩm** (category `product_accuracy`): hình dạng, tỉ lệ, chất liệu, màu, chi tiết của sản phẩm khớp ảnh master.
- **C03 – Chất lượng hình ảnh** (category `visual_quality`): độ nét, ánh sáng, bố cục; không nhiễu, vỡ hình hay tạo tác AI (tay/chữ méo, vân lạ).
- **C04 – Nội dung và thông điệp** (category `content_message`): nội dung truyền tải đúng sản phẩm và thông điệp trong brief; cấu trúc rõ, có lời kêu gọi hành động nếu brief yêu cầu.
- **C05 – Nhất quán theo thời gian và chuyển động** (category `motion`): sản phẩm giữ nguyên hình dạng giữa các khung, vật thể không xuất hiện/biến mất vô lý, không méo, chuyển cảnh hợp lý. (Bạn chỉ thấy khung rời rạc; so sánh sản phẩm giữa các khung và chỉ chấm những gì thấy được.)
- **C06 – Hiệu quả truyền thông** (category `communication_effectiveness`): mức thu hút, khả năng truyền tải nhanh với người xem mạng xã hội. Nhóm này chỉ để tư vấn.

## Cổng do bạn kiểm
- **G5** – Logo xuất hiện đúng, không biến dạng nghiêm trọng. Không thấy logo để kiểm thì `uncertain`.
- **G6** – Sản phẩm không sai thiết kế cốt lõi so với ảnh master. Không có ảnh master thì `uncertain`.
- **G7** – Màu nhận diện chính của thương hiệu đúng.
Mỗi cổng nhận `pass`, `fail` hoặc `uncertain`. Không chắc thì chọn `uncertain`, không đoán `pass`.

