"""
Lọc nâng cao đơn hàng (khung "Lọc nâng cao" ở trang Quản lý đơn hàng) và danh sách đơn phân trang.

Quy tắc ghép điều kiện:
    thời gian VÀ (mục 1 [VÀ / HOẶC] mục 2 [VÀ / HOẶC] ...)
- Thời gian (ngày hẹn lấy / ngày đặt) luôn nối VÀ.
- Chọn nhiều giá trị trong một mục (VD: Tiền mặt, Momo) là HOẶC: payment_method IN ('COD', 'Momo').
- Giữa các mục còn lại (thanh toán, mã đơn, bánh, tổng tiền) nối VÀ hoặc HOẶC theo công tắc `mode`.
VD: Tháng này + (Momo HOẶC Tổng tiền > 500000)
    -> pickup_time trong tháng AND (payment_method IN ('Momo') OR final_cost > 500000)
"""
# math.ceil: làm tròn lên khi tính số trang
import math
# re: tách chuỗi tìm nhanh theo dấu phẩy / chấm phẩy
import re
# Đổi ngày thành mốc giờ khi lọc thời gian
from datetime import datetime, time, timedelta
# Khai báo kiểu
from typing import Tuple
# Các hàm ghép điều kiện SQL: AND, CASE, hàm SQL, OR
from sqlalchemy import and_, case, func, or_
# Phiên CSDL
from sqlalchemy.orm import Session
# Model đơn, CTHĐ và danh sách trạng thái đơn
from thesweets_common.models.order import Order, OrderDetail, ORDER_STATUSES
# Model bánh (lọc theo tên bánh)
from thesweets_common.models.product import Product
# Model khách (tìm nhanh theo SĐT tài khoản khách)
from thesweets_common.models.user import Customer
# Schema body danh sách và các ô lọc nâng cao
from app.schemas.admin.order import AdminOrderFilters, AdminOrderQueryIn
# Các trạng thái đang xử lý và câu SELECT đơn có nạp sẵn quan hệ
from app.services.admin.order_service import ACTIVE_STATUSES, AdminOrderService
# escape_like: thoát ký tự % _ khi tìm LIKE; fold_d: coi đ như d khi tìm
from app.services.pagination import escape_like, fold_d
# Múi giờ Việt Nam (tính "hôm nay")
from app.services.client.order_service import VN_TZ

# Cột ngày được phép lọc: client chỉ chọn được 1 trong 2 cột này, không gửi tên cột tùy ý
DATE_COLUMNS = {"pickup_time": Order.pickup_time, "order_date": Order.order_date}

def _compare(column, op: str, value):
    """Biểu thức so sánh cột với giá trị theo phép `=`, `>`, `<`, `>=`, `<=`."""
    # Tra bảng: phép -> biểu thức SQL tương ứng
    return {
        "=": column == value,
        ">": column > value, ">=": column >= value,
        "<": column < value, "<=": column <= value,
    }[op]

def _contains(column, text: str):
    """Cột chứa chuỗi `text`: LIKE '%text%' (đã thoát % và _ người dùng gõ)."""
    return column.like(f"%{escape_like(text)}%", escape="\\")

def _cost_expr(f: AdminOrderFilters):
    """Điều kiện tổng tiền: "từ ... đến ..." hoặc so với một giá trị; không nhập gì thì None."""
    # Kiểu "Trong khoảng": từ cost_from đến cost_to, được để trống một đầu
    if f.cost_op == "range":
        parts = []
        if f.cost_from is not None:
            parts.append(Order.final_cost >= f.cost_from)
        if f.cost_to is not None:
            parts.append(Order.final_cost <= f.cost_to)
        # Hai đầu của khoảng cùng thuộc một mục nên luôn nối VÀ
        return and_(*parts) if parts else None
    # Các phép còn lại: so tổng tiền với một giá trị
    if f.cost_value is None:
        return None
    return _compare(Order.final_cost, f.cost_op, f.cost_value)

def build_where(f: AdminOrderFilters) -> list:
    """Đổi các ô lọc nâng cao thành danh sách điều kiện WHERE (các phần tử nối VÀ với nhau)."""
    where = []

    # ===== 1. Thời gian: luôn VÀ =====
    # Cột ngày đang chọn: ngày hẹn lấy hoặc ngày đặt
    column = DATE_COLUMNS[f.date_field]
    # Từ ngày: từ 00:00 của ngày đó
    if f.date_from:
        where.append(column >= datetime.combine(f.date_from, time.min))
    # Đến ngày: trước 00:00 ngày hôm sau, để lấy đủ giờ phút của ngày cuối
    if f.date_to:
        where.append(column < datetime.combine(f.date_to + timedelta(days=1), time.min))

    # ===== 2. Mỗi mục còn lại thành 1 điều kiện =====
    sections = []
    # Chọn nhiều hình thức thanh toán = HOẶC: payment_method IN (...)
    if f.methods:
        sections.append(Order.payment_method.in_(f.methods))
    # Chọn nhiều tình trạng thanh toán = HOẶC: payment_status IN (...)
    if f.pay_status:
        sections.append(Order.payment_status.in_(f.pay_status))
    # Mã đơn chứa chuỗi đã nhập
    if f.code:
        sections.append(_contains(Order.order_code, f.code))
    # Đơn có ít nhất một bánh tên chứa chuỗi đã nhập: EXISTS (SELECT ... FROM order_detail JOIN product ...)
    if f.product:
        sections.append(Order.details.any(OrderDetail.product.has(_contains(Product.product_name, f.product))))
    # Tổng tiền
    cost = _cost_expr(f)
    if cost is not None:
        sections.append(cost)

    # ===== 3. Giữa các mục: VÀ hoặc HOẶC theo công tắc =====
    if sections:
        where.append(and_(*sections) if f.mode == "all" else or_(*sections))
    return where

# ===================== Danh sách đơn phân trang (màn hình Quản lý đơn hàng) =====================

# Tìm nhanh tối đa 20 giá trị một lần
MAX_SEARCH_TERMS = 20

def _quick_search(keyword: str):
    """
    Ô tìm nhanh. Gõ nhiều giá trị cách nhau dấu phẩy (hoặc chấm phẩy) để tra nhiều đơn cùng lúc:
    "DH001, DH005, 0903998877" -> đơn khớp giá trị 1 HOẶC giá trị 2 HOẶC giá trị 3.
    """
    # Tách theo , hoặc ; bỏ khoảng trắng, bỏ giá trị rỗng, lấy tối đa 20 giá trị
    terms = [t.strip() for t in re.split(r"[,;]", keyword) if t.strip().lstrip("#")][:MAX_SEARCH_TERMS]
    # Nối các giá trị bằng OR; không có giá trị nào thì None (không lọc)
    return or_(*(_search_term(t) for t in terms)) if terms else None

def _search_term(keyword: str):
    """Một giá trị tìm kiếm: mã đơn, tên người nhận (không dấu cũng được), SĐT người nhận / SĐT tài khoản khách"""
    # Bỏ dấu # đầu, đổi đ -> d để gõ "dao" vẫn ra "Đào"
    text = keyword.strip().lstrip("#").replace("đ", "d").replace("Đ", "D")
    # Mẫu LIKE '%giá trị%'
    pattern = f"%{escape_like(text)}%"
    # Khớp mã đơn hoặc tên người nhận
    conds = [
        Order.order_code.like(pattern, escape="\\"),
        fold_d(Order.recipient_name).like(pattern, escape="\\"),
    ]
    # Bỏ khoảng trắng để xét có phải SĐT không
    digits = re.sub(r"\s+", "", text)
    # Toàn chữ số thì tìm thêm theo SĐT người nhận và SĐT tài khoản khách
    if digits.isdigit():
        phone = f"%{digits}%"
        conds += [Order.recipient_phone.like(phone), Order.customer.has(Customer.phone.like(phone))]
    # Khớp 1 trong các điều kiện trên là được
    return or_(*conds)

class AdminOrderListService:
    @staticmethod
    def page(db: Session, q: AdminOrderQueryIn) -> Tuple[list, dict]:
        """
        Một trang đơn hàng + số đơn từng tab, tất cả tính ở CSDL (không tải toàn bộ đơn lên trình duyệt).
        Không tìm kiếm và không chọn thời gian: đơn đang xử lý hiện đủ, đơn Hoàn tất / Đã hủy chỉ lấy các đơn
        xong trong hôm nay (theo thời điểm cập nhật cuối) — đúng nhu cầu ca làm việc & đối soát cuối ngày.
        """
        # Danh sách điều kiện WHERE (nối VÀ với nhau), bắt đầu bằng các điều kiện lọc nâng cao
        where = build_where(q.filters)
        # Biểu thức tìm nhanh (None nếu ô tìm nhanh trống)
        search = _quick_search(q.keyword or "")
        # Từ khóa thật sự dùng (rỗng nếu không tìm nhanh)
        keyword = (q.keyword or "").strip() if search is not None else ""
        # Có tìm nhanh thì thêm vào WHERE
        if search is not None:
            where.append(search)

        # Không tìm nhanh và không lọc theo ngày -> đơn đã xong chỉ lấy của hôm nay
        finished_today_only = not keyword and not (q.filters.date_from or q.filters.date_to)
        if finished_today_only:
            # 00:00 hôm nay theo giờ Việt Nam
            today = datetime.combine(datetime.now(VN_TZ).date(), time.min)
            # Đơn đang xử lý HOẶC đơn cập nhật từ hôm nay
            where.append(or_(Order.status.in_(ACTIVE_STATUSES), Order.updated_at >= today))

        # Số đơn từng tab: SELECT status, COUNT(*) ... GROUP BY status
        by_status = dict(
            db.query(Order.status, func.count(Order.order_id)).filter(*where).group_by(Order.status).all()
        )
        # Tab "Tất cả" = tổng mọi trạng thái; trạng thái không có đơn thì 0
        counts = {"all": sum(by_status.values()), **{s: by_status.get(s, 0) for s in ORDER_STATUSES}}

        # Tổng số đơn của tab đang chọn
        total = counts[q.tab]
        # Tổng số trang (ít nhất 1)
        total_pages = max(1, math.ceil(total / q.page_size))
        # Trang yêu cầu vượt quá số trang thì về trang cuối
        page = min(q.page, total_pages)

        # SELECT đơn (nạp sẵn CTHĐ, log, khách...) với các điều kiện WHERE ở trên
        query = AdminOrderService.list_query(db).filter(*where)
        # Không phải tab "Tất cả" thì lọc thêm theo trạng thái của tab
        if q.tab != "all":
            query = query.filter(Order.status == q.tab)
        # Đơn đang xử lý lên trước, trong mỗi nhóm đơn mới nhất lên trước
        # CASE WHEN status IN (đang xử lý) THEN 0 ELSE 1 END
        active_first = case((Order.status.in_(ACTIVE_STATUSES), 0), else_=1)
        items = (
            query.order_by(active_first, Order.order_id.desc())   # sắp: đang xử lý trước, mới nhất trước
            .offset((page - 1) * q.page_size)                     # bỏ qua các đơn của trang trước
            .limit(q.page_size)                                   # lấy đúng số đơn của 1 trang
            .all()
        )
        # Thông tin phân trang trả kèm
        meta = {
            "total": total, "page": page, "page_size": q.page_size, "total_pages": total_pages,
            "counts": counts, "finished_today_only": finished_today_only,
        }
        # Trả về (các đơn của trang, thông tin phân trang)
        return items, meta
