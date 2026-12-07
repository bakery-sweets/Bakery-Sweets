from typing import List, Optional
from decimal import Decimal
from sqlalchemy.orm import Session
from app.core.exceptions import BadRequestError, NotFoundError, OutOfStockError
from thesweets_common.models.order import Cart
from thesweets_common.models.product import ProductSize
from thesweets_common.pricing import PriceBook
from thesweets_common.models.user import User
from app.schemas.client.cart import CartItemAdd, CartItemOut, CartSummaryOut
from app.services.customer_account_service import require_customer_id
from app.services.realtime_service import RealtimeService


def _notify_cart_changed(user: User) -> None:
    """Phát `cart_updated` tới mọi thiết bị và tab của tài khoản để tải lại giỏ."""
    # Báo các thiết bị khác của cùng tài khoản (thiết bị / tab Web khác) tải lại giỏ hàng
    RealtimeService.to_user(user.phone, "cart_updated")


class ClientCartService:
    @staticmethod
    def get_cart_summary(db: Session, user: User) -> CartSummaryOut:
        """Giỏ của khách kèm giá bán thực tế (đã trừ ưu đãi sản phẩm qua `PriceBook`), tồn kho, tổng tiền."""
        customer_id = require_customer_id(user)
        cart_items = db.query(Cart).filter(Cart.customer_id == customer_id).all()
        items_out: List[CartItemOut] = []
        total_amount = Decimal("0.00")
        total_items = 0
        # Giá trong giỏ là giá bán thực tế (đã trừ ưu đãi sản phẩm), khớp với lúc đặt hàng
        price_book = PriceBook(db, [ci.product_id for ci in cart_items])

        for ci in cart_items:
            ps = db.query(ProductSize).filter(
                ProductSize.product_id == ci.product_id,
                ProductSize.size_id == ci.size_id
            ).first()

            q = price_book.quote_size(ps) if ps else None
            price = q.price if q else Decimal("0.00")
            item_total = price * ci.quantity
            total_amount += item_total
            total_items += ci.quantity

            items_out.append(CartItemOut(
                cart_id=ci.cart_id,
                product_id=ci.product_id,
                product_name=ci.product.product_name if ci.product else "",
                image=ci.product.image if ci.product else None,
                size_id=ci.size_id,
                size_name=ci.size.size_name if ci.size else "",
                unit_price=price,
                original_price=q.original_price if q else None,
                discount_percentage=q.discount_percentage if q else None,
                quantity=ci.quantity,
                item_total=item_total,
                stock_quantity=ps.stock_quantity if ps else 0,
            ))

        return CartSummaryOut(
            items=items_out,
            total_items=total_items,
            total_amount=total_amount,
        )

    @staticmethod
    def add_item(db: Session, user: User, data: CartItemAdd) -> Cart:
        """Thêm bánh vào giỏ (cộng dồn nếu đã có); kiểm tra còn bán và đủ tồn kho; phát `cart_updated`."""
        customer_id = require_customer_id(user)
        # Kiểm tra sản phẩm và biến thể kích cỡ
        ps = db.query(ProductSize).filter(
            ProductSize.product_id == data.product_id,
            ProductSize.size_id == data.size_id
        ).first()

        if not ps:
            raise NotFoundError("Sản phẩm hoặc kích cỡ không tồn tại")

        if ps.product and ps.product.status != "Available":
            raise BadRequestError("Sản phẩm này hiện không còn khả dụng")

        existing = db.query(Cart).filter(
            Cart.customer_id == customer_id,
            Cart.product_id == data.product_id,
            Cart.size_id == data.size_id,
        ).first()

        new_total_qty = (existing.quantity if existing else 0) + data.quantity
        if ps.stock_quantity < new_total_qty:
            raise OutOfStockError(
                f"Số lượng trong kho không đủ (chỉ còn {ps.stock_quantity} cái)",
            )

        if existing:
            existing.quantity = new_total_qty
            item = existing
        else:
            item = Cart(
                customer_id=customer_id,
                product_id=data.product_id,
                size_id=data.size_id,
                quantity=data.quantity,
            )
            db.add(item)
        db.commit()
        db.refresh(item)
        _notify_cart_changed(user)
        return item

    @staticmethod
    def update_quantity(db: Session, user: User, cart_id: int, quantity: int) -> Optional[Cart]:
        """Đổi số lượng một món (≤ 0 thì xóa); vượt tồn kho thì `OutOfStockError`; phát `cart_updated`."""
        customer_id = require_customer_id(user)
        item = db.query(Cart).filter(Cart.cart_id == cart_id, Cart.customer_id == customer_id).first()
        if not item:
            raise NotFoundError("Món hàng không tồn tại trong giỏ")

        if quantity <= 0:
            db.delete(item)
            db.commit()
            _notify_cart_changed(user)
            return None

        ps = db.query(ProductSize).filter(
            ProductSize.product_id == item.product_id,
            ProductSize.size_id == item.size_id
        ).first()
        if ps and ps.stock_quantity < quantity:
            raise OutOfStockError(
                f"Số lượng trong kho không đủ (chỉ còn {ps.stock_quantity} cái)",
            )

        item.quantity = quantity
        db.commit()
        db.refresh(item)
        _notify_cart_changed(user)
        return item

    @staticmethod
    def remove_item(db: Session, user: User, cart_id: int) -> None:
        """Xóa một món khỏi giỏ (chỉ trong giỏ của chính khách đó); phát `cart_updated`."""
        customer_id = require_customer_id(user)
        item = db.query(Cart).filter(Cart.cart_id == cart_id, Cart.customer_id == customer_id).first()
        if not item:
            raise NotFoundError("Món hàng không tồn tại trong giỏ")
        db.delete(item)
        db.commit()
        _notify_cart_changed(user)

    @staticmethod
    def clear_cart(db: Session, user: User) -> None:
        """Xóa toàn bộ giỏ hàng của khách; phát `cart_updated`."""
        db.query(Cart).filter(Cart.customer_id == require_customer_id(user)).delete()
        db.commit()
        _notify_cart_changed(user)
