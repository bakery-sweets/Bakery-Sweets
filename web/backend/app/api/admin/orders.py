from decimal import Decimal
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status as http_status
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_staff
from app.api.files import file_response, PDF
from thesweets_common.models.user import User
from app.services.admin.order_service import AdminOrderService
from app.services.admin.order_search_service import AdminOrderListService, AdminOrderSearchService
from app.services.export.pdf_service import PdfExportService
from app.services.client.promotion_service import to_apply_response
from app.schemas.admin.order import (
    AdminOrderOut,
    AdminOrderDetailOut,
    AdminOrderStatusLogOut,
    AdminOrderStatusUpdate,
    AdminOrderPaymentConfirm,
    AdminOrderCreate,
    AdminCustomerLookupOut,
    AdminVoucherCheckIn,
    AdminVoucherCheckOut,
    OrderSearchIn,
    AdminOrderQueryIn,
    AdminOrderPageOut,
)
from app.schemas.admin.product import AdminProductOut
from app.schemas.common import ResponseBase

router = APIRouter()

def _to_order_out(o) -> AdminOrderOut:
    details_out = [
        AdminOrderDetailOut(
            product_id=d.product_id,
            product_name=d.product.product_name if d.product else "",
            size_id=d.size_id,
            size_name=d.size.size_name if d.size else "",
            quantity=d.quantity,
            price=d.price,
            original_price=d.original_price,
            total_price=d.price * d.quantity,
            note=d.note,
        )
        for d in o.details
    ]
    logs_out = [
        AdminOrderStatusLogOut(
            log_id=log.log_id,
            old_status=log.old_status,
            new_status=log.new_status,
            changed_by=log.changed_by,
            note=log.note,
            changed_at=log.changed_at,
        )
        for log in sorted(o.status_logs, key=lambda log: log.log_id)
    ]
    promotion_code, promotion_name = AdminOrderService.promotion_display(o)
    voucher = o.single_use_voucher
    customer = o.customer

    return AdminOrderOut(
        order_id=o.order_id,
        order_code=o.order_code,
        customer_id=o.customer_id,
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
        total_cost=o.total_cost,
        discount_amount=o.discount_amount or Decimal("0"),
        final_cost=o.final_cost,
        status=o.status,
        payment_method=o.payment_method,
        payment_status=o.payment_status,
        order_date=o.order_date,
        details=details_out,
        status_logs=logs_out,
        next_statuses=AdminOrderService.next_statuses(o),
    )

@router.get("", response_model=ResponseBase[List[AdminOrderOut]], summary="Lấy danh sách đơn hàng")
def list_orders(
    status: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    orders = AdminOrderService.get_all(db, status=status)
    return ResponseBase(data=[_to_order_out(o) for o in orders])

@router.post("/query", response_model=ResponseBase[AdminOrderPageOut], summary="Danh sách đơn hàng phân trang (tab, tìm nhanh, lọc nâng cao)")
def query_orders(
    data: AdminOrderQueryIn,
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    items, meta = AdminOrderListService.page(db, data)
    return ResponseBase(data=AdminOrderPageOut(items=[_to_order_out(o) for o in items], **meta))

@router.post("/search", response_model=ResponseBase[List[AdminOrderOut]], summary="Tìm kiếm nâng cao đơn hàng (AND / OR)")
def search_orders(
    data: OrderSearchIn,
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    orders = AdminOrderSearchService.search(db, data.conditions)
    return ResponseBase(message=f"Tìm thấy {len(orders)} đơn hàng", data=[_to_order_out(o) for o in orders])

# ===== Tạo đơn tại quầy (POS) — các route tĩnh phải khai báo trước "/{order_id}" =====

@router.get("/catalog", response_model=ResponseBase[List[AdminProductOut]], summary="Danh sách bánh đang bán để tạo đơn tại quầy")
def pos_catalog(
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    return ResponseBase(data=AdminOrderService.pos_catalog(db, search=search))

@router.get("/customer-lookup", response_model=ResponseBase[AdminCustomerLookupOut], summary="Tra cứu khách hàng theo số điện thoại")
def customer_lookup(
    phone: str = Query(..., description="Số điện thoại khách"),
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    return ResponseBase(data=AdminCustomerLookupOut(**AdminOrderService.lookup_customer(db, phone)))

@router.post("/voucher-check", response_model=ResponseBase[AdminVoucherCheckOut], summary="Tính thử mức giảm của voucher cho đơn tại quầy")
def voucher_check(
    data: AdminVoucherCheckIn,
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    applied = AdminOrderService.check_voucher(db, data.voucher_code, data.order_amount, data.recipient_phone)
    r = to_apply_response(applied, data.order_amount)
    return ResponseBase(
        message="Áp dụng mã khuyến mãi thành công",
        data=AdminVoucherCheckOut(
            kind=r.kind,
            promotion_id=r.promotion_id,
            promotion_code=r.promotion_code,
            promotion_name=r.promotion_name,
            description=r.description,
            discount_amount=r.discount_amount,
            final_amount=r.final_amount,
        ),
    )

@router.post("", response_model=ResponseBase[AdminOrderOut], status_code=http_status.HTTP_201_CREATED, summary="Nhân viên tạo đơn: khách gọi điện đặt bánh hoặc bán tại quầy")
def create_order(
    data: AdminOrderCreate,
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    order = AdminOrderService.create_order(db, data, staff)
    return ResponseBase(message=f"Đã tạo đơn hàng #{order.order_code}", data=_to_order_out(order))

@router.get("/{order_id}", response_model=ResponseBase[AdminOrderOut], summary="Xem chi tiết đơn hàng")
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    order = AdminOrderService.get_by_id(db, order_id)
    return ResponseBase(data=_to_order_out(order))

@router.patch("/{order_id}/status", response_model=ResponseBase[AdminOrderOut], summary="Cập nhật trạng thái đơn hàng")
def update_order_status(
    order_id: int,
    data: AdminOrderStatusUpdate,
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    order = AdminOrderService.update_status(db, order_id, data.status, staff.phone, data.note)
    return ResponseBase(message="Cập nhật trạng thái đơn hàng thành công", data=_to_order_out(order))

@router.patch("/{order_id}/payment", response_model=ResponseBase[AdminOrderOut], summary="Xác nhận đơn hàng đã thanh toán")
def confirm_order_payment(
    order_id: int,
    data: Optional[AdminOrderPaymentConfirm] = None,
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    order = AdminOrderService.confirm_payment(db, order_id, staff.phone, data.note if data else None)
    return ResponseBase(message="Xác nhận thanh toán thành công", data=_to_order_out(order))

@router.get("/{order_id}/invoice", summary="Xuất hóa đơn bán hàng (PDF)")
def export_order_invoice(
    order_id: int,
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_staff),
):
    order = AdminOrderService.get_by_id(db, order_id)
    return file_response(PdfExportService.order_invoice(order), f"hoa-don-{order.order_code}.pdf", PDF)
