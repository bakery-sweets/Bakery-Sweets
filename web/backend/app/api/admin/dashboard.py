from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_admin
from thesweets_common.models.user import User
from app.services.admin.stats_service import AdminStatsService
from app.schemas.admin.statistical import DashboardOverviewOut
from app.schemas.common import ResponseBase
from app.api.admin.orders import _to_order_out

router = APIRouter()

@router.get("/overview", response_model=ResponseBase[DashboardOverviewOut], summary="Số liệu tổng quan Dashboard")
def get_dashboard_overview(
    year: Optional[int] = Query(None, ge=2000, le=2100, description="Năm xem số liệu, mặc định năm hiện tại"),
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Số liệu trang Tổng quan theo năm, kèm danh sách đơn sắp đến giờ lấy và đơn mới nhất (chỉ admin)."""
    overview, upcoming, latest = AdminStatsService.get_dashboard_overview(db, year)
    overview.upcoming = [_to_order_out(o) for o in upcoming]
    overview.latest = [_to_order_out(o) for o in latest]
    return ResponseBase(data=overview)
