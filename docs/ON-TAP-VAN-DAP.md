# Ôn tập vấn đáp đồ án — The Sweets

Mục tiêu: **Gói 1 (100%)** — giải thích được toàn bộ hệ thống và **code lại 1 đoạn thống kê (backend) tại chỗ**.

Đọc theo thứ tự: §1 (đối chiếu yêu cầu) → §2 (kiến trúc) → §3 (CSDL) → §4 (nghiệp vụ) → §5 (thống kê) → **§6 (luyện code — quan trọng nhất)** → §8 (câu hỏi dự kiến).

---

## 1. Đối chiếu 10 yêu cầu của cô với code

| # | Yêu cầu | Ở đâu trong code | Trạng thái |
|---|---|---|---|
| 1 | Hỏi code | Toàn bộ `web/backend/app` | Xem §2–§6 |
| 2 | CSDL chuẩn hoá, KH có mã KH | [createTable.sql](../database/createTable.sql) — `customers.customer_id` | ✅ (chuẩn bị trả lời các câu "bẫy" ở §3.3) |
| 3 | Kiến trúc 3 lớp | `api/` → `services/` → `database/` + `common/models` | ✅ |
| 4 | Form main–subform (hoá đơn) | `orders` + `order_detail`; `import_receipts` + `import_receipt_details`. UI: [OrderList.jsx](../web/frontend/src/admin/pages/OrderList.jsx) (danh sách + side panel chi tiết), [CreateOrderModal.jsx](../web/frontend/src/admin/components/CreateOrderModal.jsx), [ImportReceiptList.jsx](../web/frontend/src/admin/pages/ImportReceiptList.jsx) | ✅ |
| 5 | Tìm kiếm nâng cao (AND / OR / =) | Đơn hàng: `POST /api/admin/orders/query` (trường `filters`) — [order_search_service.py](../web/backend/app/services/admin/order_search_service.py); UI: nút **Tìm nâng cao** ở trang Quản lý đơn hàng ([AdvancedOrderFilter.jsx](../web/frontend/src/admin/components/AdvancedOrderFilter.jsx)) | ✅ — xem §10.2 |
| 6 | ≥ 3 thống kê: quý / tháng / năm; theo SP, KH, NV; top 5–10 SP theo 4 quý | [report_service.py](../web/backend/app/services/admin/report_service.py) — báo cáo cũ + `top_products_by_quarter` (`GET /api/admin/statistical/top-products-by-quarter`) | ✅ — xem §10.3 |
| 7 | Tính thuận tiện | Bỏ dấu khi tìm, phím tắt, realtime, nhập Excel, in bill nhiệt | ✅ |
| 8 | Nghiệp vụ hợp lý | Máy trạng thái đơn, khoá dòng tồn kho, voucher, hoàn kho khi huỷ | ✅ |
| 9 | Bán trừ SL / nhập cộng SL | Trừ: [order_service.py:521](../web/backend/app/services/admin/order_service.py#L521); Huỷ cộng lại: [order_service.py:153-167](../web/backend/app/services/admin/order_service.py#L153-L167); Nhập cộng: [import_receipt_service.py `_add_stock`](../web/backend/app/services/admin/import_receipt_service.py#L86) | ✅ |
| 10 | Xuất Excel / PDF | Excel báo cáo: [excel_service.py](../web/backend/app/services/export/excel_service.py) `revenue_report`; PDF hoá đơn & phiếu nhập: [pdf_service.py](../web/backend/app/services/export/pdf_service.py) `order_invoice`, `import_receipt` | ✅ |

---

## 2. Kiến trúc — câu trả lời mẫu

> "Hệ thống theo kiến trúc **client–server nhiều tầng**. Client là web React (trang khách + trang quản trị), chỉ gọi server qua HTTP/WebSocket, không chạm CSDL. Backend FastAPI chia **3 lớp**:
> 1. **Lớp API (trình bày/điều khiển)** — `app/api/`: nhận request, kiểm tra quyền bằng `Depends(get_current_admin)`, validate dữ liệu bằng schema Pydantic, gọi service, trả JSON.
> 2. **Lớp nghiệp vụ** — `app/services/`: toàn bộ quy tắc (kiểm tra tồn kho, tính tiền, chuyển trạng thái). Service **không biết HTTP**, lỗi thì ném `BadRequestError`, `NotFoundError` ở `app/core/exceptions.py`; `app/api/errors.py` đổi sang mã 400/404.
> 3. **Lớp dữ liệu** — `app/database/session.py` (kết nối) + ORM models SQLAlchemy dùng chung ở `common/thesweets_common/models/`."

Lý do tách `common/`: 2 server Python (`web_backend` và `realtime`) dùng chung 1 CSDL nên dùng chung 1 bộ model, tránh lệch nhau.

### Lần theo 1 request (nên thuộc lòng): "Nhân viên tạo đơn tại quầy"

1. React: [CreateOrderModal.jsx](../web/frontend/src/admin/components/CreateOrderModal.jsx) gọi API qua [api/admin/index.js](../web/frontend/src/api/admin/index.js) → `POST /api/admin/orders`
2. Router: [api/admin/orders.py](../web/backend/app/api/admin/orders.py) `create_order` — `Depends(get_current_staff)`, body validate bằng `AdminOrderCreate` ([schemas/admin/order.py](../web/backend/app/schemas/admin/order.py))
3. Service: `AdminOrderService.create_order` ([order_service.py:378](../web/backend/app/services/admin/order_service.py#L378)):
   - gộp dòng trùng (vì PK `order_detail` = `(order_id, product_id, size_id)`)
   - `SELECT ... FOR UPDATE` từng dòng `product_sizes` (khoá chống bán vượt tồn kho khi 2 người mua cùng lúc), sắp xếp theo khoá để tránh deadlock
   - kiểm tra còn bán, đủ tồn, giá không đổi
   - tính `total_cost`, áp voucher → `discount_amount`, `final_cost = total_cost - discount`
   - tạo `Order` → `flush()` để có `order_id` → tạo các `OrderDetail` và **trừ `stock_quantity`**
   - ghi `OrderStatusLog`
   - `commit()` (1 transaction: lỗi giữa chừng thì không có gì được ghi)
4. Sau commit: `RealtimeService` báo cho máy nhân viên khác + cập nhật tồn kho trên trang của khách đang mở.

Tài liệu chi tiết hơn cho mọi chức năng: [LUONG-XU-LY-CHUC-NANG.md](LUONG-XU-LY-CHUC-NANG.md).

---

## 3. Cơ sở dữ liệu

### 3.1. 19 bảng chia theo nhóm

| Nhóm | Bảng |
|---|---|
| Tài khoản | `users` (PK `phone`, `role`: customer/admin/staff, `status`) |
| Khách hàng | `customers` (PK `customer_id` = **mã KH**, `phone` UNIQUE → 1-1 với `users`) |
| Sản phẩm | `category`, `size`, `product`, `product_sizes` (giá + **tồn kho theo từng size**) |
| Nhập hàng | `suppliers`, `import_receipts` (master), `import_receipt_details` (detail) |
| Khuyến mãi | `promotions`, `invoice_promotions` (mức hoá đơn → % giảm), `product_promotions`, `single_use_vouchers`, `customer_saved_vouchers` |
| Bán hàng | `cart`, `orders` (master), `order_detail` (detail), `order_promotions` |
| Nhật ký | `order_status_logs` |

### 3.2. Điểm thiết kế đáng nói

- **Tồn kho đặt ở `product_sizes`**, không ở `product`: cùng 1 bánh, size S và M có giá & tồn riêng.
- `order_detail.price` lưu **giá tại thời điểm bán** → đổi giá sau này không làm sai hoá đơn cũ.
- `order_detail` → `product` là `ON DELETE RESTRICT` + **xoá mềm** (`status = 'Discontinued'`) để giữ lịch sử hoá đơn.
- Khoá chính ghép `(order_id, product_id, size_id)`: 1 hoá đơn không có 2 dòng trùng bánh-size.
- `CHECK (stock_quantity >= 0)`: CSDL tự chặn tồn kho âm (lớp bảo vệ cuối cùng).

### 3.3. Câu hỏi "bẫy" về chuẩn hoá và cách trả lời

| Cô hỏi | Trả lời |
|---|---|
| `orders.total_cost`, `final_cost`, `total_quantity` tính được từ `order_detail` — vậy có vi phạm chuẩn 3 không? | Đúng là **dư thừa có chủ đích** (denormalization): hoá đơn đã chốt thì không đổi, lưu sẵn để thống kê nhanh và giữ đúng số tiền tại thời điểm bán, kể cả khi voucher đổi sau này. |
| `recipient_name`, `recipient_phone` trùng với thông tin khách? | Không trùng: người **nhận bánh** có thể khác người đặt (mua tặng). |
| Sao `users` dùng SĐT làm khoá chính? | Tiệm định danh khách bằng SĐT (gọi điện đặt bánh, tra cứu tại quầy). `customers` vẫn có `customer_id` làm mã KH và để các bảng khác tham chiếu. |
| `orders.promotion_id` và bảng `order_promotions` có trùng không? | `orders.promotion_id` = CTKM chính áp cho hoá đơn; `order_promotions` = nhật ký lượt dùng & số tiền giảm thực tế, dùng để đếm giới hạn lượt dùng. *(Nếu cô chê trùng thì thừa nhận có thể gộp.)* |
| Nhân viên lập hoá đơn lưu ở đâu? | Không có cột riêng; lấy từ `order_status_logs.changed_by` của lần chuyển sang `Completed` ([report_service.py `_staff_of_orders`](../web/backend/app/services/admin/report_service.py#L174)). *(Điểm yếu: nên có cột `orders.staff_phone`.)* |

---

## 4. Nghiệp vụ cốt lõi

### 4.1. Máy trạng thái đơn hàng ([order_service.py:61](../web/backend/app/services/admin/order_service.py#L61))

```
Pending → Processing → Ready → Completed
   └──────────┴──────────┴────→ Cancelled   (bắt buộc nhập lý do, HOÀN TỒN KHO, trả lại voucher)
```

- Chuyển sai bước → `BadRequestError`.
- Hoàn tất đơn COD chưa trả tiền → tự đánh dấu `Paid` ("đã thu tiền mặt").
- Mỗi lần đổi trạng thái ghi 1 dòng `order_status_logs` (ai đổi, lúc nào, ghi chú).
- **Chỉ đơn `Completed` được tính là hoá đơn/doanh thu** trong thống kê.

### 4.2. Tồn kho

| Sự kiện | Tác động | Code |
|---|---|---|
| Tạo đơn (admin hoặc khách) | `stock_quantity -= quantity` | admin: [order_service.py:521](../web/backend/app/services/admin/order_service.py#L521); khách: [client/order_service.py:152](../web/backend/app/services/client/order_service.py#L152) |
| Huỷ đơn | `+= quantity` | [order_service.py:167](../web/backend/app/services/admin/order_service.py#L167), [client/order_service.py:284](../web/backend/app/services/client/order_service.py#L284) |
| Phiếu nhập `Completed` (tạo thẳng hoặc xác nhận phiếu `Pending`) | `+= quantity` | [import_receipt_service.py:95](../web/backend/app/services/admin/import_receipt_service.py#L95) |

Câu hỏi hay gặp: *"Hai người cùng mua chiếc bánh cuối thì sao?"* → `with_for_update()` = `SELECT ... FOR UPDATE`, khoá dòng `product_sizes` tới khi commit; người thứ 2 phải chờ, đọc lại thấy tồn = 0 → báo lỗi.

### 4.3. Phân quyền

- `get_current_admin`: chỉ `admin` (sản phẩm, tài khoản, thống kê, nhập hàng, khuyến mãi).
- `get_current_staff`: `admin` + `staff` (chỉ quản lý đơn hàng).
- Tài khoản bị khoá → 403, và bị đăng xuất ngay qua realtime (`kick_user`).

---

## 5. Thống kê — giải phẫu code hiện có

API: `GET /api/admin/statistical/report` ([statistical.py](../web/backend/app/api/admin/statistical.py)) → `AdminReportService.revenue_report` → `_build`.

**Cách làm của nhóm: lấy hoá đơn `Completed` về Python rồi gom nhóm bằng dict** (không dùng `GROUP BY` của SQL). Các hàm phụ:

| Hàm | Làm gì |
|---|---|
| `_period_key(group, d)` | Biến 1 ngày thành khoá kỳ: ngày → `date`; tháng → `(năm, tháng)`; quý → `(năm, (tháng-1)//3+1)`; năm → `năm` |
| `_period_label` | Khoá → chữ: "Tháng 03/2026", "Quý 2/2026" |
| `_period_keys(group, from, to)` | Liệt kê **đủ** mọi kỳ trong khoảng (kể cả kỳ không bán được gì → hiện 0) |
| `_add(acc, row_key, ...)` | Cộng dồn tiền vào ô (dòng = NV/KH/SP, cột = kỳ) |
| `_pivot` | Biến dict thành bảng chéo, sắp giảm dần theo tổng, tính tổng cột |

`_build` trả về 5 khối:

- **a) Tổng hợp** khoảng ngày: số hoá đơn, số đơn huỷ, SL bán, tiền hàng, giảm giá, doanh thu, tổng chi nhập hàng, lợi nhuận.
- **b) Thu – chi – lợi nhuận** theo ngày / tháng / quý / năm (`by_time`).
- **c) Theo nhân viên**, **d) theo khách hàng**, **e) theo sản phẩm** — bảng chéo, cột là ngày/tháng/quý/năm (`by_staff`, `by_customer`, `by_product`).
- Thêm `product_sales` (doanh thu từng sản phẩm trong khoảng ngày). Frontend **không còn vẽ** khối này (đã bỏ biểu đồ "Sản phẩm bán chạy" ở mục Tổng quan để trang không lặp 3 lần xếp hạng sản phẩm, xem §10.3); API vẫn trả về.

→ "Top SP theo 4 quý" hiện có = chọn `detail_group_by=quarter` + xem bảng sản phẩm (đã sắp giảm dần). Nhưng **không có giới hạn top N** và khoảng ngày phải tự chọn cả năm. Nếu cô hỏi đúng câu này, dùng §6 Bài 3.

Dashboard ([stats_service.py](../web/backend/app/services/admin/stats_service.py)): tổng doanh thu, số đơn, số SP, số KH, đơn theo khung giờ, tiến độ nhập/bán/tồn.

**Cô có thể hỏi:** *"Sao không dùng GROUP BY?"* → "Vì cần nhiều bảng cùng lúc từ một lần lấy dữ liệu và cần hiện đủ các kỳ không có doanh thu. Với dữ liệu lớn thì nên chuyển sang `GROUP BY` trong SQL — em có thể viết lại" → rồi viết Bài 1/3.

---

## 6. Luyện code thống kê (Gói 1 & 2)

**Quy tắc khi viết tại chỗ** (dùng cho mọi bài):

1. Chỉ lấy đơn `Order.status == "Completed"`.
2. Tiền 1 dòng chi tiết = `OrderDetail.quantity * OrderDetail.price`. Tiền hoá đơn = `Order.final_cost` (đã trừ voucher).
3. Lọc năm bằng khoảng `>= 1/1/năm` và `< 1/1/(năm+1)` (dùng được index, đúng cả giờ phút).
4. Viết trong **service** (lớp nghiệp vụ), router chỉ gọi service → đúng 3 lớp.
5. Thử bằng Swagger `http://localhost:5000/docs` (bấm Authorize, đăng nhập admin).

Import cần dùng (đặt đầu file service):

```python
from datetime import datetime, date
from sqlalchemy import func, case, desc
from sqlalchemy.orm import Session
from thesweets_common.models.order import Order, OrderDetail
from thesweets_common.models.product import Product
from thesweets_common.models.user import Customer
```

### Bài 1 — Doanh thu 12 tháng của 1 năm (dễ, nên viết được trong 5 phút)

```python
@staticmethod
def revenue_by_month(db: Session, year: int):
    month = func.month(Order.order_date).label("month")
    rows = (
        db.query(month,
                 func.count(Order.order_id).label("invoice_count"),
                 func.sum(Order.final_cost).label("revenue"))
        .filter(Order.status == "Completed",
                Order.order_date >= datetime(year, 1, 1),
                Order.order_date < datetime(year + 1, 1, 1))
        .group_by(month)
        .all()
    )
    found = {r.month: r for r in rows}
    # Tháng không bán được vẫn hiện 0
    return [
        {"month": m,
         "invoice_count": found[m].invoice_count if m in found else 0,
         "revenue": found[m].revenue if m in found else 0}
        for m in range(1, 13)
    ]
```

SQL tương đương (nên nói được):

```sql
SELECT MONTH(order_date) AS month, COUNT(order_id), SUM(final_cost)
FROM orders
WHERE status = 'Completed' AND order_date >= '2026-01-01' AND order_date < '2027-01-01'
GROUP BY MONTH(order_date);
```

**Đổi sang quý:** thay `func.month` → `func.quarter`, `range(1, 13)` → `range(1, 5)`. **Theo năm:** `func.year`, bỏ điều kiện năm.

### Bài 2 — Doanh thu theo khách hàng (hoặc nhân viên) trong khoảng ngày

```python
@staticmethod
def revenue_by_customer(db: Session, from_date: date, to_date: date, limit: int = 10):
    revenue = func.sum(Order.final_cost).label("revenue")
    return (
        db.query(Customer.customer_id, Customer.first_name, Customer.last_name, Customer.phone,
                 func.count(Order.order_id).label("invoice_count"), revenue)
        .join(Order, Order.customer_id == Customer.customer_id)
        .filter(Order.status == "Completed",
                Order.order_date >= datetime.combine(from_date, datetime.min.time()),
                Order.order_date < datetime.combine(to_date, datetime.min.time()) + timedelta(days=1))
        .group_by(Customer.customer_id, Customer.first_name, Customer.last_name, Customer.phone)
        .order_by(desc("revenue"))
        .limit(limit)
        .all()
    )
```

(Cần thêm `from datetime import timedelta`.) Mọi cột không nằm trong hàm gộp (`SUM`, `COUNT`) phải có trong `GROUP BY`.

⚠️ **Chạy thật trên dữ liệu: "Khách vãng lai" (KH#6, SĐT `0000000000`) đứng đầu với 309 hoá đơn** — đây là hồ sơ dùng chung cho mọi khách lẻ mua tại quầy ([guest_account.py](../web/backend/app/core/guest_account.py) `WALK_IN_PHONE`). Muốn xếp hạng khách quen thì loại ra:

```python
from app.core.guest_account import WALK_IN_PHONE
...
.filter(..., Customer.phone != WALK_IN_PHONE)
```

Nếu cô hỏi "sao khách vãng lai mua nhiều nhất?" → giải thích đây là gộp của mọi khách lẻ không để lại SĐT.

### Bài 3 — Top N sản phẩm, tổng tiền theo 4 quý của năm ⭐ (khả năng cao bị hỏi)

Kết quả mong muốn: mỗi dòng 1 sản phẩm, cột Q1 Q2 Q3 Q4 Tổng, lấy N sản phẩm có tổng cao nhất.

Mẹo: **`SUM(CASE WHEN quý = k THEN tiền ELSE 0 END)`** để xoay quý thành cột (pivot) ngay trong SQL.

```python
@staticmethod
def top_products_by_quarter(db: Session, year: int, limit: int = 5):
    line_total = OrderDetail.quantity * OrderDetail.price
    quarter = func.quarter(Order.order_date)
    q_cols = [
        func.sum(case((quarter == q, line_total), else_=0)).label(f"q{q}")
        for q in (1, 2, 3, 4)
    ]
    total = func.sum(line_total).label("total")
    rows = (
        db.query(Product.product_id, Product.product_name, *q_cols, total)
        .select_from(OrderDetail)
        .join(Order, Order.order_id == OrderDetail.order_id)
        .join(Product, Product.product_id == OrderDetail.product_id)
        .filter(Order.status == "Completed",
                Order.order_date >= datetime(year, 1, 1),
                Order.order_date < datetime(year + 1, 1, 1))
        .group_by(Product.product_id, Product.product_name)
        .order_by(desc("total"))
        .limit(limit)
        .all()
    )
    return [
        {"product_id": r.product_id, "product_name": r.product_name,
         "q1": r.q1, "q2": r.q2, "q3": r.q3, "q4": r.q4, "total": r.total}
        for r in rows
    ]
```

Kết quả chạy thật năm 2026 (dữ liệu mẫu 01/2023 – 12/2026):

| Sản phẩm | Q1 | Q2 | Q3 | Q4 | Tổng |
|---|---:|---:|---:|---:|---:|
| Strawberry Mousse | 35.535.000 | 24.795.000 | 29.955.000 | 30.195.000 | 120.480.000 |
| Tiramisu Mousse | 24.410.000 | 24.640.000 | 27.060.000 | 23.910.000 | 100.020.000 |
| Mango Mousse | 20.890.000 | 33.090.000 | 28.710.000 | 11.230.000 | 93.920.000 |
| Avocado Mousse | 23.625.000 | 17.940.000 | 25.885.000 | 23.240.000 | 90.690.000 |
| Blueberry Mousse | 11.220.000 | 14.335.000 | 19.725.000 | 13.495.000 | 58.775.000 |

SQL được sinh ra (đã chạy thật trên MariaDB):

```sql
SELECT p.product_id, p.product_name,
       SUM(CASE WHEN QUARTER(o.order_date) = 1 THEN od.quantity * od.price ELSE 0 END) AS q1,
       ... q2, q3, q4 ...,
       SUM(od.quantity * od.price) AS total
FROM order_detail od
JOIN orders o  ON o.order_id = od.order_id
JOIN product p ON p.product_id = od.product_id
WHERE o.status = 'Completed' AND o.order_date >= '2026-01-01' AND o.order_date < '2027-01-01'
GROUP BY p.product_id, p.product_name
ORDER BY total DESC
LIMIT 5;
```

Biến thể cô có thể yêu cầu:
- **Top N của *một* quý** (đồ án đã làm, tham số `quarter`): giữ nguyên câu truy vấn, chỉ đổi cột xếp hạng `ORDER BY q{quarter} DESC` và thêm `HAVING q{quarter} > 0` để bỏ bánh không bán được trong quý đó.
- **Top N của *từng* quý cùng lúc** (mỗi quý một danh sách riêng): `GROUP BY quarter, product_id`, `ORDER BY quarter, total DESC`, rồi trong Python lấy N dòng đầu của mỗi quý.
- **Theo số lượng** thay vì tiền: thay `line_total` bằng `OrderDetail.quantity`.
- **Theo danh mục**: join thêm `Category`, group theo `Category.category_id`.

Gắn vào router (thêm vào [statistical.py](../web/backend/app/api/admin/statistical.py)):

```python
@router.get("/top-products-by-quarter", summary="Top N sản phẩm theo 4 quý")
def top_products_by_quarter(
    year: int = Query(default_factory=lambda: date.today().year),
    limit: int = Query(5, ge=1, le=50),
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return ResponseBase(data=AdminReportService.top_products_by_quarter(db, year, limit))
```

### Bài 4 — Viết lại theo phong cách của nhóm (gom bằng Python)

Nếu cô bảo "viết giống cách nhóm em đã làm", dùng lại `completed_orders` + `_period_key`:

```python
@staticmethod
def revenue_by_period(db: Session, from_date: date, to_date: date, group: GroupBy):
    start = datetime.combine(from_date, time.min)
    end = datetime.combine(to_date + timedelta(days=1), time.min)
    buckets = {p: ZERO for p in _period_keys(group, from_date, to_date)}
    for o in AdminReportService.completed_orders(db, start, end):
        buckets[_period_key(group, o.order_date)] += o.final_cost
    return [{"label": _period_label(group, p), "revenue": v} for p, v in buckets.items()]
```

**Cách luyện:** đóng tài liệu, mở file service trống, tự gõ lại Bài 1 → 3 → 4, chạy thử ở `/docs`. Gõ được Bài 3 trong ~10 phút không nhìn là đạt.

---

## 7. Xuất file

| Chức năng | API | Service |
|---|---|---|
| Excel báo cáo doanh thu (cùng số liệu màn hình) | `GET /api/admin/statistical/report/export` | `ExcelExportService.revenue_report` (openpyxl) |
| PDF hoá đơn bán hàng | `GET /api/admin/orders/{id}/invoice` | `PdfExportService.order_invoice` (reportlab, font Be Vietnam Pro để có dấu tiếng Việt, có số tiền bằng chữ `money_in_words`) |
| PDF phiếu nhập kho | `GET /api/admin/import-receipts/{id}/pdf` | `PdfExportService.import_receipt` |
| Nhập phiếu nhập / cập nhật giá từ Excel | `.../excel/template`, `.../excel/preview` | [excel_import.py](../web/backend/app/services/excel_import.py) — chỉ kiểm tra & xem trước, chưa ghi CSDL |

File trả về bằng `file_response` ([api/files.py](../web/backend/app/api/files.py)) với header `Content-Disposition` để trình duyệt tải xuống.

---

## 8. Câu hỏi vấn đáp dự kiến

1. **Hệ thống có mấy tầng/lớp? Chỉ vào code.** → §2.
2. **Thêm 1 sản phẩm thì dữ liệu ghi vào bảng nào?** → `product` + mỗi size 1 dòng `product_sizes`.
3. **Xoá sản phẩm đã có trong hoá đơn thì sao?** → Xoá mềm `Discontinued`, FK `RESTRICT`.
4. **Bán hàng trừ kho ở đâu? Huỷ đơn thì sao?** → §4.2.
5. **Phiếu nhập `Pending` có cộng kho chưa?** → Chưa, chỉ cộng khi chuyển `Completed`; phiếu đã `Completed`/`Cancelled` không đổi được nữa.
6. **Doanh thu tính trên đơn nào? Có trừ voucher không?** → Chỉ `Completed`, dùng `final_cost` (đã trừ voucher). Thống kê theo sản phẩm dùng `price × quantity` (trước voucher hoá đơn).
7. **Lợi nhuận tính thế nào?** → Tổng `final_cost` hoá đơn − tổng `total_amount` phiếu nhập `Completed` trong cùng kỳ (lợi nhuận gộp theo dòng tiền, không phải giá vốn từng bánh).
8. **Mã đơn sinh thế nào? Mã phiếu nhập?** → Đơn: `DH` + 6 ký tự hex ngẫu nhiên, kiểm tra trùng ([order_code.py](../common/thesweets_common/order_code.py)). Phiếu nhập: `PN` + (số lớn nhất + 1), dạng `PN001`.
9. **Mật khẩu lưu thế nào? Đăng nhập thế nào?** → Băm bcrypt (`get_password_hash`), đăng nhập trả JWT, mỗi request gửi `Authorization: Bearer <token>`, `get_current_user` giải mã.
10. **Transaction ở đâu?** → Mỗi request 1 `Session` (`get_db`), service gọi `commit()` một lần ở cuối; lỗi giữa chừng không commit.
11. **Realtime hoạt động thế nào?** → Backend gọi `POST /internal/events` của server realtime (có `INTERNAL_API_KEY`), realtime đẩy qua WebSocket tới đúng user/staff.
12. **Tìm kiếm nâng cao ở đâu?** → Trang Quản lý đơn hàng: nút **Lọc nâng cao** (VÀ giữa các mục, chọn nhiều trong một mục = HOẶC, Tổng tiền từ ≥ … đến ≤ …) và ô tìm nhanh (nhiều giá trị cách nhau dấu phẩy = HOẶC). Cùng gửi lên `POST /api/admin/orders/query`, backend ghép điều kiện bằng `build_where`. Chi tiết §10.2, trả lời miệng §10.4.

---

## 9. Lỗ hổng nên vá TRƯỚC buổi chấm

| Mức | Vấn đề | Vì sao quan trọng |
|---|---|---|
| ✅ | ~~Chưa có CRUD Danh mục (loại bánh)~~ — đã làm, §10.1 | Gói 3 ghi rõ "khách, nhân viên, **loại** → thêm/sửa/xoá/tìm" |
| ✅ | ~~Chưa có tìm kiếm nâng cao AND / OR / =~~ — đã làm, §10.2 | Yêu cầu số 5 |
| 🟠 | Tài khoản (KH/NV) không có **xoá** — chỉ khoá | Gói 3 hỏi "xoá"; trả lời được: "xoá mềm bằng khoá để giữ lịch sử hoá đơn", nhưng nên biết rõ |
| 🟠 | Nhà cung cấp chỉ có xem danh sách, chưa có thêm/sửa/xoá | Có thể bị hỏi khi xem phiếu nhập |
| ✅ | ~~Chưa có API "top N SP theo 4 quý"~~ — đã làm, §10.3 | Yêu cầu số 6 |
| ✅ | ~~Thống kê dashboard theo khung giờ tải hết đơn về Python~~ — đã tính hết bằng SQL: mỗi khung giờ 2 cột `SUM(CASE ...)` trong 1 câu truy vấn ([stats_service.py](../web/backend/app/services/admin/stats_service.py#L26)) | Cô có thể hỏi về hiệu năng |

---

## 10. Phần bổ sung (02/12/2026)

### 10.1. CRUD Danh mục (loại bánh) — đủ 3 lớp

| Lớp | File | Ghi chú |
|---|---|---|
| Schema | [schemas/admin/category.py](../web/backend/app/schemas/admin/category.py) | `CategoryIn` tự cắt khoảng trắng, chặn tên rỗng; mô tả rỗng → `NULL` |
| Service | [services/admin/category_service.py](../web/backend/app/services/admin/category_service.py) | xem bên dưới |
| API | [api/admin/categories.py](../web/backend/app/api/admin/categories.py) | `GET /api/admin/categories?search=`, `POST`, `PUT/DELETE /{id}` — chỉ admin |
| Giao diện | [CategoryList.jsx](../web/frontend/src/admin/pages/CategoryList.jsx), tab **Loại Bánh** trong trang **Danh Mục Bánh** ([ProductTabs.jsx](../web/frontend/src/admin/components/ProductTabs.jsx), giống trang Voucher) | Tìm kiếm gọi backend sau 300ms ngừng gõ |

Quy tắc nghiệp vụ (cô hay hỏi "sao làm vậy"):
- **Danh sách kèm số bánh** bằng `LEFT JOIN product ... GROUP BY category_id` → danh mục chưa có bánh vẫn hiện, số bánh = 0.
- **Không trùng tên, không phân biệt hoa thường** (`LOWER(name) = LOWER(?)`); nếu 2 người lưu cùng lúc vượt qua bước kiểm tra thì ràng buộc `UNIQUE` của CSDL chặn, bắt `IntegrityError` → báo lỗi thân thiện.
- **Không cho xoá danh mục còn bánh.** Vì khoá ngoại `product.category_id` là `ON DELETE SET NULL`, xoá sẽ khiến bánh mất danh mục mà không ai biết. Phải chuyển bánh sang danh mục khác trước. (Khác sản phẩm: sản phẩm dùng **xoá mềm** vì còn nằm trong hoá đơn cũ; danh mục không có trong hoá đơn nên xoá cứng được.)

### 10.2. Tìm kiếm nâng cao đơn hàng — AND / OR / =, ≥, ≤, chứa

API: `POST /api/admin/orders/query`. Đây cũng là API danh sách đơn có phân trang của trang Quản lý đơn hàng; các ô của khung Lọc nâng cao nằm trong trường `filters`. Body:

```json
{ "tab": "all", "page": 1, "page_size": 10, "keyword": "",
  "filters": {
    "date_field": "pickup_time", "date_from": "2026-12-01", "date_to": "2026-12-31",
    "methods": ["COD", "Momo"], "pay_status": [], "code": null, "product": null,
    "cost_from": "500000", "cost_to": null
} }
```
→ `Ngày hẹn lấy trong tháng 12 VÀ (Tiền mặt HOẶC Momo) VÀ Tổng tiền ≥ 500000`

Code: [order_search_service.py](../web/backend/app/services/admin/order_search_service.py). `build_where` đổi `filters` thành điều kiện WHERE, `_quick_search` xử lý ô tìm nhanh, `AdminOrderListService.page` gộp tất cả, đếm số đơn từng tab bằng `GROUP BY status` rồi cắt trang. Schema `AdminOrderFilters` ([schemas/admin/order.py](../web/backend/app/schemas/admin/order.py)) kiểm tra dữ liệu gửi lên.

> ⚠️ Khi demo: không gõ ô tìm nhanh và không chọn thời gian thì đơn **Hoàn tất / Đã hủy chỉ hiện các đơn xong trong hôm nay** (đơn đang xử lý vẫn hiện đủ). Muốn lọc trên toàn bộ lịch sử thì chọn thời gian hoặc gõ ô tìm nhanh.

- **Quy tắc ghép — hàm `build_where`.** Đây là đoạn cô có thể bắt giải thích/viết lại. Mỗi mục có giá trị thêm điều kiện vào danh sách `where`, mục để trống thì bỏ qua; `page()` gọi `.filter(*where)` nên các điều kiện **nối VÀ**:
  - Thời gian: `cột ngày >= 00:00 ngày "từ"` và `cột ngày < 00:00 ngày sau ngày "đến"`.
  - Hình thức / tình trạng thanh toán: `IN (...)` — chọn nhiều trong một mục là **HOẶC**.
  - Mã đơn: `LIKE '%mã%'`; bánh: `EXISTS`; tổng tiền: `>= từ` và `<= đến`.
- **Không bị SQL injection**: client chỉ gửi giá trị cho các ô cố định. Cột ngày chọn trong `DATE_COLUMNS`; hình thức và tình trạng thanh toán là `Literal` trong schema, gửi giá trị lạ → 422. Giá trị luôn đi qua tham số của SQLAlchemy.
- **Kiểm tra ở schema `AdminOrderFilters`**: ô để trống = không lọc; ngày "từ" sau ngày "đến" hoặc tiền "từ" lớn hơn "đến" → lỗi; tiền không được âm.
- **Tên bánh** nằm ở bảng con nên dùng `Order.details.any(...)` = `EXISTS (SELECT ... FROM order_detail JOIN product ...)`.
- **Ngày**: cột là DATETIME, người dùng chọn NGÀY → "đến 05/10" được đổi thành `< 06/10 00:00` để lấy đủ giờ phút của ngày cuối.
- **Thoát ký tự `%` và `_`** trong LIKE để tìm đúng chữ người dùng gõ.
- Không phân biệt hoa thường / dấu là nhờ collation `utf8mb4_unicode_ci` của CSDL.

Kiểm chứng: code lọc được rút gọn ngày 07/12/2026 (trước đó nhận danh sách điều kiện phẳng `conditions`), cần chạy lại vài tổ hợp lọc và so với câu SQL viết tay.

Giao diện: nút **Lọc nâng cao** cạnh ô tìm kiếm mở một **khung riêng**:

```
┌ Lọc nâng cao ─────────────────────────────────────────────────── ✕ ┐
│ THỜI GIAN             │ THANH TOÁN             │ KHÁC               │
│ (Ngày hẹn lấy)(Đặt)   │ Hình thức (chọn nhiều) │ Mã đơn             │
│ Hôm nay · Ngày mai …  │ Tình trạng             │ Đơn có bánh        │
│ Tùy chọn: từ – đến    │                        │ Tổng tiền từ – đến │
│                                   [Bỏ chọn tất cả]  [Áp dụng]     │
└────────────────────────────────────────────────────────────────────┘
Đang lọc: [Hẹn lấy: Hôm nay ✕] [Tiền mặt / Chuyển khoản ✕] — 12 đơn khớp · Xóa lọc
```
- Chọn trong khung rồi bấm **Áp dụng** mới lọc; chưa bấm thì hiện nhắc "Có thay đổi chưa áp dụng". Đóng khung bằng ✕ thì bỏ các lựa chọn chưa áp dụng.
- Đóng khung khi đang lọc → hàng **"Đang lọc:"** với nhãn ✕ bỏ từng điều kiện; nút hiện số đơn, VD "Lọc nâng cao (12)".
- Trạng thái đơn lọc bằng các tab có sẵn trên trang.

Tách 2 file: [orderFilters.js](../web/frontend/src/admin/components/orderFilters.js) (logic thuần: `toFilterBody`, `dateRange`, `filterError`, `activeChips`) và [AdvancedOrderFilter.jsx](../web/frontend/src/admin/components/AdvancedOrderFilter.jsx) (giao diện). `toFilterBody` chỉ gửi các ô của khung lọc (các nút "Hôm nay", "Tháng này"... đổi thành từ ngày / đến ngày); việc ghép điều kiện do backend làm.

Quy tắc: **các mục nối VÀ; trong một mục chọn nhiều là HOẶC.** Dòng "Đang lọc" hiện chữ VÀ giữa các nhãn, nhãn chọn nhiều ghi "Tiền mặt hoặc Momo". Cô hỏi AND / OR / = thì chỉ vào `build_where`:

| Người dùng thao tác | Gửi lên (`filters`) | SQL |
|---|---|---|
| Thời gian + Thanh toán + Mã đơn | `date_from`, `date_to`, `methods`, `code` | thời gian **AND** `payment_method IN (...)` **AND** `order_code LIKE ...` |
| Chọn Tiền mặt **và** Chuyển khoản | `methods: ["COD","Banking"]` | `IN ('COD','Banking')` — **OR** trong một mục |
| Chỉ chọn "Chưa thanh toán" | `pay_status: ["Unpaid"]` | `IN ('Unpaid')`, tức `payment_status = 'Unpaid'` (**=**) |
| Hôm nay / Tháng này / Tùy chọn | `date_from`, `date_to` | `>= 'đầu 00:00' AND < 'cuối + 1 ngày'` |
| Tổng tiền từ 200.000 đến 500.000 | `cost_from`, `cost_to` | `final_cost >= 200000 AND final_cost <= 500000` |

### 10.3. Top N sản phẩm theo 4 quý

- Service: `AdminReportService.top_products_by_quarter` trong [report_service.py](../web/backend/app/services/admin/report_service.py) — đúng lời giải §6 Bài 3 (`SUM(CASE WHEN QUARTER(...) = k ...)`), thêm danh mục (`LEFT JOIN category`), tổng số lượng và tham số `quarter`: có `quarter` thì xếp hạng theo cột quý đó (`rank_by = quarter_cols[quarter - 1]`), không có thì theo tổng cả năm.
- API: `GET /api/admin/statistical/top-products-by-quarter?year=2026&limit=10&quarter=2` (limit 1–50, quarter 1–4, bỏ `quarter` = cả năm).
- Giao diện: khối **"Top 10 Sản Phẩm Bán Chạy Năm / Quý ..."** trong trang Báo Cáo Doanh Thu: chọn năm, **Cả năm / Quý 1–4**, Top 5 / Top 10.
  - **Bảng bên trái** (`PivotTable` chế độ `compact`): mỗi dòng một bánh, 4 cột quý + tổng cộng, tô đậm cột quý đang xếp hạng (`highlightCol`).
  - **Biểu đồ bên phải** ([PeriodTopChart.jsx](../web/frontend/src/admin/components/report/PeriodTopChart.jsx)): mỗi quý một nhóm 5 cột = **top 5 của chính quý đó**, lấy bằng 4 lần gọi cùng API với `quarter=1..4&limit=5` → bánh chỉ mạnh một mùa (VD Longan quý 3) vẫn hiện ở quý đó. Màu theo thứ hạng trong quý, chú thích ghi tên theo từng quý.
  - Mặc định **Top 5**. Đây là **chỗ duy nhất xếp hạng sản phẩm theo kỳ** trên trang: đã bỏ biểu đồ "Sản phẩm bán chạy" ở Tổng quan và biểu đồ "Top 3 sản phẩm theo kỳ" (trùng với mục này khi xem theo quý). Mục cũ đó đổi thành **Thu – Chi – Lợi nhuận theo ngày / tháng / quý / năm** ([TimeStats.jsx](../web/frontend/src/admin/components/report/TimeStats.jsx)): bảng thu – chi – lợi nhuận bên trái, biểu đồ 2 cột Thu / Chi mỗi kỳ bên phải (lợi nhuận có thể âm nên chỉ ghi ở bảng và khung rê chuột). Bấm một kỳ vẫn mở chi tiết kèm top bánh của kỳ đó.
  - Các mục **Thống kê theo nhân viên / khách hàng / sản phẩm** dùng cùng bố cục: bảng bên trái (10 dòng đầu, nút "Xem thêm"), biểu đồ top 3 / top 5 của từng kỳ bên phải; đổi **Chia theo** ngày / tháng / quý / năm thì cả hai vẽ lại (top của từng kỳ tính ngay ở trình duyệt từ bảng chéo).
- **Đã đối chiếu**: con số khớp từng đồng với bảng "Thống kê theo sản phẩm" (gom theo quý) của báo cáo cũ — 2 cách tính độc lập (SQL `GROUP BY` và gom bằng Python) cho cùng kết quả.

### 10.4. AND / OR / = / ≥ / ≤ trong tìm kiếm đơn hàng (trả lời miệng)

- **HOẶC:**
  - Ô tìm nhanh gõ nhiều giá trị cách nhau dấu phẩy: `DH001, DH005, 0903998877` → đơn có mã này **hoặc** mã kia **hoặc** SĐT kia (đối soát cuối ngày, khách gửi nhiều mã).
  - Chọn nhiều nút trong một mục: Tiền mặt + Chuyển khoản → `payment_method IN (...)`.
- **VÀ:** giữa các mục của khung Lọc nâng cao (thời gian, thanh toán, mã đơn, bánh, tổng tiền).
- **= / ≥ / ≤:** chọn 1 nút trong một mục → `=` (VD `payment_status = 'Unpaid'`); Tổng tiền "Từ" → `final_cost >= ...`, "Đến" → `final_cost <= ...`.
- Code: `toFilterBody` ([orderFilters.js](../web/frontend/src/admin/components/orderFilters.js)) → `build_where` + `_quick_search` ([order_search_service.py](../web/backend/app/services/admin/order_search_service.py)).
