from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.api.deps import get_db
from app.services.client.product_service import ClientProductService
from app.schemas.client.product import ClientProductOut, ClientCategoryOut
from app.schemas.common import ResponseBase

router = APIRouter()

@router.get("", response_model=ResponseBase[List[ClientProductOut]], summary="Xem danh sách bánh")
def list_products(
    category: Optional[str] = Query(None, description="Tên danh mục hoặc ALL"),
    search: Optional[str] = Query(None, description="Từ khóa tìm kiếm"),
    db: Session = Depends(get_db),
):
    """Danh sách bánh đang bán, lọc theo tên loại và từ khóa, kèm giá sau ưu đãi."""
    return ResponseBase(data=ClientProductService.list_products(db, category_name=category, search=search))

@router.get("/categories", response_model=ResponseBase[List[ClientCategoryOut]], summary="Lấy danh mục bánh")
def list_categories(db: Session = Depends(get_db)):
    """Các loại bánh đang có ít nhất một bánh đang bán, dùng làm nút lọc trên trang khách."""
    cats = ClientProductService.get_categories(db)
    out = [
        ClientCategoryOut(
            category_id=c.category_id,
            category_name=c.category_name,
            description=c.description,
        )
        for c in cats
    ]
    return ResponseBase(data=out)

@router.get("/best-sellers", response_model=ResponseBase[List[ClientProductOut]], summary="Top bánh bán chạy nhất")
def list_best_sellers(limit: int = 4, db: Session = Depends(get_db)):
    """Các bánh bán chạy nhất (mặc định 4) kèm giá sau ưu đãi, dùng ở trang chủ."""
    return ResponseBase(data=ClientProductService.list_best_sellers(db, limit=limit))

@router.get("/{product_id}", response_model=ResponseBase[ClientProductOut], summary="Xem chi tiết một món bánh")
def get_product(product_id: int, db: Session = Depends(get_db)):
    """Chi tiết một bánh đang bán kèm các size và giá sau ưu đãi."""
    return ResponseBase(data=ClientProductService.get_product_detail(db, product_id))
