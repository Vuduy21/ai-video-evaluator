# Kết quả vòng tự sửa: repair_20261224_114142

- Chế độ: model thật: claude-sonnet-5-5 + gpt-5.4-mini
- thresholds: 2026-12-24, quy tắc prompt: regen_rules_v1

| Ca | Lỗi cài vào | Mong đợi | Kết quả cuối | Lỗi cài vào đã sửa | Trước → sau | Vòng | Bản bị loại | Cách sửa đã nhận |
|---|---|---|---|---|---|---|---|---|
| d00_goc_4s | không lỗi cài vào (gốc Dream lệch nhãn nhẹ) | none hoặc regen | ✅ regen | - | REVIEW → REVIEW | 0 | 0 | - |
| d01_chu_sai_chinh_ta | chữ sai chính tả (G3) | fix | ✅ needs_human | ✅ | NOT READY → REVIEW | 1 | 0 | replace_text |
| d02_cau_quang_cao_bi_cam | cụm từ cấm (G4) | fix | ❌ regen | ❌ | NOT READY → NOT READY | 1 | 1 | replace_text |
| d03a_dong_bang | đứng hình 2 giây (C05) | fix hoặc regen | ✅ regen | ✅ | NOT READY → REVIEW | 2 | 1 | crossfade_frozen, cut_frozen, slow_interpolate |
| d03b_giat_manh | giật, ~3 khung/giây (C05) | fix | ❌ regen | ❌ | NOT READY → NOT READY | 1 | 1 | dedup_interpolate |
| d04a_sai_ti_le_1x1 | sai tỉ lệ, hình bị kéo méo (G2) | fix hoặc regen | ✅ regen | ✅ | NOT READY → REVIEW | 1 | 0 | pad_blur |
| d04b_thoi_luong_2s | quá ngắn 2s (G2) | fix | ✅ regen | ✅ | NOT READY → REVIEW | 1 | 0 | slow_interpolate |
| d04c_thoi_luong_8s | quá dài 8s (G2) | fix | ✅ needs_human | ✅ | NOT READY → REVIEW | 1 | 0 | trim_start |
| zyvo_defect_logo_9x16 | logo sai 'ZIVO' (G5) | regen | ✅ regen | - | NOT READY → NOT READY | 0 | 0 | - |
| zyvo_defect_shape_9x16 | lon méo (G6) | regen | ✅ regen | - | NOT READY → NOT READY | 0 | 0 | - |
| zyvo_defect_deform_9x16 | mặt hơi lệch (C03, nhẹ) | regen hoặc none | ❌ needs_human | - | REVIEW → REVIEW | 0 | 0 | - |

## Chỉ số

- cases: **11**
- khớp_mong_đợi: **8/11**
- lỗi_cài_vào_đã_sửa (bản tốt nhất hết lỗi đó): **5/7**
- chuyển_tạo_lại: **8**
- chuyển_người: **3**
- đối_chứng_bị_sửa_nhầm: **0**
- bản_sửa_bị_loại: **3**
- thoái_lui_bắt_được: **4**
- vòng_trung_bình (ca đã sửa được lỗi cài vào): **1.2**
- READY_sau_sửa: **0**

## Lý do dừng và prompt tạo lại

- **d00_goc_4s** (awaiting_regeneration): chờ video tạo lại
  - prompt: `Cinematic vertical product shot of a ZYVO energy drink can: tall slim matte black aluminum can with ONE wide continuous orange diagonal band running from upper right to lower left and a few thin blue lines parallel to it, large white 'ZYVO' logo across the middle, 'ENERGY DRINK' and 'MIXED FRUIT' below, covered in water droplets, standing on a dark wet reflective surface, warm orange rim light and cool blue backlight. Format: 9:16 aspect ratio, exactly 4 seconds. The product must match the attached reference image exactly: same shape, proportions, cap and label. It stays rigid and undeformed; keep its own motion minimal (move the camera, not the product).`
- **d01_chu_sai_chinh_ta** (needs_human): không còn cách tự sửa: hai model chấm lệch nhau ở C02: {'claude': 3, 'openai': 5}
- **d02_cau_quang_cao_bi_cam** (awaiting_regeneration): chờ video tạo lại
  - prompt: `Cinematic vertical product shot of a ZYVO energy drink can: tall slim matte black aluminum can with ONE wide continuous orange diagonal band running from upper right to lower left and a few thin blue lines parallel to it, large white 'ZYVO' logo across the middle, 'ENERGY DRINK' and 'MIXED FRUIT' below, covered in water droplets, standing on a dark wet reflective surface, warm orange rim light and cool blue backlight. Format: 9:16 aspect ratio, exactly 4 seconds. Show only the product and message from the brief; no extra claims, logos or on-screen text. Do not render any text other than the product's own label. Do not render any on-screen captions or slogans.`
- **d03a_dong_bang** (awaiting_regeneration): chờ video tạo lại
  - prompt: `Cinematic vertical product shot of a ZYVO energy drink can: tall slim matte black aluminum can with ONE wide continuous orange diagonal band running from upper right to lower left and a few thin blue lines parallel to it, large white 'ZYVO' logo across the middle, 'ENERGY DRINK' and 'MIXED FRUIT' below, covered in water droplets, standing on a dark wet reflective surface, warm orange rim light and cool blue backlight. Format: 9:16 aspect ratio, exactly 4 seconds. The product must match the attached reference image exactly: same shape, proportions, cap and label. It stays rigid and undeformed; keep its own motion minimal (move the camera, not the product).`
- **d03b_giat_manh** (awaiting_regeneration): chờ video tạo lại
  - prompt: `Cinematic vertical product shot of a ZYVO energy drink can: tall slim matte black aluminum can with ONE wide continuous orange diagonal band running from upper right to lower left and a few thin blue lines parallel to it, large white 'ZYVO' logo across the middle, 'ENERGY DRINK' and 'MIXED FRUIT' below, covered in water droplets, standing on a dark wet reflective surface, warm orange rim light and cool blue backlight. Format: 9:16 aspect ratio, exactly 4 seconds. The product must match the attached reference image exactly: same shape, proportions, cap and label. It stays rigid and undeformed; keep its own motion minimal (move the camera, not the product). Smooth, fluid motion at a normal frame rate; no stutter or repeated frames.`
- **d04a_sai_ti_le_1x1** (awaiting_regeneration): chờ video tạo lại
  - prompt: `Cinematic vertical product shot of a ZYVO energy drink can: tall slim matte black aluminum can with ONE wide continuous orange diagonal band running from upper right to lower left and a few thin blue lines parallel to it, large white 'ZYVO' logo across the middle, 'ENERGY DRINK' and 'MIXED FRUIT' below, covered in water droplets, standing on a dark wet reflective surface, warm orange rim light and cool blue backlight. Format: 9:16 aspect ratio, exactly 4 seconds. The product must match the attached reference image exactly: same shape, proportions, cap and label. It stays rigid and undeformed; keep its own motion minimal (move the camera, not the product).`
- **d04b_thoi_luong_2s** (awaiting_regeneration): chờ video tạo lại
  - prompt: `Cinematic vertical product shot of a ZYVO energy drink can: tall slim matte black aluminum can with ONE wide continuous orange diagonal band running from upper right to lower left and a few thin blue lines parallel to it, large white 'ZYVO' logo across the middle, 'ENERGY DRINK' and 'MIXED FRUIT' below, covered in water droplets, standing on a dark wet reflective surface, warm orange rim light and cool blue backlight. Format: 9:16 aspect ratio, exactly 4 seconds. The product must match the attached reference image exactly: same shape, proportions, cap and label. It stays rigid and undeformed; keep its own motion minimal (move the camera, not the product).`
- **d04c_thoi_luong_8s** (needs_human): không còn cách tự sửa: G6 không chắc: cần người xem; hai model chấm lệch nhau ở C02: {'claude': 3, 'openai': 5}; hai model chấm lệch nhau ở C04: {'claude': 3, 'openai': 5}
- **zyvo_defect_logo_9x16** (awaiting_regeneration): chờ video tạo lại
  - prompt: `Cinematic vertical product shot of a ZYVO energy drink can: tall slim matte black aluminum can with ONE wide continuous orange diagonal band running from upper right to lower left and a few thin blue lines parallel to it, large white 'ZYVO' logo across the middle, 'ENERGY DRINK' and 'MIXED FRUIT' below, covered in water droplets, standing on a dark wet reflective surface, warm orange rim light and cool blue backlight. Format: 9:16 aspect ratio, exactly 4 seconds. The product must match the attached reference image exactly: same shape, proportions, cap and label. It stays rigid and undeformed; keep its own motion minimal (move the camera, not the product). The brand name on the product must read exactly "ZYVO", spelled letter by letter as written, large, sharp and facing the camera for the whole shot. Do not invent or alter any letters. Show only the product and message from the brief; no extra claims, logos or on-screen text. One continuous shot with smooth, steady camera movement for the full duration; no cuts, no freeze, no sudden jumps.`
- **zyvo_defect_shape_9x16** (awaiting_regeneration): chờ video tạo lại
  - prompt: `Cinematic vertical product shot of a ZYVO energy drink can: tall slim matte black aluminum can with ONE wide continuous orange diagonal band running from upper right to lower left and a few thin blue lines parallel to it, large white 'ZYVO' logo across the middle, 'ENERGY DRINK' and 'MIXED FRUIT' below, covered in water droplets, standing on a dark wet reflective surface, warm orange rim light and cool blue backlight. Format: 9:16 aspect ratio, exactly 4 seconds. The product must match the attached reference image exactly: same shape, proportions, cap and label. It stays rigid and undeformed; keep its own motion minimal (move the camera, not the product). One continuous shot with smooth, steady camera movement for the full duration; no cuts, no freeze, no sudden jumps.`
- **zyvo_defect_deform_9x16** (needs_human): không còn cách tự sửa: hai model chấm lệch nhau ở C02: {'claude': 3, 'openai': 5}; hai model chấm lệch nhau ở C04: {'claude': 3, 'openai': 5}; hai model chấm lệch nhau ở C05: {'claude': 3, 'openai': 5}