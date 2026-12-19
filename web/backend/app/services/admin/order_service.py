# ===== Service Quản lý đơn hàng (BUS + các câu truy vấn DAO) =====
# Chứa quy tắc nghiệp vụ: luồng trạng thái, hủy đơn hoàn kho, xác nhận thanh toán, tạo đơn tại quầy.
# Không import FastAPI: lỗi được ném bằng BadRequestError / NotFoundError, router tự đổi thành mã HTTP.

# re: biểu thức chính quy (bỏ khoảng trắng trong SĐT)
import re
# datetime: lấy giờ hiện tại khi bán tại quầy
from datetime import datetime
# Decimal: tính tiền chính xác
from decimal import Decimal
# Khai báo kiểu dữ liệu
from typing import List, Optional, Tuple
# func: hàm SQL (COUNT, SUM...)
from sqlalchemy import func
# Session: phiên CSDL; selectinload: nạp sẵn quan hệ để tránh N+1 query
from sqlalchemy.orm import Session, selectinload
# Lỗi nghiệp vụ: 400 (dữ liệu sai) và 404 (không tìm thấy)
from app.core.exceptions import BadRequestError, NotFoundError
# Khách chưa có tài khoản: tạo tài khoản ẩn theo SĐT, khách tự đăng ký sau sẽ nhận lại (xem app/core/guest_account.py)
from app.core.guest_account import WALK_IN_PHONE, is_guest_account
# Model đơn hàng, chi tiết hóa đơn, lịch sử trạng thái
from thesweets_common.models.order import Order, OrderDetail, OrderStatusLog
# Model tồn kho + giá theo từng size của bánh (bảng product_sizes)
from thesweets_common.models.product import ProductSize
# PriceBook: tính giá bán sau ưu đãi sản phẩm; release_single_use_voucher: trả lại mã dùng 1 lần khi hủy
from thesweets_common.pricing import PriceBook, release_single_use_voucher
# Sinh mã đơn (order_code) không trùng
from thesweets_common.order_code import generate_order_code
# Model tài khoản và khách hàng
from thesweets_common.models.user import User, Customer
# Schema tạo đơn và mẫu kiểm tra SĐT (10 số, bắt đầu bằng 0)
from app.schemas.admin.order import AdminOrderCreate, PHONE_PATTERN
# Schema bánh và size trả về cho danh sách bánh khi tạo đơn
from app.schemas.admin.product import AdminProductOut, ProductSizeOut
# Dùng lại hàm lấy bánh đang bán của phía khách
from app.services.client.product_service import ClientProductService
# Múi giờ Việt Nam và hàm kiểm tra giờ hẹn lấy bánh
from app.services.client.order_service import VN_TZ, _validate_pickup_time
# Service mã giảm giá: kiểm tra mã, tính tiền giảm, ghi lượt dùng
from app.services.client.promotion_service import ClientPromotionService, AppliedVoucher, SINGLE_USE_DEFAULT_NAME
# Gửi thông báo realtime (WebSocket) sau khi commit
from app.services.realtime_service import RealtimeService
# Tìm khách theo SĐT, chưa có thì tạo tài khoản ẩn
from app.services.customer_account_service import get_or_create_customer



def _full_name(c: Customer) -> str:
    """Ghép họ tên đầy đủ của khách từ `first_name` (Họ) và `last_name` (Tên đệm + Tên)."""
    # Quy ước của dự án: first_name lưu Họ, last_name lưu Tên đệm + Tên (VD: "Nguyễn" + "Văn An")
    return f"{c.first_name} {c.last_name}".strip()


def _normalize_phone(phone: Optional[str]) -> str:
    """Bỏ mọi khoảng trắng trong SĐT; `None` thành chuỗi rỗng."""
    # \s+ là mọi khoảng trắng; thay bằng "" để "0912 345 678" thành "0912345678"
    return re.sub(r"\s+", "", phone or "")


# Các bước chuyển trạng thái hợp lệ; Completed và Cancelled là trạng thái cuối
ALLOWED_TRANSITIONS = {
    "Pending": ("Processing", "Cancelled"),      # Chờ xác nhận -> Đang chuẩn bị hoặc Hủy
    "Processing": ("Ready", "Cancelled"),        # Đang chuẩn bị -> Sẵn sàng hoặc Hủy
    "Ready": ("Completed", "Cancelled"),         # Sẵn sàng -> Hoàn tất hoặc Hủy
    "Completed": (),                             # Hoàn tất: không đổi được nữa
    "Cancelled": (),                             # Đã hủy: không đổi được nữa
}

# Đơn chưa xong, khách vẫn có thể gọi để hỏi / đổi
ACTIVE_STATUSES = ("Pending", "Processing", "Ready")

# Tên trạng thái hiển thị cho khách trong thông báo
STATUS_LABELS = {
    "Pending": "Chờ xác nhận",
    "Processing": "Đang chuẩn bị bánh",
    "Ready": "Bánh đã sẵn sàng, mời bạn tới quầy nhận",
    "Completed": "Đã hoàn tất",
    "Cancelled": "Đã bị hủy",
}

class AdminOrderService:
    @staticmethod
    def list_query(db: Session):
        """SELECT đơn hàng, nạp sẵn các quan hệ dùng khi trả danh sách (chi tiết, log, voucher...) để tránh N+1 query"""
        # SELECT * FROM orders, kèm các câu SELECT ... WHERE order_id IN (...) cho từng quan hệ
        return db.query(Order).options(
            selectinload(Order.details).selectinload(OrderDetail.product),   # CTHĐ + tên bánh
            selectinload(Order.details).selectinload(OrderDetail.size),      # CTHĐ + tên size
            selectinload(Order.status_logs),                                 # lịch sử trạng thái
            selectinload(Order.promotion),                                   # chương trình khuyến mãi
            selectinload(Order.applied_promotions),                          # các khuyến mãi đã áp
            selectinload(Order.single_use_voucher),                          # mã dùng 1 lần
            selectinload(Order.customer),                                    # khách hàng
        )

    @staticmethod
    def get_by_id(db: Session, order_id: int) -> Order:
        """Lấy đơn theo `order_id`; không có thì ném `NotFoundError`."""
        # SELECT * FROM orders WHERE order_id = ? LIMIT 1
        order = db.query(Order).filter(Order.order_id == order_id).first()
        # Không có đơn -> lỗi 404
        if not order:
            raise NotFoundError("Không tìm thấy đơn hàng")
        return order

    @staticmethod
    def next_statuses(order: Order) -> List[str]:
        """Các trạng thái nhân viên được chuyển tới từ trạng thái hiện tại của đơn"""
        # Tra bảng ALLOWED_TRANSITIONS theo trạng thái hiện tại; trạng thái lạ thì trả danh sách rỗng
        return list(ALLOWED_TRANSITIONS.get(order.status, ()))

    @staticmethod
    def promotion_display(order: Order) -> Tuple[Optional[str], Optional[str]]:
        """(mã, tên) khuyến mãi hiển thị trên đơn: ưu tiên chương trình khuyến mãi, không có thì lấy mã dùng 1 lần"""
        # Khuyến mãi gắn trực tiếp vào đơn
        promo = order.promotion
        # Không có thì lấy khuyến mãi đầu tiên trong danh sách đã áp
        if not promo and order.applied_promotions:
            promo = order.applied_promotions[0].promotion if order.applied_promotions[0] else None
        # Có chương trình khuyến mãi -> trả (mã, tên) của nó
        if promo:
            return promo.promotion_code, promo.promotion_name
        # Không có thì xét mã dùng 1 lần
        voucher = order.single_use_voucher
        if voucher:
            # Tên lô mã; không đặt tên thì dùng tên mặc định
            return voucher.code, voucher.batch_name or SINGLE_USE_DEFAULT_NAME
        # Đơn không dùng khuyến mãi nào
        return None, None

    @staticmethod
    def update_status(db: Session, order_id: int, new_status: str, changed_by: str, note: Optional[str] = None) -> Order:
        """Đổi trạng thái theo `ALLOWED_TRANSITIONS`, ghi log; hủy thì hoàn kho, trả mã 1 lần; báo realtime."""
        # [DAO] SELECT ... FROM orders WHERE order_id = ? FOR UPDATE: khóa dòng đơn tới khi commit,
        # 2 nhân viên cùng đổi 1 đơn thì người sau phải chờ người trước xong bằng hàm có sẵn của query (with_for_update())
        order = db.query(Order).filter(Order.order_id == order_id).with_for_update().first()
        # Không có đơn -> lỗi 404
        if not order:
            raise NotFoundError("Không tìm thấy đơn hàng")

        # Lưu trạng thái cũ để ghi lịch sử và gửi thông báo
        old_status = order.status
        # Trạng thái mới không nằm trong các bước được phép đi tiếp -> lỗi 400
        if new_status not in ALLOWED_TRANSITIONS.get(old_status, ()):
            raise BadRequestError(
                f"Không thể chuyển đơn hàng từ '{old_status}' sang '{new_status}'",
            )

        # Bỏ khoảng trắng 2 đầu ghi chú; ghi chú rỗng thì None
        note = note.strip() if note else None

        # ===== Nhánh HỦY ĐƠN (thay cho xóa) =====
        if new_status == "Cancelled":
            # Hủy đơn bắt buộc có lý do
            if not note:
                raise BadRequestError("Vui lòng nhập lý do hủy đơn hàng")
            # Hoàn lại tồn kho cho các sản phẩm trong đơn
            # Duyệt từng dòng CTHĐ của đơn
            for detail in order.details:
                # [DAO] Tìm dòng tồn kho đúng bánh + size và khóa lại (FOR UPDATE) để cộng kho an toàn
                ps = db.query(ProductSize).filter(
                    ProductSize.product_id == detail.product_id,
                    ProductSize.size_id == detail.size_id
                ).with_for_update().first()
                # Còn dòng tồn kho thì cộng lại số lượng khách đã đặt
                if ps:
                    ps.stock_quantity += detail.quantity
            # Đơn có dùng mã giảm giá 1 lần thì trả mã lại để khách dùng tiếp; trả về mã đã trả (hoặc None)
            released = release_single_use_voucher(db, order.order_id)
            # Có trả mã thì ghi thêm vào ghi chú
            if released:
                note += f" · Hoàn lại mã giảm giá {released}"

        # ===== Nhánh HOÀN TẤT mà đơn chưa thanh toán =====
        if new_status == "Completed" and order.payment_status != "Paid":
            # Không phải COD (chuyển khoản, ví...) mà chưa trả tiền thì không cho hoàn tất
            if order.payment_method != "COD":
                raise BadRequestError(
                    "Đơn hàng chưa được xác nhận thanh toán, không thể hoàn tất",
                )
            # Đơn COD: khách trả tiền mặt khi nhận bánh tại quầy
            # Nên khi giao bánh thì tự đánh dấu đã thanh toán
            order.payment_status = "Paid"
            # Ghi thêm "đã thu tiền mặt" vào ghi chú
            note = f"{note} · Đã thu tiền mặt" if note else "Đã thu tiền mặt khi giao bánh"

        # Đổi trạng thái đơn (UPDATE orders SET status = ? khi commit)
        order.status = new_status
        # [DAO] Thêm 1 dòng lịch sử: đơn nào, ai đổi, từ trạng thái nào sang trạng thái nào, ghi chú
        db.add(OrderStatusLog(
            order_id=order.order_id,
            changed_by=changed_by,
            old_status=old_status,
            new_status=new_status,
            note=note,
        ))

        # [DAO] Lưu tất cả thay đổi (trạng thái, kho, mã, log) trong 1 lần; mở khóa các dòng đã khóa
        db.commit()
        # Đọc lại đơn từ CSDL để có dữ liệu mới nhất
        db.refresh(order)

        # Báo realtime cho khách: web của khách hiện thông báo và tự tải lại đơn
        # Lấy SĐT tài khoản khách của đơn
        customer_phone = order.customer.phone if order.customer else None
        if customer_phone:
            # Soạn nội dung thông báo theo tên trạng thái tiếng Việt
            message = f"Đơn hàng #{order.order_code}: {STATUS_LABELS.get(new_status, new_status)}."
            # Có ghi chú (VD lý do hủy) thì nối vào thông báo
            if note:
                message += f" Ghi chú: {note}"
            # Gửi sự kiện order_status_updated tới đúng khách đó
            RealtimeService.to_user(customer_phone, "order_status_updated", {
                "title": f"Đơn hàng #{order.order_code} đã cập nhật",
                "message": message,
                "order_id": order.order_id,
                "order_code": order.order_code,
                "old_status": old_status,
                "new_status": new_status,
            })
        # Báo cho mọi máy nhân viên để danh sách đơn tự tải lại
        RealtimeService.to_staff("order_updated", {"order_id": order.order_id, "status": new_status})
        # Hủy đơn làm tồn kho đổi -> báo tồn kho mới của các bánh trong đơn
        if new_status == "Cancelled":
            RealtimeService.stock_changed(db, [(d.product_id, d.size_id) for d in order.details])
        # Trả đơn về cho router
        return order

    @staticmethod
    def confirm_payment(db: Session, order_id: int, changed_by: str, note: Optional[str] = None) -> Order:
        """Đánh dấu đơn chưa hủy là đã thanh toán, ghi log (trạng thái giữ nguyên), phát `order_updated`."""
        # [DAO] Lấy đơn và khóa dòng đơn tới khi commit
        order = db.query(Order).filter(Order.order_id == order_id).with_for_update().first()
        # Không có đơn -> 404
        if not order:
            raise NotFoundError("Không tìm thấy đơn hàng")

        # Đơn đã hủy thì không xác nhận thanh toán
        if order.status == "Cancelled":
            raise BadRequestError("Không thể xác nhận thanh toán cho đơn hàng đã hủy")
        # Chỉ đơn đang "Chưa thanh toán" mới xác nhận được (đã Paid / Refunded thì báo lỗi)
        if order.payment_status != "Unpaid":
            raise BadRequestError(f"Đơn hàng đang ở trạng thái thanh toán '{order.payment_status}'")

        # Đánh dấu đã thanh toán
        order.payment_status = "Paid"
        # Trạng thái đơn không đổi, ghi log để hiện trên timeline
        db.add(OrderStatusLog(
            order_id=order.order_id,
            changed_by=changed_by,
            old_status=order.status,       # trạng thái trước = trạng thái sau
            new_status=order.status,
            # Có ghi chú thì dùng ghi chú, không có thì ghi mặc định
            note=(note.strip() if note and note.strip() else None) or "Xác nhận đã thanh toán",
        ))
        # [DAO] Lưu thay đổi
        db.commit()
        # Đọc lại đơn mới nhất
        db.refresh(order)

        # Trạng thái thanh toán đổi: các màn hình đơn hàng tự tải lại, không cần hiện thông báo
        # Báo cho khách của đơn
        if order.customer:
            RealtimeService.to_user(order.customer.phone, "order_updated", {"order_id": order.order_id})
        # Báo cho các nhân viên
        RealtimeService.to_staff("order_updated", {"order_id": order.order_id, "status": order.status})
        return order

    # ===== Tạo đơn tại quầy (POS) =====

    @staticmethod
    def pos_catalog(db: Session, search: Optional[str] = None) -> List[AdminProductOut]:
        """
        Danh sách bánh đang bán cho màn hình tạo đơn tại quầy, kèm tồn kho thật.
        Nhân viên không có quyền vào /admin/products nên dùng danh mục riêng này.
        """
        # Lấy các bánh đang bán (có tìm theo tên nếu có search)
        products = ClientProductService.get_products(db, search=search)
        # Giá trên màn hình bán hàng là giá bán thực tế (đã trừ ưu đãi sản phẩm), khớp với lúc tạo đơn
        # Nạp sẵn các ưu đãi sản phẩm đang chạy của các bánh này
        book = PriceBook(db, [p.product_id for p in products])

        def size_out(s: ProductSize) -> ProductSizeOut:
            """Đổi một size thành `ProductSizeOut` với giá đã trừ ưu đãi sản phẩm và tồn kho thật."""
            # Tính giá của size: giá bán, giá gốc, % giảm
            q = book.quote_size(s)
            return ProductSizeOut(
                id=s.id,
                size_id=s.size_id,
                size_name=s.size.size_name if s.size else None,
                price=q.price,                             # giá sau ưu đãi
                original_price=q.original_price,           # giá gốc
                discount_percentage=q.discount_percentage, # % giảm
                stock_quantity=s.stock_quantity,           # tồn kho thật
            )

        # Đổi từng bánh thành AdminProductOut
        return [
            AdminProductOut(
                product_id=p.product_id,
                product_name=p.product_name,
                category_id=p.category_id,
                category_name=p.category.category_name if p.category else None,
                status=p.status,
                image=p.image,
                # Các size của bánh, sắp theo giá tăng dần
                sizes=[size_out(s) for s in sorted(p.sizes, key=lambda s: s.price)],
            )
            for p in products
        ]

    @staticmethod
    def lookup_customer(db: Session, phone: str) -> dict:
        """Tra khách theo SĐT cho màn hình tạo đơn: tên, có tài khoản, bị khóa, số đơn, đơn hủy, đơn dở."""
        # Bỏ khoảng trắng trong SĐT
        phone = _normalize_phone(phone)
        # SĐT sai định dạng -> 400
        if not PHONE_PATTERN.match(phone):
            raise BadRequestError("Số điện thoại phải gồm đúng 10 chữ số và bắt đầu bằng 0")
        # [DAO] Tìm khách theo SĐT
        c = db.query(Customer).filter(Customer.phone == phone).first()
        # Chưa có khách -> báo không tìm thấy (không phải lỗi)
        if not c:
            return {"found": False, "phone": phone}
        # Lịch sử đơn để nhân viên nhận đơn qua điện thoại biết khách hay hủy / đang có đơn dở (tránh tạo trùng)
        # [DAO] SELECT status, COUNT(order_id) FROM orders WHERE customer_id = ? GROUP BY status
        by_status = dict(
            db.query(Order.status, func.count(Order.order_id))
            .filter(Order.customer_id == c.customer_id)
            .group_by(Order.status)
            .all()
        )
        # Tài khoản đăng nhập của khách (có thể là tài khoản ẩn)
        user = c.user
        return {
            "found": True,
            "customer_id": c.customer_id,
            "recipient_name": _full_name(c),
            "phone": c.phone,
            # Có tài khoản thật (không phải tài khoản ẩn do nhân viên tạo)
            "has_account": user is not None and not is_guest_account(user),
            # Tài khoản có đang bị khóa không, và lý do khóa
            "is_locked": bool(user and user.status == "locked"),
            "lock_reason": user.lock_reason if user and user.status == "locked" else None,
            # Tổng số đơn = cộng số đơn của mọi trạng thái
            "order_count": sum(by_status.values()),
            # Số đơn đã hủy
            "cancelled_count": by_status.get("Cancelled", 0),
            # Số đơn đang dở (Pending + Processing + Ready)
            "active_order_count": sum(by_status.get(s, 0) for s in ACTIVE_STATUSES),
        }

    @staticmethod
    def _get_or_create_customer(db: Session, phone: str, full_name: str) -> Tuple[Customer, bool]:
        """Tìm hoặc tạo khách theo SĐT (tạo tài khoản ẩn nếu chưa có); trả về (khách, có tài khoản thật)."""
        # Gọi hàm dùng chung trong customer_account_service
        return get_or_create_customer(db, phone, full_name)

    @staticmethod
    def check_voucher(db: Session, code: str, order_amount: Decimal, phone: Optional[str] = None) -> AppliedVoucher:
        """Tính thử mức giảm của mã cho khách tại quầy (giới hạn lượt dùng tính theo SĐT khách, không theo nhân viên)."""
        # Bỏ khoảng trắng trong SĐT
        phone = _normalize_phone(phone)
        # Mặc định chưa biết khách
        c = None
        # SĐT hợp lệ và không phải khách vãng lai 0000000000 thì tìm khách để tính lượt dùng mã theo khách
        if PHONE_PATTERN.match(phone) and phone != WALK_IN_PHONE:
            c = db.query(Customer).filter(Customer.phone == phone).first()
        # Kiểm tra mã và tính tiền giảm (không khóa, không ghi gì: chỉ xem trước)
        return ClientPromotionService.resolve_voucher(
            db=db,
            code=code,
            total_amount=order_amount,
            customer_id=c.customer_id if c else None,
        )

    @staticmethod
    def create_order(db: Session, data: AdminOrderCreate, staff_user: User) -> Order:
        """Tạo đơn tại quầy/qua điện thoại: khóa tồn kho theo thứ tự, tính lại giá, áp voucher, commit 1 lần."""
        # Loại đơn: "phone" = khách gọi điện đặt
        is_phone = data.order_type == "phone"
        # "immediate" = khách mua và lấy bánh ngay tại quầy
        is_immediate = data.order_type == "immediate"
        # Đơn qua điện thoại phải có SĐT thật, không dùng SĐT khách vãng lai
        if is_phone and data.recipient_phone == WALK_IN_PHONE:
            raise BadRequestError("Đơn đặt qua điện thoại cần số điện thoại thật của khách để liên hệ")

        # ===== Bước 1: giờ lấy bánh =====
        if is_immediate:
            # Khách nhận bánh ngay tại quầy: giờ lấy bánh chính là lúc tạo đơn (giờ Việt Nam)
            pickup_time = datetime.now(VN_TZ).replace(tzinfo=None)
        else:
            # Đơn hẹn giờ: kiểm tra giờ hẹn sau hiện tại, trong 30 ngày tới, trong giờ mở cửa
            pickup_time = _validate_pickup_time(data.pickup_time)

        # ===== Bước 2: tìm khách theo SĐT, chưa có thì tạo tài khoản ẩn =====
        customer, has_real_account = AdminOrderService._get_or_create_customer(
            db, data.recipient_phone, data.recipient_name
        )

        # ===== Bước 3: gộp các dòng trùng bánh + size =====
        # order_detail có khóa chính (order_id, product_id, size_id) nên gộp các dòng trùng
        # merged: (bánh, size) -> tổng số lượng
        merged: dict[Tuple[int, int], int] = {}
        # quoted_prices: (bánh, size) -> giá nhân viên đang thấy trên màn hình
        quoted_prices: dict[Tuple[int, int], Decimal] = {}
        for item in data.items:
            key = (item.product_id, item.size_id)
            # Cộng dồn số lượng nếu cùng bánh + size
            merged[key] = merged.get(key, 0) + item.quantity
            # Ghi lại giá gửi lên để đối chiếu
            quoted_prices[key] = item.price

        # Biến cộng dồn: tổng số bánh, tổng tiền, các dòng hợp lệ
        total_quantity = 0
        total_cost = Decimal("0.00")
        lines = []
        # Giá bán thực tế: đã trừ khuyến mãi theo sản phẩm
        # Server tự tính giá từ CSDL, không tin giá client gửi
        price_book = PriceBook(db, [pid for pid, _ in merged])

        # ===== Bước 4: khóa tồn kho, kiểm tra từng dòng =====
        # Khóa dòng tồn kho tới khi commit (SELECT ... FOR UPDATE); duyệt theo thứ tự cố định để tránh deadlock
        for (product_id, size_id), quantity in sorted(merged.items()):
            # [DAO] Lấy dòng tồn kho của bánh + size và khóa lại
            ps = db.query(ProductSize).filter(
                ProductSize.product_id == product_id,
                ProductSize.size_id == size_id,
            ).with_for_update().first()
            # Bánh không có size này -> 400
            if not ps:
                raise BadRequestError(f"Sản phẩm #{product_id} không có kích cỡ #{size_id}")

            # Tên bánh và tên size để ghi vào thông báo lỗi
            p_name = ps.product.product_name if ps.product else f"#{product_id}"
            s_name = ps.size.size_name if ps.size else f"#{size_id}"

            # Bánh đã ngừng bán -> 400
            if not ps.product or ps.product.status != "Available":
                raise BadRequestError(f"Sản phẩm '{p_name}' hiện không còn kinh doanh")

            # Tồn kho không đủ số lượng đặt -> 400
            if ps.stock_quantity < quantity:
                raise BadRequestError(
                    f"Sản phẩm '{p_name}' ({s_name}) chỉ còn {ps.stock_quantity} cái trong kho, không đủ số lượng yêu cầu ({quantity})"
                )

            # Luôn tính tiền theo giá hiện hành trong DB (đã trừ ưu đãi sản phẩm);
            # giá trên màn hình đã cũ (đổi giá, ưu đãi vừa bắt đầu / kết thúc) thì báo để nhân viên báo lại khách
            q = price_book.quote_size(ps)
            # Giá gửi lên khác giá hiện tại -> 400
            if quoted_prices[(product_id, size_id)] != q.price:
                raise BadRequestError(
                    f"Giá '{p_name}' ({s_name}) vừa thay đổi thành {q.price:,.0f}đ, vui lòng kiểm tra lại đơn"
                )

            # Cộng số lượng và thành tiền của dòng vào tổng
            total_quantity += quantity
            total_cost += q.price * quantity
            # Lưu dòng hợp lệ để trừ kho và tạo CTHĐ ở bước sau
            lines.append((ps, quantity, q))

        # ===== Bước 5: áp mã giảm giá =====
        # Mặc định không giảm
        discount_amount = Decimal("0.00")
        applied = None
        # Hồ sơ vãng lai dùng chung cho mọi khách lẻ: không áp giới hạn lượt/khách (vẫn áp tổng lượt toàn hệ thống)
        voucher_customer_id = None if data.recipient_phone == WALK_IN_PHONE else customer.customer_id
        # Có nhập mã thì kiểm tra và tính tiền giảm
        if data.voucher_code:
            applied = ClientPromotionService.resolve_voucher(
                db=db,
                code=data.voucher_code,
                total_amount=total_cost,           # tính trên tổng tiền server vừa tự tính
                customer_id=voucher_customer_id,
                lock=True,                         # khóa mã dùng 1 lần để 2 đơn không dùng cùng lúc
            )
            discount_amount = applied.discount_amount
        # Tiền khách phải trả = tổng - giảm, không âm
        final_cost = max(Decimal("0.00"), total_cost - discount_amount)

        # ===== Bước 6: trạng thái ban đầu theo loại đơn =====
        if is_phone:
            # Nhân viên đã đọc lại & chốt đơn với khách trong cuộc gọi: bỏ qua bước "Chờ tiếp nhận"
            status, payment_status = "Processing", data.payment_status
            log_note = "Nhân viên nhận đơn qua điện thoại và đã xác nhận với khách"
        elif is_immediate:
            # Bán tại quầy, giao ngay: hoàn tất và đã thanh toán
            status, payment_status = "Completed", "Paid"
            log_note = "Nhân viên tạo đơn và giao bánh trực tiếp tại quầy"
        else:
            # Đặt trước tại quầy: chờ xác nhận
            status, payment_status = "Pending", data.payment_status
            log_note = "Nhân viên tạo đơn đặt trước cho khách"

        # ===== Bước 7: tạo hóa đơn (HĐ) =====
        order = Order(
            order_code=generate_order_code(db),                       # mã đơn không trùng
            customer_id=customer.customer_id,
            recipient_name=data.recipient_name,
            recipient_phone=data.recipient_phone,
            pickup_time=pickup_time,
            notes=data.notes,
            promotion_id=applied.promotion_id if applied else None,   # khuyến mãi đã áp (nếu có)
            discount_amount=discount_amount,
            total_quantity=total_quantity,
            total_cost=total_cost,
            final_cost=final_cost,
            payment_method=data.payment_method,
            payment_status=payment_status,
            status=status,
        )
        # [DAO] Thêm đơn vào session (chưa lưu hẳn)
        db.add(order)
        # [DAO] Gửi INSERT xuống CSDL để có order_id, nhưng chưa commit
        db.flush()

        # ===== Bước 8: trừ kho và tạo chi tiết hóa đơn (CTHĐ) =====
        for ps, quantity, q in lines:
            # Trừ tồn kho (dòng này đang bị khóa nên không bị bán vượt)
            ps.stock_quantity -= quantity
            # [DAO] Thêm 1 dòng CTHĐ, lưu giá lúc mua
            db.add(OrderDetail(
                order_id=order.order_id,
                product_id=ps.product_id,
                size_id=ps.size_id,
                quantity=quantity,
                price=q.price,                        # giá bán lúc mua
                original_price=q.original_price,      # giá gốc lúc mua
                promotion_id=q.promotion_id,          # chương trình tài trợ ưu đãi sản phẩm
            ))

        # Ghi lượt dùng mã giảm giá (mã dùng 1 lần thì đánh dấu đã dùng cho đơn này)
        ClientPromotionService.redeem(db, applied, order, voucher_customer_id)

        # [DAO] Ghi dòng lịch sử đầu tiên của đơn (old_status = None vì đơn mới tạo)
        db.add(OrderStatusLog(
            order_id=order.order_id,
            changed_by=staff_user.phone,
            old_status=None,
            new_status=status,
            note=log_note,
        ))

        # ===== Bước 9: commit đúng 1 lần =====
        # [DAO] Lưu tất cả: đơn, CTHĐ, kho, mã, log. Lỗi ở bất kỳ bước nào phía trên thì không có gì được lưu
        db.commit()
        # Đọc lại đơn từ CSDL
        db.refresh(order)

        # ===== Bước 10: báo realtime (sau commit) =====
        if is_phone:
            # Đơn vào thẳng "Đang chuẩn bị": báo các máy nhân viên khác (có chuông); máy người tạo tự bỏ qua theo created_by
            RealtimeService.to_staff("new_order", {
                "order_id": order.order_id,
                "order_code": order.order_code,
                "recipient_name": order.recipient_name,
                "final_cost": float(order.final_cost),
                "source": "phone",
                "created_by": staff_user.phone,
            })
        else:
            # Đơn tại quầy: chỉ báo danh sách đơn tải lại
            RealtimeService.to_staff("order_updated", {"order_id": order.order_id, "status": order.status})
        # Báo tồn kho mới của các bánh vừa bán
        RealtimeService.stock_changed(db, [(d.product_id, d.size_id) for d in order.details])

        if is_phone and has_real_account:
            # Đơn qua điện thoại: khách có tài khoản nhận xác nhận ngay trên web (realtime)
            # Định dạng tiền kiểu Việt Nam: 150000 -> "150.000"
            money = f"{final_cost:,.0f}".replace(",", ".")
            # Câu báo tình trạng thanh toán
            pay_text = "Đã thanh toán." if payment_status == "Paid" else (
                "Thanh toán khi nhận bánh." if data.payment_method in ("COD", "Credit Card") else "Đơn chưa được thanh toán."
            )
            # Gửi thông báo xác nhận đơn tới khách
            RealtimeService.to_user(customer.phone, "order_status_updated", {
                "title": f"Đơn hàng #{order.order_code} đã được xác nhận",
                "message": (
                    f"Tiệm đã nhận đơn đặt qua điện thoại của bạn: {total_quantity} bánh, tổng {money}đ. "
                    f"Hẹn lấy bánh lúc {pickup_time:%H:%M %d/%m/%Y}. {pay_text}"
                ),
                "order_id": order.order_id,
                "order_code": order.order_code,
                "old_status": None,
                "new_status": order.status,
            })
        elif has_real_account:
            # Khách có tài khoản thật: màn hình đơn hàng trên App / Web của khách tự tải lại
            RealtimeService.to_user(customer.phone, "order_updated", {"order_id": order.order_id})
        # Trả đơn vừa tạo cho router
        return order
