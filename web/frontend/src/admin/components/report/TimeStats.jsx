// Mục "Top 3 sản phẩm bán chạy theo ngày / tháng / quý / năm": biểu đồ cột + bảng thu - chi (ẩn sau nút)
import { useState } from "react";
import ColumnChart from "./ColumnChart";
import { DataTableToggle, EmptyRow } from "./ReportControls";
import { CHART_COLORS, count, groupLabel, money, shortPeriod } from "./reportFormat";

const TOP_SERIES = [
  { key: "top1", label: "Top 1 (bán chạy nhất kỳ)", color: CHART_COLORS.pink },
  { key: "top2", label: "Top 2", color: CHART_COLORS.orange },
  { key: "top3", label: "Top 3", color: CHART_COLORS.blue },
];

function PeriodTip({ row }) {
  const profit = Number(row.profit);
  return (
    <>
      <b>{row.label}</b>
      {row.top_products.length === 0 && <span>Chưa bán được bánh nào</span>}
      {row.top_products.map((p, idx) => (
        <span key={p.product_id}>
          <i className="trend-swatch" style={{ background: TOP_SERIES[idx].color }} />
          {p.name}: {money(p.amount)} ({count(p.quantity)} cái)
        </span>
      ))}
      <hr />
      <span>Thu: {money(row.revenue)}</span>
      <span>Chi: {money(row.expense)}</span>
      <span className={profit < 0 ? "neg" : ""}>Lợi nhuận: {money(profit)}</span>
      <span>{count(row.invoice_count)} hóa đơn</span>
    </>
  );
}

function TimeTable({ rows, loading, onSelect }) {
  const totals = rows.reduce(
    (t, r) => ({
      invoice_count: t.invoice_count + r.invoice_count,
      revenue: t.revenue + Number(r.revenue),
      import_count: t.import_count + r.import_count,
      expense: t.expense + Number(r.expense),
      profit: t.profit + Number(r.profit),
    }),
    { invoice_count: 0, revenue: 0, import_count: 0, expense: 0, profit: 0 },
  );
  return (
    <div className="admin-table-clean-wrapper report-table-scroll">
      <table className="admin-table-clean report-table">
        <thead>
          <tr>
            <th>Thời gian</th>
            <th className="num">Số hóa đơn</th>
            <th className="num">Tổng thu</th>
            <th className="num">Số phiếu nhập</th>
            <th className="num">Tổng chi</th>
            <th className="num">Lợi nhuận</th>
            <th>Top 3 sản phẩm</th>
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 && <EmptyRow colSpan={7} loading={loading} />}
          {rows.map((r) => (
            <tr
              key={r.label}
              className="is-clickable"
              tabIndex={0}
              title={`Xem chi tiết ${r.label}`}
              onClick={() => onSelect(r)}
              onKeyDown={(e) => e.key === "Enter" && onSelect(r)}
            >
              <td style={{ fontWeight: "700", color: "#1e293b" }}>{r.label}</td>
              <td className="num">{r.invoice_count}</td>
              <td className="num">{money(r.revenue)}</td>
              <td className="num">{r.import_count}</td>
              <td className="num">{money(r.expense)}</td>
              <td className={`num ${Number(r.profit) < 0 ? "neg" : "strong"}`}>{money(r.profit)}</td>
              <td className="trend-top-cell">
                {r.top_products?.length ? r.top_products.map((p, idx) => `${idx + 1}. ${p.name}`).join(" · ") : "—"}
              </td>
            </tr>
          ))}
        </tbody>
        {rows.length > 0 && (
          <tfoot>
            <tr>
              <td>Tổng cộng</td>
              <td className="num">{totals.invoice_count}</td>
              <td className="num">{money(totals.revenue)}</td>
              <td className="num">{totals.import_count}</td>
              <td className="num">{money(totals.expense)}</td>
              <td className={`num ${totals.profit < 0 ? "neg" : ""}`}>{money(totals.profit)}</td>
              <td></td>
            </tr>
          </tfoot>
        )}
      </table>
    </div>
  );
}

// rows: report.by_time; group: day | month | quarter | year; onSelect(row): mở chi tiết một kỳ
export default function TimeStats({ rows, group, loading, onSelect }) {
  const [showTable, setShowTable] = useState(false);
  const items = rows.map((r) => ({
    key: r.label,
    label: r.label,
    short: shortPeriod(group, r.label),
    values: [0, 1, 2].map((i) => Number(r.top_products?.[i]?.amount || 0)),
    row: r,
  }));
  const unit = groupLabel(group);

  return (
    <>
      <ColumnChart
        items={items}
        series={TOP_SERIES}
        loading={loading}
        emptyText="Chưa bán được bánh nào trong khoảng thời gian này."
        renderTip={(item) => <PeriodTip row={item.row} />}
        onSelect={(item) => onSelect(item.row)}
        notes={[
          `Mỗi ${unit} có 3 cột là 3 sản phẩm có tiền bán cao nhất của ${unit} đó (tiền bánh = đơn giá × số lượng, trước voucher).`,
          "Trục dọc: tiền bánh (tr = triệu đồng, k = nghìn đồng). Rê chuột vào cột để xem tên bánh, thu – chi – lợi nhuận của kỳ.",
        ]}
      />
      <DataTableToggle open={showTable} onToggle={() => setShowTable((v) => !v)}>
        <TimeTable rows={rows} loading={loading} onSelect={onSelect} />
      </DataTableToggle>
    </>
  );
}
