from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_customer
from thesweets_common.models.user import User
from app.services.client.cart_service import ClientCartService
from app.schemas.client.cart import CartItemAdd, CartItemUpdate, CartSummaryOut
from app.schemas.common import ResponseBase

router = APIRouter()

@router.get("", response_model=ResponseBase[CartSummaryOut], summary="Lấy danh sách món trong giỏ hàng")
def get_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_customer),
):
    """Giỏ hàng của khách kèm giá sau ưu đãi, tồn kho và tổng tiền."""
    return ResponseBase(data=ClientCartService.get_cart_summary(db, user))

@router.post("/items", response_model=ResponseBase, status_code=status.HTTP_201_CREATED, summary="Thêm món bánh vào giỏ")
def add_to_cart(
    data: CartItemAdd,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_customer),
):
    """Thêm bánh vào giỏ (cộng dồn nếu đã có); kiểm tra còn bán và đủ tồn kho."""
    ClientCartService.add_item(db, user, data)
    return ResponseBase(message="Đã thêm vào giỏ hàng")

@router.put("/items/{cart_id}", response_model=ResponseBase, summary="Cập nhật số lượng món trong giỏ")
def update_cart_item(
    cart_id: int,
    data: CartItemUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_customer),
):
    """Đổi số lượng một món trong giỏ (≤ 0 thì xóa); vượt tồn kho thì báo hết hàng."""
    ClientCartService.update_quantity(db, user, cart_id, data.quantity)
    return ResponseBase(message="Cập nhật giỏ hàng thành công")

@router.delete("/items/{cart_id}", response_model=ResponseBase, summary="Xóa một món khỏi giỏ hàng")
def remove_cart_item(
    cart_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_customer),
):
    """Xóa một món khỏi giỏ của chính khách đó."""
    ClientCartService.remove_item(db, user, cart_id)
    return ResponseBase(message="Đã xóa khỏi giỏ hàng")

@router.delete("", response_model=ResponseBase, summary="Xóa toàn bộ giỏ hàng")
def clear_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_customer),
):
    """Xóa toàn bộ giỏ hàng của khách."""
    ClientCartService.clear_cart(db, user)
    return ResponseBase(message="Đã dọn sạch giỏ hàng")
