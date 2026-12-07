# Cấu trúc thư mục Backend — The Sweets

Mỗi thư mục backend làm gì, mỗi file trong đó xử lý việc gì.

| Thư mục | Vai trò |
| :--- | :--- |
| `common/thesweets_common/` | Package Python dùng chung: model CSDL, tính giá, sinh mã đơn |
| `web/backend/` | API FastAPI (cổng 5000) cho trang khách và trang quản trị |

**Cách lần theo một chức năng:** router `app/api/…` → service `app/services/…` → model trong `common/`.

**Cột "Lớp"** cho biết file thuộc lớp nào trong mô hình 3 lớp GUI – BUS – DAO:

| Lớp | Nghĩa | Trong đồ án |
| :--- | :--- | :--- |
| GUI | Cổng vào của backend: nhận request, kiểm tra quyền, trả kết quả | `app/api/` |
| BUS | Nghiệp vụ, quy tắc | `app/services/`, `pricing.py`, `order_code.py`, phần lớn `app/core/` |
| DAO | Truy cập dữ liệu | `database/session.py`, các model, các câu `db.query` / `db.add` / `db.commit` |
| DTO | Gói dữ liệu đi giữa các lớp | `app/schemas/`; model cũng đóng vai DTO |
| BUS + DAO | File vừa có quy tắc vừa có câu truy vấn. Đồ án **không tách DAO ra file riêng**, câu truy vấn viết luôn trong service | Hầu hết file service |
| — | Không thuộc lớp nào: khởi động, cấu hình, tài nguyên | `main.py`, `config.py`… |

**Cột "Loại"** cho biết file đó làm việc với cái gì:

| Loại | Nghĩa |
| :--- | :--- |
| Khai báo | Chỉ định nghĩa (bảng, lớp, hằng số), tự nó không chạy gì |
| Đọc cấu hình | Đọc file `.env` / biến môi trường, **không** kết nối gì |
| Kết nối CSDL | Mở kết nối tới MariaDB |
| Đọc CSDL | Chỉ chạy `SELECT` |
| Đọc + ghi CSDL | `SELECT` và `INSERT` / `UPDATE` / `DELETE`, rồi `commit` |
| Gửi realtime | Gọi HTTP sang server realtime để báo sự kiện cho trình duyệt |
| Đọc file / Ghi file / Tạo file | Làm việc với file: ảnh, Excel, PDF, font |
| Nhận request | Router: nhận HTTP request, kiểm tra quyền, gọi service; **không** đụng CSDL |
| Kiểm tra dữ liệu | Pydantic: kiểm tra dữ liệu gửi lên, định dạng dữ liệu trả về |
| Xử lý thuần | Chỉ tính toán trong bộ nhớ, không đọc/ghi CSDL, file hay mạng |

---

## 1. `common/thesweets_common/` — package Python dùng chung

| File | Lớp | Loại | Chức năng |
| :--- | :--- | :--- | :--- |
| `pyproject.toml` (ở `common/`) | — | Khai báo | Khai báo package để cài bằng `pip install -e` |
| `models/base.py` | DAO | Khai báo | `Base` gốc cho mọi model |
| `models/user.py` | DAO / DTO | Khai báo | Bảng `users` (khóa chính là SĐT) và `customers` (mã KH) |
| `models/product.py` | DAO / DTO | Khai báo | Bảng `category`, `size`, `product`, `product_sizes` (giá và tồn kho theo size) |
| `models/order.py` | DAO / DTO | Khai báo | Bảng `cart`, `orders` (HĐ), `order_detail` (CTHĐ), `order_status_logs` |
| `models/promotion.py` | DAO / DTO | Khai báo | Bảng `promotions` và các bậc giảm, khuyến mãi theo sản phẩm, mã dùng 1 lần, ví voucher |
| `models/import_receipt.py` | DAO / DTO | Khai báo | Bảng `suppliers`, `import_receipts`, `import_receipt_details` |
| `pricing.py` | BUS + DAO | Đọc + ghi CSDL | Đọc các khuyến mãi sản phẩm đang chạy rồi tính giá bán (`PriceBook`). Riêng `release_single_use_voucher` sửa mã dùng 1 lần về "chưa dùng" khi đơn bị hủy (nơi gọi sẽ `commit`) |
| `order_code.py` | BUS + DAO | Đọc CSDL | Sinh mã đơn `DH` + 6 ký tự hex; đọc bảng `orders` để chắc chắn mã không trùng |

Các model chỉ mô tả bảng, **không tự kết nối CSDL**. Server nào import model thì dùng kết nối của server đó (`database/session.py`).

## 2. `web/backend/` — API FastAPI (cổng 5000)

| File | Lớp | Loại | Chức năng |
| :--- | :--- | :--- | :--- |
| `main.py` | — | Kết nối CSDL, đọc file | Tạo app, bật CORS, gắn hai nhóm router `/api/admin` và `/api/client`. Lúc khởi động thì kết nối CSDL để tạo các bảng còn thiếu (`create_all`, không sửa bảng đã có). Phục vụ ảnh trong thư mục `uploads/` ở đường dẫn `/uploads` |
| `requirements.txt` | — | Khai báo | Thư viện Python cần cài |
| `.env.example` | — | Khai báo | Mẫu biến môi trường (mật khẩu DB, `SECRET_KEY`…) |

### 2.1 `app/core/` và `app/database/` — cấu hình, bảo mật, kết nối CSDL

| File | Lớp | Loại | Chức năng |
| :--- | :--- | :--- | :--- |
| `core/config.py` | — | Đọc cấu hình | Đọc `.env` và biến môi trường vào `Settings`: thông tin DB, `SECRET_KEY`, `REALTIME_URL`… Chỉ ghép chuỗi kết nối `DATABASE_URL`, **không tự kết nối** |
| `database/session.py` | DAO | Kết nối CSDL | Tạo `engine` (nhóm kết nối tới MariaDB) từ `DATABASE_URL`; `SessionLocal` và `get_db()` mở một session cho mỗi request rồi đóng lại |
| `core/security.py` | BUS | Xử lý thuần | Băm và kiểm tra mật khẩu bcrypt; tạo và giải mã JWT đăng nhập; token tải hóa đơn cho khách vãng lai |
| `core/exceptions.py` | BUS | Khai báo | Các lỗi nghiệp vụ mà BUS ném ra: `BadRequestError`, `OutOfStockError`, `AccountExistsError`, `NotFoundError`… |
| `core/guest_account.py` | BUS | Khai báo | Quy ước tài khoản ẩn (`<SĐT>@guest.thesweets`), SĐT khách lẻ `0000000000`, hàm kiểm tra tài khoản ẩn |
| `core/labels.py` | BUS | Khai báo | Tên tiếng Việt của trạng thái và hình thức thanh toán, dùng trong báo cáo và file xuất |

### 2.2 `app/api/` — lớp router (chỉ nhận request rồi gọi service)

| File | Lớp | Loại | Chức năng |
| :--- | :--- | :--- | :--- |
| `deps.py` | GUI | Đọc CSDL | `get_db` mở session CSDL cho request. Các hàm `get_current_user`, `get_current_customer`, `get_current_staff`, `get_current_admin`, `get_optional_current_user` giải mã token rồi **đọc lại user từ CSDL mỗi request**, nên tài khoản bị khóa là bị chặn ngay |
| `errors.py` | GUI | Xử lý thuần | Đổi lỗi nghiệp vụ do BUS ném ra sang mã HTTP (400/401/403/404) |
| `files.py` | GUI | Đọc file | Đọc file người dùng tải lên (có giới hạn dung lượng); đóng gói file trả về để trình duyệt tải xuống |
| `admin/api.py`, `client/api.py` | GUI | Khai báo | Gom các router và gán đường dẫn (`/orders`, `/products`…) |
| `admin/auth.py` | GUI | Nhận request | Đăng nhập trang quản trị |
| `admin/dashboard.py` | GUI | Nhận request | Số liệu trang Tổng quan |
| `admin/products.py` | GUI | Nhận request | Thêm, sửa, xem bánh; tải ảnh lên; cập nhật giá hàng loạt bằng Excel |
| `admin/categories.py` | GUI | Nhận request | Thêm, sửa, xóa, tìm loại bánh |
| `admin/orders.py` | GUI | Nhận request | Danh sách và lọc đơn (`/query`); tạo đơn tại quầy (danh sách bánh, tra khách, thử voucher); đổi trạng thái; xác nhận thanh toán; xuất PDF hóa đơn |
| `admin/import_receipts.py` | GUI | Nhận request | Phiếu nhập: danh sách, tạo, xác nhận hoặc hủy, file Excel mẫu và xem trước, xuất PDF, nhà cung cấp |
| `admin/users.py` | GUI | Nhận request | Tài khoản: danh sách, cấp mới, sửa, khóa và mở khóa |
| `admin/promotions.py` | GUI | Nhận request | Voucher chương trình (giảm theo bậc giá trị đơn) |
| `admin/vouchers.py` | GUI | Nhận request | Mã dùng 1 lần (sinh mã, vô hiệu hóa) và khuyến mãi theo sản phẩm |
| `admin/statistical.py` | GUI | Nhận request | Báo cáo doanh thu, xuất Excel, top sản phẩm theo quý |
| `client/auth.py` | GUI | Nhận request | Đăng ký, đăng nhập, xem thông tin cá nhân |
| `client/products.py` | GUI | Nhận request | Danh sách bánh, loại bánh, bánh bán chạy, chi tiết bánh |
| `client/cart.py` | GUI | Nhận request | Giỏ hàng: xem, thêm, sửa số lượng, xóa |
| `client/orders.py` | GUI | Nhận request | Đặt hàng (có hoặc không đăng nhập), lịch sử đơn, hủy đơn, tải PDF hóa đơn |
| `client/promotions.py` | GUI | Nhận request | Voucher dùng được, tính thử mức giảm, ví voucher (lưu và xóa mã) |

### 2.3 `app/schemas/` — Pydantic

| File | Lớp | Loại | Chức năng |
| :--- | :--- | :--- | :--- |
| `common.py` | DTO | Kiểm tra dữ liệu | Khuôn trả về `ResponseBase {success, message, data}`, kết quả phân trang `PageOut`, lỗi đọc Excel |
| `admin/*.py`, `client/*.py` | DTO | Kiểm tra dữ liệu | Mỗi file ứng với nhóm API cùng tên (`order.py` cho đơn hàng, `product.py` cho bánh…). Hai file có tên khác: `admin/report.py` cho báo cáo doanh thu và top theo quý, `admin/statistical.py` cho dashboard |

### 2.4 `app/services/` — lớp nghiệp vụ (mọi truy vấn CSDL nằm ở đây)

Các file có Lớp "BUS + DAO": phần quy tắc là BUS, còn các dòng `db.query(...)`, `db.add(...)`, `db.commit()` bên trong là phần DAO.

| File | Lớp | Loại | Chức năng |
| :--- | :--- | :--- | :--- |
| `auth_service.py` | BUS + DAO | Đọc + ghi CSDL | Đăng nhập admin và khách; đăng ký (luật SĐT, mật khẩu); chuyển tài khoản ẩn thành tài khoản thật |
| `customer_account_service.py` | BUS + DAO | Đọc + ghi CSDL | Tìm khách theo SĐT, chưa có thì tạo tài khoản ẩn; tách họ và tên |
| `realtime_service.py` | BUS + DAO | Gửi realtime, đọc CSDL | Gửi sự kiện sang server realtime (`POST /internal/events`) ở thread nền, lỗi cũng không làm hỏng thao tác chính. Khi báo tồn kho thì đọc số tồn mới từ CSDL |
| `pagination.py` | BUS | Xử lý thuần | Tính trang; tạo điều kiện tìm kiếm LIKE không dấu (xử lý riêng chữ đ/d) |
| `excel_import.py` | BUS | Đọc file | Đọc file Excel tải lên và kiểm tra từng ô (phiếu nhập, giá bán); chưa ghi gì vào CSDL |
| `admin/order_service.py` | BUS + DAO | Đọc + ghi CSDL, gửi realtime | Máy trạng thái đơn; hủy đơn (hoàn kho, trả mã); xác nhận thanh toán; tạo đơn tại quầy |
| `admin/order_search_service.py` | BUS + DAO | Đọc CSDL | `build_where` (ghép VÀ/HOẶC); tìm nhanh nhiều giá trị; phân trang và đếm số đơn từng tab |
| `admin/product_service.py` | BUS + DAO | Đọc + ghi CSDL, gửi realtime | Thêm và sửa bánh cùng size, giá; ngừng bán (xóa mềm); cập nhật giá hàng loạt |
| `admin/category_service.py` | BUS + DAO | Đọc + ghi CSDL | Loại bánh: không cho trùng tên, không xóa loại còn bánh |
| `admin/import_receipt_service.py` | BUS + DAO | Đọc + ghi CSDL, gửi realtime | Tạo phiếu nhập; xác nhận phiếu thì **cộng kho**; hủy phiếu; nhập từ Excel |
| `admin/user_service.py` | BUS + DAO | Đọc + ghi CSDL, gửi realtime | Cấp, sửa, khóa tài khoản; khóa thì đăng xuất người đó ngay qua realtime |
| `admin/promotion_service.py` | BUS + DAO | Đọc + ghi CSDL | Voucher chương trình và các bậc giảm; không xóa, chỉ cho tạm dừng |
| `admin/voucher_service.py` | BUS + DAO | Đọc + ghi CSDL | Sinh mã dùng 1 lần; quản lý khuyến mãi theo sản phẩm |
| `admin/report_service.py` | BUS + DAO | Đọc CSDL | Báo cáo doanh thu theo ngày/tháng/quý/năm, theo nhân viên/khách/sản phẩm; top N theo quý; gọi `excel_service` để xuất Excel |
| `admin/stats_service.py` | BUS + DAO | Đọc CSDL | Số liệu dashboard, tính hoàn toàn bằng SQL |
| `admin/upload_service.py` | BUS | Ghi file | Kiểm tra đuôi và dung lượng ảnh, lưu ảnh bánh xuống thư mục `uploads/` |
| `client/product_service.py` | BUS + DAO | Đọc CSDL | Danh sách, chi tiết, bánh bán chạy kèm giá sau khuyến mãi; chỉ hiện loại bánh có bánh đang bán |
| `client/cart_service.py` | BUS + DAO | Đọc + ghi CSDL, gửi realtime | Giỏ hàng: kiểm tra tồn kho, báo các tab khác tải lại giỏ |
| `client/order_service.py` | BUS + DAO | Đọc + ghi CSDL, gửi realtime | **Đặt hàng**: khóa tồn kho, tính giá, áp voucher, tất cả trong một transaction; đặt hàng không đăng nhập; lịch sử; hủy; kiểm tra giờ lấy bánh |
| `client/promotion_service.py` | BUS + DAO | Đọc + ghi CSDL | `resolve_voucher` (mã dùng 1 lần hoặc voucher chương trình); ghi nhận lượt dùng; ví voucher |
| `export/pdf_service.py` | BUS | Tạo file, đọc file | Tạo PDF hóa đơn và phiếu nhập; đọc file font Be Vietnam Pro (để có dấu tiếng Việt) và logo |
| `export/excel_service.py` | BUS | Tạo file | Tạo file Excel báo cáo doanh thu và file Excel mẫu để nhập liệu |
| `export/text.py` | BUS | Xử lý thuần | Định dạng tiền, ngày; đọc số tiền bằng chữ |
| `export/assets/fonts/` | — | Khai báo | File font và giấy phép OFL (được `pdf_service.py` đọc) |
