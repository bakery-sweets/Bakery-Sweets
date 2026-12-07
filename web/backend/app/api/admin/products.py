from typing import List, Optional
from fastapi import APIRouter, Depends, status, Query, UploadFile, File
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_admin
from app.api.files import file_response, read_upload, XLSX
from thesweets_common.models.user import User
from app.services.admin.product_service import AdminProductService
from app.services.admin.upload_service import AdminUploadService
from app.services.excel_import import PRICE_TEMPLATE
from app.services.export.excel_service import ExcelExportService
from app.schemas.admin.product import (
    ProductCreate,
    ProductUpdate,
    AdminProductOut,
    ProductSizeOut,
    PriceExcelPreviewOut,
    PriceBulkUpdate,
)
from app.schemas.common import ResponseBase

router = APIRouter()

def _to_product_out(p) -> AdminProductOut:
    """Đổi `Product` thành `AdminProductOut` kèm loại bánh và giá, tồn kho từng size."""
    sizes_out = [
        ProductSizeOut(
            id=s.id,
            size_id=s.size_id,
            size_name=s.size.size_name if s.size else None,
            price=s.price,
            stock_quantity=s.stock_quantity,
        )
        for s in p.sizes
    ]
    return AdminProductOut(
        product_id=p.product_id,
        product_name=p.product_name,
        category_id=p.category_id,
        category_name=p.category.category_name if p.category else None,
        status=p.status,
        ingredients=p.ingredients,
        expiration_date=p.expiration_date,
        storage_instructions=p.storage_instructions,
        image=p.image,
        sizes=sizes_out,
    )

@router.get("", response_model=ResponseBase[List[AdminProductOut]], summary="Lấy danh sách sản phẩm quản trị")
def list_products(
    category_id: Optional[int] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Danh sách bánh (kể cả đã ngừng bán), lọc theo loại và tên (chỉ admin)."""
    products = AdminProductService.get_all(db, category_id=category_id, search=search)
    return ResponseBase(data=[_to_product_out(p) for p in products])

@router.post("/upload-image", response_model=ResponseBase[dict], summary="Tải ảnh sản phẩm lên máy chủ")
async def upload_product_image(
    file: UploadFile = File(...),
    admin: User = Depends(get_current_admin),
):
    """Tải ảnh bánh lên (kiểm tra đuôi và dung lượng), trả về URL ảnh đã lưu."""
    content = await file.read()
    saved = AdminUploadService.save_product_image(file.filename, content)
    return ResponseBase(message="Tải ảnh thành công", data=saved)

# Các route cập nhật giá hàng loạt phải khai báo trước "/{product_id}" để không bị bắt nhầm thành mã sản phẩm
@router.get("/prices/excel/template", summary="Tải file Excel mẫu để cập nhật giá bán hàng loạt")
def download_price_template(
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Tải file Excel mẫu điền sẵn giá hiện tại của từng bánh/size để sửa giá hàng loạt."""
    content = ExcelExportService.input_template(PRICE_TEMPLATE, AdminProductService.price_template_rows(db))
    return file_response(content, PRICE_TEMPLATE.filename, XLSX)

@router.post("/prices/excel/preview", response_model=ResponseBase[PriceExcelPreviewOut], summary="Đọc file Excel giá bán (chỉ so sánh, chưa lưu)")
async def preview_price_excel(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Đọc file Excel giá bán, so với giá hiện tại và trả các dòng thay đổi, lỗi; chưa lưu."""
    content = await read_upload(file)
    preview = AdminProductService.preview_price_excel(db, content, file.filename)
    message = f"Có {len(preview.changes)} giá thay đổi"
    if preview.errors:
        message += f", {len(preview.errors)} lỗi cần sửa"
    return ResponseBase(message=message, data=preview)

@router.patch("/prices", response_model=ResponseBase[dict], summary="Cập nhật giá bán nhiều bánh cùng lúc")
def bulk_update_prices(
    data: PriceBulkUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Đổi giá nhiều bánh/size trong một giao dịch: một dòng lỗi thì không đổi dòng nào."""
    changed = AdminProductService.apply_prices(db, data.items)
    return ResponseBase(
        message=f"Đã cập nhật giá cho {len(data.items)} kích cỡ của {len(changed)} bánh",
        data={"updated_products": len(changed), "updated_items": len(data.items)},
    )

@router.get("/{product_id}", response_model=ResponseBase[AdminProductOut], summary="Xem chi tiết sản phẩm")
def get_product(
    product_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Xem chi tiết một bánh kèm các size, giá và tồn kho (chỉ admin)."""
    product = AdminProductService.get_by_id(db, product_id)
    return ResponseBase(data=_to_product_out(product))

@router.post("", response_model=ResponseBase[AdminProductOut], status_code=status.HTTP_201_CREATED, summary="Thêm sản phẩm mới")
def create_product(
    data: ProductCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Thêm bánh mới cùng các size (giá, tồn kho) và báo realtime cho các trang đang mở."""
    product = AdminProductService.create(db, data)
    return ResponseBase(message="Thêm sản phẩm thành công", data=_to_product_out(product))

@router.put("/{product_id}", response_model=ResponseBase[AdminProductOut], summary="Cập nhật sản phẩm")
def update_product(
    product_id: int,
    data: ProductUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Sửa thông tin bánh (kể cả đổi trạng thái ngừng bán); có gửi `sizes` thì thay toàn bộ size."""
    product = AdminProductService.update(db, product_id, data)
    return ResponseBase(message="Cập nhật sản phẩm thành công", data=_to_product_out(product))
