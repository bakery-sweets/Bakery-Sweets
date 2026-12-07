import re
from typing import Optional, List, Literal
from pydantic import BaseModel, Field, field_validator
from pydantic_core import PydanticCustomError
from datetime import datetime
from decimal import Decimal

class CheckoutOrderItem(BaseModel):
    product_id: int
    size_id: int
    quantity: int = Field(..., gt=0)

class CheckoutRequest(BaseModel):
    recipient_name: str
    recipient_phone: str
    pickup_time: Optional[datetime] = None
    notes: Optional[str] = None
    payment_method: Literal["COD", "Banking", "Momo", "Credit Card", "VNPay"] = "COD"
    items: Optional[List[CheckoutOrderItem]] = None
    voucher_code: Optional[str] = None

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, v: Optional[str]) -> Optional[str]:
        """Kiểm tra ghi chú: tối đa 200 ký tự, 50 chữ, chữ dài ≤ 25 ký tự, không lặp 1 ký tự từ 5 lần."""
        if v:
            v_trimmed = v.strip()
            if not v_trimmed:
                return None
            if len(v_trimmed) > 200:
                raise ValueError("Ghi chú không được vượt quá 200 ký tự")
            words = v_trimmed.split()
            if len(words) > 50:
                raise ValueError("Ghi chú không được chứa quá 50 chữ")
            # Chặn 1 chữ kéo dài vô nghĩa không có dấu cách (vd: aaaaaaaaaaaaaaaaaaaaaaaaaaaaa)
            if any(len(w) > 25 for w in words):
                raise ValueError("Ghi chú không được chứa từ quá dài")
            # Chặn ký tự lặp liên tiếp vô nghĩa >= 5 lần (vd: aaaaa...)
            if re.search(r'(.)\1{4,}', v_trimmed):
                raise ValueError("Ghi chú không được chứa ký tự lặp lại nhiều lần")
            return v_trimmed
        return v

PHONE_PATTERN = re.compile(r"^0\d{9}$")


class GuestCheckoutRequest(CheckoutRequest):
    """
    Đặt hàng không cần đăng nhập: khách tự nhập thông tin người đặt (thay cho thông tin tài khoản)
    và gửi kèm danh sách món trong giỏ tạm của trình duyệt.
    """
    customer_name: str = Field(..., max_length=100)
    customer_phone: str
    items: List[CheckoutOrderItem] = Field(..., min_length=1)

    @field_validator("customer_name", "recipient_name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Gộp khoảng trắng thừa trong tên người đặt / người nhận; độ dài phải từ 2 đến 100 ký tự."""
        v = " ".join(v.split())
        if len(v) < 2:
            raise PydanticCustomError("name_required", "Vui lòng nhập họ tên (ít nhất 2 ký tự)")
        if len(v) > 100:
            raise PydanticCustomError("name_too_long", "Họ tên không được vượt quá 100 ký tự")
        return v

    @field_validator("customer_phone", "recipient_phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        """Bỏ khoảng trắng trong SĐT người đặt / người nhận; bắt buộc 10 chữ số, bắt đầu bằng 0."""
        v = re.sub(r"\s+", "", v)
        if not PHONE_PATTERN.match(v):
            raise PydanticCustomError("phone_invalid", "Số điện thoại phải gồm đúng 10 chữ số và bắt đầu bằng 0")
        return v


class CancelOrderRequest(BaseModel):
    note: Optional[str] = None

class ClientOrderDetailOut(BaseModel):
    product_id: int
    product_name: str
    image: Optional[str] = None
    size_id: int
    size_name: str
    quantity: int
    price: Decimal
    # Giá niêm yết trước ưu đãi sản phẩm (None: món không được giảm)
    original_price: Optional[Decimal] = None
    total_price: Decimal
    note: Optional[str] = None

class ClientOrderOut(BaseModel):
    order_id: int
    order_code: Optional[str] = None
    recipient_name: str
    recipient_phone: str
    pickup_time: Optional[datetime] = None
    notes: Optional[str] = None
    promotion_id: Optional[int] = None
    promotion_code: Optional[str] = None
    # Mã dùng 1 lần đã áp cho đơn (promotion_code cũng trả mã này để hiển thị chung)
    voucher_code: Optional[str] = None
    total_quantity: int
    total_cost: Decimal
    discount_amount: Decimal
    final_cost: Decimal
    payment_method: str
    payment_status: str
    status: str
    order_date: datetime
    details: List[ClientOrderDetailOut] = []
    # Chỉ có khi khách đặt không đăng nhập: dùng để tải hóa đơn PDF ngay sau khi đặt (hết hạn sau 7 ngày)
    invoice_token: Optional[str] = None
