// Biểu đồ cột dùng chung của trang Báo cáo doanh thu (cùng kiểu với biểu đồ Top 3 sản phẩm theo kỳ).
//   items : [{ key, label, short, values: [số theo từng series] }]  — mỗi item là một cột (hoặc nhóm cột)
//   series: [{ key, label, color }]                                  — mỗi series là một màu cột, liệt kê ở chú thích
//   onSelect(item): bấm (hoặc Enter) vào cột để mở chi tiết; không truyền thì cột chỉ để xem
//   renderTip(item): nội dung khung rê chuột; mặc định là tên cột + giá trị từng series
//   notes : các dòng giải thích in dưới chú thích màu
import { compactMoney, money, niceStep } from "./reportFormat";
import "./ColumnChart.css";

const MAX_X_LABELS = 16;

function DefaultTip({ item, series }) {
  return (
    <>
      <b>{item.label}</b>
      {series.map((s, i) => (
        <span key={s.key}>
          <i className="trend-swatch" style={{ background: s.color }} />
          {s.label}: {money(item.values[i] || 0)}
        </span>
      ))}
    </>
  );
}

export function ChartLegend({ series, notes = [], clickable }) {
  return (
    <div className="chart-legend">
      <div className="chart-legend-title">Chú thích</div>
      <div className="chart-legend-items">
        {series.map((s) => (
          <span key={s.key}>
            <i className="trend-swatch" style={{ background: s.color }} />
            {s.label}
          </span>
        ))}
      </div>
      <ul className="chart-legend-notes">
        {notes.map((n) => (
          <li key={n}>{n}</li>
        ))}
        {clickable && <li>Bấm vào một cột / dòng (hoặc chọn bằng phím Tab rồi nhấn Enter) để mở chi tiết và danh sách hóa đơn.</li>}
      </ul>
    </div>
  );
}

export default function ColumnChart({
  items,
  series,
  loading,
  emptyText = "Chưa có dữ liệu trong khoảng thời gian này.",
  onSelect,
  selectedKey,
  renderTip,
  notes,
  height = 240,
  colWidth = 36,
  wideLabels = false,
}) {
  const max = Math.max(0, ...items.flatMap((d) => d.values.map(Number)));
  if (max === 0) {
    return <div className="product-chart-empty">{loading ? "Đang tải..." : emptyText}</div>;
  }

  const step = niceStep(max / 4);
  const top = step * Math.ceil(max / step);
  const ticks = Array.from({ length: Math.round(top / step) + 1 }, (_, i) => i * step);
  const pct = (v) => `${(Number(v) / top) * 100}%`;
  // Nhiều cột (xem theo ngày) thì thưa nhãn trục ngang để không chồng chữ
  const every = wideLabels ? 1 : Math.ceil(items.length / MAX_X_LABELS);
  const select = (item) => onSelect && onSelect(item);

  return (
    <div className={`trend-chart column-chart ${loading ? "is-loading" : ""}`} style={{ "--trend-h": `${height}px` }}>
      <div className="trend-body">
        <div className="trend-yaxis">
          {ticks.map((t) => (
            <span key={t} style={{ bottom: pct(t) }}>{compactMoney(t)}</span>
          ))}
        </div>
        <div className="trend-scroll">
          <div className="trend-plot" style={{ minWidth: `${items.length * colWidth}px` }}>
            <div className="trend-grid">
              {ticks.map((t) => (
                <span key={t} style={{ bottom: pct(t) }} />
              ))}
            </div>
            {items.map((d, i) => (
              <div
                key={d.key}
                className={`trend-col ${onSelect ? "is-clickable" : ""} ${selectedKey === d.key ? "is-selected" : ""}`}
                style={{ minWidth: `${colWidth}px` }}
                tabIndex={0}
                role={onSelect ? "button" : undefined}
                aria-label={onSelect ? `Xem chi tiết ${d.label}` : d.label}
                onClick={() => select(d)}
                onKeyDown={(e) => {
                  if (onSelect && (e.key === "Enter" || e.key === " ")) {
                    e.preventDefault();
                    select(d);
                  }
                }}
              >
                <div className="trend-bars">
                  {series.map((s, idx) => (
                    <span key={s.key} className="trend-bar" style={{ height: pct(d.values[idx] || 0), background: s.color }} />
                  ))}
                </div>
                <span className="trend-x" title={d.label}>{i % every === 0 ? d.short : ""}</span>
                <div className={`trend-tip ${i >= items.length / 2 ? "to-left" : ""}`} role="tooltip">
                  {renderTip ? renderTip(d) : <DefaultTip item={d} series={series} />}
                  {onSelect && <em className="trend-tip-hint">Bấm để xem chi tiết</em>}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
      <ChartLegend series={series} notes={notes} clickable={!!onSelect} />
    </div>
  );
}
