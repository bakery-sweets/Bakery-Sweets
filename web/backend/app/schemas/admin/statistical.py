from typing import List, Optional
from pydantic import BaseModel
from decimal import Decimal
from app.schemas.admin.order import AdminOrderOut

class HourlyStatItem(BaseModel):
    label: str
    order_count: int
    revenue: Decimal
    percentage: float

class KitchenStockStats(BaseModel):
    total_imported: int
    total_sold: int
    total_in_stock: int
    ready_rate: float

class TopProductOverview(BaseModel):
    name: str
    quantity: int               # Số bánh bán ra trong năm (bỏ đơn đã hủy)
    stock: int                  # Tồn kho hiện tại (mọi kích cỡ)

class DashboardOverviewOut(BaseModel):
    """Số liệu trang Tổng quan trong năm hiện tại (đơn đang xử lý & tồn kho là số hiện tại)"""
    year: Optional[int] = None
    total_revenue: Decimal                  # Doanh thu đơn hoàn tất trong năm
    total_orders: int                       # Số đơn đặt trong năm
    total_products: int
    total_customers: int                    # Số khách đặt hàng trong năm
    completed_orders: int = 0
    active_orders: int = 0                  # Đơn đang chờ / chuẩn bị / sẵn sàng (hiện tại)
    paid_rate: float = 0.0                  # % đơn không hủy đã thanh toán
    top_product: Optional[TopProductOverview] = None
    hourly_stats: List[HourlyStatItem] = []
    kitchen_stats: Optional[KitchenStockStats] = None
    upcoming: List[AdminOrderOut] = []      # 3 đơn đang xử lý sắp tới giờ hẹn lấy
    latest: List[AdminOrderOut] = []        # 5 đơn mới nhất trong năm

class RevenueStatItem(BaseModel):
    date: str
    revenue: Decimal
    order_count: int

class TopProductItem(BaseModel):
    product_id: int
    product_name: str
    total_sold: int
    total_revenue: Decimal
