# Ôn tập gói 50% (+ challenge lên 6) — Quản lý đơn hàng bên admin (backend)

**Kịch bản khi chấm:**
1. Chọn gói 50%. Cô yêu cầu show chức năng **xóa**.
2. Phần quản lý đơn hàng **không có xóa** → nói với cô em làm phần Quản lý đơn hàng, rồi show **Sửa** (đổi trạng thái / hủy đơn, §4) hoặc **Thêm** (tạo đơn tại quầy, §5).
   - Nên chọn **Sửa**: chỉ 1 hàm `update_status`, ngắn, dễ giải thích, và nhánh Hủy đơn chính là cách đồ án thay cho xóa.
3. Xin challenge lên 6 → viết **1 hàm thống kê đơn giản** (§6). Chỉ cần đúng, cô xem lướt rồi cho điểm.

**Câu nói mở đầu (mẫu):**
> "Em phụ trách phần Quản lý đơn hàng bên admin. Đơn hàng là chứng từ bán hàng nên hệ thống không cho xóa, thay vào đó là Hủy đơn: đơn vẫn còn trong CSDL, kho được hoàn lại và có ghi lý do. Em xin show chức năng Sửa trạng thái đơn, trong đó có nhánh Hủy đơn."

---

## 1. Chức năng từng file của phần Quản lý đơn hàng

Một request đi qua các file theo thứ tự: **deps.py** (kiểm tra đăng nhập, mở session) → **router** → **schema** (kiểm tra dữ liệu gửi lên) → **service** (quy tắc + truy vấn) → **model** → **session.py** → MariaDB.

### 1.1. 4 file chính (code đã có chú thích từng dòng)

| File | Lớp | Chức năng |
| :--- | :--- | :--- |
| [api/admin/orders.py](../web/backend/app/api/admin/orders.py) | GUI (router) | Khai báo 8 API của `/api/admin/orders`. Mỗi API: nhận request, `Depends(get_current_staff)` kiểm tra quyền, gọi service, đổi `Order` thành `AdminOrderOut` (`_to_order_out`) rồi trả JSON. Không có câu truy vấn nào. |
| [schemas/admin/order.py](../web/backend/app/schemas/admin/order.py) | DTO | Định nghĩa dữ liệu vào / ra. **Vào:** `AdminOrderStatusUpdate` (status chỉ nhận 5 trạng thái), `AdminOrderCreate` (SĐT 10 số bắt đầu bằng 0, tên không rỗng, ghi chú ≤ 200 ký tự, đơn điện thoại / đặt trước bắt buộc giờ hẹn), `AdminOrderQueryIn` + `AdminOrderFilters` (tab, trang, từ khóa, các ô lọc nâng cao; ngày / tiền "từ" không được lớn hơn "đến"). **Ra:** `AdminOrderOut`, `AdminOrderPageOut`… Sai định dạng thì FastAPI tự báo lỗi 422, chưa vào tới service. |
| [services/admin/order_service.py](../web/backend/app/services/admin/order_service.py) | BUS + DAO | Quy tắc đơn hàng: `ALLOWED_TRANSITIONS` (luồng trạng thái), `update_status` (sửa / hủy đơn), `confirm_payment` (xác nhận đã trả tiền), `create_order` (tạo đơn tại quầy), `pos_catalog`, `lookup_customer`, `check_voucher`. Các dòng truy vấn CSDL được đánh dấu `[DAO]` trong chú thích. |
| [services/admin/order_search_service.py](../web/backend/app/services/admin/order_search_service.py) | BUS + DAO | Danh sách đơn: `build_where` đổi các ô lọc nâng cao thành điều kiện SQL nối VÀ, chọn nhiều trong 1 mục là `IN` (HOẶC) (xem §8), `_quick_search` cho ô tìm nhanh (giá trị cách nhau dấu phẩy nối bằng HOẶC), `AdminOrderListService.page` đếm số đơn từng tab và lấy đúng 1 trang. |

### 1.2. File hỗ trợ được 4 file trên gọi tới

| File | Lớp | Phần đơn hàng dùng gì ở file này |
| :--- | :--- | :--- |
| [api/deps.py](../web/backend/app/api/deps.py) | GUI | `get_db`: mở session cho mỗi request, xong thì đóng. `get_current_staff`: đọc JWT, đọc lại user trong CSDL, chỉ cho admin / nhân viên (sai thì 401 / 403). |
| [api/admin/api.py](../web/backend/app/api/admin/api.py) | GUI | Gắn router đơn hàng vào tiền tố `/orders` của nhóm `/api/admin`. |
| [api/files.py](../web/backend/app/api/files.py) | GUI | `file_response`: trả file PDF hóa đơn về để tải. |
| [core/exceptions.py](../web/backend/app/core/exceptions.py) | BUS | Các lỗi nghiệp vụ service ném ra: `BadRequestError`, `NotFoundError`. |
| [api/errors.py](../web/backend/app/api/errors.py) | GUI | Đổi lỗi nghiệp vụ thành mã HTTP (400, 404) kèm thông báo tiếng Việt. |
| [core/guest_account.py](../web/backend/app/core/guest_account.py) | BUS | `WALK_IN_PHONE` = `0000000000` (khách vãng lai), `is_guest_account` (tài khoản ẩn hay tài khoản thật). |
| [services/customer_account_service.py](../web/backend/app/services/customer_account_service.py) | BUS + DAO | `get_or_create_customer`: tìm khách theo SĐT, chưa có thì tạo tài khoản ẩn. |
| [services/client/promotion_service.py](../web/backend/app/services/client/promotion_service.py) | BUS + DAO | `resolve_voucher`: kiểm tra mã và tính tiền giảm (`lock=True` khi tạo đơn thật). `redeem`: ghi lượt dùng mã. `to_apply_response`: kết quả tính thử. |
| [services/client/order_service.py](../web/backend/app/services/client/order_service.py) | BUS | `VN_TZ` (giờ Việt Nam), `_validate_pickup_time` (giờ hẹn phải sau hiện tại, trong 30 ngày, trong giờ mở cửa). |
| [services/client/product_service.py](../web/backend/app/services/client/product_service.py) | BUS + DAO | `get_products`: lấy bánh đang bán cho `pos_catalog`. |
| [services/realtime_service.py](../web/backend/app/services/realtime_service.py) | BUS | Sau `commit` báo cho khách (`to_user`), cho nhân viên (`to_staff`), báo tồn kho mới (`stock_changed`). Lỗi realtime không làm hỏng đơn. |
| [services/pagination.py](../web/backend/app/services/pagination.py) | BUS | `escape_like` (thoát `%` `_` khi tìm LIKE), `fold_d` (coi `đ` như `d`). |
| [services/export/pdf_service.py](../web/backend/app/services/export/pdf_service.py) | BUS | `order_invoice`: vẽ hóa đơn PDF. |
| [common/.../pricing.py](../common/thesweets_common/pricing.py) | BUS | `PriceBook`: tính giá bán sau ưu đãi sản phẩm từ CSDL. `release_single_use_voucher`: trả lại mã dùng 1 lần khi hủy đơn. |
| [common/.../order_code.py](../common/thesweets_common/order_code.py) | BUS | `generate_order_code`: sinh mã đơn không trùng. |
| [common/.../models/order.py](../common/thesweets_common/models/order.py) | DAO (model) | Bảng `orders` (HĐ), `order_detail` (CTHĐ, khóa chính ghép `order_id + product_id + size_id`), `order_status_logs` (lịch sử trạng thái); hằng `ORDER_STATUSES`, `PAYMENT_METHODS`. |
| [common/.../models/product.py](../common/thesweets_common/models/product.py) | DAO (model) | `ProductSize` (bảng `product_sizes`): giá và **tồn kho theo từng size**. |
| [common/.../models/user.py](../common/thesweets_common/models/user.py) | DAO (model) | `User` (tài khoản), `Customer` (khách hàng). |
| [database/session.py](../web/backend/app/database/session.py) | DAO | `engine` (kết nối MariaDB) và `SessionLocal` (tạo session). |

### 1.3. Cách đọc chú thích trong code

- `[DAO]` đứng trước một dòng = dòng đó đọc / ghi CSDL (`db.query`, `db.add`, `db.flush`, `db.commit`). Các dòng còn lại là BUS.
- `update_status` chia thành các nhánh: **HỦY ĐƠN** và **HOÀN TẤT mà chưa thanh toán**.
- `create_order` chia thành **Bước 1 → Bước 10**, khớp với §5 bên dưới.

---

## 2. Các API của phần đơn hàng

Mọi API bắt đầu bằng `/api/admin/orders`, **admin và nhân viên** đều gọi được.

| Chức năng | API (router) | BUS (service) |
| :--- | :--- | :--- |
| Danh sách đơn: tab, tìm nhanh, lọc nâng cao, phân trang | `POST /query` ([orders.py:123](../web/backend/app/api/admin/orders.py#L123)) | `AdminOrderListService.page` ([order_search_service.py:116](../web/backend/app/services/admin/order_search_service.py#L116)) |
| **Thêm**: tạo đơn tại quầy | `POST` thẳng vào `/api/admin/orders` ([orders.py:186](../web/backend/app/api/admin/orders.py#L186)) | `create_order` ([order_service.py:378](../web/backend/app/services/admin/order_service.py#L378)) |
| **Sửa**: đổi trạng thái | `PATCH /{id}/status` ([orders.py:199](../web/backend/app/api/admin/orders.py#L199)) | `update_status` ([order_service.py:132](../web/backend/app/services/admin/order_service.py#L132)) |
| **Thay cho xóa**: hủy đơn | Cùng API trên, `status = "Cancelled"` | Nhánh `Cancelled` của `update_status` |
| Xác nhận đã thanh toán | `PATCH /{id}/payment` ([orders.py:213](../web/backend/app/api/admin/orders.py#L213)) | `confirm_payment` ([order_service.py:230](../web/backend/app/services/admin/order_service.py#L230)) |
| Xuất PDF hóa đơn | `GET /{id}/invoice` ([orders.py:227](../web/backend/app/api/admin/orders.py#L227)) | `PdfExportService.order_invoice` |
| Hỗ trợ tạo đơn: danh sách bánh, tra khách, thử mã giảm giá | `GET /catalog` ([L138](../web/backend/app/api/admin/orders.py#L138)), `GET /customer-lookup` ([L149](../web/backend/app/api/admin/orders.py#L149)), `POST /voucher-check` ([L160](../web/backend/app/api/admin/orders.py#L160)) | `pos_catalog`, `lookup_customer`, `check_voucher` |

Router đổi `Order` thành `AdminOrderOut` bằng `_to_order_out` ([orders.py:49](../web/backend/app/api/admin/orders.py#L49)) để trả JSON.

---

## 3. Vì sao đơn hàng không có xóa (nói với cô)

- Đơn là **chứng từ bán hàng**: xóa thì mất doanh thu, thống kê sai, mất lịch sử ai làm gì.
- Đơn có các dòng CTHĐ và lịch sử trạng thái đi kèm.
- Thay bằng **Hủy đơn**: đổi `status = "Cancelled"`, dòng dữ liệu vẫn còn, **hoàn lại kho**, trả lại mã giảm giá dùng 1 lần, ghi lý do vào lịch sử. Giống "xóa mềm".
- Đơn đã Hoàn tất hoặc đã Hủy thì không đổi được nữa.

---

## 4. Show "Sửa": luồng đổi trạng thái / hủy đơn ⭐ nên chọn

**Luồng trạng thái** (`ALLOWED_TRANSITIONS`, [order_service.py:61](../web/backend/app/services/admin/order_service.py#L61)):

```text
Pending → Processing → Ready → Completed
   └──────────┴──────────┴────→ Cancelled   (bắt buộc lý do, hoàn kho, trả mã)
```

**Các bước:**

1. Request `PATCH /api/admin/orders/{id}/status`, body `{status, note}`.
2. **Router** `update_order_status` ([orders.py:199](../web/backend/app/api/admin/orders.py#L199)):
   - `Depends(get_current_staff)`: chỉ admin / nhân viên.
   - Schema `AdminOrderStatusUpdate` kiểm tra `status` phải là 1 trong 5 trạng thái.
   - Gọi `AdminOrderService.update_status(db, order_id, status, staff.phone, note)`.
3. **BUS** `update_status` ([order_service.py:132-227](../web/backend/app/services/admin/order_service.py#L132-L227)):
   1. Lấy đơn và **khóa dòng đơn** bằng `with_for_update()` (2 nhân viên cùng đổi thì người sau phải chờ). Không có đơn → `NotFoundError` (404).
   2. Bước chuyển không nằm trong `ALLOWED_TRANSITIONS` → `BadRequestError` (400).
   3. **Nếu hủy** ([L153-172](../web/backend/app/services/admin/order_service.py#L153-L172)): bắt buộc có lý do; duyệt từng dòng CTHĐ, khóa dòng `product_sizes` rồi **cộng lại tồn kho**; trả lại mã giảm giá dùng 1 lần.
   4. **Nếu hoàn tất** mà chưa thanh toán ([L175-185](../web/backend/app/services/admin/order_service.py#L175-L185)): đơn COD thì tự chuyển sang `Paid` (thu tiền mặt), cách thanh toán khác thì báo lỗi.
   5. Đổi `order.status`, ghi 1 dòng `OrderStatusLog` (ai đổi, từ đâu sang đâu, ghi chú) rồi **`commit`** ([L199](../web/backend/app/services/admin/order_service.py#L199)).
   6. Sau `commit`: báo realtime cho khách (`order_status_updated`), cho các nhân viên khác (`order_updated`); nếu hủy thì báo tồn kho mới.
4. **Router** đổi `Order` thành `AdminOrderOut` và trả về. Trong đó có `next_statuses`: danh sách các bước được phép đi tiếp.

**Lỗi được báo về thế nào:** service ném `NotFoundError` / `BadRequestError` ([core/exceptions.py](../web/backend/app/core/exceptions.py)), [api/errors.py](../web/backend/app/api/errors.py) đổi thành mã HTTP 404 / 400 kèm thông báo tiếng Việt.

**DAO trong hàm này** (nếu cô hỏi): các dòng có chú thích `[DAO]`: `db.query(Order)...with_for_update()`, `db.query(ProductSize)...`, `db.add(OrderStatusLog(...))`, `db.commit()`. Còn lại là BUS.

---

## 5. (Nếu chọn show "Thêm") Luồng tạo đơn tại quầy

1. Trước khi tạo, backend có 3 API hỗ trợ:
   - `GET /catalog`: danh sách bánh đang bán kèm giá và tồn kho.
   - `GET /customer-lookup`: tra khách theo SĐT.
   - `POST /voucher-check`: tính thử mức giảm của mã, **chỉ xem trước, không ghi gì**.
2. Request `POST /api/admin/orders`. Router kiểm tra quyền, schema `AdminOrderCreate` kiểm tra dữ liệu, rồi gọi `create_order`.
3. **BUS** `create_order` ([order_service.py:378](../web/backend/app/services/admin/order_service.py#L378)). Số bước khớp với chú thích "Bước" trong code:
   - Trước Bước 1, xác định 1 trong 3 loại đơn: `immediate` (giao ngay tại quầy → `Completed` + `Paid`), `phone` (đặt qua điện thoại → `Processing`), `preorder` (đặt trước → `Pending`).
   1. Giờ lấy bánh: giao ngay thì lấy giờ hiện tại, đơn hẹn thì kiểm tra giờ hẹn.
   2. Tìm khách theo SĐT, chưa có thì tạo **tài khoản ẩn**.
   3. Gộp các dòng trùng bánh + size (vì CTHĐ có khóa chính ghép).
   4. **Khóa tồn kho** từng dòng `product_sizes` theo thứ tự; kiểm tra còn bán, đủ hàng; giá gửi lên phải khớp giá hiện tại trong CSDL.
   5. Áp mã giảm giá → `final_cost = total_cost - giảm` (không âm).
   6. Chọn trạng thái ban đầu theo loại đơn.
   7. Tạo `Order` (HĐ) → `flush()` để có `order_id` ([L516](../web/backend/app/services/admin/order_service.py#L516)).
   8. **Trừ kho** và thêm từng `OrderDetail` (CTHĐ) → ghi lượt dùng mã → ghi log.
   9. **`commit` đúng 1 lần** ([L546](../web/backend/app/services/admin/order_service.py#L546)): lỗi ở bất kỳ bước nào phía trên thì không có gì được lưu.
   10. Báo realtime cho nhân viên khác, cập nhật tồn kho, báo khách nếu có tài khoản thật.

---

## 6. Challenge lên 6: 1 hàm thống kê đơn giản

Viết vào class `AdminReportService` trong [report_service.py](../web/backend/app/services/admin/report_service.py):

```python
@staticmethod
def invoice_summary_of_month(db: Session, year: int, month: int):
    """Số hóa đơn hoàn tất và doanh thu của 1 tháng."""
    start = datetime(year, month, 1)
    end = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    count, revenue = (
        db.query(func.count(Order.order_id), func.coalesce(func.sum(Order.final_cost), 0))
        .filter(and_(
            Order.status == "Completed",
            Order.order_date >= start,
            Order.order_date < end,
        ))
        .one()
    )
    return {"year": year, "month": month, "invoice_count": count, "revenue": revenue}
```

Vừa viết vừa nói 3 ý:
1. Chỉ tính đơn `Completed` (đơn hủy không phải doanh thu).
2. Lọc từ đầu tháng tới **trước** đầu tháng sau, để lấy đủ giờ phút của ngày cuối.
3. `coalesce` để tháng không có đơn ra 0 thay vì `NULL`.

**Hàm dự phòng** (cũng đơn giản, gắn với phần đơn hàng): đếm số đơn theo từng trạng thái trong năm.

```python
@staticmethod
def order_count_by_status(db: Session, year: int):
    """Số đơn của từng trạng thái trong năm."""
    rows = (
        db.query(Order.status, func.count(Order.order_id))
        .filter(Order.order_date >= datetime(year, 1, 1), Order.order_date < datetime(year + 1, 1, 1))
        .group_by(Order.status)
        .all()
    )
    return {status: count for status, count in rows}
```

---

## 7. Câu hỏi cô có thể hỏi

| Cô hỏi | Trả lời |
| :--- | :--- |
| Ai được gọi các API đơn hàng? | Admin và nhân viên: mọi API trong `orders.py` có `Depends(get_current_staff)`. Các phần khác (sản phẩm, thống kê…) chỉ admin. |
| 2 nhân viên cùng đổi 1 đơn thì sao? | Dòng đơn bị khóa bằng `with_for_update()`, người sau chờ rồi đọc trạng thái mới, đổi sai bước thì bị báo lỗi. |
| Hủy đơn thì kho thay đổi thế nào? | Cộng lại số lượng của từng dòng CTHĐ vào `product_sizes`. |
| Sao không cho nhảy thẳng Pending → Completed? | Service chỉ cho đi theo `ALLOWED_TRANSITIONS`, sai bước báo lỗi 400. |
| Đơn đã hoàn tất có hủy được không? | Không. Completed và Cancelled là trạng thái cuối. |
| API danh sách có trả hết đơn không? | Không. Phân trang ở server: mỗi lần chỉ trả 1 trang kèm số đơn của từng tab. |
| Lọc nâng cao VÀ / HOẶC xử lý ở đâu? | `build_where` ([order_search_service.py:44](../web/backend/app/services/admin/order_search_service.py#L44)): các mục nối VÀ; chọn nhiều trong 1 mục là `IN` (HOẶC). Chi tiết §8. |
| Sao không tin tổng tiền client gửi lên? | Service tự tính lại giá từ CSDL (`PriceBook`) và tự tính mã giảm giá; giá gửi lên lệch giá hiện tại thì báo lỗi. |
| Nhân viên khác biết có đơn mới bằng cách nào? | Sau `commit`, service gọi `RealtimeService.to_staff("new_order" / "order_updated")`. |
| 3 lớp của phần này? | Router `orders.py` (nhận request), BUS `order_service.py` (quy tắc), DAO là các dòng `[DAO]` trong service + model + `session.py`. |

---

## 8. Lọc nâng cao (nếu cô hỏi tìm kiếm AND / OR / =)

**Luồng:** khung "Lọc nâng cao" → frontend gửi các ô của khung trong trường `filters` của `POST /api/admin/orders/query` → schema `AdminOrderFilters` kiểm tra → `build_where` đổi thành điều kiện SQL → `AdminOrderListService.page` lọc, đếm số đơn từng tab, lấy 1 trang.

**Quy tắc (chỉ 2 câu):**
1. **Các mục nối VÀ**: thời gian, hình thức thanh toán, tình trạng thanh toán, mã đơn, tên bánh, tổng tiền.
2. **Chọn nhiều trong một mục là HOẶC**: Tiền mặt + Momo → `payment_method IN ('COD', 'Momo')`.

Ngoài ra ô tìm nhanh gõ nhiều giá trị cách nhau dấu phẩy (`DH001, DH005`) cũng là HOẶC (`_quick_search`).

**Dữ liệu gửi lên** (VD: tháng 12, Tiền mặt hoặc Momo, tổng tiền từ 500.000):

```json
"filters": {
  "date_field": "pickup_time", "date_from": "2026-12-01", "date_to": "2026-12-31",
  "methods": ["COD", "Momo"], "pay_status": [], "code": null, "product": null,
  "cost_from": "500000", "cost_to": null
}
```

**Code** `build_where` ([order_search_service.py:44](../web/backend/app/services/admin/order_search_service.py#L44)). Nếu cô bắt viết lại thì viết đúng đoạn này:

```python
def build_where(f: AdminOrderFilters) -> list:
    where = []
    # Thời gian: từ 00:00 ngày "từ" tới trước 00:00 ngày sau ngày "đến"
    column = DATE_COLUMNS[f.date_field]                 # pickup_time hoặc order_date
    if f.date_from:
        where.append(column >= datetime.combine(f.date_from, time.min))
    if f.date_to:
        where.append(column < datetime.combine(f.date_to + timedelta(days=1), time.min))
    # Chọn nhiều trong 1 mục = HOẶC  ->  IN (...)
    if f.methods:
        where.append(Order.payment_method.in_(f.methods))
    if f.pay_status:
        where.append(Order.payment_status.in_(f.pay_status))
    # Chữ: LIKE '%...%'
    if f.code:
        where.append(_contains(Order.order_code, f.code))
    if f.product:   # đơn có ít nhất 1 bánh khớp tên -> EXISTS
        where.append(Order.details.any(OrderDetail.product.has(_contains(Product.product_name, f.product))))
    # Tổng tiền: >= từ, <= đến
    if f.cost_from is not None:
        where.append(Order.final_cost >= f.cost_from)
    if f.cost_to is not None:
        where.append(Order.final_cost <= f.cost_to)
    return where        # page() gọi .filter(*where) -> các điều kiện nối AND
```

**SQL sinh ra** với ví dụ trên:

```sql
WHERE pickup_time >= '2026-12-01 00:00' AND pickup_time < '2027-01-01 00:00'
  AND payment_method IN ('COD', 'Momo')
  AND final_cost >= 500000
```

**AND / OR / = nằm ở đâu (trả lời yêu cầu số 5):**

| Phép | Ở đâu | Ví dụ |
| :--- | :--- | :--- |
| AND | Giữa các mục, `.filter(*where)` | Tháng 12 **VÀ** Momo **VÀ** tiền ≥ 500.000 |
| OR | Chọn nhiều trong 1 mục (`IN`); ô tìm nhanh nhiều giá trị (`or_`) | Tiền mặt **hoặc** Momo; `DH001, DH005` |
| = | Chọn 1 nút trong 1 mục | `payment_status = 'Unpaid'` |
| ≥ / ≤ | Tổng tiền từ / đến; ngày từ / đến | `final_cost >= 500000` |

**Câu hỏi hay gặp:**

| Cô hỏi | Trả lời |
| :--- | :--- |
| Sao "đến ngày 31/12" lại là `< 01/01`? | Cột là DATETIME có giờ phút; `< 00:00 ngày hôm sau` mới lấy đủ đơn lúc 23:59 ngày 31/12. |
| Có bị SQL injection không? | Không. Client chỉ gửi giá trị cho các ô cố định, cột ngày chọn trong `DATE_COLUMNS`, hình thức / tình trạng thanh toán là `Literal` trong schema; giá trị đi qua tham số của SQLAlchemy. `escape_like` thoát `%` `_` khi tìm chữ. |
| Lọc theo tên bánh làm sao, tên bánh đâu có trong bảng `orders`? | `Order.details.any(...)` = `EXISTS (SELECT ... FROM order_detail JOIN product ...)`: đơn có ít nhất 1 dòng CTHĐ có bánh khớp tên. |
| Nhập "từ" lớn hơn "đến" thì sao? | Frontend chặn không cho Áp dụng; nếu gọi thẳng API thì schema `AdminOrderFilters` báo lỗi 422. |
| Sao không chọn thời gian thì đơn Hoàn tất cũ không hiện? | Mặc định chỉ hiện đơn đã xong trong hôm nay cho gọn ca làm việc; chọn thời gian hoặc gõ ô tìm nhanh thì tìm trên toàn bộ lịch sử. |
