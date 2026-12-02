from typing import Generic, TypeVar, Optional, List, Dict
from pydantic import BaseModel, Field

T = TypeVar("T")

class ResponseBase(BaseModel, Generic[T]):
    success: bool = True
    message: str = "Thành công"
    data: Optional[T] = None

class ExcelRowError(BaseModel):
    """Lỗi của một ô / dòng khi đọc file Excel nhập liệu hàng loạt"""
    row: int = Field(..., description="Số dòng trên Excel")
    column: Optional[str] = Field(None, description="Tên cột bị lỗi")
    message: str

class PageOut(BaseModel, Generic[T]):
    """Một trang dữ liệu phân trang ở máy chủ + số dòng từng tab (dùng cho các bảng quản trị)"""
    items: List[T]
    total: int                      # Số dòng của tab đang chọn
    page: int
    page_size: int
    total_pages: int
    counts: Dict[str, int] = {}     # Số dòng từng tab: {"all": ..., "<tab>": ...}
