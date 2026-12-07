# ===== Router Quản lý đơn hàng (admin + nhân viên) =====
# Lớp nhận request: đọc dữ liệu gửi lên, kiểm tra quyền, gọi service, đóng gói kết quả trả về.
# Không có db.query / db.commit ở đây: mọi truy vấn và quy tắc nằm trong service.

# Decimal: kiểu số tiền chính xác (không sai số như float)
from decimal import Decimal
# List, Optional: khai báo kiểu cho tham số và dữ liệu trả về
from typing import List, Optional
# APIRouter: nhóm các API; Depends: tiêm phụ thuộc (session CSDL, người đăng nhập); Query: tham số trên URL
from fastapi import APIRouter, Depends, Query, status as http_status
# Session: phiên làm việc với CSDL
from sqlalchemy.orm import Session
# get_db: mở session cho mỗi request; get_current_staff: chỉ cho admin / nhân viên gọi
from app.api.deps import get_db, get_current_staff
# file_response: trả file về trình duyệt để tải; PDF: kiểu nội dung application/pdf
from app.api.files import file_response, PDF
# Model người dùng (tài khoản đang đăng nhập)
from thesweets_common.models.user import User
# Service xử lý nghiệp vụ đơn hàng: đổi trạng thái, xác nhận thanh toán, tạo đơn tại quầy
from app.services.admin.order_service import AdminOrderService
# Service danh sách đơn: lọc theo tab, tìm nhanh, lọc nâng cao AND / OR, phân trang
from app.services.admin.order_search_service import AdminOrderListService
# Service xuất PDF (hóa đơn bán hàng)
from app.services.export.pdf_service import PdfExportService
# Đổi kết quả áp mã giảm giá thành dạng trả về (tiền giảm, tiền còn lại)
from app.services.client.promotion_service import to_apply_response
# Các schema (DTO): định nghĩa dữ liệu vào / ra của từng API
from app.schemas.admin.order import (
    AdminOrderOut,               # 1 đơn hàng trả về
    AdminOrderDetailOut,         # 1 dòng chi tiết hóa đơn (CTHĐ) trả về
    AdminOrderStatusLogOut,      # 1 dòng lịch sử trạng thái trả về
    AdminOrderStatusUpdate,      # body đổi trạng thái: {status, note}
    AdminOrderPaymentConfirm,    # body xác nhận thanh toán: {note}
    AdminOrderCreate,            # body tạo đơn tại quầy
    AdminCustomerLookupOut,      # kết quả tra khách theo SĐT
    AdminVoucherCheckIn,         # body tính thử mã giảm giá
    AdminVoucherCheckOut,        # kết quả tính thử mã giảm giá
    AdminOrderQueryIn,           # body lấy danh sách: tab, trang, từ khóa, điều kiện lọc
    AdminOrderPageOut,           # 1 trang đơn hàng + số đơn từng tab
)
# Schema bánh (dùng cho danh sách bánh khi tạo đơn)
from app.schemas.admin.product import AdminProductOut
# Khung trả về chung {success, message, data}
from app.schemas.common import ResponseBase

# Tạo router; app/api/admin/api.py gắn router này vào tiền tố /orders (đầy đủ: /api/admin/orders)
router = APIRouter()

def _to_order_out(o) -> AdminOrderOut:
    """Đổi `Order` thành `AdminOrderOut`: chi tiết, lịch sử trạng thái, voucher, trạng thái kế tiếp hợp lệ."""
    # Đổi từng dòng CTHĐ của đơn thành AdminOrderDetailOut
    details_out = [
        AdminOrderDetailOut(
            product_id=d.product_id,
            # Tên bánh lấy qua quan hệ product; bánh không còn thì để rỗng
            product_name=d.product.product_name if d.product else "",
            size_id=d.size_id,
            # Tên size lấy qua quan hệ size
            size_name=d.size.size_name if d.size else "",
            quantity=d.quantity,
            # Giá bán lúc mua (đã lưu trong CTHĐ, không lấy giá hiện tại)
            price=d.price,
            # Giá gốc trước ưu đãi sản phẩm
            original_price=d.original_price,
            # Thành tiền của dòng = đơn giá x số lượng
            total_price=d.price * d.quantity,
            note=d.note,
        )
        # Lặp qua mọi dòng CTHĐ của đơn
        for d in o.details
    ]
    # Đổi lịch sử trạng thái thành AdminOrderStatusLogOut
    logs_out = [
        AdminOrderStatusLogOut(
            log_id=log.log_id,
            old_status=log.old_status,     # trạng thái trước
            new_status=log.new_status,     # trạng thái sau
            changed_by=log.changed_by,     # SĐT người đổi
            note=log.note,                 # ghi chú / lý do hủy
            changed_at=log.changed_at,     # thời điểm đổi
        )
        # Sắp theo log_id tăng dần để hiện đúng thứ tự thời gian
        for log in sorted(o.status_logs, key=lambda log: log.log_id)
    ]
    # Lấy mã và tên khuyến mãi để hiển thị trên đơn
    promotion_code, promotion_name = AdminOrderService.promotion_display(o)
    # Mã giảm giá dùng 1 lần đã áp cho đơn (nếu có)
    voucher = o.single_use_voucher
    # Khách hàng của đơn
    customer = o.customer

    # Gói toàn bộ thông tin đơn vào AdminOrderOut để trả JSON
    return AdminOrderOut(
        order_id=o.order_id,
        order_code=o.order_code,
        customer_id=o.customer_id,
        # Họ tên khách = Họ + Tên; không có khách thì None
        customer_name=f"{customer.first_name} {customer.last_name}".strip() if customer else None,
        customer_phone=customer.phone if customer else None,
        recipient_name=o.recipient_name,
        recipient_phone=o.recipient_phone,
        pickup_time=o.pickup_time,
        notes=o.notes,
        promotion_id=o.promotion_id,
        promotion_code=promotion_code,
        promotion_name=promotion_name,
        voucher_code=voucher.code if voucher else None,
        total_quantity=o.total_quantity,
        total_cost=o.total_cost,                                # tổng tiền trước giảm
        discount_amount=o.discount_amount or Decimal("0"),      # tiền giảm, NULL thì 0
        final_cost=o.final_cost,                                # tiền khách phải trả
        status=o.status,
        payment_method=o.payment_method,
        payment_status=o.payment_status,
        order_date=o.order_date,
        details=details_out,
        status_logs=logs_out,
        # Các trạng thái được phép chuyển tới từ trạng thái hiện tại
        next_statuses=AdminOrderService.next_statuses(o),
    )

# POST /api/admin/orders/query: lấy 1 trang danh sách đơn
@router.post("/query", response_model=ResponseBase[AdminOrderPageOut], summary="Danh sách đơn hàng phân trang (tab, tìm nhanh, lọc nâng cao)")
def query_orders(
    data: AdminOrderQueryIn,                     # body: tab, page, keyword, filters (các ô lọc nâng cao)
    db: Session = Depends(get_db),               # session CSDL của request
    staff: User = Depends(get_current_staff),    # chỉ admin / nhân viên, sai thì 401 / 403
):
    """Lọc đơn theo tab, từ khóa nhanh và điều kiện VÀ/HOẶC; có phân trang (admin và nhân viên)."""
    # Gọi service: trả về các đơn của trang hiện tại và thông tin phân trang
    items, meta = AdminOrderListService.page(db, data)
    # Đổi từng đơn sang AdminOrderOut, gộp với thông tin phân trang rồi trả về
    return ResponseBase(data=AdminOrderPageOut(items=[_to_order_out(o) for o in items], **meta))

# ===== Tạo đơn tại quầy (POS) — các route tĩnh phải khai báo trước "/{order_id}" =====

# GET /api/admin/orders/catalog: danh sách bánh để chọn khi tạo đơn
@router.get("/catalog", response_model=ResponseBase[List[AdminProductOut]], summary="Danh sách bánh đang bán để tạo đơn tại quầy")
def pos_catalog(
    search: Optional[str] = Query(None),         # ?search=... tìm theo tên bánh (không bắt buộc)
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    """Danh sách bánh đang bán kèm giá và tồn kho để nhân viên chọn khi tạo đơn tại quầy."""
    # Gọi service lấy bánh đang bán, giá đã trừ ưu đãi, tồn kho thật
    return ResponseBase(data=AdminOrderService.pos_catalog(db, search=search))

# GET /api/admin/orders/customer-lookup?phone=...: tra khách theo SĐT
@router.get("/customer-lookup", response_model=ResponseBase[AdminCustomerLookupOut], summary="Tra cứu khách hàng theo số điện thoại")
def customer_lookup(
    phone: str = Query(..., description="Số điện thoại khách"),   # bắt buộc có SĐT
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    """Tra khách theo SĐT khi tạo đơn: tên, có tài khoản chưa, bị khóa không, số đơn đã đặt và đã hủy."""
    # Service trả về dict, ** bung dict thành các trường của AdminCustomerLookupOut
    return ResponseBase(data=AdminCustomerLookupOut(**AdminOrderService.lookup_customer(db, phone)))

# POST /api/admin/orders/voucher-check: tính thử mã giảm giá (chỉ xem trước, không ghi CSDL)
@router.post("/voucher-check", response_model=ResponseBase[AdminVoucherCheckOut], summary="Tính thử mức giảm của voucher cho đơn tại quầy")
def voucher_check(
    data: AdminVoucherCheckIn,                   # body: mã, tổng tiền đơn, SĐT khách
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    """Tính thử mức giảm của mã cho đơn tại quầy (lượt dùng tính theo SĐT khách); chỉ xem trước."""
    # Service kiểm tra mã còn hiệu lực, đủ điều kiện, rồi tính số tiền giảm; mã sai thì ném lỗi 400
    applied = AdminOrderService.check_voucher(db, data.voucher_code, data.order_amount, data.recipient_phone)
    # Đổi sang dạng trả về: tiền giảm và tiền còn lại
    r = to_apply_response(applied, data.order_amount)
    # Trả về kết quả tính thử
    return ResponseBase(
        message="Áp dụng mã khuyến mãi thành công",
        data=AdminVoucherCheckOut(
            kind=r.kind,                         # loại mã: chương trình khuyến mãi hay mã dùng 1 lần
            promotion_id=r.promotion_id,
            promotion_code=r.promotion_code,
            promotion_name=r.promotion_name,
            description=r.description,
            discount_amount=r.discount_amount,   # số tiền được giảm
            final_amount=r.final_amount,         # tiền còn lại sau giảm
        ),
    )

# POST /api/admin/orders: THÊM đơn (tạo đơn tại quầy / qua điện thoại)
@router.post("", response_model=ResponseBase[AdminOrderOut], status_code=http_status.HTTP_201_CREATED, summary="Nhân viên tạo đơn: khách gọi điện đặt bánh hoặc bán tại quầy")
def create_order(
    data: AdminOrderCreate,                      # body đã được schema kiểm tra (SĐT, tên, giờ hẹn...)
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),    # nhân viên đang tạo đơn (ghi vào log)
):
    """Nhân viên tạo đơn tại quầy hoặc qua điện thoại; server khóa tồn kho, tính lại giá và voucher."""
    # Gọi service tạo đơn: khóa kho, tính lại giá, áp mã, trừ kho, commit 1 lần
    order = AdminOrderService.create_order(db, data, staff)
    # Trả về đơn vừa tạo kèm thông báo có mã đơn (mã 201 Created)
    return ResponseBase(message=f"Đã tạo đơn hàng #{order.order_code}", data=_to_order_out(order))

# PATCH /api/admin/orders/{order_id}/status: SỬA trạng thái đơn (gồm cả hủy đơn)
@router.patch("/{order_id}/status", response_model=ResponseBase[AdminOrderOut], summary="Cập nhật trạng thái đơn hàng")
def update_order_status(
    order_id: int,                               # mã đơn lấy từ URL
    data: AdminOrderStatusUpdate,                # body {status, note}; status phải là 1 trong 5 trạng thái
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    """Đổi trạng thái đơn theo luồng cho phép; hủy đơn thì hoàn kho và trả mã dùng 1 lần."""
    # Gọi service đổi trạng thái; truyền SĐT nhân viên để ghi vào lịch sử
    order = AdminOrderService.update_status(db, order_id, data.status, staff.phone, data.note)
    # Trả về đơn sau khi đổi
    return ResponseBase(message="Cập nhật trạng thái đơn hàng thành công", data=_to_order_out(order))

# PATCH /api/admin/orders/{order_id}/payment: xác nhận đơn đã thanh toán
@router.patch("/{order_id}/payment", response_model=ResponseBase[AdminOrderOut], summary="Xác nhận đơn hàng đã thanh toán")
def confirm_order_payment(
    order_id: int,
    data: Optional[AdminOrderPaymentConfirm] = None,   # body không bắt buộc, chỉ có ghi chú
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    """Xác nhận đơn chưa hủy đã thanh toán, ghi log; trạng thái đơn giữ nguyên."""
    # Gọi service; không gửi body thì ghi chú là None
    order = AdminOrderService.confirm_payment(db, order_id, staff.phone, data.note if data else None)
    # Trả về đơn sau khi xác nhận
    return ResponseBase(message="Xác nhận thanh toán thành công", data=_to_order_out(order))

# GET /api/admin/orders/{order_id}/invoice: tải hóa đơn PDF
@router.get("/{order_id}/invoice", summary="Xuất hóa đơn bán hàng (PDF)")
def export_order_invoice(
    order_id: int,
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    """Xuất hóa đơn bán hàng của đơn ra file PDF để tải về."""
    # Lấy đơn theo id; không có thì 404
    order = AdminOrderService.get_by_id(db, order_id)
    # Tạo nội dung PDF rồi trả về thành file tải xuống, tên file theo mã đơn
    return file_response(PdfExportService.order_invoice(order), f"hoa-don-{order.order_code}.pdf", PDF)
