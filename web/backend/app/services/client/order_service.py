from typing import List, Optional
from decimal import Decimal
from datetime import datetime, timedelta, timezone, time
from sqlalchemy.orm import Session
from app.core.exceptions import AccountExistsError, BadRequestError, NotFoundError, OutOfStockError
from app.core.guest_account import WALK_IN_PHONE, is_guest_account
from app.core.security import verify_guest_invoice_token
from thesweets_common.models.order import Order, OrderDetail, Cart, OrderStatusLog
from thesweets_common.models.product import ProductSize
from thesweets_common.pricing import PriceBook, release_single_use_voucher
from thesweets_common.order_code import generate_order_code
from app.schemas.client.order import CheckoutRequest, GuestCheckoutRequest
from app.services.customer_account_service import get_or_create_customer, split_full_name
from thesweets_common.models.user import User
from app.services.client.promotion_service import ClientPromotionService
from app.services.realtime_service import RealtimeService

# Khách không đăng nhập: tối đa số đơn đang chờ xác nhận trên 1 SĐT, chặn đặt đơn rác hàng loạt
GUEST_MAX_PENDING_ORDERS = 3

# Giờ hẹn lấy bánh do client gửi là giờ địa phương (Việt Nam, UTC+7, không có giờ mùa hè)
VN_TZ = timezone(timedelta(hours=7))
PICKUP_CLOCK_SKEW = timedelta(minutes=5)
PICKUP_MAX_AHEAD = timedelta(days=30)
# Giờ mở cửa của tiệm: giờ lấy bánh phải nằm trong khoảng này (đồng bộ với Pay.jsx và CreateOrderModal.jsx)
OPEN_TIME = time(7, 30)
CLOSE_TIME = time(21, 30)

def _validate_pickup_time(pickup_time: Optional[datetime]) -> Optional[datetime]:
    """Kiểm tra giờ lấy bánh (đổi về giờ VN): sau hiện tại, trong 30 ngày tới, trong giờ mở cửa."""
    if pickup_time is None:
        return None
    if pickup_time.tzinfo is not None:
        pickup_time = pickup_time.astimezone(VN_TZ).replace(tzinfo=None)
    now = datetime.now(VN_TZ).replace(tzinfo=None)
    if pickup_time < now - PICKUP_CLOCK_SKEW:
        raise BadRequestError("Giờ lấy bánh phải ở thời điểm sau hiện tại")
    if pickup_time > now + PICKUP_MAX_AHEAD:
        raise BadRequestError("Chỉ nhận đặt bánh trước tối đa 30 ngày")
    if not (OPEN_TIME <= pickup_time.time() <= CLOSE_TIME):
        raise BadRequestError(
            f"Giờ lấy bánh phải trong giờ mở cửa của tiệm ({OPEN_TIME:%H:%M} - {CLOSE_TIME:%H:%M})"
        )
    return pickup_time

class ClientOrderService:
    @staticmethod
    def create_order(db: Session, customer_id: int, data: CheckoutRequest) -> Order:
        """Đặt hàng một commit: khóa tồn kho theo thứ tự, giá `PriceBook`, `resolve_voucher(lock=True)`; phát `new_order`."""
        pickup_time = _validate_pickup_time(data.pickup_time)
        order_code = generate_order_code(db)

        if data.items:
            items_source = data.items
        else:
            items_source = db.query(Cart).filter(Cart.customer_id == customer_id).all()

        # order_detail có khóa chính (order_id, product_id, size_id) nên gộp các dòng trùng
        merged: dict[tuple[int, int], int] = {}
        for item in items_source:
            key = (item.product_id, item.size_id)
            merged[key] = merged.get(key, 0) + item.quantity

        if not merged:
            raise BadRequestError("Giỏ hàng đang trống")

        total_quantity = 0
        total_cost = Decimal("0.00")
        details_to_create = []
        # Giá bán thực tế: đã trừ khuyến mãi theo sản phẩm
        price_book = PriceBook(db, [pid for pid, _ in merged])

        # Kiểm tra sự tồn tại của sản phẩm và số lượng tồn kho.
        # Khóa dòng tồn kho (SELECT ... FOR UPDATE) tới khi commit để 2 đơn đồng thời không cùng trừ một lượng tồn;
        # duyệt theo thứ tự khóa cố định để tránh deadlock giữa các giao dịch
        for (product_id, size_id), quantity in sorted(merged.items()):
            ps = db.query(ProductSize).filter(
                ProductSize.product_id == product_id,
                ProductSize.size_id == size_id
            ).with_for_update().first()
            if not ps:
                raise BadRequestError(f"Sản phẩm #{product_id} không có kích cỡ #{size_id}")

            if ps.product and ps.product.status != "Available":
                raise BadRequestError(
                    f"Sản phẩm '{ps.product.product_name}' hiện không còn kinh doanh, vui lòng xóa khỏi giỏ hàng",
                )

            if ps.stock_quantity < quantity:
                p_name = ps.product.product_name if ps.product else f"#{product_id}"
                s_name = ps.size.size_name if ps.size else f"#{size_id}"
                if ps.stock_quantity <= 0:
                    raise OutOfStockError(
                        f"Bánh '{p_name}' ({s_name}) đã hết hàng. "
                        f"Vui lòng chọn sản phẩm khác",
                    )
                raise OutOfStockError(
                    f"Bánh '{p_name}' ({s_name}) chỉ còn {ps.stock_quantity} cái, không đủ {quantity} cái bạn đặt — "
                    f"có thể đã có khách khác mua trước bạn. Vui lòng giảm số lượng",
                )

            q = price_book.quote_size(ps)
            total_quantity += quantity
            total_cost += q.price * quantity
            details_to_create.append({
                "ps_ref": ps,
                "product_id": product_id,
                "size_id": size_id,
                "quantity": quantity,
                "price": q.price,
                "original_price": q.original_price,
                "promotion_id": q.promotion_id,
            })

        # Xử lý áp dụng voucher nếu có (mã dùng 1 lần được khóa dòng tới khi commit)
        discount_amount = Decimal("0.00")
        applied = None
        if data.voucher_code and data.voucher_code.strip():
            applied = ClientPromotionService.resolve_voucher(
                db=db,
                code=data.voucher_code,
                total_amount=total_cost,
                customer_id=customer_id,
                lock=True,
            )
            discount_amount = applied.discount_amount

        final_cost = max(Decimal("0.00"), total_cost - discount_amount)

        order = Order(
            order_code=order_code,
            customer_id=customer_id,
            recipient_name=data.recipient_name,
            recipient_phone=data.recipient_phone,
            pickup_time=pickup_time,
            notes=data.notes,
            promotion_id=applied.promotion_id if applied else None,
            discount_amount=discount_amount,
            total_quantity=total_quantity,
            total_cost=total_cost,
            final_cost=final_cost,
            payment_method=data.payment_method,
            # Chuyển khoản là thanh toán mô phỏng: chọn là coi như đã thanh toán thành công
            payment_status="Paid" if data.payment_method == "Banking" else "Unpaid",
            status="Pending",
        )
        db.add(order)
        db.flush()

        for d in details_to_create:
            # Trừ số lượng tồn kho
            ps = d["ps_ref"]
            ps.stock_quantity -= d["quantity"]

            db.add(OrderDetail(
                order_id=order.order_id,
                product_id=d["product_id"],
                size_id=d["size_id"],
                quantity=d["quantity"],
                price=d["price"],
                original_price=d["original_price"],
                promotion_id=d["promotion_id"],
            ))

        # Ghi nhận voucher: chương trình KM -> order_promotions; mã dùng 1 lần -> chuyển sang "Đã dùng"
        ClientPromotionService.redeem(db, applied, order, customer_id)

        # Log trạng thái khởi tạo
        db.add(OrderStatusLog(
            order_id=order.order_id,
            changed_by="Hệ thống",
            old_status=None,
            new_status="Pending",
            note="Khách hàng tạo đơn hàng mới",
        ))

        # Xóa giỏ hàng sau khi đặt thành công (nếu đặt từ giỏ hàng hoặc gộp toàn bộ)
        if not data.items:
            db.query(Cart).filter(Cart.customer_id == customer_id).delete()
        else:
            # Nếu đặt từ danh sách items cụ thể, xóa các item tương ứng khỏi giỏ
            for (p_id, s_id) in merged.keys():
                db.query(Cart).filter(
                    Cart.customer_id == customer_id,
                    Cart.product_id == p_id,
                    Cart.size_id == s_id
                ).delete()

        db.commit()
        db.refresh(order)

        # Báo nhân viên có đơn mới, đồng bộ giỏ hàng các thiết bị khác của khách và tồn kho mới cho mọi người
        RealtimeService.to_staff("new_order", {
            "order_id": order.order_id,
            "order_code": order.order_code,
            "recipient_name": order.recipient_name,
            "final_cost": float(order.final_cost),
            "source": "web",
        })
        if order.customer:
            RealtimeService.to_user(order.customer.phone, "cart_updated")
            RealtimeService.to_user(order.customer.phone, "order_updated", {"order_id": order.order_id})
        RealtimeService.stock_changed(db, merged.keys())
        return order

    @staticmethod
    def create_guest_order(db: Session, data: GuestCheckoutRequest, current_user: Optional[User] = None) -> Order:
        """
        Đặt hàng không đăng nhập. Đơn được gắn với tài khoản ẩn theo SĐT người đặt (giống đơn tại quầy);
        khách đăng ký bằng đúng SĐT này sau sẽ thấy lại các đơn đã đặt.
        """
        if current_user:
            # Đã đăng nhập thì đặt bằng tài khoản (dùng create_order)
            raise BadRequestError("Bạn đã đăng nhập, vui lòng tải lại trang để đặt hàng bằng tài khoản")
        phone = data.customer_phone
        if phone == WALK_IN_PHONE:
            raise BadRequestError("Số điện thoại không hợp lệ")

        user = db.query(User).filter(User.phone == phone).first()
        # SĐT đã có tài khoản thật: bắt đăng nhập để không ai đặt đơn dưới tên tài khoản của người khác
        if user and not is_guest_account(user):
            raise AccountExistsError("Số điện thoại này đã có tài khoản. Vui lòng đăng nhập để đặt bánh")
        if user and user.status == "locked":
            raise BadRequestError("Số điện thoại này hiện không thể đặt hàng online, vui lòng liên hệ cửa hàng")

        customer, _ = get_or_create_customer(db, phone, data.customer_name)
        # Hồ sơ ẩn chưa có chủ: lấy tên khách vừa nhập để lịch sử (VD: người dùng mã giảm giá) hiện đúng người đặt
        first_name, last_name = split_full_name(data.customer_name)
        if (customer.first_name, customer.last_name) != (first_name, last_name):
            customer.first_name, customer.last_name = first_name, last_name
        pending = db.query(Order).filter(Order.customer_id == customer.customer_id, Order.status == "Pending").count()
        if pending >= GUEST_MAX_PENDING_ORDERS:
            raise BadRequestError(
                f"Số điện thoại này đang có {pending} đơn chờ xác nhận. "
                "Vui lòng chờ tiệm xác nhận hoặc gọi cho cửa hàng trước khi đặt thêm",
            )
        return ClientOrderService.create_order(db, customer.customer_id, data)

    @staticmethod
    def get_my_orders(db: Session, customer_id: int) -> List[Order]:
        """Lịch sử đơn của khách, đơn mới nhất lên trước."""
        return db.query(Order).filter(Order.customer_id == customer_id).order_by(Order.order_id.desc()).all()

    @staticmethod
    def get_order_by_id(db: Session, customer_id: int, order_id: int) -> Order:
        """Lấy một đơn của chính khách đó; không có hoặc thuộc người khác thì ném `NotFoundError`."""
        order = db.query(Order).filter(Order.order_id == order_id, Order.customer_id == customer_id).first()
        if not order:
            raise NotFoundError("Không tìm thấy đơn hàng này")
        return order

    @staticmethod
    def get_guest_invoice_order(db: Session, order_id: int, token: str) -> Order:
        """Đơn của khách không đăng nhập, chỉ trả về khi token tải hóa đơn (cấp lúc đặt hàng) đúng với đơn này."""
        order = None
        if verify_guest_invoice_token(token, order_id):
            order = db.query(Order).filter(Order.order_id == order_id).first()
        if not order:
            raise NotFoundError("Liên kết tải hóa đơn không hợp lệ hoặc đã hết hạn")
        return order

    @staticmethod
    def cancel_order(db: Session, customer_id: int, order_id: int, note: Optional[str] = None) -> Order:
        """Khách hủy đơn còn Pending: khóa đơn, hoàn kho, trả mã dùng 1 lần, ghi log; phát `order_updated`."""
        order = db.query(Order).filter(
            Order.order_id == order_id, Order.customer_id == customer_id
        ).with_for_update().first()
        if not order:
            raise NotFoundError("Không tìm thấy đơn hàng này")

        if order.status != "Pending":
            raise BadRequestError(
                f"Không thể hủy đơn hàng ở trạng thái '{order.status}'. Chỉ có thể hủy đơn khi đang chờ xử lý (Pending)",
            )

        old_status = order.status
        order.status = "Cancelled"

        # Hoàn lại số lượng tồn kho cho các sản phẩm trong đơn
        for detail in order.details:
            ps = db.query(ProductSize).filter(
                ProductSize.product_id == detail.product_id,
                ProductSize.size_id == detail.size_id
            ).with_for_update().first()
            if ps:
                ps.stock_quantity += detail.quantity

        cancel_note = note or "Khách hàng hủy đơn hàng"
        released = release_single_use_voucher(db, order.order_id)
        if released:
            cancel_note += f" · Hoàn lại mã giảm giá {released}"
        db.add(OrderStatusLog(
            order_id=order.order_id,
            changed_by="Khách hàng",
            old_status=old_status,
            new_status="Cancelled",
            note=cancel_note,
        ))

        db.commit()
        db.refresh(order)

        RealtimeService.to_staff("order_updated", {"order_id": order.order_id, "status": order.status})
        if order.customer:
            RealtimeService.to_user(order.customer.phone, "order_updated", {"order_id": order.order_id})
        RealtimeService.stock_changed(db, [(d.product_id, d.size_id) for d in order.details])
        return order
