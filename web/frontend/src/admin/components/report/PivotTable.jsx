// Bảng thống kê chéo: mỗi dòng một nhân viên / khách hàng / sản phẩm, mỗi cột một kỳ.
// highlightCol: vị trí cột kỳ được tô đậm (cột đang dùng để xếp hạng), bỏ trống = không tô
// onSelect(row): bấm (hoặc Enter) vào một dòng để mở chi tiết; selectedKey: khóa dòng đang mở chi tiết
// compact: bảng hẹp đặt cạnh biểu đồ — hạng + tên + (danh mục / SĐT · số lượng) gộp vào một ô, đầu cột kỳ dùng `shortColumns`
import { EmptyRow } from "./ReportControls";
import { money } from "./reportFormat";

export default function PivotTable({ data, nameLabel, subLabel, countLabel, loading, highlightCol = -1, onSelect, selectedKey, compact = false, shortColumns }) {
  const hl = (i) => (i === highlightCol ? "is-highlight" : "");
  const colSpan = data.columns.length + (compact ? 2 : 5);
  const count = (v) => Number(v || 0).toLocaleString("vi-VN");
  const rowProps = (r) =>
    onSelect
      ? {
          className: `is-clickable ${r.key === selectedKey ? "is-selected" : ""}`,
          tabIndex: 0,
          title: `Xem chi tiết ${r.name}`,
          onClick: () => onSelect(r),
          onKeyDown: (e) => e.key === "Enter" && onSelect(r),
        }
      : {};

  return (
    <div className={`admin-table-clean-wrapper report-table-scroll ${compact ? "is-compact" : ""}`}>
      <table className={`admin-table-clean report-table ${compact ? "report-table-compact" : ""}`}>
        <thead>
          <tr>
            {!compact && <th style={{ width: "44px" }}>STT</th>}
            <th>{nameLabel}</th>
            {!compact && <th>{subLabel}</th>}
            {data.columns.map((c, i) => (
              <th key={c} className={`num ${hl(i)}`} title={c}>{compact && shortColumns ? shortColumns[i] : c}</th>
            ))}
            <th className="num">Tổng cộng</th>
            {!compact && <th className="num">{countLabel}</th>}
          </tr>
        </thead>
        <tbody>
          {data.rows.length === 0 && <EmptyRow colSpan={colSpan} loading={loading} />}
          {data.rows.map((r, idx) => (
            <tr key={r.key ?? `${idx}-${r.name}`} {...rowProps(r)}>
              {compact ? (
                <td className="pivot-name">
                  <b title={r.name}>{idx + 1}. {r.name}</b>
                  <small>{r.sub || "—"} · {countLabel}: {count(r.count)}</small>
                </td>
              ) : (
                <>
                  <td>{idx + 1}</td>
                  <td style={{ fontWeight: "700", color: "#1e293b" }}>{r.name}</td>
                  <td style={{ color: "#64748b" }}>{r.sub || "—"}</td>
                </>
              )}
              {r.values.map((v, i) => (
                <td key={data.columns[i]} className={`num ${Number(v) ? "" : "muted"} ${hl(i)}`}>
                  {Number(v) ? money(v) : "—"}
                </td>
              ))}
              <td className="num strong">{money(r.total)}</td>
              {!compact && <td className="num">{count(r.count)}</td>}
            </tr>
          ))}
        </tbody>
        {data.rows.length > 0 && (
          <tfoot>
            <tr>
              {compact ? (
                <td className="pivot-name">
                  Tổng cộng
                  <small>{countLabel}: {count(data.count)}</small>
                </td>
              ) : (
                <>
                  <td></td>
                  <td colSpan="2">Tổng cộng</td>
                </>
              )}
              {data.column_totals.map((v, i) => (
                <td key={data.columns[i]} className={`num ${hl(i)}`}>{money(v)}</td>
              ))}
              <td className="num">{money(data.total)}</td>
              {!compact && <td className="num">{count(data.count)}</td>}
            </tr>
          </tfoot>
        )}
      </table>
    </div>
  );
}
