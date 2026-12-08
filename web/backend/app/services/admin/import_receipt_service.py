import re
from decimal import Decimal
from typing import List, Optional, Tuple
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload, selectinload
from app.core.exceptions import BadRequestError, NotFoundError
from thesweets_common.models.import_receipt import Supplier, ImportReceipt, ImportReceiptDetail
from thesweets_common.models.product import ProductSize
from app.schemas.admin.import_receipt import ImportReceiptCreate, ImportExcelLineOut, ImportExcelPreviewOut
from app.schemas.common import ExcelRowError
from app.services.excel_import import IMPORT_RECEIPT_TEMPLATE, finalize_errors, read_template
from app.services.admin.product_service import AdminProductService
from app.services.realtime_service import RealtimeService
from app.services.pagination import fold_d, like_pattern, page_window

RECEIPT_STATUSES = ("Pending", "Completed", "Cancelled")

class AdminImportReceiptService:
    # Lấy danh sách toàn bộ nhà cung cấp (sắp xếp theo mã NCC) để hiển thị dropdown chọn NCC khi tạo phiếu nhập
    @staticmethod
    def get_suppliers(db: Session) -> List[Supplier]:
        """Danh sách mọi nhà cung cấp, sắp theo mã nhà cung cấp."""
        return db.query(Supplier).order_by(Supplier.supplier_code).all()

    # Load dữ liệu phiếu nhập có phân trang lên trang quản lý phiếu nhập (lọc tab, tìm kiếm không dấu, đếm số phiếu từng tab)
    @staticmethod
    def page(db: Session, tab: str, keyword: Optional[str], page: int, page_size: int) -> Tuple[List[ImportReceipt], dict]:
        """
        Một trang phiếu nhập + số phiếu từng tab trạng thái, tính ở CSDL.
        Tìm theo mã phiếu, tên / mã nhà cung cấp (không dấu cũng được).
        """
        where = []
        if keyword and keyword.strip():
            pattern = like_pattern(keyword)
            where.append(or_(
                ImportReceipt.import_code.like(pattern, escape="\\"),
                ImportReceipt.supplier.has(or_(
                    fold_d(Supplier.supplier_name).like(pattern, escape="\\"),
                    Supplier.supplier_code.like(pattern, escape="\\"),
                )),
            ))

        # Số phiếu từng trạng thái: SELECT status, COUNT(*) ... GROUP BY status
        by_status = dict(
            db.query(ImportReceipt.status, func.count(ImportReceipt.import_id)).filter(*where).group_by(ImportReceipt.status).all()
        )
        counts = {"all": sum(by_status.values()), **{s: by_status.get(s, 0) for s in RECEIPT_STATUSES}}

        # Nạp sẵn nhà cung cấp & chi tiết (bánh, kích cỡ) cho cả trang trong vài câu truy vấn thay vì từng phiếu một
        query = db.query(ImportReceipt).options(
            joinedload(ImportReceipt.supplier),
            selectinload(ImportReceipt.details).joinedload(ImportReceiptDetail.product),
            selectinload(ImportReceipt.details).joinedload(ImportReceiptDetail.size),
        ).filter(*where)
        if tab != "all":
            query = query.filter(ImportReceipt.status == tab)
        total = counts.get(tab, 0)
        page, total_pages, offset = page_window(total, page, page_size)
        items = query.order_by(ImportReceipt.import_id.desc()).offset(offset).limit(page_size).all()
        return items, {"total": total, "page": page, "page_size": page_size, "total_pages": total_pages, "counts": counts}

    # Lấy chi tiết 1 phiếu nhập theo ID (dùng khi xuất PDF phiếu nhập; báo 404 nếu không tồn tại)
    @staticmethod
    def get_by_id(db: Session, import_id: int) -> ImportReceipt:
        """Lấy phiếu nhập theo `import_id`; không có thì ném `NotFoundError`."""
        receipt = db.query(ImportReceipt).filter(ImportReceipt.import_id == import_id).first()
        if not receipt:
            raise NotFoundError("Không tìm thấy phiếu nhập")
        return receipt

    # Gửi sự kiện realtime 'stock_changed' để các màn hình đang mở tự cập nhật số lượng tồn kho mới
    @staticmethod
    def _notify_stock(db: Session, receipt: ImportReceipt) -> None:
        """Phát sự kiện tồn kho đổi (`RealtimeService.stock_changed`) cho các bánh trong phiếu."""
        # Tồn kho vừa được cộng: báo các màn hình đang mở cập nhật số lượng còn lại
        RealtimeService.stock_changed(db, [(d.product_id, d.size_id) for d in receipt.details])

    # Tự sinh mã phiếu nhập tiếp theo dạng PN001, PN002... dựa trên mã lớn nhất hiện có trong CSDL
    @staticmethod
    def _next_code(db: Session) -> str:
        """Sinh mã phiếu nhập kế tiếp dạng `PN001`: số lớn nhất hiện có cộng 1."""
        # Mã phiếu dạng PN001, PN002... lấy số lớn nhất hiện có + 1
        numbers = [
            int(m.group(1))
            for (code,) in db.query(ImportReceipt.import_code).all()
            if (m := re.fullmatch(r"PN(\d+)", code or ""))
        ]
        return f"PN{(max(numbers) + 1) if numbers else 1:03d}"

    # Cộng số lượng nhập từ chi tiết phiếu vào tồn kho product_sizes (khóa dòng FOR UPDATE để tránh xung đột)
    @staticmethod
    def _add_stock(db: Session, receipt: ImportReceipt) -> None:
        """Cộng kho theo từng dòng phiếu, khóa dòng `product_sizes` bằng `with_for_update`; chưa commit."""
        for d in receipt.details:
            ps = db.query(ProductSize).filter(
                ProductSize.product_id == d.product_id,
                ProductSize.size_id == d.size_id,
            ).with_for_update().first()
            if not ps:
                raise BadRequestError(f"Sản phẩm #{d.product_id} không còn kích cỡ này để nhập kho")
            ps.stock_quantity += d.quantity

    # Tạo phiếu nhập mới: kiểm tra NCC & chi tiết bánh, tính tổng tiền; nếu Completed thì cộng kho & bắn realtime
    @staticmethod
    def create(db: Session, data: ImportReceiptCreate) -> ImportReceipt:
        """Tạo phiếu nhập kèm chi tiết (master-detail); tạo ở trạng thái `Completed` thì cộng kho luôn."""
        supplier = db.query(Supplier).filter(Supplier.supplier_id == data.supplier_id).first()
        if not supplier:
            raise NotFoundError("Không tìm thấy nhà cung cấp")
        if supplier.status != "Active":
            raise BadRequestError("Nhà cung cấp đang ngừng hợp tác")

        seen = set()
        for d in data.details:
            key = (d.product_id, d.size_id)
            if key in seen:
                raise BadRequestError("Một bánh cùng kích cỡ chỉ được nhập một dòng trong phiếu")
            seen.add(key)
            exists = db.query(ProductSize.id).filter(
                ProductSize.product_id == d.product_id,
                ProductSize.size_id == d.size_id,
            ).first()
            if not exists:
                raise BadRequestError(f"Sản phẩm #{d.product_id} không có kích cỡ đã chọn")

        receipt = ImportReceipt(
            import_code=AdminImportReceiptService._next_code(db),
            supplier_id=data.supplier_id,
            notes=data.notes.strip() if data.notes and data.notes.strip() else None,
            status=data.status,
            total_amount=sum((Decimal(d.quantity) * d.import_price for d in data.details), Decimal(0)),
        )
        if data.import_date:
            receipt.import_date = data.import_date
        receipt.details = [
            ImportReceiptDetail(
                product_id=d.product_id,
                size_id=d.size_id,
                quantity=d.quantity,
                import_price=d.import_price,
                total_price=Decimal(d.quantity) * d.import_price,
                note=d.note.strip() if d.note and d.note.strip() else None,
            )
            for d in data.details
        ]
        db.add(receipt)
        db.flush()

        if data.status == "Completed":
            AdminImportReceiptService._add_stock(db, receipt)

        db.commit()
        db.refresh(receipt)
        if receipt.status == "Completed":
            AdminImportReceiptService._notify_stock(db, receipt)
        return receipt

    # Xác nhận nhập kho (Completed) hoặc hủy phiếu tạm (Cancelled); chỉ đổi được khi phiếu đang ở Pending
    @staticmethod
    def update_status(db: Session, import_id: int, new_status: str) -> ImportReceipt:
        """Xác nhận hoặc hủy phiếu đang `Pending`; xác nhận (`Completed`) thì cộng kho và báo realtime."""
        receipt = db.query(ImportReceipt).filter(ImportReceipt.import_id == import_id).with_for_update().first()
        if not receipt:
            raise NotFoundError("Không tìm thấy phiếu nhập")

        # Chỉ phiếu tạm mới đổi được trạng thái; phiếu đã nhập kho hoặc đã hủy là trạng thái cuối
        if receipt.status != "Pending":
            raise BadRequestError("Chỉ phiếu đang chờ nhập kho mới được xác nhận hoặc hủy")

        if new_status == "Completed":
            AdminImportReceiptService._add_stock(db, receipt)

        receipt.status = new_status
        db.commit()
        db.refresh(receipt)
        if new_status == "Completed":
            AdminImportReceiptService._notify_stock(db, receipt)
        return receipt

    # ===================== Nhập phiếu từ file Excel theo mẫu =====================

    # Chuẩn bị danh sách dòng bánh/size đang kinh doanh kèm tồn kho để đổ sẵn vào file Excel mẫu tải về
    @staticmethod
    def excel_template_rows(db: Session) -> List[list]:
        """Các dòng điền sẵn cho file mẫu, theo thứ tự cột của IMPORT_RECEIPT_TEMPLATE"""
        return [
            [
                ps.product_id,
                ps.product.product_name,
                ps.product.category.category_name if ps.product.category else "",
                ps.size_id,
                ps.size.size_name if ps.size else "",
                ps.stock_quantity,
                None,
                None,
                None,
            ]
            for ps in AdminProductService.active_variants(db)
        ]

    # Đọc và kiểm tra file Excel nhập hàng (chưa ghi CSDL) để frontend đổ các dòng hợp lệ lên form tạo phiếu
    @staticmethod
    def preview_excel(db: Session, content: bytes, filename: Optional[str]) -> ImportExcelPreviewOut:
        """
        Đọc file Excel đã điền và kiểm tra theo quy tắc phiếu nhập. KHÔNG ghi gì vào CSDL:
        frontend đưa các dòng hợp lệ vào form tạo phiếu, người dùng chọn nhà cung cấp rồi lưu bằng API tạo phiếu.
        """
        spec = IMPORT_RECEIPT_TEMPLATE
        rows, errors = read_template(content, filename, spec)

        pairs = {(r.values["product_id"], r.values["size_id"]) for r in rows}
        variants = {}
        if pairs:
            product_ids = {p for p, _ in pairs if p is not None}
            for ps in (
                db.query(ProductSize)
                .filter(ProductSize.product_id.in_(product_ids))
                .options(joinedload(ProductSize.product), joinedload(ProductSize.size))
                .all()
            ):
                variants[(ps.product_id, ps.size_id)] = ps

        lines: List[ImportExcelLineOut] = []
        seen = {}
        for r in rows:
            v = r.values

            def error(key: str, message: str):
                """Ghi một lỗi cho dòng Excel đang xét, kèm tên cột hiển thị."""
                errors.append(ExcelRowError(row=r.row, column=spec.header(key), message=message))

            if v["product_id"] is None or v["size_id"] is None:
                error("product_id", "Thiếu Mã SP / Mã size. Đừng xóa hai cột này trong file mẫu")
                continue
            key = (v["product_id"], v["size_id"])
            ps = variants.get(key)
            if not ps:
                error("product_id", f"Không tìm thấy bánh #{key[0]} với kích cỡ này (có thể đã bị xóa). Hãy tải lại file mẫu")
                continue
            name = ps.product.product_name
            if ps.product.status == "Discontinued":
                error("product_name", f"\"{name}\" đã ngừng kinh doanh")
                continue
            if key in seen:
                error("product_id", f"\"{name}\" cùng kích cỡ đã có ở dòng {seen[key]}, mỗi bánh chỉ nhập một dòng")
                continue
            seen[key] = r.row

            valid = True
            if v["quantity"] is None:
                error("quantity", "Chưa nhập số lượng")
                valid = False
            elif v["quantity"] <= 0:
                error("quantity", "Số lượng phải lớn hơn 0")
                valid = False
            if v["import_price"] is None:
                error("import_price", "Chưa nhập giá nhập")
                valid = False
            if not valid:
                continue

            lines.append(ImportExcelLineOut(
                row=r.row,
                product_id=ps.product_id,
                product_name=name,
                size_id=ps.size_id,
                size_name=ps.size.size_name if ps.size else "",
                stock_quantity=ps.stock_quantity,
                quantity=v["quantity"],
                import_price=v["import_price"],
                note=v["note"],
            ))

        if not lines and not errors:
            raise BadRequestError("File chưa có dòng nào được điền số lượng và giá nhập")
        return ImportExcelPreviewOut(lines=lines, errors=finalize_errors(errors))
