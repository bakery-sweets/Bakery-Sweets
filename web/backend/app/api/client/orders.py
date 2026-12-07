from decimal import Decimal
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_customer, get_optional_current_user
from app.api.files import file_response, PDF
from thesweets_common.models.user import User
from app.services.client.order_service import ClientOrderService
from app.services.customer_account_service import require_customer_id
from app.services.export.pdf_service import PdfExportService
from app.schemas.client.order import (
    CheckoutRequest,
    GuestCheckoutRequest,
    ClientOrderOut,
    ClientOrderDetailOut,
    CancelOrderRequest,
)
from app.schemas.common import ResponseBase
from app.core.security import create_guest_invoice_token

router = APIRouter()

def _to_client_order_out(o) -> ClientOrderOut:
    """Đổi `Order` thành `ClientOrderOut` cho khách: chi tiết món, mã giảm đã dùng, tiền và trạng thái."""
    details_out = [
        ClientOrderDetailOut(
            product_id=d.product_id,
            product_name=d.product.product_name if d.product else "",
            image=d.product.image if d.product else None,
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
    voucher = getattr(o, "single_use_voucher", None)
    promotion_code = o.promotion.promotion_code if getattr(o, "promotion", None) else None
    return ClientOrderOut(
        order_id=o.order_id,
        order_code=o.order_code,
        recipient_name=o.recipient_name,
        recipient_phone=o.recipient_phone,
        pickup_time=o.pickup_time,
        notes=o.notes,
        promotion_id=o.promotion_id,
        promotion_code=promotion_code or (voucher.code if voucher else None),
        voucher_code=voucher.code if voucher else None,
        total_quantity=o.total_quantity,
        total_cost=o.total_cost,
        discount_amount=o.discount_amount or Decimal("0"),
        final_cost=o.final_cost,
        payment_method=o.payment_method,
        payment_status=o.payment_status,
        status=o.status,
        order_date=o.order_date,
        details=details_out,
    )

@router.post("", response_model=ResponseBase[ClientOrderOut], status_code=status.HTTP_201_CREATED, summary="Đặt hàng mới (Checkout)")
def create_order(
    data: CheckoutRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_customer),
):
    """Khách đã đăng nhập đặt hàng; server khóa tồn kho, tự tính lại giá và voucher trong một giao dịch."""
    order = ClientOrderService.create_order(db, require_customer_id(user), data)
    return ResponseBase(message="Đặt hàng thành công", data=_to_client_order_out(order))

@router.post("/guest", response_model=ResponseBase[ClientOrderOut], status_code=status.HTTP_201_CREATED, summary="Đặt hàng không cần đăng nhập")
def create_guest_order(
    data: GuestCheckoutRequest,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_current_user),
):
    """Đặt hàng không đăng nhập (gắn tài khoản ẩn theo SĐT); trả kèm token tải hóa đơn của đơn này."""
    order = ClientOrderService.create_guest_order(db, data, current_user=user)
    out = _to_client_order_out(order)
    # Khách không có token đăng nhập: cấp token chỉ dùng để tải hóa đơn của đúng đơn này
    out.invoice_token = create_guest_invoice_token(order.order_id)
    return ResponseBase(message="Đặt hàng thành công", data=out)

@router.get("/guest/{order_id}/invoice", summary="Tải hóa đơn PDF của đơn đặt không đăng nhập")
def download_guest_invoice(
    order_id: int,
    token: str = Query(..., description="invoice_token trả về lúc đặt hàng"),
    db: Session = Depends(get_db),
):
    """Tải PDF hóa đơn của đơn đặt không đăng nhập; cần đúng token cấp lúc đặt hàng."""
    order = ClientOrderService.get_guest_invoice_order(db, order_id, token)
    return file_response(PdfExportService.order_invoice(order), f"hoa-don-{order.order_code}.pdf", PDF)

@router.get("", response_model=ResponseBase[List[ClientOrderOut]], summary="Lịch sử đơn hàng của tôi")
def get_my_orders(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_customer),
):
    """Lịch sử đơn hàng của khách đang đăng nhập, đơn mới nhất lên trước."""
    orders = ClientOrderService.get_my_orders(db, require_customer_id(user))
    return ResponseBase(data=[_to_client_order_out(o) for o in orders])

@router.get("/{order_id}/invoice", summary="Tải hóa đơn PDF của đơn hàng")
def download_my_invoice(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_customer),
):
    """Tải PDF hóa đơn của một đơn thuộc chính khách đang đăng nhập."""
    order = ClientOrderService.get_order_by_id(db, require_customer_id(user), order_id)
    return file_response(PdfExportService.order_invoice(order), f"hoa-don-{order.order_code}.pdf", PDF)

@router.put("/{order_id}/cancel", response_model=ResponseBase[ClientOrderOut], summary="Hủy đơn hàng đang chờ xử lý")
def cancel_my_order(
    order_id: int,
    data: Optional[CancelOrderRequest] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_customer),
):
    """Khách hủy đơn còn chờ xử lý (`Pending`); hoàn kho và trả mã dùng 1 lần nếu có."""
    note = data.note if data else None
    order = ClientOrderService.cancel_order(db, require_customer_id(user), order_id, note)
    return ResponseBase(message="Hủy đơn hàng thành công", data=_to_client_order_out(order))
