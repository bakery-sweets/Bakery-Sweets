from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_admin
from app.api.files import file_response, XLSX
from app.core.exceptions import BadRequestError
from thesweets_common.models.user import User
from app.services.admin.report_service import AdminReportService
from app.services.admin.report_invoice_service import AdminReportInvoiceService
from app.schemas.admin.report import MAX_DETAIL_DAYS, GroupBy, ReportFilter, RevenueReportOut, TopProductsByQuarterOut
from app.schemas.admin.report_invoice import ReportDimension, ReportInvoiceFilter, ReportInvoicePageOut
from app.schemas.common import ResponseBase

router = APIRouter()

def report_filter(
    from_date: Optional[date] = Query(None, description="Bảng tổng tiền hóa đơn: từ ngày (YYYY-MM-DD), mặc định 01/01 của năm đến ngày"),
    to_date: Optional[date] = Query(None, description="Bảng tổng tiền hóa đơn: đến ngày (YYYY-MM-DD), mặc định hôm nay"),
    time_from_date: Optional[date] = Query(None, description="Bảng thu - chi theo ngày: từ ngày, mặc định bằng from_date"),
    time_to_date: Optional[date] = Query(None, description="Bảng thu - chi theo ngày: đến ngày, mặc định bằng to_date"),
    time_year: Optional[int] = Query(None, ge=1900, le=9999, description="Bảng thu - chi theo tháng / quý: năm, mặc định năm hiện tại"),
    group_by: GroupBy = Query("month", description="Bảng thu - chi theo: day | month | quarter | year"),
    detail_from_date: Optional[date] = Query(None, description="Bảng nhân viên / khách hàng / sản phẩm: từ ngày, mặc định bằng from_date"),
    detail_to_date: Optional[date] = Query(None, description="Bảng nhân viên / khách hàng / sản phẩm: đến ngày, mặc định bằng to_date"),
    detail_group_by: GroupBy = Query("month", description="Cột của bảng nhân viên / khách hàng / sản phẩm: day | month | quarter | year"),
) -> ReportFilter:
    """Gom tham số lọc báo cáo, điền mặc định ngày/năm và kiểm tra khoảng ngày hợp lệ."""
    to_date = to_date or date.today()
    from_date = from_date or to_date.replace(month=1, day=1)
    time_to_date = time_to_date or to_date
    time_from_date = time_from_date or min(from_date, time_to_date)
    detail_to_date = detail_to_date or to_date
    detail_from_date = detail_from_date or min(from_date, detail_to_date)
    if from_date > to_date or time_from_date > time_to_date or detail_from_date > detail_to_date:
        raise BadRequestError("Từ ngày phải nhỏ hơn hoặc bằng Đến ngày")
    if detail_group_by == "day" and (detail_to_date - detail_from_date).days + 1 > MAX_DETAIL_DAYS:
        raise BadRequestError(f"Xem theo ngày chỉ được chọn tối đa {MAX_DETAIL_DAYS} ngày")
    return ReportFilter(
        from_date=from_date, to_date=to_date, time_from_date=time_from_date, time_to_date=time_to_date,
        time_year=time_year or date.today().year,
        group_by=group_by,
        detail_from_date=detail_from_date, detail_to_date=detail_to_date, detail_group_by=detail_group_by,
    )

@router.get("/report", response_model=ResponseBase[RevenueReportOut], summary="Báo cáo doanh thu từ ngày đến ngày")
def get_revenue_report(
    admin: User = Depends(get_current_admin),
    f: ReportFilter = Depends(report_filter),
    db: Session = Depends(get_db),
):
    """Báo cáo doanh thu: tổng hóa đơn, thu - chi theo thời gian, theo nhân viên/khách/sản phẩm (chỉ admin)."""
    return ResponseBase(data=AdminReportService.revenue_report(db, f))

@router.get("/report/invoices", response_model=ResponseBase[ReportInvoicePageOut], summary="Danh sách hóa đơn của một dòng thống kê (xem chi tiết)")
def get_report_invoices(
    dimension: ReportDimension = Query(..., description="period: một kỳ | staff: nhân viên | customer: khách hàng | product: sản phẩm"),
    key: Optional[str] = Query(None, description="Khóa của dòng: SĐT/tên nhân viên, mã khách hàng, mã sản phẩm; period bỏ trống"),
    from_date: date = Query(..., description="Từ ngày (YYYY-MM-DD)"),
    to_date: date = Query(..., description="Đến ngày (YYYY-MM-DD)"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    f = ReportInvoiceFilter(dimension=dimension, key=key, from_date=from_date, to_date=to_date, page=page, page_size=page_size)
    return ResponseBase(data=AdminReportInvoiceService.invoices(db, f))

@router.get("/report/export", summary="Xuất báo cáo doanh thu ra file Excel")
def export_revenue_report(
    admin: User = Depends(get_current_admin),
    f: ReportFilter = Depends(report_filter),
    db: Session = Depends(get_db),
):
    """Xuất báo cáo doanh thu cùng bộ lọc ra file Excel để tải về (chỉ admin)."""
    content, filename = AdminReportService.export_excel(db, f)
    return file_response(content, filename, XLSX)

@router.get("/top-products-by-quarter", response_model=ResponseBase[TopProductsByQuarterOut], summary="Top N sản phẩm theo 4 quý của năm")
def top_products_by_quarter(
    year: Optional[int] = Query(None, ge=1900, le=9999, description="Năm thống kê, mặc định năm hiện tại"),
    limit: int = Query(5, ge=1, le=50, description="Số sản phẩm (top 5, top 10...)"),
    quarter: Optional[int] = Query(None, ge=1, le=4, description="Xếp hạng theo tiền bán của quý này; bỏ trống = cả năm"),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Top N sản phẩm bán chạy của năm, xếp theo tiền bán của 1 quý hoặc cả năm, kèm số liệu 4 quý."""
    return ResponseBase(data=AdminReportService.top_products_by_quarter(db, year or date.today().year, limit, quarter))
