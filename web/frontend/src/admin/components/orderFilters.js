// Logic bộ lọc đơn hàng (không có giao diện): đổi lựa chọn của nhân viên thành điều kiện gửi lên
// POST /admin/orders/query.
//   - Thời gian luôn là phạm vi                               -> VÀ
//   - Giữa các mục còn lại (thanh toán, mã đơn, bánh, tiền)    -> VÀ hoặc HOẶC theo công tắc "Kết hợp các mục" (mode all / any)
//       VD: Tháng này + (Momo HOẶC Tổng tiền > 500000) -> pickup_time trong tháng AND (payment_method = Momo OR final_cost > 500000)
//   - Chọn nhiều giá trị trong một mục (Tiền mặt, Momo)        -> HOẶC (op "in" = IN (...))
//   - Tổng tiền: =, >, <, >=, <= một giá trị, hoặc "từ ... đến ..." (>= VÀ <=)
//   (HOẶC còn có ở ô tìm nhanh: gõ nhiều mã đơn / SĐT cách nhau dấu phẩy)
import { formatVND, PAYMENT_METHOD, PAYMENT_STATUS } from "../../utils/format";

export const EMPTY_FILTERS = {
  dateField: "pickup_time", // pickup_time: ngày hẹn lấy | order_date: ngày đặt
  datePreset: "",           // "" | today | tomorrow | yesterday | 7d | month | custom
  dateFrom: "",
  dateTo: "",
  methods: [],              // Hình thức thanh toán
  payStatus: [],            // Tình trạng thanh toán
  code: "",
  product: "",
  costOp: "range",          // "range" = từ ... đến ... | "=", ">", "<", ">=", "<=" với một giá trị
  costFrom: "",
  costTo: "",
  costValue: "",
  mode: "all",              // Kết hợp các mục (trừ thời gian): "all" = VÀ | "any" = HOẶC
};

export const MODES = [
  { key: "all", label: "VÀ" },
  { key: "any", label: "HOẶC" },
];
const modeWord = (f) => (f.mode === "any" ? "HOẶC" : "VÀ");

// Phép so sánh tổng tiền: value là phép gửi lên máy chủ, label là chữ hiện cho nhân viên
export const COST_OPS = [
  { value: "range", label: "Trong khoảng" },
  { value: "=", label: "Bằng" },
  { value: ">", label: "Lớn hơn" },
  { value: "<", label: "Nhỏ hơn" },
  { value: ">=", label: "Lớn hơn hoặc bằng" },
  { value: "<=", label: "Nhỏ hơn hoặc bằng" },
];

export const DATE_FIELDS = { pickup_time: "Hẹn lấy", order_date: "Đặt" };
export const DATE_PRESETS = [
  { key: "today", label: "Hôm nay" },
  { key: "tomorrow", label: "Ngày mai" },
  { key: "yesterday", label: "Hôm qua" },
  { key: "7d", label: "7 ngày qua" },
  { key: "month", label: "Tháng này" },
  { key: "custom", label: "Tùy chọn" },
];
export const METHOD_OPTIONS = Object.entries(PAYMENT_METHOD).map(([value, label]) => ({ value, label }));
export const PAY_STATUS_OPTIONS = Object.entries(PAYMENT_STATUS).map(([value, label]) => ({ value, label }));

// Ngày theo giờ máy (không dùng toISOString vì bị đổi sang giờ UTC)
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
const dmy = (s) => s.split("-").reverse().join("/");

// [từ ngày, đến ngày] dạng YYYY-MM-DD (một đầu có thể trống), null nếu không lọc thời gian
function dateRange(f, now = new Date()) {
  switch (f.datePreset) {
    case "today": return [iso(now), iso(now)];
    case "tomorrow": return [iso(addDays(now, 1)), iso(addDays(now, 1))];
    case "yesterday": return [iso(addDays(now, -1)), iso(addDays(now, -1))];
    case "7d": return [iso(addDays(now, -6)), iso(now)];
    case "month": return [iso(new Date(now.getFullYear(), now.getMonth(), 1)), iso(new Date(now.getFullYear(), now.getMonth() + 1, 0))];
    case "custom": return f.dateFrom || f.dateTo ? [f.dateFrom, f.dateTo] : null;
    default: return null;
  }
}

const rangeText = (from, to, fmt) =>
  from && to ? (from === to ? fmt(from) : `${fmt(from)} – ${fmt(to)}`) : from ? `từ ${fmt(from)}` : `đến ${fmt(to)}`;
const labelsOf = (options, values) => values.map((v) => options.find((o) => o.value === v)?.label || v);

// Chữ hiện trên từng nút; "" là mục chưa lọc
function dateLabel(f) {
  const range = dateRange(f);
  if (!range) return "";
  const preset = DATE_PRESETS.find((p) => p.key === f.datePreset);
  return `${DATE_FIELDS[f.dateField]}: ${f.datePreset === "custom" ? rangeText(range[0], range[1], dmy) : preset.label}`;
}

const money = (v) => formatVND(v, "đ");

// Nhãn tổng tiền: "Tổng tiền từ 200.000đ đến 300.000đ" hoặc "Tổng tiền lớn hơn 500.000đ" ("" nếu chưa nhập)
function costLabel(f) {
  if ((f.costOp || "range") === "range") {
    const parts = [f.costFrom !== "" && `từ ${money(f.costFrom)}`, f.costTo !== "" && `đến ${money(f.costTo)}`].filter(Boolean);
    return parts.length ? `Tổng tiền ${parts.join(" ")}` : "";
  }
  if (f.costValue === "" || f.costValue == null) return "";
  const op = COST_OPS.find((o) => o.value === f.costOp)?.label.toLowerCase() || f.costOp;
  return `Tổng tiền ${op} ${money(f.costValue)}`;
}

// Câu mô tả bộ lọc: "Hẹn lấy: Tháng này VÀ (Momo HOẶC Tổng tiền lớn hơn 500.000đ)"
export function describeFilters(f) {
  const chips = activeChips(f);
  const time = chips.filter((chip) => chip.key === "date").map((chip) => chip.label);
  const others = chips.filter((chip) => chip.key !== "date").map((chip) => chip.label);
  const rest = others.join(` ${modeWord(f)} `);
  const grouped = f.mode === "any" && others.length > 1 && time.length ? `(${rest})` : rest;
  return [...time, grouped].filter(Boolean).join(" VÀ ");
}

// Chữ nối đứng trước nhãn thứ i trên dòng "Đang lọc": sau nhãn thời gian luôn là VÀ, còn lại theo công tắc
export function chipJoinWord(f, chips, i) {
  return chips[i - 1].key === "date" ? "VÀ" : modeWord(f);
}

// Lỗi nhập liệu để hiện ngay trong ô chọn ("" là hợp lệ)
export function filterError(f) {
  const range = dateRange(f);
  if (range && range[0] && range[1] && range[0] > range[1]) return "Ngày bắt đầu phải trước ngày kết thúc";
  if ((f.costOp || "range") === "range") {
    if (f.costFrom !== "" && f.costTo !== "" && Number(f.costFrom) > Number(f.costTo)) return "Số tiền \"từ\" phải nhỏ hơn \"đến\"";
    if ([f.costFrom, f.costTo].some((v) => v !== "" && Number(v) < 0)) return "Số tiền không được âm";
  } else if (f.costValue !== "" && f.costValue != null && Number(f.costValue) < 0) {
    return "Số tiền không được âm";
  }
  return "";
}

const c = (field, op, value) => ({ field, op, value });

// Các mục trừ thời gian, mỗi mục một nhóm; trong nhóm luôn nối VÀ (VD: tiền từ ... VÀ đến ...)
function conditionGroups(f) {
  const groups = [];
  if (f.methods.length) groups.push([c("payment_method", "in", f.methods)]);
  if (f.payStatus.length) groups.push([c("payment_status", "in", f.payStatus)]);
  const code = f.code.trim().replace(/^#/, "");
  if (code) groups.push([c("order_code", "contains", code)]);
  if (f.product.trim()) groups.push([c("product_name", "contains", f.product.trim())]);
  const cost = [];
  if ((f.costOp || "range") === "range") {
    if (f.costFrom !== "") cost.push(c("final_cost", ">=", String(f.costFrom)));
    if (f.costTo !== "") cost.push(c("final_cost", "<=", String(f.costTo)));
  } else if (f.costValue !== "" && f.costValue != null) {
    cost.push(c("final_cost", f.costOp, String(f.costValue)));
  }
  if (cost.length) groups.push(cost);
  return groups;
}

// Dãy điều kiện phẳng gửi lên máy chủ; máy chủ tính VÀ trước HOẶC (giống SQL).
//  - VÀ:   T1 VÀ T2 VÀ A VÀ B
//  - HOẶC: chép thời gian vào từng nhánh: (T1 VÀ T2 VÀ A) HOẶC (T1 VÀ T2 VÀ B) = thời gian VÀ (A HOẶC B)
export function toConditions(f) {
  const range = dateRange(f);
  const time = [];
  if (range?.[0]) time.push(c(f.dateField, ">=", range[0]));
  if (range?.[1]) time.push(c(f.dateField, "<=", range[1]));
  const groups = conditionGroups(f);
  if (f.mode === "any" && groups.length > 1) {
    return groups.flatMap((g, gi) => [...time, ...g].map((cond, i) => ({ join: i === 0 && gi > 0 ? "or" : "and", ...cond })));
  }
  return [...time, ...groups.flat()].map((cond) => ({ join: "and", ...cond }));
}

// Từng điều kiện đang lọc thành một nhãn có nút ✕: { key, label, clear: phần cần đặt lại khi bỏ nhãn }
export function activeChips(f) {
  const chips = [];
  const date = dateLabel(f);
  if (date) chips.push({ key: "date", label: date, clear: { datePreset: "", dateFrom: "", dateTo: "" } });
  if (f.methods.length) chips.push({ key: "methods", label: labelsOf(METHOD_OPTIONS, f.methods).join(" hoặc "), clear: { methods: [] } });
  if (f.payStatus.length) chips.push({ key: "payStatus", label: labelsOf(PAY_STATUS_OPTIONS, f.payStatus).join(" hoặc "), clear: { payStatus: [] } });
  const code = f.code.trim().replace(/^#/, "");
  if (code) chips.push({ key: "code", label: `Mã đơn: ${code}`, clear: { code: "" } });
  if (f.product.trim()) chips.push({ key: "product", label: `Có bánh: ${f.product.trim()}`, clear: { product: "" } });
  const cost = costLabel(f);
  if (cost) chips.push({ key: "cost", label: cost, clear: { costFrom: "", costTo: "", costValue: "" } });
  return chips;
}
