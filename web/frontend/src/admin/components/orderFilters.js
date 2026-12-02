// Logic bộ lọc đơn hàng (không có giao diện): đổi lựa chọn của nhân viên thành điều kiện gửi lên
// POST /admin/orders/search.
//   - Giữa các mục (thời gian, thanh toán, mã đơn...)        -> VÀ   (join "and")
//   - Chọn nhiều giá trị trong một mục (Tiền mặt, Momo)      -> HOẶC (op "in" = IN (...))
//   - Một giá trị duy nhất (chỉ chọn "Chưa thanh toán")       -> =    (IN 1 phần tử = phép bằng)
//   - Khoảng "từ ... đến ..."                                -> >= VÀ <=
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
  costFrom: "",
  costTo: "",
};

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
export function dateRange(f, now = new Date()) {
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
export function dateLabel(f) {
  const range = dateRange(f);
  if (!range) return "";
  const preset = DATE_PRESETS.find((p) => p.key === f.datePreset);
  return `${DATE_FIELDS[f.dateField]}: ${f.datePreset === "custom" ? rangeText(range[0], range[1], dmy) : preset.label}`;
}
export const payLabel = (f) => [...labelsOf(METHOD_OPTIONS, f.methods), ...labelsOf(PAY_STATUS_OPTIONS, f.payStatus)].join(", ");
export function moreLabel(f) {
  const parts = [];
  const code = f.code.trim().replace(/^#/, "");
  if (code) parts.push(`Mã ${code}`);
  if (f.product.trim()) parts.push(`Bánh "${f.product.trim()}"`);
  if (f.costFrom !== "" || f.costTo !== "") parts.push(rangeText(f.costFrom, f.costTo, (v) => formatVND(v, "đ")));
  return parts.join(" · ");
}
export const describeFilters = (f) => [dateLabel(f), payLabel(f), moreLabel(f)].filter(Boolean).join(" · ");

// Lỗi nhập liệu để hiện ngay trong ô chọn ("" là hợp lệ)
export function filterError(f) {
  const range = dateRange(f);
  if (range && range[0] && range[1] && range[0] > range[1]) return "Ngày bắt đầu phải trước ngày kết thúc";
  if (f.costFrom !== "" && f.costTo !== "" && Number(f.costFrom) > Number(f.costTo)) return "Số tiền \"từ\" phải nhỏ hơn \"đến\"";
  if ([f.costFrom, f.costTo].some((v) => v !== "" && Number(v) < 0)) return "Số tiền không được âm";
  return "";
}

export function toConditions(f) {
  const conds = [];
  const add = (field, op, value) => conds.push({ join: "and", field, op, value });

  const range = dateRange(f);
  if (range?.[0]) add(f.dateField, ">=", range[0]);
  if (range?.[1]) add(f.dateField, "<=", range[1]);
  if (f.methods.length) add("payment_method", "in", f.methods);
  if (f.payStatus.length) add("payment_status", "in", f.payStatus);
  const code = f.code.trim().replace(/^#/, "");
  if (code) add("order_code", "contains", code);
  if (f.product.trim()) add("product_name", "contains", f.product.trim());
  if (f.costFrom !== "") add("final_cost", ">=", String(f.costFrom));
  if (f.costTo !== "") add("final_cost", "<=", String(f.costTo));
  return conds;
}

// Từng điều kiện đang lọc thành một nhãn có nút ✕: { key, label, clear: phần cần đặt lại khi bỏ nhãn }
export function activeChips(f) {
  const chips = [];
  const date = dateLabel(f);
  if (date) chips.push({ key: "date", label: date, clear: { datePreset: "", dateFrom: "", dateTo: "" } });
  if (f.methods.length) chips.push({ key: "methods", label: labelsOf(METHOD_OPTIONS, f.methods).join(" / "), clear: { methods: [] } });
  if (f.payStatus.length) chips.push({ key: "payStatus", label: labelsOf(PAY_STATUS_OPTIONS, f.payStatus).join(" / "), clear: { payStatus: [] } });
  const code = f.code.trim().replace(/^#/, "");
  if (code) chips.push({ key: "code", label: `Mã đơn: ${code}`, clear: { code: "" } });
  if (f.product.trim()) chips.push({ key: "product", label: `Có bánh: ${f.product.trim()}`, clear: { product: "" } });
  if (f.costFrom !== "" || f.costTo !== "") {
    chips.push({ key: "cost", label: `Tổng tiền ${rangeText(f.costFrom, f.costTo, (v) => formatVND(v, "đ"))}`, clear: { costFrom: "", costTo: "" } });
  }
  return chips;
}
