// Bảng thống kê chéo: mỗi dòng một nhân viên / khách hàng / sản phẩm, mỗi cột một kỳ.
// highlightCol: vị trí cột kỳ được tô đậm (cột đang dùng để xếp hạng), bỏ trống = không tô
// onSelect(row): bấm (hoặc Enter) vào một dòng để mở chi tiết
import { EmptyRow } from "./ReportControls";
import { money } from "./reportFormat";

export default function PivotTable({ data, nameLabel, subLabel, countLabel, loading, highlightCol = -1, onSelect }) {
  const hl = (i) => (i === highlightCol ? "is-highlight" : "");
  const colSpan = data.columns.length + 5;
  const rowProps = (r) =>
    onSelect
      ? {
          className: "is-clickable",
          tabIndex: 0,
          title: `Xem chi tiết ${r.name}`,
          onClick: () => onSelect(r),
          onKeyDown: (e) => e.key === "Enter" && onSelect(r),
        }
      : {};

  return (
    <div className="admin-table-clean-wrapper report-table-scroll">
      <table className="admin-table-clean report-table">
        <thead>
          <tr>
            <th style={{ width: "44px" }}>STT</th>
            <th>{nameLabel}</th>
            <th>{subLabel}</th>
            {data.columns.map((c, i) => (
              <th key={c} className={`num ${hl(i)}`}>{c}</th>
            ))}
            <th className="num">Tổng cộng</th>
            <th className="num">{countLabel}</th>
          </tr>
        </thead>
        <tbody>
          {data.rows.length === 0 && <EmptyRow colSpan={colSpan} loading={loading} />}
          {data.rows.map((r, idx) => (
            <tr key={r.key ?? `${idx}-${r.name}`} {...rowProps(r)}>
              <td>{idx + 1}</td>
              <td style={{ fontWeight: "700", color: "#1e293b" }}>{r.name}</td>
              <td style={{ color: "#64748b" }}>{r.sub || "—"}</td>
              {r.values.map((v, i) => (
                <td key={data.columns[i]} className={`num ${Number(v) ? "" : "muted"} ${hl(i)}`}>
                  {Number(v) ? money(v) : "—"}
                </td>
              ))}
              <td className="num strong">{money(r.total)}</td>
              <td className="num">{r.count.toLocaleString("vi-VN")}</td>
            </tr>
          ))}
        </tbody>
        {data.rows.length > 0 && (
          <tfoot>
            <tr>
              <td></td>
              <td colSpan="2">Tổng cộng</td>
              {data.column_totals.map((v, i) => (
                <td key={data.columns[i]} className={`num ${hl(i)}`}>{money(v)}</td>
              ))}
              <td className="num">{money(data.total)}</td>
              <td className="num">{data.count.toLocaleString("vi-VN")}</td>
            </tr>
          </tfoot>
        )}
      </table>
    </div>
  );
}
