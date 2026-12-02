from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.api.deps import get_db, get_current_customer
from thesweets_common.models.user import User
from app.schemas.order import CartItemAdd, CartItemUpdate, CartItemOut
from app.services.cart_service import CartService

router = APIRouter()

@router.get("/cart", response_model=List[CartItemOut])
def get_cart(
    current_user: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
):
    return CartService.get_cart(db, current_user.customer.customer_id)

@router.post("/cart", response_model=CartItemOut)
def add_to_cart(
    req: CartItemAdd,
    current_user: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
):
    return CartService.add_item(db, current_user, req)

@router.put("/cart/{cart_id}", response_model=CartItemOut)
def update_cart_item(
    cart_id: int,
    req: CartItemUpdate,
    current_user: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
):
    item = CartService.update_item(db, current_user, cart_id, req.quantity)
    if item is None:
        raise HTTPException(status_code=200, detail="Đã xóa sản phẩm khỏi giỏ hàng")
    return item

@router.delete("/cart/{cart_id}")
def delete_cart_item(
    cart_id: int,
    current_user: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
):
    CartService.remove_item(db, current_user, cart_id)
    return {"message": "Đã xóa sản phẩm khỏi giỏ hàng thành công"}

@router.delete("/cart")
def clear_cart(
    current_user: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
):
    CartService.clear(db, current_user)
    return {"message": "Đã làm trống giỏ hàng thành công"}
