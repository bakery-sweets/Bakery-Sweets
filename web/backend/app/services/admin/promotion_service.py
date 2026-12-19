from typing import Dict, List, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.core.exceptions import BadRequestError, NotFoundError
from thesweets_common.models.order import Order
from thesweets_common.models.promotion import Promotion, InvoicePromotion, ProductPromotion, SingleUseVoucher
from thesweets_common.budget import get_budget_stats
from app.schemas.admin.promotion import PromotionInput

# Voucher không có chức năng xóa: voucher gắn với hóa đơn (orders.promotion_id, order_promotions),
# muốn ngừng áp dụng thì chuyển sang Tạm dừng / Hết hạn
class AdminPromotionService:
    @staticmethod
    def get_all(db: Session) -> List[Promotion]:
        """Danh sách voucher chương trình, voucher mới nhất lên trước."""
        return db.query(Promotion).order_by(Promotion.promotion_id.desc()).all()

    @staticmethod
    def get_by_id(db: Session, promotion_id: int) -> Promotion:
        """Lấy một voucher chương trình theo mã số; không có thì ném `NotFoundError`."""
        promo = db.query(Promotion).filter(Promotion.promotion_id == promotion_id).first()
        if not promo:
            raise NotFoundError("Không tìm thấy voucher")
        return promo

    @staticmethod
    def used_counts(db: Session) -> Dict[int, int]:
        """Số lượt đã dùng của từng voucher, dạng {promotion_id: số đơn chưa bị hủy}."""
        # Đếm giống ClientPromotionService: đơn đã hủy không tính lượt dùng
        rows = (
            db.query(Order.promotion_id, func.count(Order.order_id))
            .filter(Order.promotion_id.isnot(None), Order.status != "Cancelled")
            .group_by(Order.promotion_id)
            .all()
        )
        return {pid: count for pid, count in rows}

    @staticmethod
    def item_counts(db: Session) -> Dict[int, tuple]:
        """Đếm số ưu đãi sản phẩm và mã dùng 1 lần thuộc từng chương trình: {promotion_id: (sp_count, voucher_count)}."""
        sp = dict(
            db.query(ProductPromotion.promotion_id, func.count(ProductPromotion.id))
            .group_by(ProductPromotion.promotion_id)
            .all()
        )
        vc = dict(
            db.query(SingleUseVoucher.promotion_id, func.count(SingleUseVoucher.voucher_id))
            .group_by(SingleUseVoucher.promotion_id)
            .all()
        )
        keys = set(sp) | set(vc)
        return {pid: (sp.get(pid, 0), vc.get(pid, 0)) for pid in keys}

    @staticmethod
    def _validate(db: Session, data: PromotionInput, promotion_id: Optional[int] = None) -> str:
        """Kiểm tra mã không trùng (kể cả mã dùng 1 lần), ngày và các bậc; trả về mã đã viết hoa."""
        code = data.promotion_code.strip().upper()
        if not code:
            raise BadRequestError("Vui lòng nhập mã voucher")
        query = db.query(Promotion.promotion_id).filter(func.upper(Promotion.promotion_code) == code)
        if promotion_id:
            query = query.filter(Promotion.promotion_id != promotion_id)
        if query.first():
            raise BadRequestError(f"Mã voucher '{code}' đã tồn tại")
        # Khách nhập mã ở cùng một ô: mã dùng 1 lần được ưu tiên nên không cho trùng
        if db.query(SingleUseVoucher.voucher_id).filter(SingleUseVoucher.code == code).first():
            raise BadRequestError(f"Mã '{code}' đang là mã dùng 1 lần, vui lòng chọn mã khác")
        if data.end_date <= data.start_date:
            raise BadRequestError("Ngày kết thúc phải sau ngày bắt đầu")
        mins = [t.min_order_value for t in data.tiers]
        if len(set(mins)) != len(mins):
            raise BadRequestError("Các mức giảm không được trùng giá trị đơn tối thiểu")
        # Tầng 1: kiểm soát mức giảm tối đa trong phạm vi ngân sách (quota tiền)
        max_tier_cap = max(t.max_discount_value for t in data.tiers)
        if max_tier_cap > data.budget:
            raise BadRequestError(
                f"Mức giảm tối đa của bậc ({max_tier_cap:,.0f}đ) không được vượt ngân sách chương trình ({data.budget:,.0f}đ)".replace(",", ".")
            )
        if promotion_id:
            current = AdminPromotionService.get_by_id(db, promotion_id)
            st = get_budget_stats(db, current)
            min_required_budget = st.spent_amount + st.committed_amount
            if data.budget < min_required_budget:
                raise BadRequestError(
                    f"Ngân sách không được thấp hơn số tiền đã dùng và đã phát hành ({min_required_budget:,.0f}đ)".replace(",", ".")
                )
        return code

    @staticmethod
    def _apply(promo: Promotion, data: PromotionInput, code: str) -> None:
        """Chép dữ liệu form vào `promo` và tạo lại các bậc giảm, sắp theo giá trị đơn tối thiểu."""
        promo.promotion_code = code
        promo.promotion_name = data.promotion_name.strip()
        promo.description = data.description.strip() if data.description and data.description.strip() else None
        promo.start_date = data.start_date
        promo.end_date = data.end_date
        promo.status = data.status
        promo.budget = data.budget
        promo.usage_limit_per_user = data.usage_limit_per_user
        promo.total_usage_limit = data.total_usage_limit
        promo.invoice_promotions = [
            InvoicePromotion(
                min_order_value=t.min_order_value,
                discount_percentage=t.discount_percentage,
                max_discount_value=t.max_discount_value,
            )
            for t in sorted(data.tiers, key=lambda t: t.min_order_value)
        ]

    @staticmethod
    def create(db: Session, data: PromotionInput) -> Promotion:
        """Tạo voucher chương trình mới cùng các bậc giảm sau khi kiểm tra hợp lệ."""
        code = AdminPromotionService._validate(db, data)
        promo = Promotion()
        AdminPromotionService._apply(promo, data, code)
        db.add(promo)
        db.commit()
        db.refresh(promo)
        return promo

    @staticmethod
    def update(db: Session, promotion_id: int, data: PromotionInput) -> Promotion:
        """Sửa voucher chương trình: xóa hết bậc giảm cũ (flush) rồi ghi lại theo dữ liệu mới."""
        promo = AdminPromotionService.get_by_id(db, promotion_id)
        code = AdminPromotionService._validate(db, data, promotion_id)
        # Xóa hẳn các bậc cũ trước khi thêm lại (khóa chính gồm promotion_id + min_order_value)
        promo.invoice_promotions = []
        db.flush()
        AdminPromotionService._apply(promo, data, code)
        db.commit()
        db.refresh(promo)
        return promo

    @staticmethod
    def update_status(db: Session, promotion_id: int, status: str) -> Promotion:
        """Đổi trạng thái voucher (tạm dừng thay cho xóa, vì voucher đã gắn với hóa đơn)."""
        promo = AdminPromotionService.get_by_id(db, promotion_id)
        promo.status = status
        db.commit()
        db.refresh(promo)
        return promo
