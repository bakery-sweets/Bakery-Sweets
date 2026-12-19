from typing import Optional, List, Literal
from pydantic import BaseModel, Field
from datetime import datetime
from decimal import Decimal

class InvoiceTierInput(BaseModel):
    min_order_value: Decimal = Field(..., ge=0)
    discount_percentage: Decimal = Field(..., gt=0, le=100)
    # Bắt buộc nhập mức giảm tối đa (> 0) để kiểm soát hạn mức ngân sách chương trình
    max_discount_value: Decimal = Field(..., gt=0)

class PromotionInput(BaseModel):
    promotion_code: str = Field(..., min_length=1, max_length=50)
    promotion_name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    start_date: datetime
    end_date: datetime
    status: Literal["Draft", "Active", "Paused", "Expired"] = "Active"
    # Ngân sách (quota tiền) tối đa bắt buộc > 0 cho toàn chương trình
    budget: Decimal = Field(..., gt=0)
    usage_limit_per_user: int = Field(1, ge=1)
    # None: không giới hạn tổng lượt dùng
    total_usage_limit: Optional[int] = Field(None, ge=1)
    tiers: List[InvoiceTierInput] = Field(..., min_length=1)

class PromotionStatusUpdate(BaseModel):
    status: Literal["Draft", "Active", "Paused", "Expired"]

class InvoiceTierOut(BaseModel):
    min_order_value: Decimal
    discount_percentage: Decimal
    max_discount_value: Optional[Decimal] = None

class AdminPromotionOut(BaseModel):
    promotion_id: int
    promotion_code: str
    promotion_name: str
    description: Optional[str] = None
    start_date: datetime
    end_date: datetime
    status: str
    budget: Decimal
    spent_amount: Decimal = Decimal("0.00")
    committed_amount: Decimal = Decimal("0.00")
    remaining_budget: Decimal = Decimal("0.00")
    available_to_issue: Decimal = Decimal("0.00")
    usage_limit_per_user: Optional[int] = None
    total_usage_limit: Optional[int] = None
    # Số đơn (chưa hủy) đã dùng mã, cùng cách đếm với lúc khách áp mã
    used_count: int = 0
    product_count: int = 0
    voucher_count: int = 0
    tiers: List[InvoiceTierOut] = []
    created_at: Optional[datetime] = None
