# The Sweets — Tài liệu tổng quan & kỹ thuật (dùng để báo cáo)

Tài liệu này giúp bạn **hiểu dự án từ trên xuống**: hệ thống gồm những phần nào, một thao tác của người dùng đi qua những file/hàm nào, dữ liệu được ghi vào đâu, và vì sao code được viết như vậy. Cuối tài liệu có **bộ câu hỏi giảng viên hay hỏi** kèm gợi ý trả lời.

> Cách đọc: tên file tính từ thư mục gốc repo, tên hàm ghi dạng `file › Lớp.hàm`. Mở VS Code, bấm `Ctrl+P` gõ tên file, rồi `Ctrl+Shift+O` gõ tên hàm để nhảy tới.
>
> Bảng tra nhanh "chức năng → endpoint → router → service" đầy đủ nằm ở [LUONG-XU-LY-CHUC-NANG.md](LUONG-XU-LY-CHUC-NANG.md). Tài liệu này tập trung giải thích **cách nó chạy**.

---

## Mục lục

1. [Dự án là gì, ai dùng](#1-dự-án-là-gì-ai-dùng)
2. [Công nghệ sử dụng](#2-công-nghệ-sử-dụng)
3. [Kiến trúc tổng thể](#3-kiến-trúc-tổng-thể)
4. [Hệ thống khởi động như thế nào](#4-hệ-thống-khởi-động-như-thế-nào)
5. [Vòng đời của MỘT request (nắm cái này là hiểu mọi chức năng)](#5-vòng-đời-của-một-request)
6. [Cơ sở dữ liệu](#6-cơ-sở-dữ-liệu)
7. [Xác thực & phân quyền](#7-xác-thực--phân-quyền)
8. [Chi tiết từng luồng chức năng](#8-chi-tiết-từng-luồng-chức-năng)
9. [Realtime (WebSocket) hoạt động ra sao](#9-realtime-websocket-hoạt-động-ra-sao)
10. [App di động khác web ở đâu](#10-app-di-động-khác-web-ở-đâu)
11. [Các kỹ thuật đáng trình bày](#11-các-kỹ-thuật-đáng-trình-bày)
12. [Câu hỏi giảng viên hay hỏi & gợi ý trả lời](#12-câu-hỏi-giảng-viên-hay-hỏi--gợi-ý-trả-lời)
13. [Hạn chế hiện tại (nên chủ động nói)](#13-hạn-chế-hiện-tại)
14. [Chạy thử & tài khoản demo](#14-chạy-thử--tài-khoản-demo)

---

## 1. Dự án là gì, ai dùng

**The Sweets** là hệ thống bán bánh của một tiệm bánh, khách **đặt trước rồi đến tiệm lấy bánh** (không giao hàng). Gồm:

- **Website khách hàng**: xem bánh, giỏ hàng, áp mã giảm giá, đặt bánh (có hoặc không đăng nhập), xem/hủy đơn, tải hóa đơn PDF.
- **Website quản trị**: quản lý đơn, tạo đơn tại quầy/qua điện thoại, sản phẩm, nhập kho, voucher & khuyến mãi, tài khoản, báo cáo doanh thu.
- **App Flutter** cho khách hàng (chức năng giống trang khách trên web).
- **Realtime**: đơn mới hiện ngay trên màn hình nhân viên, khách nhận thông báo khi đơn đổi trạng thái, tồn kho tự cập nhật.

| Vai trò | Lưu ở đâu | Được làm gì |
| :--- | :--- | :--- |
| Khách vãng lai (chưa đăng nhập) | Không có token | Xem bánh, giỏ tạm trong trình duyệt, **đặt hàng không đăng nhập** |
| Khách hàng (`customer`) | `users.role = 'customer'` | Thêm: giỏ hàng trên server, lịch sử đơn, hủy đơn, ví voucher, thông báo |
| Nhân viên (`staff`) | `users.role = 'staff'` | **Chỉ** trang Quản lý đơn hàng (xử lý đơn, tạo đơn tại quầy) |
| Quản trị (`admin`) | `users.role = 'admin'` | Toàn bộ trang quản trị |

---

## 2. Công nghệ sử dụng

| Phần | Công nghệ | Vai trò |
| :--- | :--- | :--- |
| Web frontend | **React 19 + Vite**, `react-router-dom` (định tuyến), **Zustand** (lưu trạng thái: đăng nhập, giỏ hàng), **Axios** (gọi API) | Giao diện khách + quản trị |
| App | **Flutter**, **Riverpod** (quản lý trạng thái), **Dio** (gọi API), `go_router`, `flutter_secure_storage` (lưu token) | App khách hàng |
| Backend | **Python FastAPI**, **SQLAlchemy 2** (ORM), **Pydantic 2** (kiểm tra dữ liệu), `python-jose` (JWT), `passlib/bcrypt` (băm mật khẩu) | API |
| Xuất file | `reportlab` (PDF hóa đơn, phiếu nhập), `openpyxl` (Excel báo cáo, file mẫu nhập liệu) | |
| CSDL | **MariaDB 10.11** (`utf8mb4`) | Lưu toàn bộ dữ liệu |
| Realtime | FastAPI **WebSocket** | Đẩy sự kiện tới web & app |
| Hạ tầng | **Docker Compose**, **Nginx** (gateway cho app khi đi qua ngrok) | |

---

## 3. Kiến trúc tổng thể

Kiến trúc **Client–Server nhiều tầng** (3 tầng: trình bày – ứng dụng – dữ liệu), mỗi backend lại chia lớp bên trong (**Layered architecture**).

```text
 TẦNG TRÌNH BÀY (Client)          TẦNG ỨNG DỤNG (Server)                          TẦNG DỮ LIỆU
┌───────────────────────┐ HTTP  ┌───────────────────────────┐
│ Web React      :3000  │──────▶│ web_backend       :5000   │───┐
│ (khách + quản trị)    │       │ /api/client  /api/admin   │   │
└──────────┬────────────┘       └─────────────┬─────────────┘   │
           │ WebSocket                        │ POST /internal/events
           │                    ┌─────────────▼─────────────┐   │  SQL   ┌───────────────┐
           ├───────────────────▶│ realtime          :8001   │───┼───────▶│ MariaDB :3308 │
           │ WebSocket          │ /ws                       │   │        └───────────────┘
┌──────────┴────────────┐       └─────────────▲─────────────┘   │
│ App Flutter           │ HTTP  ┌─────────────┴─────────────┐   │
│ (điện thoại)          │──────▶│ mobile_backend    :8000   │───┘
└───────────────────────┘   ▲   │ /api/v1                   │
                            │   └───────────────────────────┘
              mobile_gateway :8080 (Nginx, chỉ khi dùng ngrok: /ws → realtime, còn lại → mobile_backend)

             common/thesweets_common  = ORM models + hàm dùng chung, được 3 server Python cùng import
```

| Thư mục | Là gì |
| :--- | :--- |
| `web/frontend/` | React. `src/client/` = trang khách, `src/admin/` = trang quản trị |
| `web/backend/` | FastAPI phục vụ web. `app/api/client/*`, `app/api/admin/*` |
| `mobile/frontend/` | Flutter. `lib/features/<tính năng>/{screens,providers,models}` |
| `mobile/backend/` | FastAPI phục vụ app. `app/api/v1/endpoints/*` |
| `realtime/` | Server WebSocket riêng, giữ kết nối và phát sự kiện |
| `common/thesweets_common/` | `models/` (các bảng), `pricing.py` (tính giá khuyến mãi), `order_code.py` (sinh mã đơn) |
| `database/` | `createTable.sql`, `data.sql` (dữ liệu mẫu), `data_recent.sql` (bán hàng 01/2024 - nay), `seed.sh` (tự nạp dữ liệu), `generate_recent_data.py`, `migrations/` |
| `gateway/nginx.conf` | Gom app về một cổng khi chạy qua ngrok |

**Ba quy tắc kiến trúc quan trọng** (giảng viên hay hỏi):

1. **Client không bao giờ đụng CSDL** — chỉ gọi API qua HTTP / WebSocket.
2. **Hai backend không gọi nhau.** Chúng chia sẻ **dữ liệu** qua chung một CSDL và chia sẻ **sự kiện** qua chung một realtime server. Vì vậy khách đặt trên app (mobile_backend) thì admin trên web (web_backend) vẫn thấy đơn ngay.
3. **Mỗi backend chia 3 lớp** và chỉ gọi lớp ngay dưới:

```text
app/api/       (Router)   nhận HTTP, kiểm tra token/quyền, gọi service, đổi kết quả thành JSON
   ▼                     — KHÔNG viết db.query / db.commit ở đây
app/services/  (Service)  toàn bộ nghiệp vụ: tính tiền, trừ kho, kiểm tra quy tắc, ghi CSDL
   ▼                     — KHÔNG import FastAPI; lỗi thì raise BadRequestError/NotFoundError...
thesweets_common.models   (ORM)  mỗi class = một bảng
```

---

## 4. Hệ thống khởi động như thế nào

Lệnh: `docker compose up --build` (đọc `docker-compose.yml`, biến bí mật trong `.env`).

| Bước | Chuyện gì xảy ra | File |
| :- | :--- | :--- |
| 1 | Container `db` (MariaDB) khởi động, rồi `db_seed` chạy `database/seed.sh`: nếu CSDL mới hoặc dữ liệu mẫu trên git đã đổi (so mã băm lưu ở bảng `_seed_version`) thì **xóa & nạp lại** 3 file SQL: tạo bảng → dữ liệu mẫu → dữ liệu bán hàng từ 01/2024 đến nay; không đổi thì bỏ qua. Backend đợi `db_seed` xong mới chạy. Tắt tự nạp lại: `SEED_AUTO_RESET=false` trong `.env` | `database/seed.sh`, `createTable.sql`, `data.sql`, `data_recent.sql` |
| 2 | Chờ `db` healthy (`mysqladmin ping`) rồi mới bật các server | `docker-compose.yml` › `healthcheck` |
| 3 | `realtime` bật ở cổng 8001 | `realtime/main.py` |
| 4 | `web_backend` bật ở 5000: tạo app FastAPI, đăng ký bộ đổi lỗi, CORS, phục vụ `/uploads`, gắn 2 cụm router `/api/admin` và `/api/client` | `web/backend/main.py` |
| 5 | `mobile_backend` bật ở 8000, router `/api/v1` | `mobile/backend/main.py` |
| 6 | `web_frontend`: Vite **build** React (URL API được "đóng" vào bundle lúc build qua `VITE_API_URL`, `VITE_WS_URL`), phục vụ bằng Nginx ở 3000 | `web/frontend/Dockerfile`, `src/api/config.js` |
| 7 | `mobile_gateway` (Nginx 8080) | `gateway/nginx.conf` |

Ba server Python dùng **chung** `SECRET_KEY` (ký JWT) và `INTERNAL_API_KEY` (khóa nội bộ để backend gửi sự kiện sang realtime). Nhờ chung `SECRET_KEY`, token do web_backend cấp vẫn mở được WebSocket ở realtime.

Kết nối CSDL: `web/backend/app/database/session.py` tạo `engine` (pool 10 kết nối, `pool_pre_ping` chống rớt kết nối) và `SessionLocal`. Mỗi request lấy một session qua `get_db()` và tự đóng khi xong.

---

## 5. Vòng đời của MỘT request

**Mọi chức năng đều đi theo đúng khuôn này.** Hiểu một lần là đọc được mọi chức năng khác.

```text
[1] Trang React  ──▶ [2] Hàm gọi API ──▶ [3] axiosClient ──▶ HTTP ──▶ [4] FastAPI main.py
    (pages/*.jsx)       (src/api/*/index.js)  (gắn Bearer token)              │
                                                                              ▼
                       [5] Router (app/api/...)  ◀── Depends(get_db)            : mở DB session
                            │                    ◀── Depends(get_current_xxx)   : giải JWT, kiểm tra quyền
                            │                    ◀── Pydantic schema            : kiểm tra body (sai → 422)
                            ▼
                       [6] Service (app/services/...)  — nghiệp vụ + db.query / db.add / db.commit
                            │        │
                            │        └─▶ [7] RealtimeService (sau commit) ─▶ realtime ─▶ người khác
                            ▼
                       [8] Router đổi ORM → schema Out → JSON {success, message, data}
                            ▼
                       [9] axiosClient trả response.data → trang cập nhật giao diện

 Lỗi nghiệp vụ: Service raise BadRequestError("...") → app/api/errors.py đổi thành HTTP 400 {"detail": "..."}
               → trang hiện err.response.data.detail
```

### Từng bước ứng với code nào (web)

| Bước | File | Ghi chú |
| :- | :--- | :--- |
| 2 | `web/frontend/src/api/client/index.js`, `src/api/admin/index.js` | Mỗi API là một hàm, VD `clientOrdersApi.createOrder` |
| 3 | `src/api/axiosClient.js` | **Interceptor request**: URL bắt đầu `/admin` → lấy token từ `adminAuthStore`, ngược lại lấy từ `authStore`, gắn `Authorization: Bearer <token>`. **Interceptor response**: trả thẳng `response.data`; gặp **401** thì tự đăng xuất |
| 4 | `web/backend/main.py` | `include_router(admin_router, prefix="/api/admin")`, `include_router(client_router, prefix="/api/client")` |
| 5 | `app/api/client/*.py`, `app/api/admin/*.py`; gom ở `app/api/*/api.py` | Router chỉ gọi service |
| 5 | `app/api/deps.py` | `get_db`, `get_current_user`, `get_current_customer`, `get_current_staff`, `get_current_admin`, `get_optional_current_user` |
| 5 | `app/schemas/client/*.py`, `app/schemas/admin/*.py` | Pydantic: kiểu dữ liệu + validator (VD SĐT phải `^0\d{9}$`) |
| 6 | `app/services/...` | Nghiệp vụ |
| 7 | `app/services/realtime_service.py` | Gửi sự kiện ở **thread nền** |
| Lỗi | `app/core/exceptions.py` → `app/api/errors.py` | `BadRequestError→400`, `UnauthorizedError→401`, `ForbiddenError→403`, `NotFoundError→404`. Một số lỗi có thêm `code` (VD `OUT_OF_STOCK`, `ACCOUNT_EXISTS`) để frontend xử lý riêng |

Khuôn JSON trả về: `app/schemas/common.py` › `ResponseBase` = `{ "success": true, "message": "...", "data": ... }`.

---

## 6. Cơ sở dữ liệu

File gốc: `database/createTable.sql`. Mỗi bảng có một class ORM trong `common/thesweets_common/models/`.

### 6.1. Sơ đồ quan hệ

```text
users (phone PK, email, password[bcrypt], role, status, lock_reason)
  │ 1─1
customers (customer_id PK, phone FK, first_name, last_name)
  │ 1─n                          │ 1─n
cart (customer, product, size,   orders (order_id, order_code UNIQUE, customer_id, recipient_*, pickup_time,
      quantity)                          promotion_id, total_cost, discount_amount, final_cost,
                                         payment_method, payment_status, status)
                                    │ 1─n                 │ 1─n                 │ 1─n
                             order_detail           order_status_logs      order_promotions
                             PK(order_id,           (old_status,            (promotion_id,
                                product_id,          new_status,             discount_amount)
                                size_id)             changed_by, note)
                             price, original_price

category 1─n product 1─n product_sizes n─1 size        (product_sizes: price, stock_quantity — GIÁ & TỒN KHO theo size)
product 1─n product_promotions (giảm % trực tiếp trên bánh, có thể theo 1 size)

promotions 1─n invoice_promotions (các BẬC giảm: min_order_value, %, giảm tối đa)
single_use_vouchers (code 8 ký tự, status Unused/Used/Disabled, used_order_id → orders)
customer_saved_vouchers (customer_id, voucher_id)  — ví voucher

suppliers 1─n import_receipts 1─n import_receipt_details (product, size, quantity, import_price)
notifications (phone → users, title, message, type, is_read)
```

### 6.2. Ý nghĩa các bảng chính

| Bảng | Ý nghĩa & điểm cần biết |
| :--- | :--- |
| `users` | Tài khoản. **Khóa chính là số điện thoại**. `role`: customer/admin/staff. `status`: active/locked |
| `customers` | Hồ sơ khách (họ, tên), 1-1 với `users`. Giỏ hàng và đơn hàng gắn với `customer_id` |
| `product` | Thông tin bánh. `status`: Available / Out of Stock / Discontinued (ngừng bán = xóa mềm) / Hidden |
| `product_sizes` | **Giá và tồn kho nằm ở đây, theo từng size**. `UNIQUE(product_id, size_id)` |
| `orders` | Đơn hàng. `total_cost` (tiền hàng) − `discount_amount` (voucher) = `final_cost` (phải trả) |
| `order_detail` | Từng món trong đơn. **Lưu `price` tại thời điểm mua** (đã trừ khuyến mãi sản phẩm) và `original_price` (giá niêm yết) — sau này đổi giá không làm sai đơn cũ |
| `order_status_logs` | Lịch sử đổi trạng thái: ai đổi, từ gì sang gì, ghi chú. Dùng để vẽ timeline và để báo cáo "nhân viên lập hóa đơn" |
| `promotions` + `invoice_promotions` | **Voucher chương trình** (VD `TET2026`): nhiều bậc theo giá trị đơn, giới hạn lượt/khách và tổng lượt |
| `single_use_vouchers` | **Mã dùng 1 lần** 8 ký tự sinh ngẫu nhiên, dùng xong thành `Used`; đơn bị hủy thì trả về `Unused` |
| `product_promotions` | **Khuyến mãi theo sản phẩm** (VD bánh sắp hết hạn giảm 15%). Khách chỉ thấy mức giảm, lý do ghi ở `note` cho admin |
| `import_receipts` + details | Phiếu nhập hàng. Status `Completed` mới cộng vào tồn kho |
| `notifications` | Thông báo cho từng tài khoản (theo SĐT) |

### 6.3. Các trạng thái cần thuộc

```text
Đơn hàng (orders.status) — "máy trạng thái" trong web/backend/app/services/admin/order_service.py › ALLOWED_TRANSITIONS
   Pending ──▶ Processing ──▶ Ready ──▶ Completed
      │            │            │
      └────────────┴────────────┴──▶ Cancelled          (Completed và Cancelled là trạng thái cuối)

Thanh toán (orders.payment_status): Unpaid → Paid (→ Refunded)
Phiếu nhập: Pending → Completed | Cancelled
Mã dùng 1 lần: Unused → Used (hủy đơn: Used → Unused) ; Unused ↔ Disabled
```

### 6.4. Ràng buộc đáng chú ý

- `order_detail → product/size` là **`ON DELETE RESTRICT`**: không cho xóa cứng sản phẩm đã từng bán (giữ lịch sử). Vì vậy "xóa" sản phẩm là **xóa mềm** (đổi sang `Discontinued`). Xem `database/migrations/001_order_detail_fk_restrict.sql`.
- `CHECK (stock_quantity >= 0)`, `CHECK (price >= 0)`, `CHECK (discount_percentage <= 90)` ở mức CSDL.
- Thư mục `database/migrations/` chứa các thay đổi cấu trúc sau này (thêm role staff, cột `lock_reason`, bảng khuyến mãi…), dùng cho CSDL đã tạo từ bản cũ.

---

## 7. Xác thực & phân quyền

### 7.1. Đăng nhập tạo ra gì

```text
Mật khẩu lưu dạng băm bcrypt          web/backend/app/core/security.py › get_password_hash / verify_password
Đăng nhập đúng → cấp JWT               security.py › create_access_token({"sub": <SĐT>, "role": <role>})
   - ký bằng SECRET_KEY, thuật toán HS256, hết hạn sau ACCESS_TOKEN_EXPIRE_MINUTES (1440 phút = 1 ngày)
Client lưu token                       Web: Zustand + localStorage ("auth-storage" cho khách, "admin-auth-storage" cho quản trị)
                                       App: flutter_secure_storage (key "access_token")
Mỗi request gửi kèm                    Header  Authorization: Bearer <token>
```

> `verify_password` tự đổi tiền tố `$2y$` (bcrypt của PHP, dùng trong dữ liệu mẫu) sang `$2b$` để thư viện Python đọc được.

### 7.2. Server kiểm tra quyền thế nào — `web/backend/app/api/deps.py`

FastAPI **Dependency Injection**: router khai báo `user = Depends(get_current_admin)`, FastAPI tự chạy hàm đó trước khi vào router.

```text
get_current_user      : không có token → 401 | giải mã sai/hết hạn → 401 | không thấy user → 401
                        | user.status == "locked" → 403 "Tài khoản này đã bị khóa"
   ├─ get_current_customer : role ∈ {customer, admin, staff}     → giỏ hàng, đặt đơn
   ├─ get_current_staff    : role ∈ {admin, staff}               → mọi API /admin/orders/*
   └─ get_current_admin    : role == admin                        → sản phẩm, nhập kho, voucher, tài khoản, báo cáo
get_optional_current_user : có token hợp lệ thì trả user, không có thì trả None (không báo lỗi) → danh sách voucher, đặt hàng guest
```

**Điểm hay để nói:** vì `get_current_user` đọc lại user từ CSDL **ở mỗi request**, nên admin vừa khóa tài khoản thì request kế tiếp của người đó bị chặn ngay, dù token chưa hết hạn.

### 7.3. Phía giao diện

- Hai phiên đăng nhập **tách riêng**: `src/store/authStore.js` (khách) và `src/store/adminAuthStore.js` (quản trị) → đăng nhập admin không ghi đè phiên khách trong cùng trình duyệt.
- `src/admin/components/AdminRoute.jsx`: chưa đăng nhập quản trị → về `/admin/login`; nhân viên mở trang chỉ dành cho admin → bị đẩy về `/admin/orders`.
- Menu theo quyền: `src/admin/access.js` › `NAV_ITEMS` (mỗi mục có `roles`).
- **Lưu ý khi trình bày:** chặn ở giao diện chỉ là để đẹp; **bảo mật thật nằm ở backend** (`deps.py`). Gọi thẳng API không đủ quyền vẫn bị 403.

---

## 8. Chi tiết từng luồng chức năng

Mỗi luồng ghi theo thứ tự **giao diện → API → router → service → bảng → realtime**. Đường dẫn backend web tính từ `web/backend/app/`.

### 8.1. Đăng ký, đăng nhập (và "tài khoản ẩn")

**Đăng nhập khách (web)**

```text
client/pages/Login.jsx › handleLogin
  └▶ clientAuthApi.login  →  POST /api/client/auth/login
      └▶ api/client/auth.py › login
          └▶ services/auth_service.py › AuthService.login_customer
               - tìm user theo SĐT; là "tài khoản ẩn" → báo hướng dẫn đăng ký
               - verify_password sai → 400; bị khóa → 403 kèm lý do
               - _issue_token → JWT
  ◀ trả access_token → setUser(...) → gọi /auth/me lấy hồ sơ
  └▶ cartStore.syncAfterLogin(): đẩy giỏ tạm (localStorage) lên server rồi tải lại giỏ
```

**Đăng nhập quản trị**: `admin/pages/AdminLogin.jsx` → `POST /api/admin/auth/login` → `AuthService.login_backoffice` (cho nhập SĐT **hoặc** email; chỉ role admin/staff; khóa → 403). Xong chuyển tới `homePathFor(role)`: admin → `/admin`, staff → `/admin/orders`.

**Đăng ký**: `client/pages/Register.jsx` → `POST /api/client/auth/register` → `AuthService.register_customer`:
- `validate_register_fields`: SĐT đúng 10 số bắt đầu bằng 0, mật khẩu ≥ 6 ký tự, đủ họ tên.
- Tạo `User` + `Customer` (`db.flush()` để có dữ liệu trước khi thêm Customer, rồi `commit`).

**"Tài khoản ẩn" là gì?** (`app/core/guest_account.py`, `app/services/customer_account_service.py`)
Khi khách **đặt không đăng nhập** hoặc **nhân viên tạo đơn cho SĐT mới**, hệ thống vẫn cần một `customer_id` để gắn đơn. Nó tạo `User` với email giả `<SĐT>@guest.thesweets` và mật khẩu ngẫu nhiên không ai biết. Sau này khách **đăng ký bằng đúng SĐT đó** → `register_customer` **chuyển tài khoản ẩn thành tài khoản thật**, giữ nguyên các đơn cũ (thông báo "N đơn hàng bạn đã đặt... đã có trong tài khoản"). SĐT `0000000000` là hồ sơ chung cho khách lẻ tại quầy, không ai đăng ký được.

### 8.2. Xem bánh & cách tính giá khuyến mãi

```text
client/pages/Home.jsx, Products.jsx, ProductDetail.jsx
  └▶ clientProductsApi.getAll / getById / getDeals / getBestSellers
      └▶ api/client/products.py › list_products / get_product / list_deals / list_best_sellers
          ├▶ services/client/product_service.py › ClientProductService.get_products (chỉ lấy status = Available,
          │     lọc danh mục, tìm theo tên bằng ILIKE, joinedload size + category để tránh N+1 query)
          └▶ common/thesweets_common/pricing.py › PriceBook  ← tính giá sau khuyến mãi
```

**`PriceBook` (file `common/thesweets_common/pricing.py`) — nên hiểu kỹ vì web, app, giỏ hàng, đặt hàng đều dùng:**

1. `active_product_promotions`: **một câu truy vấn** lấy mọi khuyến mãi sản phẩm đang hiệu lực (`status = Active`, `start_date <= now < end_date`), gom theo `product_id`.
2. `best_promotion`: với mỗi (bánh, size), lấy khuyến mãi áp dụng được (cho size đó hoặc cho mọi size), chọn **% cao nhất**.
3. `discounted_price`: giá × (100 − %) / 100, làm tròn tới đồng.
4. Trả `PriceQuote(price, original_price, discount_percentage, promo_end_date)`.

Bán chạy (`get_best_sellers`): subquery `SUM(order_detail.quantity)` theo sản phẩm, `OUTER JOIN` với `product`, sắp giảm dần.

### 8.3. Giỏ hàng — hai chế độ

`web/frontend/src/store/cartStore.js` quyết định theo `isLoggedIn()`:

| | Khách vãng lai | Đã đăng nhập |
| :--- | :--- | :--- |
| Lưu ở đâu | `localStorage` (key `cart-storage`) | Bảng `cart` trên server |
| Thêm món | `addItem` chỉ sửa state, tự kiểm tra tồn kho | `clientCartApi.addToCart` → `POST /api/client/cart/items` |
| Đồng bộ | `revalidateGuestCart`: so với danh sách bánh đang bán, bỏ món ngừng bán, cập nhật giá/tồn | Server luôn là nguồn đúng; `fetchCart` tải lại |
| Đăng nhập xong | `syncAfterLogin` đẩy từng món lên server | — |

**Phía server (đã đăng nhập):** `api/client/cart.py` › `add_to_cart` → `services/client/cart_service.py` › `ClientCartService.add_item`:
- Kiểm tra (bánh, size) tồn tại, bánh còn `Available`.
- Nếu món đã có trong giỏ → cộng dồn số lượng; tổng mới > tồn kho → `OutOfStockError`.
- Sau đó router gọi `RealtimeService.to_user(phone, "cart_updated")` → các thiết bị khác cùng tài khoản (app, tab khác) tự tải lại giỏ.

`get_cart_summary` tính lại giá bằng `PriceBook` mỗi lần xem → giá trong giỏ luôn khớp giá lúc đặt.

### 8.4. Áp mã giảm giá — có 2 loại mã, 1 ô nhập

Khách gõ mã ở trang thanh toán (`client/pages/Pay.jsx` › `handleApplyCustomCode` → `POST /api/client/promotions/apply`). Hàm trung tâm: `services/client/promotion_service.py` › **`ClientPromotionService.resolve_voucher`**:

```text
resolve_voucher(code, total_amount, customer_id, lock)
  1) check_single_use: mã có dạng đúng 8 ký tự [A-Z0-9]? tìm trong single_use_vouchers
       - Used / Disabled / hết hạn / chưa đạt min_order_value → 400
       - giảm: percent (có trần max_discount_value) hoặc fixed (số tiền), không vượt tổng đơn
  2) Không phải mã dùng 1 lần → calculate_discount (bảng promotions):
       - status Active, trong khoảng start_date..end_date
       - tổng lượt toàn hệ thống < total_usage_limit   (đếm đơn có promotion_id, bỏ đơn Cancelled)
       - lượt của khách này < usage_limit_per_user
       - chọn BẬC có min_order_value cao nhất mà đơn đạt được → giảm % (có trần)
  → trả AppliedVoucher(kind = "single_use" | "promotion", discount_amount, ...)
```

**Ví voucher** (chỉ khách đăng nhập): nhập mã dùng 1 lần → `SavedVoucherService.save` lưu vào `customer_saved_vouchers`. Danh sách ví chỉ hiện mã còn dùng được (`Unused`, chưa hết hạn); đơn dùng mã bị hủy → mã hiện lại.

> Điểm quan trọng: endpoint `/apply` chỉ để **xem trước**. Lúc đặt hàng thật, server **tính lại từ đầu** và **khóa dòng mã** (`lock=True`) — không tin số tiền giảm do client gửi.

### 8.5. ĐẶT HÀNG (khách đã đăng nhập) — luồng quan trọng nhất

```text
client/pages/Pay.jsx › handlePay
  - kiểm tra ở client: họ tên/SĐT người nhận, giờ lấy bánh, ghi chú (≤200 ký tự, ≤50 chữ...)
  └▶ clientOrdersApi.createOrder(orderData)        → POST /api/client/orders
      └▶ api/client/orders.py › create_order       [Depends(get_current_customer)]
          body kiểm tra bằng schemas/client/order.py › CheckoutRequest
          └▶ services/client/order_service.py › ClientOrderService.create_order
```

**Bên trong `ClientOrderService.create_order` (đọc theo thứ tự):**

| # | Việc | Code |
| :- | :--- | :--- |
| 1 | Kiểm tra giờ lấy bánh: không ở quá khứ (cho lệch 5 phút), tối đa 30 ngày tới, trong giờ mở cửa 07:30–21:30 (giờ VN) | `_validate_pickup_time` |
| 2 | Sinh mã đơn `DH` + 6 ký tự hex, kiểm tra chưa trùng | `common/.../order_code.py › generate_order_code` |
| 3 | Lấy món: từ `data.items` nếu có, không thì từ bảng `cart` của khách. Gộp các dòng trùng (bánh, size) | `merged` |
| 4 | Với từng món, **theo thứ tự sắp xếp**: `SELECT ... FOR UPDATE` dòng `product_sizes` (khóa tồn kho), kiểm tra bánh còn bán, đủ tồn kho (thiếu → `OutOfStockError`) | vòng `for ... sorted(merged.items())` |
| 5 | Tính giá từng món bằng `PriceBook`, cộng `total_cost` | `price_book.quote_size(ps)` |
| 6 | Có mã → `resolve_voucher(..., lock=True)` tính `discount_amount` | |
| 7 | `final_cost = max(0, total_cost − discount_amount)`. Chọn `Banking` (chuyển khoản mô phỏng) → `payment_status = Paid`, còn lại `Unpaid` | |
| 8 | `INSERT orders` → `db.flush()` để có `order_id` | |
| 9 | Trừ tồn kho + `INSERT order_detail` (lưu `price` và `original_price`) | |
| 10 | `ClientPromotionService.redeem`: mã chương trình → `INSERT order_promotions`; mã dùng 1 lần → đổi sang `Used`, ghi `used_order_id` | |
| 11 | `INSERT order_status_logs` (None → Pending, "Hệ thống") | |
| 12 | Xóa các món đã đặt khỏi `cart` | |
| 13 | **`db.commit()`** — tất cả bước 8–12 nằm trong **một transaction**: lỗi ở bất kỳ bước nào thì không có gì được ghi | |
| 14 | Realtime sau commit: `to_staff("new_order")` (chuông + popup ở trang admin), `to_user("cart_updated")`, `to_user("order_updated")`, `stock_changed(...)` → `stock_updated` cho mọi người | `RealtimeService` |

Frontend nhận đơn → hiện modal "Đặt hàng thành công", cho tải hóa đơn PDF (`GET /api/client/orders/{id}/invoice` → `services/export/pdf_service.py › PdfExportService.order_invoice`).

Nếu bánh vừa bị người khác mua hết: server trả 400 kèm `code: "OUT_OF_STOCK"` → `Pay.jsx` hiện cảnh báo "Sản phẩm đã hết" và tải lại giỏ.

### 8.6. Đặt hàng KHÔNG đăng nhập (guest checkout)

```text
Pay.jsx (isGuest)  → clientOrdersApi.createGuestOrder → POST /api/client/orders/guest
  └▶ api/client/orders.py › create_guest_order   [get_optional_current_user — đang đăng nhập thì từ chối]
      body: GuestCheckoutRequest (thêm customer_name, customer_phone, items bắt buộc)
      └▶ ClientOrderService.create_guest_order
           - SĐT đã có TÀI KHOẢN THẬT → AccountExistsError (code ACCOUNT_EXISTS): bắt đăng nhập,
             tránh người lạ đặt đơn dưới tên tài khoản người khác
           - get_or_create_customer → tạo "tài khoản ẩn" nếu SĐT mới
           - chống spam: SĐT đã có ≥ 3 đơn Pending → từ chối
           - gọi lại create_order (dùng chung toàn bộ logic ở 8.5)
      ◀ trả thêm invoice_token
```

**`invoice_token`** (`app/core/security.py › create_guest_invoice_token`): khách không có token đăng nhập nhưng vẫn cần tải hóa đơn. Server cấp một JWT **riêng**, ký bằng khóa suy ra từ `SECRET_KEY + ":guest-invoice"`, chỉ chứa `order_id`, hết hạn sau 7 ngày. Token này **không** dùng để đăng nhập được, và chỉ mở được hóa đơn của **đúng đơn đó** (`GET /api/client/orders/guest/{id}/invoice?token=...`).

Nếu frontend nhận `ACCOUNT_EXISTS` → hỏi "Đăng nhập?" → chuyển `/login` kèm `state.from = '/pay'`, đăng nhập xong quay lại trang thanh toán, giỏ tạm được đẩy lên tài khoản.

### 8.7. Khách xem & hủy đơn

- Xem: `client/pages/Receipt.jsx` → `GET /api/client/orders` → `ClientOrderService.get_my_orders` (chỉ đơn của `customer_id` mình). Trang tự tải lại khi nhận `order_status_updated` / `order_updated` (`useRealtimeVersion`).
- Hủy: `Receipt.jsx › handleCancelOrder` → `PUT /api/client/orders/{id}/cancel` → `ClientOrderService.cancel_order`:
  - Khóa dòng đơn (`with_for_update`), **chỉ hủy được khi `Pending`**.
  - Hoàn tồn kho từng món, `release_single_use_voucher` trả mã dùng 1 lần, ghi log "Khách hàng".
  - Realtime: `to_staff("order_updated")`, `stock_changed`.

### 8.8. Nhân viên/Admin xử lý đơn

Giao diện: `admin/pages/OrderList.jsx`. API: `src/api/admin/index.js › adminOrdersApi`. Router: `api/admin/orders.py` (tất cả dùng `get_current_staff`). Service: `services/admin/order_service.py › AdminOrderService`.

**Đổi trạng thái** — `PATCH /api/admin/orders/{id}/status` → `update_status`:

```text
1. SELECT đơn ... FOR UPDATE   (2 nhân viên bấm cùng lúc không đè nhau)
2. new_status có nằm trong ALLOWED_TRANSITIONS[old_status]? không → 400
3. Hủy: bắt buộc nhập lý do; hoàn tồn kho (khóa từng dòng product_sizes); trả mã dùng 1 lần
4. Hoàn tất (Completed) mà chưa Paid:
      - thanh toán không phải COD → 400 "chưa xác nhận thanh toán"
      - COD → tự chuyển Paid, ghi chú "Đã thu tiền mặt"
5. Ghi order_status_logs (changed_by = SĐT nhân viên)
6. Tạo notifications cho khách: "Đơn hàng #DH...: Bánh đã sẵn sàng, mời bạn tới quầy nhận."
7. commit → to_user(khách, "order_status_updated"), to_staff("order_updated"), (hủy) stock_changed
```

Router trả thêm `next_statuses` (các trạng thái được phép chuyển tiếp) để giao diện chỉ hiện đúng nút.

**Xác nhận thanh toán** — `PATCH /{id}/payment` → `confirm_payment`: đơn chưa hủy và đang `Unpaid` → `Paid`, ghi log (trạng thái đơn giữ nguyên).

**Xuất hóa đơn PDF** — `GET /{id}/invoice` → `PdfExportService.order_invoice` (reportlab, font Be Vietnam Pro để hiển thị tiếng Việt, có số tiền bằng chữ — `services/export/text.py › money_in_words`). Router trả file qua `api/files.py › file_response` (header `Content-Disposition: attachment`), frontend lưu bằng `src/utils/download.js`.

### 8.9. Tạo đơn tại quầy / qua điện thoại (POS)

Giao diện: `admin/components/CreateOrderModal.jsx`. Các API phụ:

| API | Hàm | Mục đích |
| :--- | :--- | :--- |
| `GET /admin/orders/catalog` | `pos_catalog` | Danh sách bánh đang bán + giá sau khuyến mãi (staff không vào được `/admin/products` nên có API riêng) |
| `GET /admin/orders/customer-lookup?phone=` | `AdminOrderService.lookup_customer` | Gõ SĐT → biết khách cũ/mới, có tài khoản chưa, bị khóa không, đã hủy bao nhiêu đơn, đang có đơn dở không |
| `POST /admin/orders/voucher-check` | `check_voucher` | Tính thử mã (giới hạn lượt tính theo SĐT **khách**, không theo nhân viên) |
| `POST /admin/orders` | `AdminOrderService.create_order` | Tạo đơn |

`create_order` giống 8.5 (khóa tồn kho, PriceBook, voucher, một transaction) nhưng có 3 loại đơn (`order_type`):

| Loại | Trạng thái khởi tạo | Ghi chú |
| :--- | :--- | :--- |
| `phone` — khách gọi điện | **Processing** (bỏ qua Pending vì đã chốt trong cuộc gọi) | Khách có tài khoản thật nhận thông báo xác nhận; các máy nhân viên khác nhận `new_order` (máy người tạo tự bỏ qua theo `created_by`) |
| `immediate` — mua mang về ngay | **Completed**, **Paid** | Giờ lấy bánh = lúc tạo |
| `preorder` — đặt trước tại quầy | Pending | |

Thêm một kiểm tra hay: client gửi kèm **giá đang hiển thị**; nếu khác giá hiện hành trong CSDL (vừa đổi giá / khuyến mãi vừa hết) → báo "Giá vừa thay đổi", tránh nhân viên báo sai giá cho khách.

### 8.10. Quản lý sản phẩm (chỉ admin)

`admin/pages/ProductList.jsx`, `ProductForm.jsx` → `api/admin/products.py` → `services/admin/product_service.py › AdminProductService`.

- **Thêm**: `create` → INSERT `product`, `flush()` lấy `product_id`, INSERT các `product_sizes` (giá + tồn kho từng size). Router phát `products_changed` → trang khách và app tự tải lại.
- **Sửa**: `update` → cập nhật các trường được gửi (`model_dump(exclude_unset=True)`); nếu gửi `sizes` thì xóa hết size cũ và tạo lại.
- **Xóa** = **xóa mềm**: `delete` đổi `status = 'Discontinued'` và xóa bánh đó khỏi mọi giỏ hàng. Lý do: `order_detail` tham chiếu sản phẩm với `RESTRICT`, phải giữ lịch sử đơn.
- **Upload ảnh**: `POST /admin/products/upload-image` → `services/admin/upload_service.py › save_product_image`: chỉ nhận jpg/png/webp/gif/svg, ≤ 10MB, đổi tên ngẫu nhiên `cake_<uuid>.ext`, lưu vào `web/backend/uploads/`, phục vụ qua `/uploads/...` (`main.py` mount `StaticFiles`).
- **Đổi giá hàng loạt bằng Excel** (3 bước, an toàn):
  1. `GET /prices/excel/template` → file mẫu điền sẵn mọi (bánh, size) + giá hiện tại (`ExcelExportService.input_template`).
  2. `POST /prices/excel/preview` → `preview_price_excel` đọc file (`services/excel_import.py › read_template`), so với giá hiện tại, báo lỗi theo từng dòng. **Không ghi CSDL.**
  3. `PATCH /prices` → `apply_prices`: khóa các dòng, nếu giá trong CSDL khác `old_price` lúc xem trước (người khác vừa sửa) → hủy toàn bộ. Tất cả hoặc không gì cả.

### 8.11. Nhập kho (phiếu nhập)

`admin/pages/ImportReceiptList.jsx` → `api/admin/import_receipts.py` → `services/admin/import_receipt_service.py › AdminImportReceiptService`.

- `create`: kiểm tra nhà cung cấp còn hợp tác, mỗi (bánh, size) chỉ một dòng; sinh mã `PN001`, `PN002`… (`_next_code` = số lớn nhất + 1); `total_amount = Σ số lượng × giá nhập`.
  - Lưu với status **`Completed`** → `_add_stock` cộng tồn kho ngay (khóa dòng `product_sizes`).
  - Lưu **`Pending`** (phiếu tạm) → chưa cộng kho; sau đó `update_status` → `Completed` (cộng kho) hoặc `Cancelled`.
- Nhập kho xong phát `stock_updated` cho mọi người.
- Nhập từ Excel: tải mẫu → `preview_excel` (chỉ kiểm tra, trả các dòng hợp lệ) → frontend đổ vào form → người dùng chọn nhà cung cấp và lưu bằng API tạo phiếu bình thường.
- Xuất phiếu nhập PDF: `PdfExportService.import_receipt`.

### 8.12. Voucher & khuyến mãi (chỉ admin) — trang `/admin/vouchers` có 3 tab

| Tab | Giao diện | API | Service | Ghi chú |
| :--- | :--- | :--- | :--- | :--- |
| Voucher chương trình | `PromotionList.jsx` | `/api/admin/promotions` | `services/admin/promotion_service.py` | Nhiều bậc giảm; mã không trùng mã dùng 1 lần; **không có xóa** (đã gắn hóa đơn) — chỉ Tạm dừng |
| Mã dùng 1 lần | `SingleUseVoucherList.jsx` | `/api/admin/single-use-vouchers` | `services/admin/voucher_service.py › AdminSingleUseVoucherService` | Sinh 1–500 mã/đợt |
| Khuyến mãi sản phẩm | `ProductPromotionList.jsx` | `/api/admin/product-promotions` | `voucher_service.py › AdminProductPromotionService` | Giảm ≤ 90%, theo 1 size hoặc mọi size, có ngày bắt đầu/kết thúc |

**Sinh mã dùng 1 lần** (`generate`): bảng chữ `ABCDEFGHJKMNPQRSTUVWXYZ23456789` — **bỏ 0/O, 1/I/L** để khách không gõ nhầm; 8 ký tự → 31⁸ ≈ 850 tỷ tổ hợp; sinh bằng `secrets` (ngẫu nhiên an toàn mật mã), kiểm tra không trùng mã cũ và mã chương trình; nếu vẫn đụng `UNIQUE` (2 admin sinh cùng lúc) thì rollback và thử lại tối đa 3 lần.

Trạng thái khuyến mãi sản phẩm hiển thị (`promo_state`): Paused / Ended / Upcoming / Running — tính từ ngày giờ, không cần job chạy nền.

### 8.13. Quản lý tài khoản & khóa tài khoản (chỉ admin)

`admin/pages/UserList.jsx` → `api/admin/users.py` → `services/admin/user_service.py › AdminUserService`.

- `create_user`: kiểm tra trùng SĐT/email, băm mật khẩu, tạo `User` + `Customer`. Bắt `IntegrityError` phòng 2 request trùng gửi cùng lúc.
- `update_user`: đổi email/vai trò/trạng thái/họ tên. **Chặn admin tự hạ quyền hoặc tự khóa chính mình.**
- `toggle_status` (khóa/mở): lưu `lock_reason`. Vừa khóa → `_kick_if_locked` → `RealtimeService.kick_user(phone, "account_locked", {reason})`:

```text
realtime gửi "account_locked" tới mọi kết nối của SĐT đó, rồi ĐÓNG kết nối (mã 4403)
  ├ Web khách: ClientLayout.jsx  → logout, về /login, popup "Tài khoản đã bị khóa. Lý do: ..."
  ├ Web admin: AdminLayout.jsx   → logout, về /admin/login
  └ App:       realtime_provider.dart → authProvider.forceLogout(reason)
Request sau đó (nếu còn token): deps.get_current_user thấy status=locked → 403
```

### 8.14. Dashboard & báo cáo doanh thu (chỉ admin)

**Dashboard** (`admin/pages/Dashboard.jsx` → `GET /api/admin/dashboard/overview` → `services/admin/stats_service.py › get_dashboard_overview`): tổng doanh thu (đơn `Completed`), số đơn, sản phẩm, khách; số đơn/doanh thu theo khung giờ; tồn kho/đã bán/đã nhập. Tự tải lại khi có `new_order`, `order_updated`, `stock_updated`, `products_changed`.

**Báo cáo doanh thu** (`admin/pages/Statistical.jsx` → `GET /api/admin/statistical/report` → `services/admin/report_service.py › AdminReportService._build`):

| Phần | Cách tính |
| :--- | :--- |
| Hóa đơn | Đơn **`Completed`**, lọc theo `order_date` |
| Doanh thu (thu) | `Σ final_cost` của hóa đơn |
| Chi phí (chi) | `Σ total_amount` của phiếu nhập `Completed` |
| Lợi nhuận | Thu − Chi |
| Bảng thu–chi theo thời gian | Gom theo ngày / tháng / quý / năm (`_period_key`), kể cả kỳ không phát sinh |
| Theo nhân viên | Nhân viên = người **đầu tiên** chuyển đơn sang `Completed` trong `order_status_logs` (`_staff_of_orders`) |
| Theo khách hàng, sản phẩm | Bảng pivot: mỗi dòng một khách/sản phẩm, mỗi cột một kỳ (`_pivot`) |

**Xuất Excel**: `GET /report/export` → `export_excel` dùng **chính `_build`** (cùng số liệu với màn hình) → `services/export/excel_service.py › ExcelExportService.revenue_report` (6 sheet: Tổng hợp, Theo thời gian (có biểu đồ cột), Theo nhân viên, Theo khách hàng, Theo sản phẩm, Hóa đơn).

---

## 9. Realtime (WebSocket) hoạt động ra sao

### 9.1. Ba bước

```text
(1) Client mở kết nối
    Web:  ClientLayout.jsx / AdminLayout.jsx → useRealtimeConnection(token)
          → src/realtime/realtimeClient.js → new WebSocket("ws://localhost:8001/ws?token=<JWT>")
    App:  lib/core/realtime/realtime_provider.dart → WebSocketService().connect(token)
    Server: realtime/app/api/websocket.py › realtime_socket
          → IdentityService.resolve(token): giải JWT, đọc bảng users → (SĐT, có phải staff?)
          → manager.connect(...) lưu kết nối kèm danh tính; gửi {"event": "connected", ...}
          (không token vẫn kết nối được, chỉ nhận sự kiện công khai)

(2) Backend phát sự kiện (sau db.commit)
    RealtimeService.to_user / to_staff / broadcast / kick_user          (app/services/realtime_service.py)
       → tạo THREAD NỀN → POST http://realtime:8001/internal/events
         header X-Internal-Key: <INTERNAL_API_KEY>
         body {target: "user"|"staff"|"all", phone, event, data, disconnect}
    realtime/app/api/internal.py: so khóa bằng hmac.compare_digest (sai → 403)
       → connection_manager.py › manager.publish → chọn kết nối theo target → send_json

(3) Client nhận
    Web:  realtimeClient.onmessage → emit(event) → các component đã đăng ký useRealtimeEvent("tên", handler)
    App:  realtime_provider.dart › _dispatch: switch (data['event']) → gọi provider tương ứng
```

- Client gửi `ping` mỗi 25 giây để giữ kết nối; mất kết nối thì tự kết nối lại sau 5 giây.
- Gửi ở thread nền ("bắn rồi quên"): realtime server có chết thì **đặt hàng vẫn thành công**, chỉ là không có thông báo tức thời.

### 9.2. Danh sách sự kiện

| Sự kiện | Gửi tới | Phát khi | Ai nhận & làm gì |
| :--- | :--- | :--- | :--- |
| `connected` | người vừa kết nối | mở WebSocket | xác nhận đã xác thực |
| `new_order` | staff | khách đặt đơn (web/app), nhân viên nhận đơn qua điện thoại | `AdminLayout.jsx`: chuông + popup; `OrderList.jsx`, `Dashboard.jsx`: tải lại |
| `order_updated` | staff (+ khách) | đổi trạng thái, xác nhận thanh toán, hủy, đặt đơn | tải lại danh sách đơn (admin, `Receipt.jsx`, app) |
| `order_status_updated` | khách của đơn | admin/nhân viên đổi trạng thái | Web: popup trong `ClientLayout.jsx`; App: thông báo |
| `new_notification` | khách | đặt đơn trên app | App: hiện thông báo |
| `cart_updated` | chính chủ giỏ | thêm/sửa/xóa giỏ, đặt đơn | tải lại giỏ ở thiết bị khác |
| `stock_updated` | tất cả | đặt / hủy đơn, nhập kho | cập nhật tồn kho đang hiển thị, giỏ hàng (`applyStock`) |
| `products_changed` | tất cả | admin thêm/sửa/ngừng bán, đổi giá | tải lại danh sách bánh |
| `profile_updated` | chính chủ | sửa hồ sơ | tải lại hồ sơ |
| `account_locked` | người bị khóa (+ đóng kết nối 4403) | admin khóa | đăng xuất ngay |

Tìm nhanh ai phát/ai nhận: `grep -rn "stock_updated" web mobile realtime`.

---

## 10. App di động khác web ở đâu

| | Web | App |
| :--- | :--- | :--- |
| Backend | `web/backend` (`/api/client`) | `mobile/backend` (`/api/v1`) — server riêng, **cùng CSDL** |
| Gọi API | `src/api/*/index.js` + `axiosClient.js` | `lib/features/*/providers/*_provider.dart` dùng `ApiClient().dio` (`lib/core/network/api_client.dart` tự thêm `/api/v1` và token) |
| Trạng thái | Zustand store | Riverpod provider |
| Đặt hàng | `ClientOrderService.create_order` | `mobile/backend/app/services/order_service.py › OrderService._create_order` (cùng quy tắc: khóa tồn kho, PriceBook, voucher, giờ lấy bánh) + tạo thông báo "Đặt hàng thành công" và phát `new_notification` |
| Đăng ký | Trả profile, phải đăng nhập lại | Trả luôn token (đăng ký xong là đăng nhập) |
| Đăng nhập | SĐT | SĐT **hoặc** email (`AuthService.authenticate`) |
| Quay lại app từ nền | — | `AppLifecycleListener.onResume` → kết nối lại WebSocket và tải lại dữ liệu (`_refreshAll`) |
| Qua Internet | — | ngrok → `mobile_gateway` (Nginx :8080): `/ws` → realtime, còn lại → mobile_backend |

Phần dùng chung để hai backend không lệch nhau: models, `pricing.py` (giá khuyến mãi, trả mã dùng 1 lần), `order_code.py` (mã đơn) trong `common/thesweets_common/`.

---

## 11. Các kỹ thuật đáng trình bày

Đây là những chỗ "có chiều sâu", nên chủ động nhắc khi báo cáo:

1. **Khóa dòng chống bán vượt tồn kho (race condition).** Hai khách cùng mua chiếc bánh cuối cùng: nếu chỉ "đọc tồn kho rồi trừ", cả hai cùng đọc thấy còn 1 và cùng đặt thành công. Code dùng `SELECT ... FOR UPDATE` (`.with_for_update()`) trong transaction: người thứ hai phải **chờ** người thứ nhất commit, rồi đọc thấy còn 0 → báo hết hàng. Áp dụng cả cho đơn hàng, mã dùng 1 lần, đổi trạng thái đơn, phiếu nhập.
2. **Chống deadlock**: khóa các dòng tồn kho **theo thứ tự sắp xếp cố định** (`sorted(merged.items())`). Hai đơn cùng chứa bánh A và B luôn khóa A trước B, nên không bao giờ chờ vòng tròn.
3. **Transaction "tất cả hoặc không gì"**: tạo đơn, chi tiết, trừ kho, ghi voucher, log, xóa giỏ chỉ có một `db.commit()` cuối. Lỗi giữa chừng → không ghi gì. `db.flush()` dùng để lấy `order_id` mà chưa commit.
4. **Server tự tính lại tiền**: không tin giá/tiền giảm client gửi; luôn tính lại từ CSDL bằng `PriceBook` và `resolve_voucher`.
5. **Lưu giá tại thời điểm mua** (`order_detail.price`, `original_price`): đổi giá hay xóa khuyến mãi sau này không làm sai hóa đơn cũ.
6. **Xóa mềm + `ON DELETE RESTRICT`**: giữ toàn vẹn lịch sử bán hàng.
7. **Máy trạng thái đơn hàng** (`ALLOWED_TRANSITIONS`): chặn chuyển trạng thái vô lý (VD Completed → Pending); hủy đơn tự hoàn kho và trả mã.
8. **Kiến trúc phân lớp + tách lỗi khỏi HTTP**: service ném `BadRequestError`, chỉ lớp API biết HTTP (`errors.py`). Service nhờ vậy dùng lại được ở nhiều router (VD `resolve_voucher` dùng cho web khách, POS, đặt hàng).
9. **Package dùng chung `common/`**: một nguồn định nghĩa bảng cho 3 server, tránh lệch cấu trúc.
10. **Realtime tách server riêng, giao tiếp bằng HTTP nội bộ có khóa** (`X-Internal-Key`, so bằng `hmac.compare_digest` để chống tấn công dò theo thời gian). Gửi ở thread nền nên lỗi realtime không làm hỏng nghiệp vụ.
11. **Savepoint** (`db.begin_nested()` trong `get_or_create_customer`): hai quầy cùng tạo khách cho một SĐT mới → bên chậm hơn bắt `IntegrityError` và lấy lại bản ghi vừa được tạo, không làm hỏng cả đơn.
12. **Token hóa đơn cho khách vãng lai**: JWT riêng, khóa ký riêng, phạm vi một đơn, hết hạn 7 ngày.
13. **Mã ngẫu nhiên an toàn** (`secrets`), bỏ ký tự dễ nhầm, `UNIQUE` ở CSDL làm chốt chặn cuối.
14. **Nhập liệu Excel 2 bước (xem trước → áp dụng)** + kiểm tra "giá đã bị người khác sửa" (optimistic check bằng `old_price`).
15. **Tránh N+1 query**: `joinedload` / `selectinload` nạp sẵn quan hệ khi trả danh sách (VD `AdminOrderService.get_all`).

---

## 12. Câu hỏi giảng viên hay hỏi & gợi ý trả lời

**H: Hệ thống theo kiến trúc gì?**
Client–Server nhiều tầng: tầng trình bày (React, Flutter), tầng ứng dụng (2 backend FastAPI + 1 realtime server), tầng dữ liệu (MariaDB). Bên trong mỗi backend chia lớp Router → Service → Model. Client không truy cập CSDL trực tiếp.

**H: Sao lại có 2 backend? Có trùng code không?**
Mỗi client có API riêng phù hợp nhu cầu (web có thêm trang quản trị, xuất file; app có route `/api/v1`). Hai backend dùng chung CSDL và chung package `common/` (models, tính giá, mã đơn) nên quy tắc nghiệp vụ cốt lõi giống nhau. Có trùng một phần ở service (VD đặt hàng) — đây là điểm có thể cải thiện (xem mục 13).

**H: Khi bấm "Đặt hàng" thì hàm nào chạy?**
`Pay.jsx › handlePay` → `clientOrdersApi.createOrder` → `POST /api/client/orders` → `api/client/orders.py › create_order` (kiểm tra token bằng `get_current_customer`, body bằng `CheckoutRequest`) → `ClientOrderService.create_order` (khóa tồn kho, tính giá, áp voucher, tạo đơn, trừ kho, ghi log, xóa giỏ, commit) → `RealtimeService` báo nhân viên. Chi tiết ở mục 8.5.

**H: Hai người cùng mua chiếc bánh cuối thì sao?**
`SELECT ... FOR UPDATE` khóa dòng tồn kho trong transaction; người sau phải chờ, đọc lại thấy hết hàng → nhận lỗi `OUT_OF_STOCK`. CSDL còn có `CHECK (stock_quantity >= 0)` làm chốt chặn cuối.

**H: Xác thực người dùng thế nào? Mật khẩu lưu ra sao?**
Mật khẩu băm bằng bcrypt (không lưu bản rõ, không giải ngược được). Đăng nhập đúng thì server cấp JWT ký bằng `SECRET_KEY` (HS256), chứa SĐT và vai trò, hạn 1 ngày. Client gửi token trong header `Authorization: Bearer`. Mỗi request, `deps.get_current_user` giải mã token và đọc lại user từ CSDL.

**H: Phân quyền admin/staff làm ở đâu?**
Backend: `app/api/deps.py` (`get_current_admin`, `get_current_staff`) gắn vào từng endpoint bằng `Depends`. Frontend: `AdminRoute.jsx` + `access.js` chỉ để ẩn menu/chuyển trang — bảo mật thật ở backend.

**H: Admin khóa tài khoản thì người đang dùng có bị văng ra không?**
Có. `AdminUserService.toggle_status` → `RealtimeService.kick_user` → realtime gửi `account_locked` rồi đóng WebSocket (mã 4403) → web/app tự đăng xuất. Dù client không nhận được sự kiện, request tiếp theo vẫn bị `get_current_user` chặn 403.

**H: Realtime hoạt động thế nào? Sao không dùng polling?**
Client giữ một kết nối WebSocket tới realtime server. Backend sau khi ghi CSDL gọi `POST /internal/events` (có khóa nội bộ), realtime chọn đúng người nhận (theo SĐT / nhóm staff / tất cả) và đẩy JSON. So với polling: tức thời, không tốn request lặp lại.

**H: Nếu realtime server sập thì sao?**
Nghiệp vụ không bị ảnh hưởng: sự kiện gửi ở thread nền, lỗi chỉ ghi log. Người dùng chỉ mất cập nhật tức thời, tải lại trang vẫn thấy dữ liệu đúng. Client tự kết nối lại sau 5 giây.

**H: Voucher tính thế nào? Chống dùng mã nhiều lần ra sao?**
Có 2 loại, cùng một ô nhập, hàm `resolve_voucher` thử mã dùng 1 lần trước rồi đến voucher chương trình. Voucher chương trình: đếm số đơn (không tính đơn hủy) để giới hạn lượt/khách và tổng lượt, chọn bậc giảm cao nhất mà đơn đạt. Mã dùng 1 lần: lúc đặt hàng khóa dòng mã (`FOR UPDATE`) rồi đổi sang `Used` trong cùng transaction → hai đơn không dùng chung được một mã. Hủy đơn thì trả mã lại.

**H: Khuyến mãi sản phẩm và voucher có cộng dồn không?**
Có: giá từng món đã trừ khuyến mãi sản phẩm (`PriceBook`), voucher áp trên tổng tiền hàng sau đó. Nhiều khuyến mãi sản phẩm cùng lúc cho một bánh thì lấy mức cao nhất, không cộng.

**H: Sao xóa sản phẩm lại không xóa khỏi CSDL?**
Đơn hàng cũ tham chiếu tới sản phẩm (`order_detail`, `ON DELETE RESTRICT`). Xóa cứng sẽ làm mất/sai lịch sử và báo cáo. Nên "xóa" = đổi `status` sang `Discontinued`, đồng thời bỏ khỏi giỏ hàng.

**H: Đổi giá bánh thì hóa đơn cũ có bị sai không?**
Không. `order_detail.price` lưu giá tại thời điểm mua.

**H: Khách không có tài khoản đặt hàng được không? Lưu đơn vào đâu?**
Được (`POST /client/orders/guest`). Hệ thống tạo "tài khoản ẩn" theo SĐT để gắn đơn; giới hạn 3 đơn đang chờ/SĐT để chống spam; SĐT đã có tài khoản thật thì bắt đăng nhập. Sau này khách đăng ký bằng SĐT đó sẽ nhận lại toàn bộ đơn.

**H: Doanh thu, lợi nhuận tính thế nào?**
Doanh thu = tổng `final_cost` của đơn `Completed` trong khoảng ngày. Chi = tổng tiền phiếu nhập `Completed`. Lợi nhuận = Thu − Chi. Code: `AdminReportService._build`. File Excel xuất dùng lại đúng hàm này nên số khớp màn hình.

**H: Dữ liệu đầu vào được kiểm tra ở đâu?**
Ba lớp: (1) giao diện (VD `Pay.jsx` kiểm tra ghi chú, SĐT) cho trải nghiệm tốt; (2) Pydantic schema ở backend (sai kiểu → 422, VD `CheckoutRequest.validate_notes`); (3) quy tắc nghiệp vụ trong service (đủ tồn kho, giờ mở cửa…) → 400. Cuối cùng là ràng buộc `CHECK`/`UNIQUE`/`FOREIGN KEY` của CSDL.

**H: Có chống SQL Injection không?**
Có, nhờ ORM SQLAlchemy: truy vấn được tham số hóa, không ghép chuỗi SQL từ dữ liệu người dùng.

**H: Làm sao chạy và thử API?**
`docker compose up --build`; Swagger tự sinh ở `http://localhost:5000/docs` (web) và `http://localhost:8000/docs` (app) — bấm **Authorize**, dán token để thử API cần đăng nhập.

---

## 13. Hạn chế hiện tại

Chủ động nêu hạn chế cho thấy bạn hiểu hệ thống. Các điểm sau là **thật trong code hiện tại**:

- **Trùng logic giữa 2 backend**: đặt hàng, voucher, giỏ hàng được viết ở cả `web/backend` và `mobile/backend` (đã gom phần lõi vào `common/` nhưng chưa hết). Hướng cải thiện: đưa service dùng chung vào `common/`, hoặc gộp thành một backend.
- **Thanh toán chỉ là mô phỏng**: chọn "Chuyển khoản" là coi như đã thanh toán (`payment_status = Paid`), chưa tích hợp cổng thanh toán thật.
- **Hàm gửi thông báo voucher cho mọi khách** (`services/client/notification_service.py › notify_promotion`) đã viết nhưng **chưa được gọi ở đâu** — tạo voucher mới hiện chưa sinh thông báo.
- **CORS** web backend đang cho phép `"*"` (thuận tiện khi phát triển, nên giới hạn khi triển khai thật).
- **Dashboard** (`stats_service.get_dashboard_overview`) nạp mọi đơn chưa hủy vào bộ nhớ để gom theo khung giờ — ổn với dữ liệu nhỏ, dữ liệu lớn nên chuyển sang `GROUP BY` trong SQL.
- **Bảng được tạo bằng file SQL + migration viết tay**; khi khởi động backend còn gọi `Base.metadata.create_all`. Dự án lớn nên dùng công cụ migration như Alembic.
- **Token không thu hồi được trước hạn** (JWT stateless); bù lại, khóa tài khoản vẫn có hiệu lực ngay vì mỗi request đều đọc lại trạng thái user.
- **Thông báo trạng thái trên app** ghi tên trạng thái tiếng Anh (`Trạng thái đơn hàng đổi thành: Ready`) trong khi web dùng nhãn tiếng Việt.

---

## 14. Chạy thử & tài khoản demo

```bash
cp .env.example .env          # điền DB_PASSWORD, DB_ROOT_PASSWORD, SECRET_KEY, INTERNAL_API_KEY
docker compose up --build
```

| Dịch vụ | Địa chỉ |
| :--- | :--- |
| Website | http://localhost:3000 (quản trị: `/admin/login`) |
| Swagger web API | http://localhost:5000/docs |
| Swagger mobile API | http://localhost:8000/docs |
| WebSocket | ws://localhost:8001/ws |
| MariaDB | localhost:3308 |

Tài khoản trong `database/data.sql` (mật khẩu đều là `123`):

| SĐT | Email | Vai trò |
| :--- | :--- | :--- |
| `0900000000` | admin@thesweets.com | admin |
| `0912345678` | customer1@gmail.com | customer |
| `0987654321` | customer2@gmail.com | customer |

**Kịch bản demo gợi ý (thể hiện được realtime):** mở 2 cửa sổ — một cửa sổ đăng nhập admin ở trang Quản lý đơn hàng, một cửa sổ khách. Khách đặt bánh → admin nghe chuông và thấy đơn mới ngay → admin chuyển "Đang chuẩn bị" → "Sẵn sàng" → khách thấy popup thông báo → admin khóa tài khoản khách → cửa sổ khách bị đăng xuất ngay.

Kịch bản kiểm thử chi tiết: [KICH-BAN-KIEM-THU.md](KICH-BAN-KIEM-THU.md).

---

### Công thức dò một chức năng bất kỳ (khi bị hỏi bất ngờ)

1. **Giao diện**: tìm chữ trên nút trong `web/frontend/src/**/*.jsx` → thấy hàm `xxxApi.yyy(...)`.
2. **Endpoint**: mở `src/api/client/index.js` hoặc `src/api/admin/index.js` → thấy URL, VD `/client/orders/{id}/cancel`.
3. **Router**: `/api/admin/<nhóm>` → `web/backend/app/api/admin/<nhóm>.py`; `/api/client/<nhóm>` → `app/api/client/<nhóm>.py`; `/api/v1/...` → `mobile/backend/app/api/v1/endpoints/`. Tìm decorator `@router.put("/{order_id}/cancel")`.
4. **Service**: router gọi `XxxService.ham(...)` → mở file trong `app/services/` — **đây là nơi có toàn bộ logic**.
5. **Bảng & realtime**: xem các `import ... models` để biết bảng; tìm `RealtimeService.` trong hàm để biết sự kiện phát ra.
