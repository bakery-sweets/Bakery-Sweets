from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List, Optional

from app.api.deps import get_db, get_optional_current_user, get_current_customer
from thesweets_common.models.user import User
from app.schemas.promotion import (
    PromotionOut, ApplyVoucherRequest, ApplyVoucherResponse, SaveVoucherRequest, SavedVoucherOut,
)
from app.services.promotion_service import PromotionService, SavedVoucherService

router = APIRouter()

@router.get("/promotions", response_model=List[PromotionOut])
def get_promotions(
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """
    Lấy danh sách tất cả mã khuyến mãi (voucher) đang hoạt động.
    Nếu người dùng đã đăng nhập, tự động tính toán số lần đã dùng và cờ `is_used` cho từng voucher.
    """
    customer_id = current_user.customer.customer_id if current_user and current_user.customer else None
    return PromotionService.get_active_promotions(db, customer_id)

@router.post("/promotions/apply", response_model=ApplyVoucherResponse)
def apply_voucher(
    data: ApplyVoucherRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """Kiểm tra mã khách nhập (mã dùng 1 lần hoặc mã chương trình) và tính thử mức giảm"""
    customer_id = current_user.customer.customer_id if current_user and current_user.customer else None
    applied = PromotionService.resolve_voucher(db, data.code, data.order_amount, customer_id)
    return applied.to_response(data.order_amount)


# ===== Ví voucher: mã dùng 1 lần đã lưu vào tài khoản (dùng chung với Web) =====

@router.get("/promotions/saved", response_model=List[SavedVoucherOut])
def list_saved_vouchers(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_customer),
):
    return SavedVoucherService.get_saved(db, user.customer.customer_id)

@router.post("/promotions/saved", response_model=SavedVoucherOut)
def save_voucher(
    data: SaveVoucherRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_customer),
):
    return SavedVoucherService.save(db, user.customer.customer_id, data.code)

@router.delete("/promotions/saved/{voucher_id}")
def remove_saved_voucher(
    voucher_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_customer),
):
    SavedVoucherService.remove(db, user.customer.customer_id, voucher_id)
    return {"message": "Đã xóa mã khỏi danh sách đã lưu"}
