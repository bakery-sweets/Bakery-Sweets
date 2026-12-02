"""
Tìm kiếm nâng cao đơn hàng: ghép nhiều điều kiện "trường - phép so sánh - giá trị" bằng AND / OR.

Thứ tự ưu tiên giống SQL: AND trước OR.
    A AND B OR C AND D   ->   (A AND B) OR (C AND D)
Cách làm: cắt dãy điều kiện tại mỗi chữ OR thành các nhóm; trong nhóm nối AND, giữa các nhóm nối OR.
"""
import math
import re
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from typing import List, Tuple
from sqlalchemy import and_, case, func, not_, or_
from sqlalchemy.orm import Session
from app.core.exceptions import BadRequestError
from thesweets_common.models.order import Order, OrderDetail, ORDER_STATUSES, PAYMENT_METHODS
from thesweets_common.models.product import Product
from thesweets_common.models.user import Customer
from app.schemas.admin.order import AdminOrderQueryIn, OrderSearchCondition
from app.services.admin.order_service import ACTIVE_STATUSES, AdminOrderService
from app.services.client.order_service import VN_TZ

TEXT_OPS = {"=", "!=", "contains", "not_contains", "starts_with"}
COMPARE_OPS = {"=", "!=", ">", ">=", "<", "<="}
ENUM_OPS = {"=", "!=", "in"}

# Trường được phép tìm -> (cột, kiểu). Chỉ cho tìm trên danh sách này, không nhận tên cột tùy ý từ client
TEXT_FIELDS = {
    "order_code": Order.order_code,
    "recipient_name": Order.recipient_name,
    "recipient_phone": Order.recipient_phone,
}
ENUM_FIELDS = {
    "status": (Order.status, ORDER_STATUSES),
    "payment_method": (Order.payment_method, PAYMENT_METHODS),
    "payment_status": (Order.payment_status, ("Unpaid", "Paid", "Refunded")),
}
NUMBER_FIELDS = {"final_cost": Order.final_cost, "total_quantity": Order.total_quantity}
DATE_FIELDS = {"order_date": Order.order_date, "pickup_time": Order.pickup_time}

# Từ khóa: khớp một trong ba cột mã đơn, tên người nhận, SĐT người nhận
KEYWORD_COLUMNS = (Order.order_code, Order.recipient_name, Order.recipient_phone)

FIELD_LABELS = {
    "keyword": "Từ khóa", "order_code": "Mã đơn", "recipient_name": "Tên người nhận", "recipient_phone": "SĐT người nhận",
    "product_name": "Tên bánh", "status": "Trạng thái", "payment_method": "Hình thức thanh toán",
    "payment_status": "Thanh toán", "final_cost": "Tổng tiền", "total_quantity": "Số lượng bánh",
    "order_date": "Ngày đặt", "pickup_time": "Ngày lấy bánh",
}

def _escape_like(value: str) -> str:
    # % và _ là ký tự đại diện của LIKE: thoát đi để tìm đúng chữ người dùng gõ
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

def _text_expr(column, op: str, value: str):
    """Điều kiện trên cột chữ. Collation utf8mb4_unicode_ci của CSDL đã không phân biệt hoa thường"""
    if op in ("=", "!="):
        expr = column == value
    elif op == "starts_with":
        expr = column.like(f"{_escape_like(value)}%", escape="\\")
    else:  # contains / not_contains
        expr = column.like(f"%{_escape_like(value)}%", escape="\\")
    return not_(expr) if op in ("!=", "not_contains") else expr

def _compare(column, op: str, value):
    return {
        "=": column == value, "!=": column != value,
        ">": column > value, ">=": column >= value,
        "<": column < value, "<=": column <= value,
    }[op]

def _date_expr(column, op: str, d: date):
    """Cột kiểu DATETIME so với một NGÀY: '= 05/10' nghĩa là trong khoảng [05/10 00:00, 06/10 00:00)"""
    start = datetime.combine(d, time.min)
    end = start + timedelta(days=1)
    return {
        "=": and_(column >= start, column < end),
        "!=": or_(column < start, column >= end),
        ">": column >= end,
        ">=": column >= start,
        "<": column < start,
        "<=": column < end,
    }[op]

def _condition_expr(c: OrderSearchCondition):
    label = FIELD_LABELS[c.field]

    def check_op(allowed: set):
        if c.op not in allowed:
            raise BadRequestError(f"Phép so sánh \"{c.op}\" không dùng được cho \"{label}\"")

    # Phép "in" nhận danh sách giá trị, các phép khác nhận một giá trị
    if c.op == "in":
        check_op(ENUM_OPS if c.field in ENUM_FIELDS else set())
        values = [v.strip() for v in c.value] if isinstance(c.value, list) else []
        if not values or not all(values):
            raise BadRequestError(f"Chưa chọn giá trị nào cho \"{label}\"")
        column, allowed = ENUM_FIELDS[c.field]
        wrong = [v for v in values if v not in allowed]
        if wrong:
            raise BadRequestError(f"\"{wrong[0]}\" không phải giá trị hợp lệ của \"{label}\"")
        return column.in_(values)   # WHERE status IN ('Completed', 'Processing') = status = A OR status = B

    if isinstance(c.value, list):
        raise BadRequestError(f"\"{label}\" chỉ nhận một giá trị")
    value = c.value.strip()
    if not value:
        raise BadRequestError(f"Chưa nhập giá trị cho điều kiện \"{label}\"")

    if c.field == "keyword":
        check_op(TEXT_OPS)
        positive = {"!=": "=", "not_contains": "contains"}.get(c.op, c.op)
        expr = or_(*(_text_expr(col, positive, value) for col in KEYWORD_COLUMNS))
        return not_(expr) if positive != c.op else expr

    if c.field in TEXT_FIELDS:
        check_op(TEXT_OPS)
        return _text_expr(TEXT_FIELDS[c.field], c.op, value)

    if c.field == "product_name":
        # Đơn có ít nhất một món thỏa điều kiện: EXISTS (SELECT ... FROM order_detail JOIN product ...)
        check_op(TEXT_OPS)
        positive = {"!=": "=", "not_contains": "contains"}.get(c.op, c.op)
        expr = Order.details.any(OrderDetail.product.has(_text_expr(Product.product_name, positive, value)))
        return not_(expr) if positive != c.op else expr

    if c.field in ENUM_FIELDS:
        check_op(ENUM_OPS)
        column, allowed = ENUM_FIELDS[c.field]
        if value not in allowed:
            raise BadRequestError(f"\"{value}\" không phải giá trị hợp lệ của \"{label}\"")
        return _compare(column, c.op, value)

    if c.field in NUMBER_FIELDS:
        check_op(COMPARE_OPS)
        try:
            number = Decimal(value.replace(".", "").replace(",", "")) if c.field == "final_cost" else int(value)
        except (InvalidOperation, ValueError):
            raise BadRequestError(f"\"{label}\" phải là số")
        return _compare(NUMBER_FIELDS[c.field], c.op, number)

    # Ngày
    check_op(COMPARE_OPS)
    try:
        d = date.fromisoformat(value)
    except ValueError:
        raise BadRequestError(f"\"{label}\" phải là ngày dạng YYYY-MM-DD")
    return _date_expr(DATE_FIELDS[c.field], c.op, d)

def build_where(conditions: List[OrderSearchCondition]):
    """Ghép các điều kiện thành 1 biểu thức WHERE: AND trong nhóm, OR giữa các nhóm"""
    groups: List[list] = []
    for i, c in enumerate(conditions):
        expr = _condition_expr(c)
        if i == 0 or c.join == "or":
            groups.append([expr])     # OR: mở nhóm mới
        else:
            groups[-1].append(expr)   # AND: thêm vào nhóm hiện tại
    return or_(*(and_(*g) for g in groups))

class AdminOrderSearchService:
    @staticmethod
    def search(db: Session, conditions: List[OrderSearchCondition]) -> List[Order]:
        return (
            AdminOrderService.list_query(db)
            .filter(build_where(conditions))
            .order_by(Order.order_id.desc())
            .all()
        )


# ===================== Danh sách đơn phân trang (màn hình Quản lý đơn hàng) =====================

FINISHED_STATUSES = ("Completed", "Cancelled")
TIME_FIELDS = {"order_date", "pickup_time"}

def _fold_d(expr):
    """Đổi đ/Đ thành d/D: collation của CSDL đã bỏ qua dấu (ễ = e) nhưng coi đ khác d"""
    return func.replace(func.replace(expr, "đ", "d"), "Đ", "D")

def _quick_search(keyword: str):
    """Ô tìm nhanh: mã đơn, tên người nhận (không dấu cũng được), SĐT người nhận / SĐT tài khoản khách"""
    text = keyword.strip().lstrip("#").replace("đ", "d").replace("Đ", "D")
    pattern = f"%{_escape_like(text)}%"
    conds = [
        Order.order_code.like(pattern, escape="\\"),
        _fold_d(Order.recipient_name).like(pattern, escape="\\"),
    ]
    digits = re.sub(r"\s+", "", text)
    if digits.isdigit():
        phone = f"%{digits}%"
        conds += [Order.recipient_phone.like(phone), Order.customer.has(Customer.phone.like(phone))]
    return or_(*conds)

class AdminOrderListService:
    @staticmethod
    def page(db: Session, q: AdminOrderQueryIn) -> Tuple[list, dict]:
        """
        Một trang đơn hàng + số đơn từng tab, tất cả tính ở CSDL (không tải toàn bộ đơn lên trình duyệt).
        Không tìm kiếm và không chọn thời gian: đơn đang xử lý hiện đủ, đơn Hoàn tất / Đã hủy chỉ lấy các đơn
        xong trong hôm nay (theo thời điểm cập nhật cuối) — đúng nhu cầu ca làm việc & đối soát cuối ngày.
        """
        where = []
        if q.conditions:
            where.append(build_where(q.conditions))
        keyword = (q.keyword or "").strip()
        if keyword:
            where.append(_quick_search(keyword))

        finished_today_only = not keyword and not any(c.field in TIME_FIELDS for c in q.conditions)
        if finished_today_only:
            today = datetime.combine(datetime.now(VN_TZ).date(), time.min)
            where.append(or_(Order.status.in_(ACTIVE_STATUSES), Order.updated_at >= today))

        # Số đơn từng tab: SELECT status, COUNT(*) ... GROUP BY status
        by_status = dict(
            db.query(Order.status, func.count(Order.order_id)).filter(*where).group_by(Order.status).all()
        )
        counts = {"all": sum(by_status.values()), **{s: by_status.get(s, 0) for s in ORDER_STATUSES}}

        total = counts[q.tab]
        total_pages = max(1, math.ceil(total / q.page_size))
        page = min(q.page, total_pages)

        query = AdminOrderService.list_query(db).filter(*where)
        if q.tab != "all":
            query = query.filter(Order.status == q.tab)
        # Đơn đang xử lý lên trước, trong mỗi nhóm đơn mới nhất lên trước
        active_first = case((Order.status.in_(ACTIVE_STATUSES), 0), else_=1)
        items = (
            query.order_by(active_first, Order.order_id.desc())
            .offset((page - 1) * q.page_size)
            .limit(q.page_size)
            .all()
        )
        meta = {
            "total": total, "page": page, "page_size": q.page_size, "total_pages": total_pages,
            "counts": counts, "finished_today_only": finished_today_only,
        }
        return items, meta
