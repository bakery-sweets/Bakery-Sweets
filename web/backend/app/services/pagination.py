"""Tiện ích phân trang & tìm kiếm dùng chung cho các danh sách quản trị (đơn hàng, phiếu nhập, tài khoản)."""
import math
from typing import Tuple
from sqlalchemy import func

def page_window(total: int, page: int, page_size: int) -> Tuple[int, int, int]:
    """Tính (trang thực tế, tổng số trang, offset); trang vượt quá số trang thì về trang cuối."""
    total_pages = max(1, math.ceil(total / page_size))
    page = min(max(page, 1), total_pages)
    return page, total_pages, (page - 1) * page_size

def escape_like(value: str) -> str:
    """Thoát các ký tự đặc biệt của LIKE (`%`, `_`, dấu gạch ngược) trong chuỗi người dùng gõ."""
    # % và _ là ký tự đại diện của LIKE: thoát đi để tìm đúng chữ người dùng gõ
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

def fold_d(expr):
    """Đổi đ/Đ thành d/D: collation của CSDL đã bỏ qua dấu (ễ = e) nhưng coi đ khác d"""
    return func.replace(func.replace(expr, "đ", "d"), "Đ", "D")

def like_pattern(keyword: str) -> str:
    """Mẫu LIKE '%từ khóa%' (bỏ dấu # đầu, đ -> d để so với cột đã fold_d)"""
    text = keyword.strip().lstrip("#").replace("đ", "d").replace("Đ", "D")
    return f"%{escape_like(text)}%"
