from datetime import date, datetime
from decimal import Decimal
from typing import Optional, Tuple
from sqlalchemy import and_, case, extract, func, or_
from sqlalchemy.orm import Session
from thesweets_common.models.order import Order, OrderDetail
from thesweets_common.models.product import Product, ProductSize
from thesweets_common.models.import_receipt import ImportReceipt, ImportReceiptDetail
from app.schemas.admin.statistical import DashboardOverviewOut, HourlyStatItem, KitchenStockStats, TopProductOverview
from app.services.admin.order_service import ACTIVE_STATUSES, AdminOrderService

ZERO = Decimal("0")

# Khung giờ hoạt động của tiệm bánh: (nhãn, từ giờ, tới giờ)
SLOTS = [
    ("09h", 8, 10),
    ("11h", 10, 12),
    ("14h-16h", 12, 16),
    ("17h", 16, 18),
    ("19h", 18, 20),
    ("21h", 20, 22),
]

class AdminStatsService:
    @staticmethod
    def get_dashboard_overview(db: Session, year: Optional[int] = None) -> Tuple[DashboardOverviewOut, list, list]:
        """
        Số liệu trang Tổng quan trong năm hiện tại (xem năm khác / chi tiết: trang Báo cáo doanh thu), tính hết bằng SQL.
        Trả về (số liệu, 3 đơn sắp tới hẹn lấy, 5 đơn mới nhất trong năm).
        """
        year = year or date.today().year
        start, end = datetime(year, 1, 1), datetime(year + 1, 1, 1)
        in_year = and_(Order.order_date >= start, Order.order_date < end)
        not_cancelled = Order.status != "Cancelled"
        completed = Order.status == "Completed"

        # 1. Đơn hàng trong năm: một câu SELECT với các hàm gộp có điều kiện
        row = db.query(
            func.count(Order.order_id).label("orders"),
            func.count(func.distinct(Order.customer_id)).label("customers"),
            func.coalesce(func.sum(case((completed, Order.final_cost), else_=0)), 0).label("revenue"),
            func.coalesce(func.sum(case((completed, 1), else_=0)), 0).label("completed"),
            func.coalesce(func.sum(case((not_cancelled, 1), else_=0)), 0).label("valid"),
            func.coalesce(func.sum(case((and_(not_cancelled, Order.payment_status == "Paid"), 1), else_=0)), 0).label("paid"),
        ).filter(in_year).one()
        paid_rate = float(round(int(row.paid) / int(row.valid) * 100, 1)) if row.valid else 0.0

        # Đơn đang xử lý là việc của hiện tại, không phụ thuộc năm đang xem
        active_orders = db.query(func.count(Order.order_id)).filter(Order.status.in_(ACTIVE_STATUSES)).scalar() or 0
        total_products = db.query(func.count(Product.product_id)).scalar() or 0

        # 2. Bánh bán chạy nhất năm (theo số lượng, bỏ đơn đã hủy)
        top = (
            db.query(Product.product_id, Product.product_name, func.sum(OrderDetail.quantity).label("qty"))
            .join(OrderDetail, OrderDetail.product_id == Product.product_id)
            .join(Order, Order.order_id == OrderDetail.order_id)
            .filter(in_year, not_cancelled)
            .group_by(Product.product_id, Product.product_name)
            .order_by(func.sum(OrderDetail.quantity).desc())
            .first()
        )
        top_product = None
        if top:
            stock = db.query(func.coalesce(func.sum(ProductSize.stock_quantity), 0)).filter(ProductSize.product_id == top.product_id).scalar()
            top_product = TopProductOverview(name=top.product_name, quantity=int(top.qty), stock=int(stock))

        # 3. Nhịp độ theo khung giờ (giờ đặt hoặc giờ hẹn lấy rơi vào khung) — mỗi khung 2 cột SUM(CASE ...)
        def in_slot(a: int, b: int):
            """Điều kiện SQL: giờ đặt hoặc giờ hẹn lấy của đơn nằm trong khung [a, b)."""
            return or_(
                and_(extract("hour", Order.order_date) >= a, extract("hour", Order.order_date) < b),
                and_(extract("hour", Order.pickup_time) >= a, extract("hour", Order.pickup_time) < b),
            )
        cols = []
        for _, a, b in SLOTS:
            cols.append(func.coalesce(func.sum(case((in_slot(a, b), 1), else_=0)), 0))
            cols.append(func.coalesce(func.sum(case((and_(in_slot(a, b), completed), Order.final_cost), else_=0)), 0))
        values = db.query(*cols).filter(in_year, not_cancelled).one()
        items = [
            {"label": label, "order_count": int(values[2 * i]), "revenue": Decimal(values[2 * i + 1])}
            for i, (label, _, _) in enumerate(SLOTS)
        ]
        max_rev = max((it["revenue"] for it in items), default=ZERO)
        max_cnt = max((it["order_count"] for it in items), default=0)
        hourly_stats = []
        for it in items:
            if max_rev > 0:
                pct = float(round(it["revenue"] / max_rev * 100, 1))
            elif max_cnt > 0:
                pct = float(round(it["order_count"] / max_cnt * 100, 1))
            else:
                pct = 0.0
            hourly_stats.append(HourlyStatItem(percentage=pct, **it))

        # 4. Tiến độ nhập hàng & tồn tủ mát: nhập / bán trong năm, tồn kho hiện tại
        total_in_stock = int(db.query(func.coalesce(func.sum(ProductSize.stock_quantity), 0)).scalar() or 0)
        total_sold = int(
            db.query(func.coalesce(func.sum(OrderDetail.quantity), 0))
            .join(Order, Order.order_id == OrderDetail.order_id)
            .filter(in_year, completed)
            .scalar() or 0
        )
        receipt_imported = int(
            db.query(func.coalesce(func.sum(ImportReceiptDetail.quantity), 0))
            .join(ImportReceipt, ImportReceipt.import_id == ImportReceiptDetail.import_id)
            .filter(ImportReceipt.status == "Completed", ImportReceipt.import_date >= start, ImportReceipt.import_date < end)
            .scalar() or 0
        )
        total_imported = max(receipt_imported, total_in_stock + total_sold)
        ready_rate = float(round(total_in_stock / total_imported * 100, 1)) if total_imported > 0 else 0.0

        # 5. Vài đơn để hiển thị: 3 đơn đang xử lý sắp tới giờ hẹn, 5 đơn mới nhất trong năm
        upcoming = (
            AdminOrderService.list_query(db)
            .filter(Order.status.in_(ACTIVE_STATUSES))
            .order_by(Order.pickup_time.is_(None), Order.pickup_time)
            .limit(3)
            .all()
        )
        latest = AdminOrderService.list_query(db).filter(in_year).order_by(Order.order_date.desc()).limit(5).all()

        overview = DashboardOverviewOut(
            year=year,
            total_revenue=Decimal(row.revenue),
            total_orders=int(row.orders),
            total_products=total_products,
            total_customers=int(row.customers),
            completed_orders=int(row.completed),
            active_orders=int(active_orders),
            paid_rate=paid_rate,
            top_product=top_product,
            hourly_stats=hourly_stats,
            kitchen_stats=KitchenStockStats(
                total_imported=total_imported,
                total_sold=total_sold,
                total_in_stock=total_in_stock,
                ready_rate=ready_rate,
            ),
        )
        return overview, upcoming, latest
