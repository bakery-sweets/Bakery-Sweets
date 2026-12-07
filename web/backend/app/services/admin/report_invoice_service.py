"""
Danh sách hóa đơn đứng sau một dòng thống kê của trang Báo cáo doanh thu (form phụ của cửa sổ xem chi tiết).

Dùng đúng quy ước của AdminReportService để số liệu khớp với biểu đồ / bảng vừa bấm:
  - Hóa đơn = đơn Completed, lọc theo ngày đặt (order_date)
  - Nhân viên lập hóa đơn = người chuyển đơn sang Completed đầu tiên (AdminReportService.staff_of_orders)
  - Tiền bánh của sản phẩm = đơn giá x số lượng trên hóa đơn (trước voucher)
"""
from datetime import datetime, time, timedelta
from decimal import Decimal
from typing import Dict, Optional, Tuple
from sqlalchemy import func, select
from sqlalchemy.orm import Query, Session, selectinload
from thesweets_common.models.order import Order, OrderDetail
from app.core.exceptions import BadRequestError
from app.schemas.admin.report_invoice import (
    ReportInvoiceFilter,
    ReportInvoiceLineOut,
    ReportInvoiceOut,
    ReportInvoicePageOut,
    ReportInvoiceSummaryOut,
)
from app.services.admin.report_service import UNKNOWN_STAFF, AdminReportService, full_name, staff_key
from app.services.pagination import page_window

ZERO = Decimal("0")
MAX_PAGE_SIZE = 50

def _int_key(key: Optional[str]) -> int:
    try:
        return int(key)
    except (TypeError, ValueError):
        raise BadRequestError("Khóa của dòng thống kê không hợp lệ")

class AdminReportInvoiceService:
    @staticmethod
    def invoices(db: Session, f: ReportInvoiceFilter) -> ReportInvoicePageOut:
        if f.from_date > f.to_date:
            raise BadRequestError("Từ ngày phải nhỏ hơn hoặc bằng Đến ngày")
        if f.dimension != "period" and not f.key:
            raise BadRequestError("Thiếu khóa của dòng thống kê")

        start = datetime.combine(f.from_date, time.min)
        end = datetime.combine(f.to_date + timedelta(days=1), time.min)
        staff_of = AdminReportService.staff_of_orders(db, start, end)

        query = db.query(Order).filter(Order.status == "Completed", Order.order_date >= start, Order.order_date < end)
        product_id = None
        if f.dimension == "customer":
            query = query.filter(Order.customer_id == _int_key(f.key))
        elif f.dimension == "product":
            product_id = _int_key(f.key)
            query = query.filter(Order.details.any(OrderDetail.product_id == product_id))
        elif f.dimension == "staff":
            order_ids = [oid for oid, (name, phone) in staff_of.items() if staff_key(name, phone) == f.key]
            if f.key == UNKNOWN_STAFF:
                # Hóa đơn không có lịch sử chuyển sang Hoàn tất cũng được gom vào "Chưa xác định"
                query = query.filter(Order.order_id.in_(order_ids) | Order.order_id.notin_(list(staff_of)))
            else:
                query = query.filter(Order.order_id.in_(order_ids))

        summary = AdminReportInvoiceService._summary(db, query, product_id)
        page_size = min(max(f.page_size, 1), MAX_PAGE_SIZE)
        page, total_pages, offset = page_window(summary.invoice_count, f.page, page_size)
        orders = (
            query.options(
                selectinload(Order.details).selectinload(OrderDetail.product),
                selectinload(Order.details).selectinload(OrderDetail.size),
                selectinload(Order.customer),
            )
            .order_by(Order.order_date.desc(), Order.order_id.desc())
            .offset(offset)
            .limit(page_size)
            .all()
        )
        return ReportInvoicePageOut(
            items=[AdminReportInvoiceService._invoice_out(o, staff_of, product_id) for o in orders],
            total=summary.invoice_count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            summary=summary,
        )

    @staticmethod
    def _summary(db: Session, query: Query, product_id: Optional[int]) -> ReportInvoiceSummaryOut:
        """Tổng trên mọi hóa đơn khớp bộ lọc, gom bằng SQL"""
        count, revenue, quantity = query.with_entities(
            func.count(Order.order_id),
            func.coalesce(func.sum(Order.final_cost), 0),
            func.coalesce(func.sum(Order.total_quantity), 0),
        ).one()
        product_amount = None
        if product_id is not None:
            order_ids = query.with_entities(Order.order_id).subquery()
            quantity, product_amount = (
                db.query(
                    func.coalesce(func.sum(OrderDetail.quantity), 0),
                    func.coalesce(func.sum(OrderDetail.quantity * OrderDetail.price), 0),
                )
                .filter(OrderDetail.product_id == product_id, OrderDetail.order_id.in_(select(order_ids.c.order_id)))
                .one()
            )
        return ReportInvoiceSummaryOut(
            invoice_count=count,
            revenue=revenue,
            quantity=int(quantity),
            product_amount=product_amount,
        )

    @staticmethod
    def _invoice_out(o: Order, staff_of: Dict[int, Tuple[str, str]], product_id: Optional[int]) -> ReportInvoiceOut:
        items = [
            ReportInvoiceLineOut(
                product_id=d.product_id,
                product_name=d.product.product_name if d.product else f"#{d.product_id}",
                size_name=d.size.size_name if d.size else "",
                quantity=d.quantity,
                price=d.price,
                original_price=d.original_price,
                amount=d.price * d.quantity,
            )
            for d in o.details
        ]
        focus = [i for i in items if i.product_id == product_id] if product_id is not None else []
        c = o.customer
        return ReportInvoiceOut(
            order_id=o.order_id,
            order_code=o.order_code,
            order_date=o.order_date,
            customer_name=(full_name(c) if c else "") or o.recipient_name,
            customer_phone=c.phone if c else o.recipient_phone,
            staff_name=staff_of.get(o.order_id, (UNKNOWN_STAFF, ""))[0],
            payment_method=o.payment_method,
            total_quantity=o.total_quantity,
            total_cost=o.total_cost,
            discount_amount=o.discount_amount or ZERO,
            final_cost=o.final_cost,
            focus_quantity=sum(i.quantity for i in focus) if product_id is not None else None,
            focus_amount=sum((i.amount for i in focus), ZERO) if product_id is not None else None,
            items=items,
        )
