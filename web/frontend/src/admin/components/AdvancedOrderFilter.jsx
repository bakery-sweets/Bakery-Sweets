import { Fragment, useState } from "react";
import {
  COST_OPS,
  DATE_FIELDS,
  DATE_PRESETS,
  EMPTY_FILTERS,
  METHOD_OPTIONS,
  MODES,
  PAY_STATUS_OPTIONS,
  activeChips,
  chipJoinWord,
  filterError,
} from "./orderFilters";

// Khung "Lọc nâng cao" của trang đơn hàng (chỉ giữ lựa chọn; trang danh sách gửi điều kiện lên POST /admin/orders/query).
//  - Mở khung: mọi lựa chọn chỉ nằm trong bản nháp, bấm "Áp dụng" mới lọc.
//    Đóng khung bằng ✕ mà không áp dụng thì bỏ các lựa chọn vừa chọn.
//  - Thời gian luôn VÀ. Các mục còn lại nối VÀ / HOẶC theo công tắc "Kết hợp các mục".
//  - Chọn nhiều giá trị trong một mục (VD: Tiền mặt + Chuyển khoản) là HOẶC.
//  - Tổng tiền: chọn "Bằng / Lớn hơn / Nhỏ hơn / Lớn hơn hoặc bằng / Nhỏ hơn hoặc bằng" một số tiền,
//    hoặc "Trong khoảng" từ ... đến ... (>= VÀ <=).
//  - Đóng khung khi đang lọc: hiện các nhãn "Hẹn lấy: Hôm nay ✕"... để bỏ nhanh từng điều kiện.

const chip = { padding: "5px 12px", fontSize: "12.5px" };
const input = { height: "34px", width: "100%", padding: "0 10px", border: "1px solid #e2e8f0", borderRadius: "8px", fontSize: "13px", fontFamily: "inherit", background: "#fff", boxSizing: "border-box", minWidth: 0 };
const heading = { fontSize: "11.5px", fontWeight: "800", color: "#94a3b8", letterSpacing: "0.4px", textTransform: "uppercase", marginBottom: "10px" };
const sub = { display: "block", fontSize: "12px", fontWeight: "600", color: "#64748b", margin: "0 0 6px" };
const orHint = { fontSize: "11px", fontWeight: "700", color: "#d97706" };

const toggleIn = (list, v) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);

function Chips({ options, values, onChange }) {
  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
      {options.map((o) => (
        <button key={o.value} type="button" className={`tab-pill-btn ${values.includes(o.value) ? "active" : ""}`} style={chip} aria-pressed={values.includes(o.value)} onClick={() => onChange(toggleIn(values, o.value))}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

function Range({ type, from, to, onFrom, onTo, label }) {
  const num = type === "number";
  return (
    <div style={{ display: "grid", gridTemplateColumns: "1fr 10px 1fr", gap: "6px", alignItems: "center" }}>
      <input type={type} min={num ? "0" : undefined} step={num ? "1000" : undefined} placeholder="Từ" value={from} onChange={(e) => onFrom(e.target.value)} style={input} aria-label={`${label} từ`} />
      <span style={{ color: "#94a3b8", textAlign: "center" }}>–</span>
      <input type={type} min={num ? "0" : from || undefined} step={num ? "1000" : undefined} placeholder="Đến" value={to} onChange={(e) => onTo(e.target.value)} style={input} aria-label={`${label} đến`} />
    </div>
  );
}

export default function AdvancedOrderFilter({ open, onClose, filters, onApply, resultCount }) {
  const [draft, setDraft] = useState(filters);
  const set = (patch) => setDraft((d) => ({ ...d, ...patch }));

  // Mở khung: bắt đầu từ bộ lọc đang áp dụng
  const [lastOpen, setLastOpen] = useState(open);
  if (open !== lastOpen) {
    setLastOpen(open);
    if (open) setDraft(filters);
  }

  const error = filterError(draft);
  const dirty = JSON.stringify(draft) !== JSON.stringify(filters);
  const apply = (f) => {
    if (filterError(f)) return;
    onApply(f);
    onClose();
  };
  const applied = activeChips(filters);
  const costOp = draft.costOp || "range";

  return (
    <>
      {open && (
        <div style={{ border: "1px solid #f1f2f4", background: "#fafbfc", borderRadius: "14px", padding: "16px 18px", marginBottom: "16px" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
            <span style={{ fontWeight: "800", color: "#1e293b", fontSize: "14.5px" }}>Lọc nâng cao</span>
            <button type="button" onClick={onClose} aria-label="Đóng" style={{ border: "none", background: "transparent", color: "#94a3b8", fontSize: "20px", cursor: "pointer", lineHeight: 1 }}>
              <ion-icon name="close-outline"></ion-icon>
            </button>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: "18px 28px" }}>
            <section>
              <div style={heading}>Thời gian</div>
              <div style={{ display: "flex", gap: "6px", marginBottom: "10px" }}>
                {Object.entries(DATE_FIELDS).map(([field, text]) => (
                  <button key={field} type="button" className={`tab-pill-btn ${draft.dateField === field ? "active" : ""}`} style={chip} onClick={() => set({ dateField: field })}>
                    Ngày {text.toLowerCase()}
                  </button>
                ))}
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
                {DATE_PRESETS.map((p) => (
                  <button key={p.key} type="button" className={`tab-pill-btn ${draft.datePreset === p.key ? "active" : ""}`} style={chip} onClick={() => set({ datePreset: draft.datePreset === p.key ? "" : p.key })}>
                    {p.label}
                  </button>
                ))}
              </div>
              {draft.datePreset === "custom" && (
                <div style={{ marginTop: "10px" }}>
                  <Range type="date" label="Ngày" from={draft.dateFrom} to={draft.dateTo} onFrom={(v) => set({ dateFrom: v })} onTo={(v) => set({ dateTo: v })} />
                </div>
              )}
            </section>

            <section>
              <div style={heading}>Thanh toán</div>
              <span style={sub}>Hình thức <span style={orHint}>(chọn nhiều = HOẶC)</span></span>
              <Chips options={METHOD_OPTIONS} values={draft.methods} onChange={(methods) => set({ methods })} />
              <span style={{ ...sub, marginTop: "12px" }}>Tình trạng <span style={orHint}>(chọn nhiều = HOẶC)</span></span>
              <Chips options={PAY_STATUS_OPTIONS} values={draft.payStatus} onChange={(payStatus) => set({ payStatus })} />
            </section>

            <section>
              <div style={heading}>Khác</div>
              <span style={sub}>Mã đơn</span>
              <input type="text" placeholder="Nhập mã hoặc một phần mã" value={draft.code} onChange={(e) => set({ code: e.target.value.toUpperCase() })} onKeyDown={(e) => e.key === "Enter" && apply(draft)} style={input} />
              <span style={{ ...sub, marginTop: "10px" }}>Đơn có bánh</span>
              <input type="text" placeholder="VD: Tiramisu" value={draft.product} onChange={(e) => set({ product: e.target.value })} onKeyDown={(e) => e.key === "Enter" && apply(draft)} style={input} />
              <span style={{ ...sub, marginTop: "10px" }}>Tổng tiền (đ)</span>
              <div style={{ display: "grid", gap: "6px" }}>
                <select value={costOp} onChange={(e) => set({ costOp: e.target.value })} style={{ ...input, fontWeight: "600" }} aria-label="Phép so sánh tổng tiền">
                  {COST_OPS.map((o) => (
                    <option key={o.value} value={o.value}>{o.label}</option>
                  ))}
                </select>
                {costOp === "range" ? (
                  <Range type="number" label="Tổng tiền" from={draft.costFrom} to={draft.costTo} onFrom={(v) => set({ costFrom: v })} onTo={(v) => set({ costTo: v })} />
                ) : (
                  <input type="number" min="0" step="1000" placeholder="VD: 500000" value={draft.costValue} onChange={(e) => set({ costValue: e.target.value })} onKeyDown={(e) => e.key === "Enter" && apply(draft)} style={input} aria-label="Số tiền" />
                )}
              </div>
            </section>
          </div>

          <div style={{ display: "flex", justifyContent: "flex-end", alignItems: "center", gap: "8px", marginTop: "16px", paddingTop: "14px", borderTop: "1px solid #eef0f3", flexWrap: "wrap" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap", marginRight: "auto", fontSize: "12px", color: "#64748b" }}>
              <span style={{ fontSize: "12.5px", fontWeight: "700", color: "#334155" }}>Kết hợp các mục</span>
              {MODES.map((m) => (
                <button key={m.key} type="button" className={`tab-pill-btn ${(draft.mode || "all") === m.key ? "active" : ""}`} style={{ ...chip, fontWeight: "800", minWidth: "60px" }} aria-pressed={(draft.mode || "all") === m.key} onClick={() => set({ mode: m.key })}>
                  {m.label}
                </button>
              ))}
              <span>· Thời gian luôn <b style={{ color: "#334155" }}>VÀ</b> · Chọn nhiều trong một mục: <b style={{ color: "#d97706" }}>HOẶC</b></span>
            </div>
            {error ? (
              <span style={{ fontSize: "12.5px", color: "#e11d48", fontWeight: "600" }}>{error}</span>
            ) : dirty ? (
              <span style={{ fontSize: "12.5px", color: "#d97706", fontWeight: "600" }}>Có thay đổi chưa áp dụng — bấm "Áp dụng" để lọc</span>
            ) : null}
            <button type="button" className="btn-pill-outline" onClick={() => setDraft(EMPTY_FILTERS)}>
              Bỏ chọn tất cả
            </button>
            <button type="button" className="btn-pill-primary" disabled={Boolean(error)} onClick={() => apply(draft)}>
              <ion-icon name="checkmark-outline"></ion-icon>
              <span>Áp dụng</span>
            </button>
          </div>
        </div>
      )}

      {!open && applied.length > 0 && (
        <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap", marginBottom: "14px", fontSize: "12.5px", color: "#64748b" }}>
          <span style={{ fontWeight: "700" }}>Đang lọc:</span>
          {applied.map((c, i) => (
            <Fragment key={c.key}>
              {i > 0 && (
                <span style={{ fontSize: "11px", fontWeight: "800", color: chipJoinWord(filters, applied, i) === "HOẶC" ? "#d97706" : "#94a3b8" }}>
                  {chipJoinWord(filters, applied, i)}
                </span>
              )}
              <span className="badge-pill pink" style={{ display: "inline-flex", alignItems: "center", gap: "4px", fontSize: "12px", fontWeight: "700" }}>
                {c.label}
                <button type="button" aria-label={`Bỏ lọc ${c.label}`} onClick={() => onApply({ ...filters, ...c.clear })} style={{ border: "none", background: "none", padding: 0, cursor: "pointer", color: "inherit", display: "inline-flex" }}>
                  <ion-icon name="close-circle"></ion-icon>
                </button>
              </span>
            </Fragment>
          ))}
          {resultCount != null && <span>— <strong style={{ color: "#1e293b" }}>{resultCount}</strong> đơn khớp</span>}
          <button type="button" onClick={() => onApply(EMPTY_FILTERS)} style={{ border: "none", background: "none", color: "#db2777", fontWeight: "700", cursor: "pointer", fontSize: "12.5px", padding: 0 }}>
            Xóa lọc
          </button>
        </div>
      )}
    </>
  );
}
