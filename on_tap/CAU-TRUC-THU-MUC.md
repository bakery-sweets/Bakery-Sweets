# Cấu trúc thư mục — The Sweets

Mỗi thư mục làm gì, mỗi file trong đó xử lý việc gì, chia theo hai phần Backend (BE) và Frontend (FE).

| Phần | Thư mục | Vai trò |
| :--- | :--- | :--- |
| **BE** | `common/thesweets_common/` | Package Python dùng chung: model CSDL, tính giá, sinh mã đơn |
| **BE** | `realtime/` | Server WebSocket (cổng 8001), đẩy sự kiện tới trình duyệt |
| **BE** | `web/backend/` | API FastAPI (cổng 5000) cho trang khách và trang quản trị |
| **FE** | `web/frontend/` | Website React + Vite (cổng 3000): trang khách (`src/client/`) và trang quản trị (`src/admin/`) |

**Cách lần theo một chức năng:**
- **FE:** trang `.jsx` → hàm trong `src/api/…/index.js` → gửi HTTP sang BE.
- **BE:** router `app/api/…` → service `app/services/…` → model trong `common/`.
- **Realtime:** service BE gửi sự kiện sang `realtime/` → `realtime/` đẩy qua WebSocket → trang FE nhận bằng `useRealtimeEvent`.

---

# PHẦN 1 — BACKEND (BE)

## 1.1 `common/thesweets_common/` — package Python dùng chung

| File | Chức năng |
| :--- | :--- |
| `pyproject.toml` (ở `common/`) | Khai báo package để cài bằng `pip install -e` |
| `models/base.py` | `Base` gốc cho mọi model |
| `models/user.py` | `User` (bảng users, khóa chính là SĐT), `Customer` (mã KH) |
| `models/product.py` | `Category`, `Size`, `Product`, `ProductSize` (giá và tồn kho theo size) |
| `models/order.py` | `Cart`, `Order`, `OrderDetail`, `OrderStatusLog` |
| `models/promotion.py` | `Promotion` và các bậc giảm `InvoicePromotion`, `OrderPromotion`, `ProductPromotion`, `SingleUseVoucher`, `CustomerSavedVoucher` |
| `models/import_receipt.py` | `Supplier`, `ImportReceipt`, `ImportReceiptDetail` |
| `pricing.py` | `PriceBook`: tính giá sau khuyến mãi sản phẩm; trả lại mã dùng 1 lần khi đơn bị hủy |
| `order_code.py` | Sinh mã đơn `DH` + 6 ký tự hex, có kiểm tra trùng |

## 1.2 `realtime/` — server WebSocket (cổng 8001)

| File | Chức năng |
| :--- | :--- |
| `main.py` | Tạo app FastAPI, gắn `/ws`, `/internal/events`, `/health` |
| `app/api/websocket.py` | `GET /ws`: trình duyệt kết nối kèm token, giữ kết nối |
| `app/api/internal.py` | `POST /internal/events`: backend gửi sự kiện sang; kiểm tra khóa `X-Internal-Key` |
| `app/services/connection_manager.py` | Quản lý các kết nối; phát sự kiện tới một user, toàn bộ nhân viên hoặc tất cả; đóng kết nối khi tài khoản bị khóa |
| `app/services/identity_service.py` | Giải mã JWT và đọc bảng `users` để biết SĐT, có phải nhân viên không |
| `app/schemas/event.py` | Khuôn dữ liệu một sự kiện gửi tới (`RealtimeEventIn`) |
| `app/core/config.py`, `security.py` | Đọc biến môi trường; giải mã JWT |
| `app/database/session.py` | Kết nối CSDL |
| `requirements.txt`, `.env.example` | Thư viện Python cần cài; mẫu biến môi trường |

## 1.3 `web/backend/` — API FastAPI (cổng 5000)

`main.py` tạo app, bật CORS, phục vụ ảnh ở `/uploads`, và gắn hai nhóm router `/api/admin` và `/api/client`. `requirements.txt` liệt kê thư viện Python cần cài, `.env.example` là mẫu biến môi trường.

### `app/core/` — cấu hình và bảo mật

| File | Chức năng |
| :--- | :--- |
| `config.py` | `Settings` đọc `.env` (DB, `SECRET_KEY`, `REALTIME_URL`…) |
| `security.py` | Băm mật khẩu bcrypt; tạo và giải mã JWT đăng nhập; token tải hóa đơn cho khách vãng lai |
| `exceptions.py` | Các lỗi nghiệp vụ: `BadRequestError`, `OutOfStockError`, `AccountExistsError`, `NotFoundError`… |
| `guest_account.py` | Quy ước tài khoản ẩn (`<SĐT>@guest.thesweets`) và SĐT khách lẻ `0000000000` |
| `labels.py` | Tên tiếng Việt của trạng thái và hình thức thanh toán, dùng trong báo cáo và file xuất |

`app/database/session.py` tạo engine kết nối MariaDB và hàm `get_db()` (mỗi request một session).

### `app/api/` — lớp router (chỉ nhận request rồi gọi service)

| File | Chức năng |
| :--- | :--- |
| `deps.py` | Kiểm tra token và quyền: `get_current_user`, `get_current_customer`, `get_current_staff`, `get_current_admin`, `get_optional_current_user` |
| `errors.py` | Đổi lỗi nghiệp vụ sang mã HTTP (400/401/403/404) |
| `files.py` | Đọc file tải lên có giới hạn dung lượng; trả file về để trình duyệt tải xuống |
| `admin/api.py` | Gom các router admin và gán đường dẫn (`/orders`, `/products`…) |
| `admin/auth.py` | Đăng nhập trang quản trị |
| `admin/dashboard.py` | Số liệu trang Tổng quan |
| `admin/products.py` | Thêm, sửa, xem bánh; tải ảnh lên; cập nhật giá hàng loạt bằng Excel |
| `admin/categories.py` | Thêm, sửa, xóa, tìm loại bánh |
| `admin/orders.py` | Danh sách và lọc đơn (`/query`); tạo đơn tại quầy (danh sách bánh, tra khách, thử voucher); đổi trạng thái; xác nhận thanh toán; xuất PDF hóa đơn |
| `admin/import_receipts.py` | Phiếu nhập: danh sách, tạo, xác nhận hoặc hủy, file Excel mẫu và xem trước, xuất PDF, nhà cung cấp |
| `admin/users.py` | Tài khoản: danh sách, cấp mới, sửa, khóa và mở khóa |
| `admin/promotions.py` | Voucher chương trình (giảm theo bậc giá trị đơn) |
| `admin/vouchers.py` | Hai nhóm API: mã dùng 1 lần (sinh mã, vô hiệu hóa) và khuyến mãi theo sản phẩm |
| `admin/statistical.py` | Báo cáo doanh thu, xuất Excel, top sản phẩm theo quý |
| `client/api.py` | Gom các router phía khách |
| `client/auth.py` | Đăng ký, đăng nhập, xem thông tin cá nhân |
| `client/products.py` | Danh sách bánh, loại bánh, bánh bán chạy, chi tiết bánh |
| `client/cart.py` | Giỏ hàng: xem, thêm, sửa số lượng, xóa |
| `client/orders.py` | Đặt hàng (có hoặc không đăng nhập), lịch sử đơn, hủy đơn, tải PDF hóa đơn |
| `client/promotions.py` | Voucher dùng được, tính thử mức giảm, ví voucher (lưu và xóa mã) |

### `app/schemas/` — Pydantic (kiểm tra dữ liệu vào và định dạng dữ liệu ra)

- `common.py`: khuôn trả về `ResponseBase {success, message, data}`, kết quả phân trang `PageOut`, lỗi đọc Excel.
- `admin/*.py` và `client/*.py`: mỗi file ứng với nhóm API cùng tên (`order.py` cho đơn hàng, `product.py` cho bánh…). Hai file có tên khác: `admin/report.py` cho báo cáo doanh thu và top theo quý, `admin/statistical.py` cho dashboard.

### `app/services/` — lớp nghiệp vụ (chứa toàn bộ logic và truy vấn CSDL)

| File | Chức năng |
| :--- | :--- |
| `auth_service.py` | Đăng nhập admin và khách; đăng ký (luật SĐT, mật khẩu); chuyển tài khoản ẩn thành tài khoản thật |
| `customer_account_service.py` | Tìm hoặc tạo khách theo SĐT (tạo tài khoản ẩn); tách họ và tên |
| `realtime_service.py` | Gửi sự kiện sang server realtime ở thread nền |
| `pagination.py` | Tính trang; tìm kiếm LIKE không dấu (xử lý riêng chữ đ/d) |
| `excel_import.py` | Đọc và kiểm tra từng ô của file Excel nhập liệu (phiếu nhập, giá bán) |
| `admin/order_service.py` | Máy trạng thái đơn; hủy đơn (hoàn kho, trả mã); xác nhận thanh toán; tạo đơn tại quầy |
| `admin/order_search_service.py` | `build_where` (ghép VÀ/HOẶC); tìm nhanh nhiều giá trị; phân trang và đếm số đơn từng tab |
| `admin/product_service.py` | Thêm và sửa bánh cùng size, giá; ngừng bán (xóa mềm); cập nhật giá hàng loạt |
| `admin/category_service.py` | Loại bánh: không cho trùng tên, không xóa loại còn bánh |
| `admin/import_receipt_service.py` | Tạo phiếu nhập; xác nhận phiếu thì **cộng kho**; hủy phiếu; nhập từ Excel |
| `admin/user_service.py` | Cấp, sửa, khóa tài khoản (khóa thì đăng xuất người đó ngay qua realtime) |
| `admin/promotion_service.py` | Voucher chương trình và các bậc giảm; không xóa, chỉ cho tạm dừng |
| `admin/voucher_service.py` | Sinh mã dùng 1 lần; quản lý khuyến mãi theo sản phẩm |
| `admin/report_service.py` | Báo cáo doanh thu theo ngày/tháng/quý/năm, theo nhân viên/khách/sản phẩm; top N theo quý; xuất Excel |
| `admin/stats_service.py` | Số liệu dashboard, tính hoàn toàn bằng SQL |
| `admin/upload_service.py` | Lưu ảnh bánh vào thư mục `uploads/` |
| `client/product_service.py` | Danh sách, chi tiết, bánh bán chạy kèm giá sau khuyến mãi; chỉ hiện loại bánh có bánh đang bán |
| `client/cart_service.py` | Giỏ hàng: kiểm tra tồn kho, báo các tab khác tải lại giỏ |
| `client/order_service.py` | **Đặt hàng**: khóa tồn kho, tính giá, áp voucher, tất cả trong một transaction; đặt hàng không đăng nhập; lịch sử; hủy; kiểm tra giờ lấy bánh |
| `client/promotion_service.py` | `resolve_voucher` (mã dùng 1 lần hoặc voucher chương trình); ghi nhận lượt dùng; ví voucher |
| `export/pdf_service.py` | PDF hóa đơn và phiếu nhập (font Be Vietnam Pro cho tiếng Việt) |
| `export/excel_service.py` | Excel báo cáo doanh thu; file Excel mẫu để nhập liệu |
| `export/text.py` | Định dạng tiền, ngày; đọc số tiền bằng chữ |
| `export/assets/fonts/` | File font và giấy phép OFL |

---

# PHẦN 2 — FRONTEND (FE)

Toàn bộ FE nằm trong `web/frontend/` — React + Vite (cổng 3000). Mỗi file `.jsx` thường đi kèm một file `.css` cùng tên chứa giao diện, nên các file `.css` không được liệt kê riêng.

## 2.1 Cấu hình

- `index.html`: trang HTML gốc.
- `vite.config.js`: chạy ở cổng 3000, chuyển tiếp `/api` sang cổng 5000.
- `package.json`: thư viện và các lệnh `dev`/`build`/`lint`.
- `.oxlintrc.json`: luật lint.
- `.env`: URL của API và WebSocket.
- `public/assets/Img/`: ảnh bánh mẫu, logo, banner.

## 2.2 `src/` — phần dùng chung

| File | Chức năng |
| :--- | :--- |
| `main.jsx` | Khởi động React, nạp bộ icon Ionicons |
| `App.jsx` | Khai báo mọi đường dẫn trang (khách và quản trị) |
| `api/config.js` | URL API và WebSocket |
| `api/axiosClient.js` | Tự gắn token (token admin cho `/admin…`, token khách cho phần còn lại); gặp 401 thì đăng xuất |
| `api/client/index.js`, `api/admin/index.js` | Mỗi API backend là một hàm, ví dụ `clientOrdersApi.createOrder` |
| `store/authStore.js`, `adminAuthStore.js` | Hai phiên đăng nhập tách riêng: khách và quản trị |
| `store/cartStore.js` | Giỏ hàng: khách vãng lai lưu trong trình duyệt, đã đăng nhập lưu trên server |
| `store/popupStore.js`, `adminUIStore.js` | Trạng thái hộp thoại và thông báo; trạng thái đóng/mở sidebar admin |
| `realtime/realtimeClient.js` | Kết nối WebSocket chung, tự kết nối lại khi mất |
| `realtime/useRealtime.js` | Hook `useRealtimeEvent` để trang nhận sự kiện |
| `realtime/sound.js` | Tiếng "ting ting" báo đơn mới |
| `utils/format.js` | Định dạng tiền và ngày; nhãn trạng thái; đổi đường dẫn ảnh |
| `utils/deal.js`, `stock.js`, `voucher.js` | Hiển thị khuyến mãi, tình trạng còn hàng, mô tả voucher cho khách |
| `utils/download.js` | Lưu file PDF/Excel do backend trả về |
| `utils/thermalReceipt.js` | In hóa đơn nhiệt khổ 80mm |
| `utils/popup.js`, `components/common/GlobalPopup.jsx` | Hộp thoại xác nhận và thông báo nhỏ dùng toàn web |

## 2.3 `src/client/` — trang khách hàng

| File | Chức năng |
| :--- | :--- |
| `layouts/ClientLayout.jsx` | Khung chung (Header + Footer); kết nối realtime; tải giỏ hàng; hiện thông báo khi đơn đổi trạng thái |
| `components/Header.jsx`, `Footer.jsx` | Thanh menu và chân trang |
| `components/ProductCard.jsx` | Thẻ bánh dùng ở trang chủ và trang sản phẩm |
| `components/CartDrawer.jsx` | Ngăn giỏ hàng trượt ra từ cạnh màn hình |
| `hooks/useListReturn.js` | Quay về đúng thẻ bánh vừa xem khi bấm Back |
| `pages/Home.jsx` (`/`) | Trang chủ: bánh khuyến mãi, bán chạy |
| `pages/Products.jsx` (`/products`) | Danh sách bánh, lọc theo loại, tìm kiếm |
| `pages/ProductDetail.jsx` (`/product/:id`) | Chi tiết bánh, chọn size, thêm vào giỏ |
| `pages/Pay.jsx` (`/pay`) | Thanh toán: thông tin người nhận, giờ lấy bánh, áp voucher, đặt hàng |
| `pages/Receipt.jsx` (`/receipt`) | Đơn hàng của tôi: theo dõi trạng thái, hủy đơn, tải PDF |
| `pages/Login.jsx`, `Register.jsx`, `About.jsx` | Đăng nhập, đăng ký, giới thiệu tiệm |

## 2.4 `src/admin/` — trang quản trị

| File | Chức năng |
| :--- | :--- |
| `access.js` | Menu theo quyền: nhân viên chỉ thấy Quản lý đơn hàng |
| `layouts/AdminLayout.jsx` | Khung admin; kết nối realtime; chuông báo đơn mới |
| `components/AdminRoute.jsx` | Chặn trang khi chưa đăng nhập hoặc không đủ quyền |
| `components/AdminHeader.jsx`, `AdminSidebar.jsx` | Thanh trên và menu bên trái |
| `components/AdvancedOrderFilter.jsx` | Giao diện khung "Lọc nâng cao" |
| `components/orderFilters.js` | Logic giữ lựa chọn lọc và đổi thành trường `filters` gửi lên server (`toFilterBody`); server tự ghép VÀ/HOẶC |
| `components/CreateOrderModal.jsx` | Tạo đơn tại quầy hoặc qua điện thoại, tính tiền thối |
| `components/ExcelImport.jsx` | Khung tải file Excel lên và xem trước kết quả |
| `components/ListPagination.jsx` | Thanh chuyển trang dùng chung |
| `components/ProductTabs.jsx`, `VoucherTabs.jsx` | Chuyển tab trong trang Danh mục bánh và trang Voucher |
| `hooks/useServerList.js` | Hook danh sách phân trang ở server (đơn, phiếu nhập, tài khoản) |
| `pages/AdminLogin.jsx` | Đăng nhập quản trị |
| `pages/Dashboard.jsx` | Tổng quan: doanh thu, số đơn, khung giờ, tồn kho |
| `pages/OrderList.jsx` | Quản lý đơn hàng: tab trạng thái, tìm nhanh, lọc nâng cao, panel chi tiết, đổi trạng thái, in hóa đơn |
| `pages/ProductCatalogPage.jsx` | Trang "Danh Mục Bánh": chọn hiện `ProductList` hoặc `CategoryList` theo tab |
| `pages/ProductList.jsx`, `ProductForm.jsx` | Danh sách bánh, cập nhật giá bằng Excel; form thêm và sửa bánh |
| `pages/CategoryList.jsx` | Quản lý loại bánh |
| `pages/ImportReceiptList.jsx` | Phiếu nhập hàng (dạng form chính–phụ) |
| `pages/VoucherPage.jsx` | Trang Voucher gồm 3 tab: `PromotionList` (voucher chương trình), `SingleUseVoucherList` (mã dùng 1 lần), `ProductPromotionList` (khuyến mãi sản phẩm) |
| `pages/UserList.jsx` | Quản lý tài khoản, khóa và mở khóa |
| `pages/Statistical.jsx` | Báo cáo doanh thu, bảng chéo, top sản phẩm theo quý, xuất Excel |
