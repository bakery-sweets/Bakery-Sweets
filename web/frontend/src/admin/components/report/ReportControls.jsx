// Các khối giao diện nhỏ dùng chung của trang Báo cáo doanh thu: khung mục, tab, bộ lọc ngày / năm, thẻ số liệu
import { toLocalDateInput } from "../../../utils/format";
import { rangeError } from "./reportFilters";

// detail: khung chi tiết (form chính - form phụ) của dòng vừa bấm, hiện bên phải nội dung của mục
export function Section({ title, subtitle, actions, detail, children }) {
  return (
    <div className="admin-card-box">
      <div className="admin-card-box-header">
        <div className="card-title-group">
          <h3>{title}</h3>
          <p>{subtitle}</p>
        </div>
        {actions}
      </div>
      <div className={`report-split ${detail ? "has-detail" : ""}`}>
        <div className="report-split-main">{children}</div>
        {detail}
      </div>
    </div>
  );
}

export function GroupTabs({ items, value, onChange }) {
  return (
    <div className="report-group-tabs">
      {items.map((g) => (
        <button key={g.key} type="button" onClick={() => onChange(g.key)} className={`tab-pill-btn ${value === g.key ? "active" : ""}`}>
          {g.label}
        </button>
      ))}
    </div>
  );
}

// Bộ lọc khoảng ngày đặt ngay trong bảng mà nó áp dụng
export function DateRangeFilter({ from, to, onChange, extraError }) {
  const error = rangeError(from, to) || extraError;
  return (
    <div className="report-filter-row">
      <label>
        Từ ngày
        <input type="date" value={from} max={to || undefined} onChange={(e) => onChange(e.target.value, to)} />
      </label>
      <label>
        Đến ngày
        <input type="date" value={to} min={from || undefined} onChange={(e) => onChange(from, e.target.value)} />
      </label>
      {error && <span className="report-filter-error">{error}</span>}
    </div>
  );
}

export function YearFilter({ value, years, onChange }) {
  return (
    <div className="report-filter-row">
      <label>
        Năm
        <select value={value} onChange={(e) => onChange(Number(e.target.value))}>
          {years.map((y) => (
            <option key={y} value={y}>{y}</option>
          ))}
        </select>
      </label>
    </div>
  );
}

// Chọn nhanh khoảng ngày cho bộ lọc chung
const DATE_PRESETS = [
  { key: "today", label: "Hôm nay", range: (now) => [now, now] },
  { key: "7d", label: "7 ngày qua", range: (now) => [new Date(now.getFullYear(), now.getMonth(), now.getDate() - 6), now] },
  { key: "month", label: "Tháng này", range: (now) => [new Date(now.getFullYear(), now.getMonth(), 1), now] },
  { key: "year", label: "Năm nay", range: (now) => [new Date(now.getFullYear(), 0, 1), now] },
];
const presetRange = (p) => p.range(new Date()).map(toLocalDateInput);

export function RangePresets({ from, to, onChange }) {
  return (
    <div className="report-group-tabs">
      {DATE_PRESETS.map((p) => {
        const [pFrom, pTo] = presetRange(p);
        return (
          <button
            key={p.key}
            type="button"
            className={`tab-pill-btn ${pFrom === from && pTo === to ? "active" : ""}`}
            onClick={() => onChange(pFrom, pTo)}
          >
            {p.label}
          </button>
        );
      })}
    </div>
  );
}

export function KpiTile({ label, value, note, icon, tone }) {
  return (
    <div className={`report-kpi ${tone || ""}`}>
      <div className="report-kpi-label">
        <ion-icon name={icon}></ion-icon>
        <span>{label}</span>
      </div>
      <div className="report-kpi-value">{value}</div>
      {note && <div className="report-kpi-note">{note}</div>}
    </div>
  );
}

// Nút "Xem bảng số liệu": bảng ẩn mặc định, bấm mới hiện (giống phần Top 3 sản phẩm)
export function DataTableToggle({ open, onToggle, children }) {
  return (
    <>
      <button type="button" className="report-more-btn" aria-expanded={open} onClick={onToggle}>
        <ion-icon name="list-outline"></ion-icon>
        {open ? "Ẩn bảng số liệu" : "Xem bảng số liệu"}
        <ion-icon name={open ? "chevron-up-outline" : "chevron-down-outline"}></ion-icon>
      </button>
      {open && <div className="report-time-table">{children}</div>}
    </>
  );
}

export function EmptyRow({ colSpan, loading }) {
  return (
    <tr>
      <td colSpan={colSpan} style={{ textAlign: "center", color: "#8c9ba5" }}>
        {loading ? "Đang tải..." : "Chưa có hóa đơn trong khoảng thời gian này."}
      </td>
    </tr>
  );
}
