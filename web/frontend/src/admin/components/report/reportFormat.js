// Định dạng số liệu dùng chung cho trang Báo cáo doanh thu (không có giao diện)
import { formatVND } from "../../../utils/format";

export const TIME_GROUPS = [
  { key: "day", label: "Ngày" },
  { key: "month", label: "Tháng" },
  { key: "quarter", label: "Quý" },
  { key: "year", label: "Năm" },
];
export const groupLabel = (key) => TIME_GROUPS.find((g) => g.key === key)?.label.toLowerCase() || "";
export const groupTitle = (key) => TIME_GROUPS.find((g) => g.key === key)?.label || "";

// "2026-10-28" -> "28/10/2026" (không qua Date để khỏi lệch múi giờ)
export const dmy = (s) => (s ? s.split("-").reverse().join("/") : "—");
export const money = (v) => formatVND(v, " đ");
export const count = (v) => Number(v || 0).toLocaleString("vi-VN");
export const percent = (v, total) =>
  total ? `${((v / total) * 100).toLocaleString("vi-VN", { maximumFractionDigits: 1 })}%` : "0%";

// "2026-10-28T14:05:00" -> "14:05 28/10/2026"
export const dateTime = (s) => {
  if (!s) return "—";
  const [d, t = ""] = s.split("T");
  return `${t.slice(0, 5)} ${dmy(d)}`.trim();
};

// Nhãn trục ngang ngắn gọn: "Tháng 01/2026" -> "T1", "Quý 2/2026" -> "Q2", "Năm 2026" -> "2026", "05/10/2026" -> "05/10"
export const shortPeriod = (group, label) => {
  const n = label.match(/\d+/g) || [label];
  if (group === "day") return `${n[0]}/${n[1]}`;
  if (group === "month") return `T${Number(n[0])}`;
  if (group === "quarter") return `Q${n[0]}`;
  return n[0];
};

// Trục dọc: 1.500.000 -> "1,5 tr"
export const compactMoney = (v) => {
  const fmt = (x, unit) => `${x.toLocaleString("vi-VN", { maximumFractionDigits: 1 })}${unit}`;
  if (v >= 1e9) return fmt(v / 1e9, " tỷ");
  if (v >= 1e6) return fmt(v / 1e6, " tr");
  if (v >= 1e3) return fmt(v / 1e3, "k");
  return fmt(v, "");
};

// Bước chia trục dọc "đẹp": 1, 2, 2.5, 5, 10 x 10^n
export const niceStep = (raw) => {
  const pow = 10 ** Math.floor(Math.log10(raw));
  const f = raw / pow;
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * pow;
};

// Khoảng ngày [từ, đến] (YYYY-MM-DD) của cả năm (quarter = 0) hoặc của một quý
const pad = (n) => String(n).padStart(2, "0");
export function quarterRange(year, quarter) {
  if (!quarter) return [`${year}-01-01`, `${year}-12-31`];
  const lastDay = new Date(year, quarter * 3, 0).getDate();
  return [`${year}-${pad(quarter * 3 - 2)}-01`, `${year}-${pad(quarter * 3)}-${pad(lastDay)}`];
}

// Màu cột dùng chung (khớp biến màu trong Statistical.css)
export const CHART_COLORS = {
  pink: "#de5d7c",
  orange: "#f2a65a",
  blue: "#5b8def",
  green: "#22a06b",
  purple: "#9b6bd6",
};

// Màu lần lượt cho các series của biểu đồ nhiều cột (Top 1, Top 2, ...).
// Cam đậm hơn CHART_COLORS.orange để 5 màu đủ tách nhau (kể cả người mù màu) và không chìm trên nền trắng
export const SERIES_COLORS = [CHART_COLORS.pink, "#e08a2e", CHART_COLORS.blue, CHART_COLORS.green, CHART_COLORS.purple];
