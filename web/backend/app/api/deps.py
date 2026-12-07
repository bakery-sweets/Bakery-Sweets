from typing import Generator, Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.database.session import SessionLocal
from app.core.security import decode_access_token
from thesweets_common.models.user import User
from app.services.auth_service import AuthService, BACKOFFICE_ROLES

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/client/auth/login", auto_error=False)

def get_db() -> Generator[Session, None, None]:
    """Cung cấp database session cho request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User:
    """Xác thực người dùng hiện tại từ JWT token."""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Chưa cung cấp token xác thực",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token không hợp lệ hoặc đã hết hạn",
            headers={"WWW-Authenticate": "Bearer"},
        )

    phone: Optional[str] = payload.get("sub")
    if not phone:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token không chứa thông tin định danh",
        )

    user = AuthService.get_user_by_phone(db, phone)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Không tìm thấy người dùng",
        )

    if user.status == "locked":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản này đã bị khóa",
        )

    return user

def get_current_admin(
    current_user: User = Depends(get_current_user)
) -> User:
    """Chỉ cho phép tài khoản có role là 'admin'."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bạn không có quyền quản trị để truy cập chức năng này",
        )
    return current_user

def get_current_staff(
    current_user: User = Depends(get_current_user)
) -> User:
    """Cho phép 'admin' và nhân viên 'staff' (staff chỉ được dùng các chức năng quản lý đơn hàng)."""
    if current_user.role not in BACKOFFICE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bạn không có quyền truy cập chức năng này",
        )
    return current_user

def get_current_customer(
    current_user: User = Depends(get_current_user)
) -> User:
    """Cho các chức năng phía khách: chấp nhận khách hàng và cả admin/nhân viên, vai trò khác bị 403."""
    if current_user.role not in ("customer", *BACKOFFICE_ROLES):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chức năng dành cho khách hàng",
        )
    return current_user

def get_optional_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> Optional[User]:
    """Dependency lấy thông tin user nếu có token, không raise 401 nếu chưa đăng nhập."""
    if not token:
        return None
    payload = decode_access_token(token)
    if not payload:
        return None
    phone: Optional[str] = payload.get("sub")
    if not phone:
        return None
    user = AuthService.get_user_by_phone(db, phone)
    if not user or user.status == "locked":
        return None
    return user
