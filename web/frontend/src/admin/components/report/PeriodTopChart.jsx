// Biểu đồ "Top N theo kỳ" đặt bên phải bảng thống kê: mỗi kỳ (tháng / quý / năm...) là một nhóm cột,
// mỗi cột là 1 trong N người / sản phẩm cao nhất của CHÍNH kỳ đó (xếp giảm dần), nên mỗi kỳ có top riêng.
// Màu theo thứ hạng trong kỳ; chú thích bên dưới ghi tên theo từng kỳ. Nhiều kỳ quá (xem theo ngày)
// thì chỉ ghi màu của từng hạng, rê chuột vào nhóm cột để xem tên.
//   periods : [{ key, label, short, top: [{ key, name, value, row }] }]
//   onSelect(entry, period): bấm một cột để mở chi tiết người / sản phẩm đó
import ColumnChart, { ChartLegend } from "./ColumnChart";
import { SERIES_COLORS, money } from "./reportFormat";

// Tối đa bao nhiêu kỳ thì còn ghi tên theo từng kỳ ở chú thích (12 tháng vẫn ghi được)
const MAX_NAMED_PERIODS = 12;

function PeriodTip({ item, series }) {
  return (
    <>
      <b>{item.label}</b>
      {item.top.length === 0 && <span>Không phát sinh</span>}
      {item.top.map((e, i) => (
        <span key={e.key}>
          <i className="trend-swatch" style={{ background: series[i].color }} />
          {i + 1}. {e.name}: {money(e.value)}
        </span>
      ))}
    </>
  );
}

function PeriodLegend({ periods, series }) {
  return (
    <div className="period-legend">
      {periods.map((p) => (
        <div key={p.key} className="period-legend-group">
          <b>{p.label}</b>
          {p.top.length === 0 && <span className="period-legend-empty">Không phát sinh</span>}
          <ol>
            {p.top.map((e, i) => (
              <li key={e.key} title={e.name}>
                <i className="trend-swatch" style={{ background: series[i].color }} />
                {e.name}
              </li>
            ))}
          </ol>
        </div>
      ))}
    </div>
  );
}

export default function PeriodTopChart({ title, subtitle, periods, limit, loading, onSelect, emptyText, caption }) {
  const series = Array.from({ length: limit }, (_, i) => ({ key: `rank-${i + 1}`, label: `Hạng ${i + 1}`, color: SERIES_COLORS[i] }));
  const items = periods.map((p) => ({ ...p, values: series.map((_, i) => p.top[i]?.value || 0) }));
  const named = periods.length <= MAX_NAMED_PERIODS;

  return (
    <div className="period-top">
      <div className="period-top-head">
        <h4>{title}</h4>
        <p>{subtitle}</p>
      </div>
      <ColumnChart
        items={items}
        series={series}
        loading={loading}
        emptyText={emptyText}
        renderTip={(item) => <PeriodTip item={item} series={series} />}
        onSelectBar={(item, idx) => item.top[idx] && onSelect(item.top[idx], item)}
        colWidth={Math.max(30, limit * (periods.length > 6 ? 9 : 14))}
        wideLabels={named}
        legend={
          named ? (
            <PeriodLegend periods={periods} series={series} />
          ) : (
            <ChartLegend series={series} caption={`${caption} Rê chuột vào một nhóm cột để xem tên.`} />
          )
        }
      />
    </div>
  );
}
