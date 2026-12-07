from typing import Literal, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_admin
from thesweets_common.models.user import User
from app.schemas.admin.user import AdminUserItemOut, AdminUserCreateIn, AdminUserUpdateIn, UserStatusUpdateIn
from app.schemas.common import PageOut, ResponseBase
from app.services.admin.user_service import AdminUserService

router = APIRouter()

def to_item_out(u: User) -> AdminUserItemOut:
    """Đổi `User` (kèm họ tên từ `Customer` nếu có) thành schema dòng danh sách tài khoản."""
    return AdminUserItemOut(
        phone=u.phone,
        email=u.email,
        role=u.role,
        status=u.status,
        lock_reason=u.lock_reason,
        first_name=u.customer.first_name if u.customer else None,
        last_name=u.customer.last_name if u.customer else None,
        created_at=u.created_at,
    )

@router.get("/page", response_model=ResponseBase[PageOut[AdminUserItemOut]], summary="Danh sách tài khoản phân trang (tab vai trò, tìm kiếm)")
def page_users(
    role: Literal["all", "admin", "staff", "customer"] = Query("all"),
    keyword: Optional[str] = Query(None, max_length=100, description="SĐT, email hoặc họ tên"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Danh sách tài khoản có phân trang, lọc theo vai trò và tìm theo SĐT, email, họ tên (chỉ admin)."""
    items, meta = AdminUserService.page(db, role, keyword, page, page_size)
    return ResponseBase(data=PageOut[AdminUserItemOut](items=[to_item_out(u) for u in items], **meta))

@router.post("", response_model=ResponseBase[AdminUserItemOut], status_code=status.HTTP_201_CREATED, summary="Cấp tài khoản mới")
def create_user(
    data: AdminUserCreateIn,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Cấp tài khoản mới; báo lỗi nếu SĐT hoặc email đã được dùng (chỉ admin)."""
    new_user = AdminUserService.create_user(db, data)
    return ResponseBase(message="Cấp tài khoản thành công", data=to_item_out(new_user))

@router.patch("/{phone}", response_model=ResponseBase[AdminUserItemOut], summary="Cập nhật thông tin, vai trò & trạng thái tài khoản")
def update_user(
    phone: str,
    data: AdminUserUpdateIn,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Sửa thông tin, vai trò, trạng thái tài khoản; admin không tự hạ quyền hay tự khóa mình."""
    target_user = AdminUserService.update_user(db, admin, phone, data)
    return ResponseBase(message="Cập nhật tài khoản thành công", data=to_item_out(target_user))

@router.patch("/{phone}/status", response_model=ResponseBase[AdminUserItemOut], summary="Khóa / Mở khóa tài khoản người dùng")
def toggle_user_status(
    phone: str,
    data: Optional[UserStatusUpdateIn] = None,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Đảo trạng thái khóa/mở khóa (kèm lý do); khóa thì người đó bị đăng xuất ngay qua realtime."""
    user, msg = AdminUserService.toggle_status(db, admin, phone, data.reason if data else None)
    return ResponseBase(message=msg, data=to_item_out(user))
