"""Danh sách hóa đơn của một dòng thống kê (form phụ của cửa sổ xem chi tiết trên trang Báo cáo doanh thu)"""
from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional
from pydantic import BaseModel

# Dòng thống kê được mở: một kỳ (ngày / tháng / quý / năm), một nhân viên, một khách hàng hoặc một sản phẩm
ReportDimension = Literal["period", "staff", "customer", "product"]

class ReportInvoiceFilter(BaseModel):
    dimension: ReportDimension
    key: Optional[str] = None   # Khóa của dòng (PivotRowOut.key / product_id); "period" không cần khóa
    from_date: date
    to_date: date
    page: int = 1
    page_size: int = 10

class ReportInvoiceLineOut(BaseModel):
    """Một món trên hóa đơn"""
    product_id: int
    product_name: str
    size_name: str
    quantity: int
    price: Decimal              # Đơn giá lúc bán (đã trừ khuyến mãi sản phẩm)
    original_price: Optional[Decimal] = None
    amount: Decimal             # price x quantity

class ReportInvoiceOut(BaseModel):
    order_id: int
    order_code: Optional[str] = None
    order_date: datetime
    customer_name: str
    customer_phone: str
    staff_name: str             # Nhân viên lập hóa đơn (người chuyển đơn sang Hoàn tất)
    payment_method: Optional[str] = None
    total_quantity: int
    total_cost: Decimal         # Tiền hàng trước voucher
    discount_amount: Decimal
    final_cost: Decimal         # Tiền hóa đơn
    # Khi mở theo sản phẩm: số lượng và tiền bánh của riêng sản phẩm đó trên hóa đơn
    focus_quantity: Optional[int] = None
    focus_amount: Optional[Decimal] = None
    items: List[ReportInvoiceLineOut]

class ReportInvoiceSummaryOut(BaseModel):
    """Tổng của mọi hóa đơn khớp bộ lọc (không chỉ trang đang xem)"""
    invoice_count: int
    revenue: Decimal            # Tổng tiền hóa đơn
    quantity: int               # Tổng số bánh (theo sản phẩm: số bánh của sản phẩm đó)
    product_amount: Optional[Decimal] = None   # Theo sản phẩm: tổng tiền bánh của sản phẩm đó

class ReportInvoicePageOut(BaseModel):
    items: List[ReportInvoiceOut]
    total: int
    page: int
    page_size: int
    total_pages: int
    summary: ReportInvoiceSummaryOut
