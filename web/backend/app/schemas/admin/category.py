from typing import Optional
from pydantic import BaseModel, Field, field_validator

class CategoryIn(BaseModel):
    """Dữ liệu thêm / sửa danh mục (loại bánh)"""
    category_name: str = Field(..., max_length=255)
    description: Optional[str] = None

    @field_validator("category_name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        """Bỏ khoảng trắng hai đầu tên danh mục; tên rỗng thì báo lỗi."""
        v = v.strip()
        if not v:
            raise ValueError("Tên danh mục không được để trống")
        return v

    @field_validator("description")
    @classmethod
    def blank_to_none(cls, v: Optional[str]) -> Optional[str]:
        """Bỏ khoảng trắng hai đầu mô tả; mô tả rỗng thì đổi thành `None`."""
        return v.strip() or None if v else None

class CategoryOut(BaseModel):
    category_id: int
    category_name: str
    description: Optional[str] = None
    product_count: int = 0      # Số bánh đang thuộc danh mục (kể cả bánh đã ngừng bán)
