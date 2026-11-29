from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from decimal import Decimal

# Cart Schemas
class CartItemAdd(BaseModel):
    product_id: int
    size_id: int
    quantity: int = Field(1, gt=0)

class CartItemUpdate(BaseModel):
    quantity: int = Field(..., ge=0)

class CartItemOut(BaseModel):
    cart_id: int
    product_id: int
    product_name: str
    image: Optional[str] = None
    size_id: int
    size_name: str
    price: Decimal
    original_price: Optional[Decimal] = None
    discount_percentage: Optional[Decimal] = None
    quantity: int
    subtotal: Decimal
    stock_quantity: int = 0  # Tồn kho của size, để giỏ hàng chặn tăng quá số lượng

    class Config:
        from_attributes = True

# Order Schemas
class OrderItemCreate(BaseModel):
    product_id: int
    size_id: int
    quantity: int
    note: Optional[str] = None

class OrderCreate(BaseModel):
    recipient_name: str
    recipient_phone: str
    pickup_time: Optional[datetime] = None
    notes: Optional[str] = None
    # Mã giảm giá khách nhập / chọn (mã chương trình hoặc mã dùng 1 lần), giống Web
    voucher_code: Optional[str] = None
    # App bản cũ gửi id chương trình khuyến mãi; chỉ dùng khi không có voucher_code
    promotion_id: Optional[int] = None
    payment_method: str = "COD"
    items: List[OrderItemCreate]

class GuestOrderCreate(OrderCreate):
    """
    Đặt hàng không cần đăng nhập (giống Web): khách nhập họ tên & SĐT người đặt thay cho thông tin tài khoản,
    gửi kèm các món trong giỏ tạm của App. Server kiểm tra dữ liệu và trả lỗi dạng chuỗi để App hiện được.
    """
    customer_name: str
    customer_phone: str

class OrderDetailOut(BaseModel):
    product_id: int
    product_name: str
    image: Optional[str] = None
    size_id: int
    size_name: str
    quantity: int
    price: Decimal
    original_price: Optional[Decimal] = None
    subtotal: Decimal
    note: Optional[str] = None

    class Config:
        from_attributes = True

class OrderStatusLogOut(BaseModel):
    log_id: int
    old_status: Optional[str] = None
    new_status: str
    note: Optional[str] = None
    changed_at: datetime
    changed_by: Optional[str] = None

    class Config:
        from_attributes = True

class OrderOut(BaseModel):
    order_id: int
    order_code: Optional[str] = None
    customer_id: int
    recipient_name: str
    recipient_phone: str
    pickup_time: Optional[datetime] = None
    notes: Optional[str] = None
    promotion_id: Optional[int] = None
    # Mã đã áp cho đơn: mã chương trình hoặc mã dùng 1 lần (voucher_code chỉ có với mã dùng 1 lần)
    promotion_code: Optional[str] = None
    voucher_code: Optional[str] = None
    discount_amount: Decimal
    total_quantity: int
    total_cost: Decimal
    final_cost: Decimal
    payment_method: str
    payment_status: str
    status: str
    order_date: datetime
    details: List[OrderDetailOut] = []
    status_logs: List[OrderStatusLogOut] = []

    class Config:
        from_attributes = True
