"""
Tính toán hạn mức ngân sách (quota tiền) cho từng chương trình khuyến mãi (promotions).

Mỗi chương trình có một `budget` cố định dùng chung cho cả 3 loại khuyến mãi:
  1. Voucher chương trình (`orders.promotion_id` -> `orders.discount_amount`)
  2. Mã dùng 1 lần (`single_use_vouchers.promotion_id` -> `orders.discount_amount`)
  3. Ưu đãi sản phẩm (`order_detail.promotion_id` -> `(original_price - price) * quantity`)

Kiểm soát 2 tầng:
  - `remaining_budget = budget - spent_amount` (Tầng 2: ngân sách còn lại khi khách áp mã / mua hàng)
  - `available_to_issue = budget - spent_amount - committed_amount` (Tầng 1: phần còn được phát hành thêm mã mới)
"""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Dict, Iterable, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from thesweets_common.models.order import Order, OrderDetail
from thesweets_common.models.promotion import Promotion, SingleUseVoucher

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class BudgetStats:
    budget: Decimal
    spent_amount: Decimal       # Tổng tiền giảm thực tế (các đơn chưa hủy)
    committed_amount: Decimal   # Tổng mức giảm tối đa của các mã dùng 1 lần còn hạn, chưa dùng
    remaining_budget: Decimal   # Ngân sách thực tế còn lại (budget - spent)
    available_to_issue: Decimal # Ngân sách còn được cấp thêm (budget - spent - committed)


def single_use_max_cost(v_discount_type: str, v_discount_value: Decimal, v_max_discount_value: Optional[Decimal]) -> Decimal:
    """Chi phí tối đa của 1 mã dùng 1 lần: số tiền cố định (fixed) hoặc mức trần (percent)."""
    if v_discount_type == "fixed":
        return Decimal(v_discount_value)
    return Decimal(v_max_discount_value or v_discount_value)


def spent_by_promotion(db: Session, promotion_ids: Optional[Iterable[int]] = None) -> Dict[int, Decimal]:
    """Tổng tiền đã giảm thực tế (chưa tính đơn hủy) cho từng chương trình, gộp cả 3 loại."""
    ids = list(set(promotion_ids)) if promotion_ids is not None else None
    if ids is not None and not ids:
        return {}

    totals: Dict[int, Decimal] = {}

    def _add(pid: int, amount) -> None:
        if pid is not None and amount:
            totals[pid] = totals.get(pid, ZERO) + Decimal(amount)

    # 1. Voucher chương trình
    q1 = (
        db.query(Order.promotion_id, func.coalesce(func.sum(Order.discount_amount), 0))
        .filter(Order.promotion_id.isnot(None), Order.status != "Cancelled")
    )
    if ids is not None:
        q1 = q1.filter(Order.promotion_id.in_(ids))
    for pid, amt in q1.group_by(Order.promotion_id).all():
        _add(pid, amt)

    # 2. Mã dùng 1 lần đã gắn với đơn chưa hủy
    q2 = (
        db.query(SingleUseVoucher.promotion_id, func.coalesce(func.sum(Order.discount_amount), 0))
        .join(Order, Order.order_id == SingleUseVoucher.used_order_id)
        .filter(Order.status != "Cancelled")
    )
    if ids is not None:
        q2 = q2.filter(SingleUseVoucher.promotion_id.in_(ids))
    for pid, amt in q2.group_by(SingleUseVoucher.promotion_id).all():
        _add(pid, amt)

    # 3. Ưu đãi sản phẩm (chênh lệch giá niêm yết - giá bán x số lượng)
    q3 = (
        db.query(
            OrderDetail.promotion_id,
            func.coalesce(func.sum((OrderDetail.original_price - OrderDetail.price) * OrderDetail.quantity), 0),
        )
        .join(Order, Order.order_id == OrderDetail.order_id)
        .filter(
            OrderDetail.promotion_id.isnot(None),
            OrderDetail.original_price.isnot(None),
            OrderDetail.original_price > OrderDetail.price,
            Order.status != "Cancelled",
        )
    )
    if ids is not None:
        q3 = q3.filter(OrderDetail.promotion_id.in_(ids))
    for pid, amt in q3.group_by(OrderDetail.promotion_id).all():
        _add(pid, amt)

    return totals


def committed_by_promotion(
    db: Session, promotion_ids: Optional[Iterable[int]] = None, now: Optional[datetime] = None
) -> Dict[int, Decimal]:
    """Tổng mức giảm tối đa đã cấp cho các mã dùng 1 lần chưa dùng & còn hạn."""
    ids = list(set(promotion_ids)) if promotion_ids is not None else None
    if ids is not None and not ids:
        return {}
    now = now or datetime.now()
    q = (
        db.query(
            SingleUseVoucher.promotion_id,
            func.coalesce(
                func.sum(func.coalesce(SingleUseVoucher.max_discount_value, SingleUseVoucher.discount_value)),
                0,
            ),
        )
        .filter(
            SingleUseVoucher.status == "Unused",
            (SingleUseVoucher.expires_at.is_(None)) | (SingleUseVoucher.expires_at >= now),
        )
    )
    if ids is not None:
        q = q.filter(SingleUseVoucher.promotion_id.in_(ids))
    return {pid: Decimal(amt) for pid, amt in q.group_by(SingleUseVoucher.promotion_id).all()}


def budget_stats_map(db: Session, promotions: Iterable[Promotion]) -> Dict[int, BudgetStats]:
    """Tính `BudgetStats` cho danh sách chương trình bằng ít câu truy vấn gom nhóm."""
    promo_list = list(promotions)
    ids = [p.promotion_id for p in promo_list]
    spent_map = spent_by_promotion(db, ids)
    committed_map = committed_by_promotion(db, ids)
    result: Dict[int, BudgetStats] = {}
    for p in promo_list:
        budget = Decimal(p.budget)
        spent = spent_map.get(p.promotion_id, ZERO)
        committed = committed_map.get(p.promotion_id, ZERO)
        result[p.promotion_id] = BudgetStats(
            budget=budget,
            spent_amount=spent,
            committed_amount=committed,
            remaining_budget=max(ZERO, budget - spent),
            available_to_issue=max(ZERO, budget - spent - committed),
        )
    return result


def get_budget_stats(db: Session, promo: Promotion) -> BudgetStats:
    """Tính `BudgetStats` cho một chương trình."""
    return budget_stats_map(db, [promo])[promo.promotion_id]


def remaining_budget_for(db: Session, promo: Promotion) -> Decimal:
    """Ngân sách thực tế còn lại (Tầng 2) của chương trình `promo`."""
    spent = spent_by_promotion(db, [promo.promotion_id]).get(promo.promotion_id, ZERO)
    return max(ZERO, Decimal(promo.budget) - spent)


def available_to_issue_for(db: Session, promo: Promotion) -> Decimal:
    """Ngân sách còn được phép phát hành thêm (Tầng 1) của chương trình `promo`."""
    return get_budget_stats(db, promo).available_to_issue


__all__ = [
    "ZERO",
    "BudgetStats",
    "single_use_max_cost",
    "spent_by_promotion",
    "committed_by_promotion",
    "budget_stats_map",
    "get_budget_stats",
    "remaining_budget_for",
    "available_to_issue_for",
]

