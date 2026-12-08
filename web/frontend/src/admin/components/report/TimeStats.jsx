// Mục "Thu – Chi – Lợi nhuận theo ngày / tháng / quý / năm": bảng bên trái + biểu đồ 2 cột Thu / Chi mỗi kỳ bên phải.
// Lợi nhuận có thể âm nên không vẽ thành cột; số cụ thể nằm ở bảng và khung rê chuột.
// Bấm một dòng của bảng hoặc một nhóm cột để mở chi tiết kỳ đó ở khung bên cạnh.
import ColumnChart from "./ColumnChart";
import { EmptyRow } from "./ReportControls";
import { CHART_COLORS, count, groupLabel, money, shortPeriod } from "./reportFormat";

const SERIES = [
  { key: "revenue", label: "Tổng thu (tiền hóa đơn)", color: CHART_COLORS.pink },
  { key: "expense", label: "Tổng chi (nhập hàng)", color: CHART_COLORS.blue },
];

function PeriodTip({ row }) {
  const profit = Number(row.profit);
  return (
    <>
      <b>{row.label}</b>
      <span>
        <i className="trend-swatch" style={{ background: SERIES[0].color }} />
        Thu: {money(row.revenue)} ({count(row.invoice_count)} hóa đơn)
      </span>
      <span>
        <i className="trend-swatch" style={{ background: SERIES[1].color }} />
        Chi: {money(row.expense)} ({count(row.import_count)} phiếu nhập)
      </span>
      <hr />
      <span className={profit < 0 ? "neg" : ""}>Lợi nhuận: {money(profit)}</span>
    </>
  );
}

// scroll: chỉ cuộn trong khung khi xem theo ngày (nhiều dòng); tháng / quý / năm hiện hết
function TimeTable({ rows, loading, onSelect, selectedKey, scroll }) {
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
    <div className={`admin-table-clean-wrapper report-table-scroll ${scroll ? "" : "is-compact"}`}>
      <table className="admin-table-clean report-table report-table-compact">
        <thead>
          <tr>
            <th>Thời gian</th>
            <th className="num">Tổng thu</th>
            <th className="num">Tổng chi</th>
            <th className="num">Lợi nhuận</th>
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 && <EmptyRow colSpan={4} loading={loading} />}
          {rows.map((r) => (
            <tr
              key={r.label}
              className={`is-clickable ${selectedKey === r.label ? "is-selected" : ""}`}
              tabIndex={0}
              title={`Xem chi tiết ${r.label}`}
              onClick={() => onSelect(r)}
              onKeyDown={(e) => e.key === "Enter" && onSelect(r)}
            >
              <td className="pivot-name">
                <b>{r.label}</b>
              </td>
              <td className="num">
                {money(r.revenue)}
                <small className="time-sub">{count(r.invoice_count)} hóa đơn</small>
              </td>
              <td className="num">
                {money(r.expense)}
                <small className="time-sub">{count(r.import_count)} phiếu nhập</small>
              </td>
              <td className={`num ${Number(r.profit) < 0 ? "neg" : "strong"}`}>{money(r.profit)}</td>
            </tr>
          ))}
        </tbody>
        {rows.length > 0 && (
          <tfoot>
            <tr>
              <td>Tổng cộng</td>
              <td className="num">
                {money(totals.revenue)}
                <small className="time-sub">{count(totals.invoice_count)} hóa đơn</small>
              </td>
              <td className="num">
                {money(totals.expense)}
                <small className="time-sub">{count(totals.import_count)} phiếu nhập</small>
              </td>
              <td className={`num ${totals.profit < 0 ? "neg" : ""}`}>{money(totals.profit)}</td>
            </tr>
          </tfoot>
        )}
      </table>
    </div>
  );
}

// rows: report.by_time; group: day | month | quarter | year; onSelect(row): mở chi tiết một kỳ; selectedKey: kỳ đang mở
export default function TimeStats({ rows, group, loading, onSelect, selectedKey }) {
  const unit = groupLabel(group);
  const items = rows.map((r) => ({
    key: r.label,
    label: r.label,
    short: shortPeriod(group, r.label),
    values: [Number(r.revenue), Number(r.expense)],
    row: r,
  }));

  return (
    <div className="stat-split">
      <div className="stat-split-table">
        <TimeTable rows={rows} loading={loading} onSelect={onSelect} selectedKey={selectedKey} scroll={group === "day"} />
      </div>
      <div className="period-top">
        <div className="period-top-head">
          <h4>Thu – chi theo {unit}</h4>
          <p>Đơn vị VND · bấm một {unit} để xem chi tiết</p>
        </div>
        <ColumnChart
          items={items}
          series={SERIES}
          loading={loading}
          emptyText="Chưa có hóa đơn hay phiếu nhập trong khoảng thời gian này."
          renderTip={(item) => <PeriodTip row={item.row} />}
          onSelect={(item) => onSelect(item.row)}
          selectedKey={selectedKey}
          caption={`Mỗi ${unit} gồm 2 cột: tổng thu (hóa đơn hoàn tất) và tổng chi (phiếu nhập hoàn tất). Cột thu cao hơn cột chi là ${unit} có lãi.`}
        />
      </div>
    </div>
  );
}
