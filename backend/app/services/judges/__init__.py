"""Bộ chấm model thị giác. Mỗi bộ nhận cùng system prompt và cùng danh sách phần nội dung
(("text", str) | ("image", bytes_jpeg)) rồi trả (văn_bản_thô, mã_model_thực_tế)."""


class JudgeError(Exception):
    pass
