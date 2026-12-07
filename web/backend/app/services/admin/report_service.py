from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Dict, Hashable, List, Optional, Tuple, Union
from sqlalchemy import case, desc, func
from sqlalchemy.orm import Session, selectinload
from thesweets_common.models.order import Order, OrderDetail, OrderStatusLog
from thesweets_common.models.product import Category, Product
from thesweets_common.models.user import User
from thesweets_common.models.import_receipt import ImportReceipt
from app.schemas.admin.report import (
    GroupBy,
    PeriodProductOut,
    PivotRowOut,
    QuarterProductRowOut,
    TopProductsByQuarterOut,
    PivotTableOut,
    ProductSaleOut,
    ReportFilter,
    ReportSummaryOut,
    RevenueReportOut,
    TimeRowOut,
)
from app.services.export.excel_service import ExcelExportService

ZERO = Decimal("0")
# Số sản phẩm bán chạy hiển thị cho mỗi kỳ trên biểu đồ theo thời gian
TOP_PER_PERIOD = 3
UNKNOWN_STAFF = "Chưa xác định"

# Khóa của một kỳ: ngày -> date, tháng/quý -> (năm, tháng/quý), năm -> năm
PeriodKey = Union[date, Tuple[int, int], int]

def _period_key(group: GroupBy, d: Union[date, datetime]) -> PeriodKey:
    """Khóa kỳ chứa ngày `d`: ngày, (năm, tháng), (năm, quý) hoặc năm, tùy `group`."""
    if group == "day":
        return d.date() if isinstance(d, datetime) else d
    if group == "month":
        return (d.year, d.month)
    if group == "quarter":
        return (d.year, (d.month - 1) // 3 + 1)
    return d.year

def _period_label(group: GroupBy, key: PeriodKey) -> str:
    """Nhãn tiếng Việt của một kỳ để làm tên cột/dòng: `dd/mm/yyyy`, Tháng, Quý hoặc Năm."""
    if group == "day":
        return f"{key:%d/%m/%Y}"
    if group == "month":
        return f"Tháng {key[1]:02d}/{key[0]}"
    if group == "quarter":
        return f"Quý {key[1]}/{key[0]}"
    return f"Năm {key}"

def _period_bounds(group: GroupBy, key: PeriodKey) -> Tuple[date, date]:
    """Ngày đầu và ngày cuối của một kỳ"""
    if group == "day":
        return key, key
    if group == "month":
        year, month = key
        nxt = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
        return date(year, month, 1), nxt - timedelta(days=1)
    if group == "quarter":
        year, q = key
        first = date(year, 3 * q - 2, 1)
        nxt = date(year + 1, 1, 1) if q == 4 else date(year, 3 * q + 1, 1)
        return first, nxt - timedelta(days=1)
    return date(key, 1, 1), date(key, 12, 31)

def _period_keys(group: GroupBy, from_date: date, to_date: date) -> List[PeriodKey]:
    """Mọi kỳ nằm trong [from_date, to_date] theo thứ tự thời gian, kể cả kỳ không phát sinh"""
    keys: List[PeriodKey] = []
    d = from_date
    while d <= to_date:
        key = _period_key(group, d)
        if not keys or keys[-1] != key:
            keys.append(key)
        d += timedelta(days=1)
    return keys

def full_name(person) -> str:
    """Ghép `first_name` và `last_name` thành họ tên, bỏ phần trống."""
    return " ".join(p for p in (person.first_name, person.last_name) if p).strip()

def staff_key(name: str, phone: str) -> str:
    """Khóa của một nhân viên trong bảng thống kê: SĐT, không có SĐT thì dùng tên hiển thị"""
    return phone or name

def _add(acc: Dict[Hashable, dict], row_key: str, name: str, sub: str, period: PeriodKey, amount: Decimal, count: int):
    """Cộng tiền vào ô (dòng `row_key`, kỳ `period`) và cộng số lượng của dòng trong bảng chéo đang gom."""
    row = acc.setdefault(row_key, {"key": row_key, "name": name, "sub": sub, "values": {}, "count": 0})
    row["values"][period] = row["values"].get(period, ZERO) + amount
    row["count"] += count

def _pivot(group: GroupBy, periods: List[PeriodKey], acc: Dict[Hashable, dict]) -> PivotTableOut:
    """Đổi dữ liệu đã gom thành bảng chéo (mỗi kỳ một cột), dòng xếp theo tổng tiền giảm dần, kèm tổng cột."""
    rows = []
    for r in acc.values():
        values = [r["values"].get(p, ZERO) for p in periods]
        rows.append(PivotRowOut(key=r["key"], name=r["name"], sub=r["sub"], count=r["count"], values=values, total=sum(values, ZERO)))
    rows.sort(key=lambda r: (-r.total, r.name))
    column_totals = [sum((r.values[i] for r in rows), ZERO) for i in range(len(periods))]
    return PivotTableOut(
        columns=[_period_label(group, p) for p in periods],
        rows=rows,
        column_totals=column_totals,
        count=sum(r.count for r in rows),
        total=sum(column_totals, ZERO),
    )

class AdminReportService:
    @staticmethod
    def completed_orders(db: Session, start: datetime, end: datetime) -> List[Order]:
        """Hóa đơn = đơn Completed có ngày đặt trong [start, end), kèm khách hàng và chi tiết món"""
        return (
            db.query(Order)
            .options(
                selectinload(Order.details).selectinload(OrderDetail.product).selectinload(Product.category),
                selectinload(Order.details).selectinload(OrderDetail.size),
                selectinload(Order.promotion),
                selectinload(Order.customer),
            )
            .filter(Order.status == "Completed", Order.order_date >= start, Order.order_date < end)
            .order_by(Order.order_date)
            .all()
        )

    @staticmethod
    def top_products_by_quarter(db: Session, year: int, limit: int = 5, quarter: Optional[int] = None) -> TopProductsByQuarterOut:
        """
        Top N sản phẩm có tiền bán cao nhất trong năm (hoặc trong quý `quarter` nếu có), tách theo 4 quý.
        Gom nhóm ngay trong SQL; "xoay" quý thành cột bằng SUM(CASE WHEN QUARTER(ngày) = k THEN tiền ELSE 0 END).
        Tiền 1 dòng = số lượng x đơn giá lúc bán (chưa trừ voucher hóa đơn), chỉ tính đơn đã hoàn tất.
        """
        line_total = OrderDetail.quantity * OrderDetail.price
        order_quarter = func.quarter(Order.order_date)
        quarter_cols = [func.sum(case((order_quarter == q, line_total), else_=0)).label(f"q{q}") for q in (1, 2, 3, 4)]
        total = func.sum(line_total).label("total")
        rank_by = quarter_cols[quarter - 1] if quarter else total   # cột dùng để xếp hạng
        rows = (
            db.query(
                Product.product_id,
                Product.product_name,
                Category.category_name,
                func.sum(OrderDetail.quantity).label("quantity"),
                *quarter_cols,
                total,
            )
            .select_from(OrderDetail)
            .join(Order, Order.order_id == OrderDetail.order_id)
            .join(Product, Product.product_id == OrderDetail.product_id)
            .outerjoin(Category, Category.category_id == Product.category_id)   # bánh chưa có danh mục vẫn được tính
            .filter(
                Order.status == "Completed",
                # Lọc theo khoảng thay vì YEAR(order_date) = năm để CSDL dùng được index của cột ngày
                Order.order_date >= datetime(year, 1, 1),
                Order.order_date < datetime(year + 1, 1, 1),
            )
            .group_by(Product.product_id, Product.product_name, Category.category_name)
            .having(rank_by > 0)   # xem theo quý: bỏ bánh không bán được trong quý đó
            .order_by(desc(rank_by.name), Product.product_name)
            .limit(limit)
            .all()
        )
        out_rows = [
            QuarterProductRowOut(
                product_id=r.product_id,
                product_name=r.product_name,
                category=r.category_name or "Khác",
                quantity=int(r.quantity or 0),
                quarters=[r.q1 or ZERO, r.q2 or ZERO, r.q3 or ZERO, r.q4 or ZERO],
                total=r.total or ZERO,
            )
            for r in rows
        ]
        quarter_totals = [sum((r.quarters[i] for r in out_rows), ZERO) for i in range(4)]
        return TopProductsByQuarterOut(
            year=year, limit=limit, quarter=quarter, rows=out_rows,
            quarter_totals=quarter_totals, total=sum(quarter_totals, ZERO),
        )

    @staticmethod
    def revenue_report(db: Session, f: ReportFilter) -> RevenueReportOut:
        """Báo cáo doanh thu cho màn hình Thống kê theo bộ lọc `f`."""
        return AdminReportService._build(db, f)[0]

    @staticmethod
    def export_excel(db: Session, f: ReportFilter) -> Tuple[bytes, str]:
        """File Excel của báo cáo doanh thu (cùng số liệu với màn hình) và tên file gợi ý"""
        report, orders = AdminReportService._build(db, f)
        filename = f"bao-cao-doanh-thu-{f.from_date:%Y%m%d}-{f.to_date:%Y%m%d}.xlsx"
        return ExcelExportService.revenue_report(report, orders), filename

    @staticmethod
    def staff_of_orders(db: Session, start: datetime, end: datetime) -> Dict[int, Tuple[str, str]]:
        """
        Nhân viên lập hóa đơn = người chuyển đơn sang 'Completed' (lần đầu) trong lịch sử trạng thái.
        changed_by lưu SĐT tài khoản nhân viên; trả về {order_id: (tên, SĐT)}.
        """
        logs = (
            db.query(OrderStatusLog.order_id, OrderStatusLog.changed_by)
            .join(Order, Order.order_id == OrderStatusLog.order_id)
            .filter(
                Order.status == "Completed", Order.order_date >= start, Order.order_date < end,
                OrderStatusLog.new_status == "Completed",
            )
            .order_by(OrderStatusLog.changed_at, OrderStatusLog.log_id)
            .all()
        )
        first_by_order: Dict[int, str] = {}
        for order_id, changed_by in logs:
            first_by_order.setdefault(order_id, changed_by)

        phones = {p for p in first_by_order.values() if p}
        users = (
            db.query(User).options(selectinload(User.customer)).filter(User.phone.in_(phones)).all()
            if phones else []
        )
        names = {u.phone: (full_name(u.customer) if u.customer else "") or u.email for u in users}
        return {
            order_id: (names[phone], phone) if phone in names else (phone or UNKNOWN_STAFF, "")
            for order_id, phone in first_by_order.items()
        }

    @staticmethod
    def _data_years(db: Session) -> Tuple[int, int]:
        """Năm đầu và năm cuối có hóa đơn / phiếu nhập hoàn tất (luôn gồm năm hiện tại)"""
        years = [date.today().year]
        for low, high in (
            db.query(func.min(Order.order_date), func.max(Order.order_date)).filter(Order.status == "Completed").one(),
            db.query(func.min(ImportReceipt.import_date), func.max(ImportReceipt.import_date))
            .filter(ImportReceipt.status == "Completed").one(),
        ):
            years += [d.year for d in (low, high) if d]
        return min(years), max(years)

    @staticmethod
    def _build(db: Session, f: ReportFilter) -> Tuple[RevenueReportOut, List[Order]]:
        """Tính toàn bộ báo cáo: tổng quan, thu-chi theo kỳ, bảng chéo nhân viên/khách/sản phẩm; kèm hóa đơn."""
        start = datetime.combine(f.from_date, time.min)
        end = datetime.combine(f.to_date + timedelta(days=1), time.min)

        # Bảng thu - chi theo năm liệt kê đủ mọi năm có dữ liệu; các bảng khác chỉ dùng khoảng ngày lọc của mình
        first_year, last_year = AdminReportService._data_years(db)
        all_from, all_to = date(first_year, 1, 1), date(last_year, 12, 31)

        # Khoảng ngày của bảng thu - chi: theo ngày trong khoảng ngày, theo tháng / quý trong một năm, theo năm trên mọi năm
        if f.group_by == "day":
            t_from, t_to = f.time_from_date, f.time_to_date
        elif f.group_by == "year":
            t_from, t_to = all_from, all_to
        else:
            t_from, t_to = date(f.time_year, 1, 1), date(f.time_year, 12, 31)

        # Chỉ tải hóa đơn / phiếu nhập trong khoảng ngày mà các bảng cần (không tải mọi năm khi chỉ xem 1 năm)
        all_start = datetime.combine(min(f.from_date, t_from, f.detail_from_date), time.min)
        all_end = datetime.combine(max(f.to_date, t_to, f.detail_to_date) + timedelta(days=1), time.min)

        all_orders = AdminReportService.completed_orders(db, all_start, all_end)
        orders = [o for o in all_orders if start <= o.order_date < end]
        cancelled = db.query(Order).filter(
            Order.status == "Cancelled", Order.order_date >= start, Order.order_date < end
        ).count()
        all_receipts = (
            db.query(ImportReceipt.import_date, ImportReceipt.total_amount)
            .filter(ImportReceipt.status == "Completed", ImportReceipt.import_date >= all_start, ImportReceipt.import_date < all_end)
            .all()
        )
        receipts = [r for r in all_receipts if start <= r.import_date < end]

        # a) Tổng tiền hóa đơn trong khoảng ngày
        revenue = sum((o.final_cost for o in orders), ZERO)
        expense = sum((r.total_amount for r in receipts), ZERO)
        summary = ReportSummaryOut(
            invoice_count=len(orders),
            cancelled_count=cancelled,
            items_sold=sum(o.total_quantity for o in orders),
            gross_amount=sum((o.total_cost for o in orders), ZERO),
            discount_amount=sum((o.discount_amount or ZERO for o in orders), ZERO),
            revenue=revenue,
            import_count=len(receipts),
            expense=expense,
            profit=revenue - expense,
        )

        # Doanh thu từng sản phẩm trong khoảng ngày (biểu đồ)
        sales: Dict[Hashable, dict] = {}
        for o in orders:
            for d in o.details:
                row = sales.setdefault(d.product_id, {
                    "product_id": d.product_id,
                    "name": d.product.product_name if d.product else f"#{d.product_id}",
                    "category": d.product.category.category_name if d.product and d.product.category else "Khác",
                    "quantity": 0,
                    "amount": ZERO,
                })
                row["quantity"] += d.quantity
                row["amount"] += d.price * d.quantity
        product_sales = sorted((ProductSaleOut(**r) for r in sales.values()), key=lambda r: r.amount, reverse=True)

        # b) Thu - chi - lợi nhuận theo ngày / tháng / quý / năm (khoảng t_from - t_to tính ở trên)
        periods = _period_keys(f.group_by, t_from, t_to)
        t_start = datetime.combine(t_from, time.min)
        t_end = datetime.combine(t_to + timedelta(days=1), time.min)
        time_orders = [o for o in all_orders if t_start <= o.order_date < t_end]
        time_receipts = [r for r in all_receipts if t_start <= r.import_date < t_end]
        buckets = {p: {"invoice_count": 0, "revenue": ZERO, "import_count": 0, "expense": ZERO} for p in periods}
        # Tiền bán của từng sản phẩm trong từng kỳ: {kỳ: {product_id: {...}}}
        period_sales: Dict[PeriodKey, Dict[int, dict]] = {p: {} for p in periods}
        for o in time_orders:
            period = _period_key(f.group_by, o.order_date)
            b = buckets[period]
            b["invoice_count"] += 1
            b["revenue"] += o.final_cost
            for d in o.details:
                row = period_sales[period].setdefault(d.product_id, {
                    "product_id": d.product_id,
                    "name": d.product.product_name if d.product else f"#{d.product_id}",
                    "category": d.product.category.category_name if d.product and d.product.category else "Khác",
                    "quantity": 0,
                    "amount": ZERO,
                })
                row["quantity"] += d.quantity
                row["amount"] += d.price * d.quantity
        for r in time_receipts:
            b = buckets[_period_key(f.group_by, r.import_date)]
            b["import_count"] += 1
            b["expense"] += r.total_amount
        by_time = [
            TimeRowOut(
                label=_period_label(f.group_by, p),
                # Kỳ đầu / cuối có thể bị cắt bởi khoảng ngày đang xem (xem theo ngày)
                from_date=max(_period_bounds(f.group_by, p)[0], t_from),
                to_date=min(_period_bounds(f.group_by, p)[1], t_to),
                profit=b["revenue"] - b["expense"],
                # Top 3 sản phẩm của kỳ: giảm dần theo tiền, bằng tiền thì theo tên
                top_products=[
                    PeriodProductOut(**r)
                    for r in sorted(period_sales[p].values(), key=lambda r: (-r["amount"], r["name"]))[:TOP_PER_PERIOD]
                ],
                **b,
            )
            for p, b in buckets.items()
        ]

        # c) Nhân viên, d) khách hàng, e) sản phẩm — trong khoảng ngày riêng, mỗi cột một ngày / tháng / quý / năm
        d_group = f.detail_group_by
        d_start = datetime.combine(f.detail_from_date, time.min)
        d_end = datetime.combine(f.detail_to_date + timedelta(days=1), time.min)
        d_periods = _period_keys(d_group, f.detail_from_date, f.detail_to_date)
        staff_of = AdminReportService.staff_of_orders(db, d_start, d_end)
        by_staff: Dict[Hashable, dict] = {}
        by_customer: Dict[Hashable, dict] = {}
        by_product: Dict[Hashable, dict] = {}
        for o in all_orders:
            if not d_start <= o.order_date < d_end:
                continue
            period = _period_key(d_group, o.order_date)
            staff_name, staff_phone = staff_of.get(o.order_id, (UNKNOWN_STAFF, ""))
            _add(by_staff, staff_key(staff_name, staff_phone), staff_name, staff_phone, period, o.final_cost, 1)

            c = o.customer
            customer_name = (full_name(c) if c else "") or o.recipient_name
            _add(by_customer, str(o.customer_id), customer_name, c.phone if c else o.recipient_phone, period, o.final_cost, 1)

            for d in o.details:
                category = d.product.category.category_name if d.product and d.product.category else "Khác"
                product_name = d.product.product_name if d.product else f"#{d.product_id}"
                _add(by_product, str(d.product_id), product_name, category, period, d.price * d.quantity, d.quantity)

        report = RevenueReportOut(
            from_date=f.from_date,
            to_date=f.to_date,
            time_from_date=f.time_from_date,
            time_to_date=f.time_to_date,
            time_year=f.time_year,
            group_by=f.group_by,
            detail_from_date=f.detail_from_date,
            detail_to_date=f.detail_to_date,
            detail_group_by=d_group,
            first_year=first_year,
            last_year=last_year,
            summary=summary,
            product_sales=product_sales,
            by_time=by_time,
            by_staff=_pivot(d_group, d_periods, by_staff),
            by_customer=_pivot(d_group, d_periods, by_customer),
            by_product=_pivot(d_group, d_periods, by_product),
        )
        return report, orders
