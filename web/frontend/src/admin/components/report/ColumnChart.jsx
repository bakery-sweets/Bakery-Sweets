// Biểu đồ cột dùng chung của trang Báo cáo doanh thu (thu – chi theo kỳ, top N theo kỳ, khung chi tiết).
//   items  : [{ key, label, short, values: [số theo từng series] }] — mỗi item là một nhóm cột trên trục ngang
//   series : [{ key, label, color }]                                 — mỗi series là một màu cột, liệt kê ở chú thích
//   onSelect(item)            : bấm (hoặc Enter) vào cả nhóm cột để mở chi tiết
//   onSelectBar(item, index)  : bấm vào một cột màu (series thứ index) để mở chi tiết của series đó
//   onSelectSeries(s, index)  : bấm vào tên series ở chú thích
//   renderTip(item)           : nội dung khung rê chuột; mặc định là tên nhóm + giá trị từng series
//   caption                   : một câu ngắn nói biểu đồ thể hiện gì, in ở chú thích
//   legend                    : chú thích tự vẽ thay cho chú thích màu mặc định (VD tên theo từng kỳ)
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

export function ChartLegend({ series, caption, onSelectSeries }) {
  return (
    <div className="chart-legend">
      <div className="chart-legend-items">
        <span className="chart-legend-title">Chú thích:</span>
        {series.map((s, i) =>
          onSelectSeries ? (
            <button key={s.key} type="button" className="chart-legend-btn" title={`Xem chi tiết ${s.label}`} onClick={() => onSelectSeries(s, i)}>
              <i className="trend-swatch" style={{ background: s.color }} />
              {s.label}
            </button>
          ) : (
            <span key={s.key}>
              <i className="trend-swatch" style={{ background: s.color }} />
              {s.label}
            </span>
          ),
        )}
      </div>
      {caption && <p className="chart-legend-caption">{caption}</p>}
    </div>
  );
}

export default function ColumnChart({
  items,
  series,
  loading,
  emptyText = "Chưa có dữ liệu trong khoảng thời gian này.",
  onSelect,
  onSelectBar,
  onSelectSeries,
  selectedKey,
  renderTip,
  caption,
  height = 240,
  colWidth = 36,
  wideLabels = false,
  legend,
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
  const clickable = !!(onSelect || onSelectBar);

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
                    <span
                      key={s.key}
                      className={`trend-bar ${onSelectBar ? "is-clickable" : ""}`}
                      style={{ height: pct(d.values[idx] || 0), background: s.color }}
                      onClick={
                        onSelectBar &&
                        ((e) => {
                          e.stopPropagation();
                          onSelectBar(d, idx);
                        })
                      }
                    />
                  ))}
                </div>
                <span className="trend-x" title={d.label}>{i % every === 0 ? d.short : ""}</span>
                <div className={`trend-tip ${i >= items.length / 2 ? "to-left" : ""}`} role="tooltip">
                  {renderTip ? renderTip(d) : <DefaultTip item={d} series={series} />}
                  {clickable && <em className="trend-tip-hint">{onSelectBar ? "Bấm vào một cột để xem chi tiết" : "Bấm để xem chi tiết"}</em>}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
      {legend ?? <ChartLegend series={series} caption={caption} onSelectSeries={onSelectSeries} />}
    </div>
  );
}
