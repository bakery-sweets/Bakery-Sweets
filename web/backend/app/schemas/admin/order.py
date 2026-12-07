import re
from typing import Optional, List, Literal
from pydantic import BaseModel, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError
from datetime import date, datetime
from decimal import Decimal

class AdminOrderDetailOut(BaseModel):
    product_id: int
    product_name: str
    size_id: int
    size_name: str
    quantity: int
    price: Decimal
    original_price: Optional[Decimal] = None
    total_price: Decimal
    note: Optional[str] = None

class AdminOrderStatusLogOut(BaseModel):
    log_id: int
    old_status: Optional[str] = None
    new_status: str
    changed_by: Optional[str] = None
    note: Optional[str] = None
    changed_at: Optional[datetime] = None

class AdminOrderOut(BaseModel):
    order_id: int
    order_code: Optional[str] = None
    customer_id: int
    # Người đặt đơn (chủ tài khoản); khác người nhận khi chọn "Người khác nhận dùm"
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    recipient_name: str
    recipient_phone: str
    pickup_time: Optional[datetime] = None
    notes: Optional[str] = None
    total_quantity: int
    total_cost: Decimal
    discount_amount: Decimal
    promotion_id: Optional[int] = None
    promotion_code: Optional[str] = None
    promotion_name: Optional[str] = None
    voucher_code: Optional[str] = None
    final_cost: Decimal
    status: str
    payment_method: str
    payment_status: str
    order_date: datetime
    details: List[AdminOrderDetailOut] = []
    status_logs: List[AdminOrderStatusLogOut] = []
    # Các trạng thái admin được phép chuyển tới từ trạng thái hiện tại
    next_statuses: List[str] = []

class AdminOrderStatusUpdate(BaseModel):
    status: Literal["Pending", "Processing", "Ready", "Completed", "Cancelled"]
    note: Optional[str] = None

class AdminOrderPaymentConfirm(BaseModel):
    note: Optional[str] = None


# ===== Nhân viên & admin tạo đơn: khách gọi điện đặt bánh, hoặc bán tại quầy =====

PHONE_PATTERN = re.compile(r"^0\d{9}$")
NOTES_MAX_LENGTH = 200

# Loại đơn:
#  - "phone":     khách gọi điện, nhân viên đặt hộ & đã chốt với khách -> vào thẳng "Processing", bắt buộc giờ hẹn
#  - "immediate": khách mua tại quầy, lấy bánh ngay -> "Completed" + "Paid"
#  - "preorder":  khách đặt tại quầy, hẹn giờ quay lại lấy -> "Pending"
PICKUP_REQUIRED_TYPES = ("phone", "preorder")
# Phương thức cần khách có mặt để thu tiền: đơn qua điện thoại không thể đã thanh toán bằng các cách này
IN_PERSON_PAYMENT_METHODS = ("COD", "Credit Card")

class AdminOrderItemCreate(BaseModel):
    product_id: int
    size_id: int
    quantity: int = Field(..., gt=0, le=999)
    # Đơn giá nhân viên đang thấy trên màn hình; server đối chiếu với giá hiện hành để báo khi giá vừa đổi
    price: Decimal = Field(..., ge=0)

class AdminOrderCreate(BaseModel):
    recipient_name: str = Field(..., max_length=100)
    recipient_phone: str
    order_type: Literal["phone", "immediate", "preorder"] = "phone"
    pickup_time: Optional[datetime] = None
    notes: Optional[str] = None
    payment_method: Literal["COD", "Banking", "Momo", "Credit Card", "VNPay"] = "COD"
    payment_status: Literal["Paid", "Unpaid"] = "Unpaid"
    voucher_code: Optional[str] = None
    items: List[AdminOrderItemCreate] = Field(..., min_length=1)

    @field_validator("recipient_phone", mode="before")
    @classmethod
    def validate_phone(cls, v):
        """Bỏ khoảng trắng trong SĐT người nhận; bắt buộc đúng 10 chữ số, bắt đầu bằng 0."""
        phone = re.sub(r"\s+", "", str(v or ""))
        if not PHONE_PATTERN.match(phone):
            raise PydanticCustomError("phone_format", "Số điện thoại phải gồm đúng 10 chữ số và bắt đầu bằng 0")
        return phone

    @field_validator("recipient_name", mode="before")
    @classmethod
    def validate_name(cls, v):
        """Gộp khoảng trắng thừa trong tên khách; tên rỗng thì báo lỗi."""
        name = " ".join(str(v or "").split())
        if not name:
            raise PydanticCustomError("name_required", "Vui lòng nhập tên khách hàng")
        return name

    @field_validator("notes", "voucher_code", mode="before")
    @classmethod
    def blank_to_none(cls, v):
        """Bỏ khoảng trắng hai đầu ghi chú và mã voucher; chuỗi rỗng thì đổi thành `None`."""
        if v is None:
            return None
        v = str(v).strip()
        return v or None

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, v: Optional[str]) -> Optional[str]:
        """Ghi chú không được dài quá `NOTES_MAX_LENGTH` (200) ký tự."""
        if v and len(v) > NOTES_MAX_LENGTH:
            raise PydanticCustomError("notes_too_long", f"Ghi chú không được vượt quá {NOTES_MAX_LENGTH} ký tự")
        return v

    @model_validator(mode="after")
    def check_order_rules(self):
        """Đơn điện thoại / đặt trước phải có giờ hẹn; đơn điện thoại không được ghi đã trả tiền mặt / quẹt thẻ."""
        if self.order_type in PICKUP_REQUIRED_TYPES and self.pickup_time is None:
            raise PydanticCustomError("pickup_required", "Đơn đặt trước cần chọn giờ hẹn lấy bánh")
        if (
            self.order_type == "phone"
            and self.payment_status == "Paid"
            and self.payment_method in IN_PERSON_PAYMENT_METHODS
        ):
            raise PydanticCustomError(
                "phone_paid_in_person",
                "Đơn qua điện thoại chỉ ghi nhận đã thanh toán trước khi khách chuyển khoản hoặc trả qua ví; "
                "tiền mặt / quẹt thẻ sẽ thu khi khách đến nhận bánh",
            )
        return self

class AdminCustomerLookupOut(BaseModel):
    found: bool
    customer_id: Optional[int] = None
    recipient_name: Optional[str] = None
    phone: str
    # Khách tự đăng ký tài khoản (sẽ nhận thông báo đơn trên App / Web); False = hồ sơ do nhân viên tạo
    has_account: bool = False
    # Cảnh báo cho nhân viên khi nhận đơn qua điện thoại
    is_locked: bool = False
    lock_reason: Optional[str] = None
    order_count: int = 0
    cancelled_count: int = 0
    # Đơn chưa xong (Chờ tiếp nhận / Đang chuẩn bị / Sẵn sàng): khách có thể đang gọi để hỏi / sửa đơn cũ
    active_order_count: int = 0

class AdminVoucherCheckIn(BaseModel):
    voucher_code: str = Field(..., min_length=1)
    order_amount: Decimal = Field(..., ge=0)
    # SĐT khách để kiểm tra giới hạn lượt dùng mã theo từng khách
    recipient_phone: Optional[str] = None

class AdminVoucherCheckOut(BaseModel):
    kind: str = "promotion"
    promotion_id: Optional[int] = None
    promotion_code: str
    promotion_name: str
    description: Optional[str] = None
    discount_amount: Decimal
    final_amount: Decimal

# ===== Lọc nâng cao đơn hàng: nhận thẳng các ô của khung "Lọc nâng cao" =====
# Máy chủ ghép (order_search_service.build_where):  thời gian VÀ (mục 1 [VÀ / HOẶC] mục 2 [VÀ / HOẶC] ...)
#   - Thời gian luôn VÀ
#   - Chọn nhiều giá trị trong một mục (VD: Tiền mặt, Momo) -> HOẶC
#   - Giữa các mục còn lại -> VÀ hoặc HOẶC theo công tắc `mode`
PaymentMethod = Literal["COD", "Banking", "Momo", "Credit Card", "VNPay"]
PaymentStatus = Literal["Unpaid", "Paid", "Refunded"]
# "range" = từ ... đến ...; các phép còn lại so tổng tiền với một giá trị
CostOp = Literal["range", "=", ">", "<", ">=", "<="]

class AdminOrderFilters(BaseModel):
    # Lọc thời gian theo ngày hẹn lấy hay ngày đặt
    date_field: Literal["pickup_time", "order_date"] = "pickup_time"
    # Từ ngày / đến ngày (YYYY-MM-DD), được để trống một đầu
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    # Hình thức thanh toán: chọn nhiều = HOẶC
    methods: List[PaymentMethod] = Field(default_factory=list, max_length=5)
    # Tình trạng thanh toán: chọn nhiều = HOẶC
    pay_status: List[PaymentStatus] = Field(default_factory=list, max_length=3)
    # Mã đơn chứa chuỗi này
    code: Optional[str] = Field(None, max_length=50)
    # Đơn có ít nhất một bánh mà tên chứa chuỗi này
    product: Optional[str] = Field(None, max_length=100)
    # Tổng tiền: "range" dùng cost_from / cost_to, phép khác dùng cost_value
    cost_op: CostOp = "range"
    cost_from: Optional[Decimal] = Field(None, ge=0)
    cost_to: Optional[Decimal] = Field(None, ge=0)
    cost_value: Optional[Decimal] = Field(None, ge=0)
    # Kết hợp các mục (trừ thời gian): "all" = VÀ, "any" = HOẶC
    mode: Literal["all", "any"] = "all"

    @field_validator("date_from", "date_to", "code", "product", "cost_from", "cost_to", "cost_value", mode="before")
    @classmethod
    def blank_to_none(cls, v):
        """Ô để trống (chuỗi rỗng hoặc toàn khoảng trắng) coi như không lọc."""
        if isinstance(v, str):
            v = v.strip()
        return None if v == "" else v

    @field_validator("code")
    @classmethod
    def strip_hash(cls, v):
        """Bỏ dấu # đầu mã đơn: gõ "#DH001" cũng tìm được."""
        return (v.lstrip("#").strip() or None) if v else None

    @model_validator(mode="after")
    def check_ranges(self):
        """Khoảng ngày và khoảng tiền: đầu "từ" không được lớn hơn đầu "đến"."""
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise PydanticCustomError("date_range", "Ngày bắt đầu phải trước ngày kết thúc")
        if self.cost_from is not None and self.cost_to is not None and self.cost_from > self.cost_to:
            raise PydanticCustomError("cost_range", "Số tiền \"từ\" phải nhỏ hơn \"đến\"")
        return self

# ===== Danh sách đơn hàng phân trang ở máy chủ (màn hình Quản lý đơn hàng) =====
OrderTab = Literal["all", "Pending", "Processing", "Ready", "Completed", "Cancelled"]

class AdminOrderQueryIn(BaseModel):
    tab: OrderTab = "all"
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    # Ô tìm nhanh: mã đơn / tên / SĐT người nhận / SĐT tài khoản khách (tìm trên toàn bộ lịch sử)
    keyword: Optional[str] = Field(None, max_length=100)
    # Các ô của khung "Lọc nâng cao" (để trống hết = không lọc)
    filters: AdminOrderFilters = Field(default_factory=AdminOrderFilters)

class AdminOrderPageOut(BaseModel):
    items: List[AdminOrderOut]
    total: int                  # Số đơn của tab đang chọn
    page: int
    page_size: int
    total_pages: int
    counts: dict                # Số đơn từng tab: {"all": ..., "Pending": ..., ...}
    # True: không tìm kiếm / không chọn thời gian -> đơn Hoàn tất / Đã hủy chỉ tính các đơn xong trong hôm nay
    finished_today_only: bool
