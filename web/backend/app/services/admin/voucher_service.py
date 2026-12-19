import secrets
from datetime import datetime
from typing import List, Optional
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload
from app.core.exceptions import BadRequestError, NotFoundError
from thesweets_common.models.product import Product, ProductSize
from thesweets_common.models.promotion import Promotion, ProductPromotion, SingleUseVoucher
from thesweets_common.pricing import discounted_price
from thesweets_common.budget import get_budget_stats, remaining_budget_for, single_use_max_cost
from app.schemas.admin.voucher import SingleUseVoucherGenerate, ProductPromotionInput

# Bỏ các ký tự dễ đọc nhầm khi khách gõ lại mã: 0/O, 1/I/L
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8


def _random_code() -> str:
    """Sinh một mã 8 ký tự ngẫu nhiên từ `CODE_ALPHABET` (bỏ ký tự dễ nhầm như 0/O, 1/I/L)."""
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


class AdminSingleUseVoucherService:
    @staticmethod
    def is_expired(v: SingleUseVoucher, now: Optional[datetime] = None) -> bool:
        """Mã chưa dùng nhưng đã quá hạn (trạng thái trong CSDL vẫn là Unused)"""
        now = now or datetime.now()
        return v.status == "Unused" and v.expires_at is not None and v.expires_at < now

    @staticmethod
    def get_all(db: Session, status: Optional[str] = None, search: Optional[str] = None) -> List[SingleUseVoucher]:
        """Danh sách mã dùng 1 lần, lọc theo trạng thái (Hết hạn tính theo `expires_at`) và mã hoặc tên đợt."""
        q = db.query(SingleUseVoucher).options(
            joinedload(SingleUseVoucher.promotion),
            joinedload(SingleUseVoucher.used_order),
            joinedload(SingleUseVoucher.used_by_customer),
        )
        now = datetime.now()
        if status == "Expired":
            q = q.filter(
                SingleUseVoucher.status == "Unused",
                SingleUseVoucher.expires_at.isnot(None),
                SingleUseVoucher.expires_at < now,
            )
        elif status == "Unused":
            # "Chưa dùng" chỉ gồm mã còn dùng được (mã quá hạn nằm ở bộ lọc "Hết hạn")
            q = q.filter(
                SingleUseVoucher.status == "Unused",
                (SingleUseVoucher.expires_at.is_(None)) | (SingleUseVoucher.expires_at >= now),
            )
        elif status in ("Used", "Disabled"):
            q = q.filter(SingleUseVoucher.status == status)
        if search and search.strip():
            term = f"%{search.strip()}%"
            q = q.filter(SingleUseVoucher.code.ilike(term) | SingleUseVoucher.batch_name.ilike(term))
        return q.order_by(SingleUseVoucher.voucher_id.desc()).all()

    @staticmethod
    def _unique_codes(db: Session, quantity: int) -> List[str]:
        """Sinh mã ngẫu nhiên không trùng mã dùng 1 lần đã có và không trùng mã chương trình khuyến mãi."""
        codes: set[str] = set()
        while len(codes) < quantity:
            batch = {_random_code() for _ in range(quantity - len(codes))} - codes
            taken = {
                c for (c,) in db.query(SingleUseVoucher.code).filter(SingleUseVoucher.code.in_(batch)).all()
            } | {
                c.upper() for (c,) in db.query(Promotion.promotion_code)
                .filter(func.upper(Promotion.promotion_code).in_(batch)).all()
            }
            codes |= batch - taken
        return list(codes)

    @staticmethod
    def generate(db: Session, data: SingleUseVoucherGenerate, created_by: Optional[str]) -> List[SingleUseVoucher]:
        """Sinh một đợt mã dùng 1 lần gắn vào chương trình; kiểm tra Tầng 1 không vượt ngân sách còn lại."""
        # Khóa dòng chương trình để 2 admin sinh cùng lúc không vượt ngân sách
        promo = (
            db.query(Promotion)
            .filter(Promotion.promotion_id == data.promotion_id)
            .with_for_update()
            .first()
        )
        if not promo:
            raise BadRequestError("Chương trình khuyến mãi không tồn tại")

        unit_cap = single_use_max_cost(data.discount_type, data.discount_value, data.max_discount_value)
        batch_cost = unit_cap * data.quantity
        st = get_budget_stats(db, promo)
        if batch_cost > st.available_to_issue:
            fmt = lambda x: f"{x:,.0f}đ".replace(",", ".")
            raise BadRequestError(
                f"Tổng mức giảm tối đa của đợt ({fmt(batch_cost)}) vượt ngân sách còn được phát hành "
                f"của chương trình '{promo.promotion_code}' ({fmt(st.available_to_issue)})"
            )

        # 31^8 ≈ 850 tỷ tổ hợp nên gần như không trùng; ràng buộc UNIQUE vẫn chặn trường hợp 2 admin sinh cùng lúc
        for _ in range(3):
            vouchers = [
                SingleUseVoucher(
                    promotion_id=promo.promotion_id,
                    code=code,
                    discount_type=data.discount_type,
                    discount_value=data.discount_value,
                    max_discount_value=data.max_discount_value,
                    min_order_value=data.min_order_value,
                    expires_at=data.expires_at,
                    status="Unused",
                    batch_name=data.batch_name,
                    created_by=created_by,
                )
                for code in AdminSingleUseVoucherService._unique_codes(db, data.quantity)
            ]
            try:
                db.add_all(vouchers)
                db.commit()
            except IntegrityError:
                db.rollback()
                continue
            for v in vouchers:
                db.refresh(v)
            return vouchers
        raise BadRequestError("Không sinh được mã, vui lòng thử lại")

    @staticmethod
    def update_status(db: Session, voucher_id: int, status: str) -> SingleUseVoucher:
        """Khóa dòng mã (`with_for_update`) rồi đổi trạng thái; bật lại mã cần còn ngân sách."""
        v = db.query(SingleUseVoucher).filter(SingleUseVoucher.voucher_id == voucher_id).with_for_update().first()
        if not v:
            raise NotFoundError("Không tìm thấy mã giảm giá")
        if v.status == "Used":
            raise BadRequestError(f"Mã '{v.code}' đã được sử dụng, không thể đổi trạng thái")
        if v.status == "Disabled" and status == "Unused":
            not_expired = v.expires_at is None or v.expires_at >= datetime.now()
            if not_expired:
                promo = db.query(Promotion).filter(Promotion.promotion_id == v.promotion_id).with_for_update().first()
                st = get_budget_stats(db, promo)
                unit_cap = single_use_max_cost(v.discount_type, v.discount_value, v.max_discount_value)
                if unit_cap > st.available_to_issue:
                    fmt = lambda x: f"{x:,.0f}đ".replace(",", ".")
                    raise BadRequestError(
                        f"Không thể kích hoạt lại: chương trình '{promo.promotion_code}' chỉ còn "
                        f"{fmt(st.available_to_issue)} ngân sách chưa phát hành"
                    )
        v.status = status
        db.commit()
        db.refresh(v)
        return v


def promo_state(p: ProductPromotion, now: Optional[datetime] = None) -> str:
    """Trạng thái hiển thị của ưu đãi sản phẩm theo thời gian: Paused, Ended, Upcoming hoặc Running."""
    now = now or datetime.now()
    if p.status == "Paused":
        return "Paused"
    if p.end_date <= now:
        return "Ended"
    if p.start_date > now:
        return "Upcoming"
    return "Running"


class AdminProductPromotionService:
    @staticmethod
    def get_all(db: Session) -> List[ProductPromotion]:
        """Danh sách ưu đãi sản phẩm kèm bánh và các size, ưu đãi mới nhất lên trước."""
        return (
            db.query(ProductPromotion)
            .options(
                joinedload(ProductPromotion.promotion),
                joinedload(ProductPromotion.product).joinedload(Product.sizes).joinedload(ProductSize.size),
                joinedload(ProductPromotion.size),
            )
            .order_by(ProductPromotion.id.desc())
            .all()
        )

    @staticmethod
    def get_by_id(db: Session, promo_id: int) -> ProductPromotion:
        """Lấy một ưu đãi sản phẩm theo id; không có thì ném `NotFoundError`."""
        p = db.query(ProductPromotion).filter(ProductPromotion.id == promo_id).first()
        if not p:
            raise NotFoundError("Không tìm thấy ưu đãi sản phẩm")
        return p

    @staticmethod
    def prices(p: ProductPromotion) -> List[dict]:
        """Giá niêm yết -> giá sau giảm của các size được áp dụng."""
        sizes = p.product.sizes if p.product else []
        return [
            {
                "size_id": s.size_id,
                "size_name": s.size.size_name if s.size else "",
                "price": s.price,
                "sale_price": discounted_price(s.price, p.discount_percentage),
            }
            for s in sorted(sizes, key=lambda s: s.price)
            if p.size_id is None or s.size_id == p.size_id
        ]

    @staticmethod
    def _validate(db: Session, data: ProductPromotionInput) -> None:
        """Kiểm tra chương trình còn ngân sách, bánh tồn tại và có size được chọn."""
        promo = db.query(Promotion).filter(Promotion.promotion_id == data.promotion_id).first()
        if not promo:
            raise BadRequestError("Chương trình khuyến mãi không tồn tại")
        if data.status == "Active" and remaining_budget_for(db, promo) <= 0:
            raise BadRequestError(f"Chương trình '{promo.promotion_code}' đã hết ngân sách")
        product = db.query(Product).filter(Product.product_id == data.product_id).first()
        if not product:
            raise BadRequestError("Sản phẩm không tồn tại")
        if data.size_id is not None and not any(s.size_id == data.size_id for s in product.sizes):
            raise BadRequestError(f"Sản phẩm '{product.product_name}' không có kích cỡ này")

    @staticmethod
    def _apply(p: ProductPromotion, data: ProductPromotionInput) -> None:
        """Chép dữ liệu form vào ưu đãi sản phẩm `p`."""
        p.promotion_id = data.promotion_id
        p.product_id = data.product_id
        p.size_id = data.size_id
        p.discount_percentage = data.discount_percentage
        p.start_date = data.start_date
        p.end_date = data.end_date
        p.status = data.status
        p.note = data.note

    @staticmethod
    def create(db: Session, data: ProductPromotionInput) -> ProductPromotion:
        """Tạo ưu đãi giảm % cho một bánh (một size, hoặc mọi size nếu `size_id` rỗng)."""
        AdminProductPromotionService._validate(db, data)
        p = ProductPromotion()
        AdminProductPromotionService._apply(p, data)
        db.add(p)
        db.commit()
        db.refresh(p)
        return p

    @staticmethod
    def update(db: Session, promo_id: int, data: ProductPromotionInput) -> ProductPromotion:
        """Sửa ưu đãi sản phẩm sau khi kiểm tra lại bánh và size."""
        p = AdminProductPromotionService.get_by_id(db, promo_id)
        AdminProductPromotionService._validate(db, data)
        AdminProductPromotionService._apply(p, data)
        db.commit()
        db.refresh(p)
        return p

    @staticmethod
    def update_status(db: Session, promo_id: int, status: str) -> ProductPromotion:
        """Đổi trạng thái ưu đãi sản phẩm; kích hoạt lại cần chương trình còn ngân sách."""
        p = AdminProductPromotionService.get_by_id(db, promo_id)
        if status == "Active":
            promo = db.query(Promotion).filter(Promotion.promotion_id == p.promotion_id).first()
            if promo and remaining_budget_for(db, promo) <= 0:
                raise BadRequestError(f"Chương trình '{promo.promotion_code}' đã hết ngân sách")
        p.status = status
        db.commit()
        db.refresh(p)
        return p

    @staticmethod
    def delete(db: Session, promo_id: int) -> None:
        """Xóa hẳn ưu đãi sản phẩm; đơn cũ không bị ảnh hưởng vì giá đã lưu trong `order_detail`."""
        # Xóa được: đơn cũ đã lưu giá bán & giá niêm yết trong order_detail, không tham chiếu tới bảng này
        p = AdminProductPromotionService.get_by_id(db, promo_id)
        db.delete(p)
        db.commit()
