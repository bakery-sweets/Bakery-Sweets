"""
Giá bán & mã giảm giá dùng chung cho mọi luồng bán hàng (trang khách, giỏ hàng, đặt hàng, tạo đơn tại quầy).

- Khuyến mãi theo sản phẩm (bảng product_promotions): giá bán thực tế = giá niêm yết trừ % giảm.
  Nhiều ưu đãi cùng hiệu lực cho một sản phẩm/size thì lấy mức giảm cao nhất.
- Mã dùng 1 lần (bảng single_use_vouchers): hàm trả mã khi đơn bị hủy, để mọi luồng hủy đơn dùng chung.
"""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Iterable, Optional

from sqlalchemy.orm import Session

from thesweets_common.models.promotion import Promotion, ProductPromotion, SingleUseVoucher
from thesweets_common.budget import budget_stats_map


@dataclass(frozen=True)
class PriceQuote:
    price: Decimal                              # Giá bán thực tế (đã trừ ưu đãi)
    original_price: Optional[Decimal] = None    # Giá niêm yết, chỉ có khi được giảm
    discount_percentage: Optional[Decimal] = None
    promo_end_date: Optional[datetime] = None
    promotion_id: Optional[int] = None          # Chương trình tài trợ ưu đãi sản phẩm này

# hàm tính giá tiền sau khi 
def discounted_price(price: Decimal, percentage: Decimal) -> Decimal:
    """Giá sau khi giảm `percentage` %, làm tròn tới đồng, không âm."""
    raw = Decimal(price) * (Decimal("100") - Decimal(percentage)) / Decimal("100")
    return max(Decimal("0"), raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def active_product_promotions(
    db: Session, product_ids: Optional[Iterable[int]] = None, now: Optional[datetime] = None
) -> Dict[int, list]:
    """Lấy các ưu đãi sản phẩm đang hiệu lực và chương trình cha còn ngân sách, gom theo `product_id`."""
    now = now or datetime.now()
    q = db.query(ProductPromotion).filter(
        ProductPromotion.status == "Active",
        ProductPromotion.start_date <= now,
        ProductPromotion.end_date > now,
    )
    if product_ids is not None:
        ids = list(set(product_ids))
        if not ids:
            return {}
        q = q.filter(ProductPromotion.product_id.in_(ids))
    rows = q.all()
    if not rows:
        return {}
    campaign_ids = {r.promotion_id for r in rows}
    campaigns = db.query(Promotion).filter(Promotion.promotion_id.in_(campaign_ids)).all()
    stats = budget_stats_map(db, campaigns)
    grouped: Dict[int, list] = {}
    for promo in rows:
        st = stats.get(promo.promotion_id)
        if not st or st.remaining_budget <= 0:
            continue
        grouped.setdefault(promo.product_id, []).append(promo)
    return grouped


def best_promotion(promos_by_product: Dict[int, list], product_id: int, size_id: int) -> Optional[ProductPromotion]:
    """Chọn ưu đãi giảm nhiều nhất cho sản phẩm/size; bằng % thì lấy ưu đãi hết hạn sớm hơn."""
    candidates = [
        p for p in promos_by_product.get(product_id, ())
        if p.size_id is None or p.size_id == size_id
    ]
    # Bằng % thì ưu tiên ưu đãi hết hạn sớm hơn (hiện hạn gần nhất cho khách)
    return max(candidates, key=lambda p: (p.discount_percentage, -p.end_date.timestamp()), default=None)


def quote(price: Decimal, promo: Optional[ProductPromotion]) -> PriceQuote:
    """Tạo `PriceQuote` từ giá niêm yết và ưu đãi (nếu có): giá bán, giá gốc, % giảm, hạn ưu đãi, mã chương trình."""
    if not promo:
        return PriceQuote(price=price)
    return PriceQuote(
        price=discounted_price(price, promo.discount_percentage),
        original_price=price,
        discount_percentage=promo.discount_percentage,
        promo_end_date=promo.end_date,
        promotion_id=promo.promotion_id,
    )


class PriceBook:
    """Tra giá bán cho nhiều sản phẩm với 1 câu truy vấn ưu đãi."""

    def __init__(self, db: Session, product_ids: Optional[Iterable[int]] = None, now: Optional[datetime] = None):
        """Nạp sẵn mọi ưu đãi đang hiệu lực của các sản phẩm cần tra giá bằng 1 câu truy vấn."""
        self._promos = active_product_promotions(db, product_ids, now)

    def quote(self, product_id: int, size_id: int, price: Decimal) -> PriceQuote:
        """Tính giá bán của một sản phẩm/size theo ưu đãi tốt nhất đã nạp."""
        return quote(price, best_promotion(self._promos, product_id, size_id))

    def quote_size(self, ps) -> PriceQuote:
        """Tính giá bán cho một dòng `ProductSize` (`ps`) theo ưu đãi tốt nhất đã nạp."""
        return self.quote(ps.product_id, ps.size_id, ps.price)


def release_single_use_voucher(db: Session, order_id: int) -> Optional[str]:
    """
    Đơn bị hủy: trả mã dùng 1 lần của đơn về trạng thái chưa dùng để khách dùng lại.
    Trả về mã đã trả lại (để ghi vào log), None nếu đơn không dùng mã nào.
    """
    voucher = (
        db.query(SingleUseVoucher)
        .filter(SingleUseVoucher.used_order_id == order_id)
        .with_for_update()
        .first()
    )
    if not voucher:
        return None
    voucher.status = "Unused"
    voucher.used_order_id = None
    voucher.used_by_customer_id = None
    voucher.used_at = None
    return voucher.code


__all__ = [
    "PriceQuote",
    "PriceBook",
    "discounted_price",
    "active_product_promotions",
    "best_promotion",
    "quote",
    "release_single_use_voucher",
]
