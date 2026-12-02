from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_admin
from thesweets_common.models.user import User
from thesweets_common.models.product import Category
from app.schemas.admin.category import CategoryIn, CategoryOut
from app.schemas.common import ResponseBase
from app.services.admin.category_service import AdminCategoryService

router = APIRouter()

def to_out(category: Category, product_count: int) -> CategoryOut:
    return CategoryOut(
        category_id=category.category_id,
        category_name=category.category_name,
        description=category.description,
        product_count=product_count,
    )

@router.get("", response_model=ResponseBase[List[CategoryOut]], summary="Danh sách danh mục (tìm theo tên / mô tả)")
def list_categories(
    search: Optional[str] = Query(None, description="Từ khóa trong tên hoặc mô tả"),
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return ResponseBase(data=[to_out(c, n) for c, n in AdminCategoryService.list(db, search)])

@router.get("/{category_id}", response_model=ResponseBase[CategoryOut], summary="Xem chi tiết danh mục")
def get_category(
    category_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return ResponseBase(data=to_out(*AdminCategoryService.get(db, category_id)))

@router.post("", response_model=ResponseBase[CategoryOut], status_code=status.HTTP_201_CREATED, summary="Thêm danh mục")
def create_category(
    data: CategoryIn,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return ResponseBase(message="Đã thêm danh mục", data=to_out(*AdminCategoryService.create(db, data)))

@router.put("/{category_id}", response_model=ResponseBase[CategoryOut], summary="Sửa danh mục")
def update_category(
    category_id: int,
    data: CategoryIn,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return ResponseBase(message="Đã cập nhật danh mục", data=to_out(*AdminCategoryService.update(db, category_id, data)))

@router.delete("/{category_id}", response_model=ResponseBase, summary="Xóa danh mục (chỉ khi không còn bánh)")
def delete_category(
    category_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    name = AdminCategoryService.delete(db, category_id)
    return ResponseBase(message=f"Đã xóa danh mục \"{name}\"")
