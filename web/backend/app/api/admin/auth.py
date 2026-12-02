from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.deps import get_db
from app.schemas.admin.auth import AdminLoginRequest, AdminTokenResponse
from app.services.auth_service import AuthService

router = APIRouter()

@router.post("/login", response_model=AdminTokenResponse, summary="Đăng nhập tài khoản Quản trị viên")
def admin_login(data: AdminLoginRequest, db: Session = Depends(get_db)):
    user, token = AuthService.login_backoffice(db, data.username, data.password)
    return AdminTokenResponse(
        access_token=token,
        role=user.role,
        phone=user.phone,
        email=user.email,
    )
