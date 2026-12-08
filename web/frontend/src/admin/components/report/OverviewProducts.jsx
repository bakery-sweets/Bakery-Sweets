// "Sản phẩm bán chạy" trong mục Tổng quan: thanh ngang theo tiền bánh trong khoảng ngày đang lọc.
// Bấm một sản phẩm để mở chi tiết ở khung bên cạnh.
import { useState } from "react";
import { ChartLegend } from "./ColumnChart";
import { CHART_COLORS, money, percent } from "./reportFormat";

const TOP_PRODUCTS = 5;

// sales: report.product_sales; onSelect({ product_id, name, category, amount, quantity, share }); selectedKey: mã sản phẩm đang mở
export default function OverviewProducts({ sales, loading, onSelect, selectedKey }) {
  const [showAll, setShowAll] = useState(false);

  const rows = sales.map((r) => ({ ...r, value: Number(r.amount) })).filter((r) => r.value > 0);
  const total = rows.reduce((t, r) => t + r.value, 0);
  const max = rows[0]?.value || 0;
  const shown = showAll ? rows : rows.slice(0, TOP_PRODUCTS);
  const select = (r) => onSelect({ ...r, amount: r.value, share: percent(r.value, total) });

  return (
    <div className="top-products">
      <div className="top-products-head">
        <h4>Sản phẩm bán chạy</h4>
        {rows.length > 0 && (
          <span>
            Tổng tiền bánh <b>{money(total)}</b> · {rows.length} sản phẩm
          </span>
        )}
      </div>
      {rows.length === 0 ? (
        <div className="product-chart-empty">{loading ? "Đang tải..." : "Chưa có sản phẩm nào được bán trong khoảng thời gian này."}</div>
      ) : (
        <>
          <ol className="product-chart">
            {shown.map((r, i) => (
              <li
                key={r.product_id}
                className={`product-chart-row is-clickable ${String(r.product_id) === selectedKey ? "is-selected" : ""}`}
                tabIndex={0}
                role="button"
                aria-label={`${r.name}: ${money(r.value)}. Bấm để xem chi tiết`}
                onClick={() => select(r)}
                onKeyDown={(e) => e.key === "Enter" && select(r)}
              >
                <span className="product-chart-rank">{i + 1}</span>
                <span className="product-chart-name">
                  <b>{r.name}</b>
                  <small>{r.category}</small>
                </span>
                <span className="product-chart-track">
                  <span className="product-chart-bar" style={{ width: `${Math.max(1, (r.value / max) * 100)}%` }} />
                </span>
                <span className="product-chart-value">
                  {money(r.value)}
                  <small>{percent(r.value, total)}</small>
                </span>
                <span className="product-chart-tip" role="tooltip">
                  <b>{r.name}</b>
                  <span>Doanh thu: {money(r.value)}</span>
                  <span>Tỷ trọng: {percent(r.value, total)}</span>
                  <span>Số lượng bán: {r.quantity.toLocaleString("vi-VN")}</span>
                </span>
              </li>
            ))}
          </ol>
          {rows.length > TOP_PRODUCTS && (
            <button type="button" className="report-more-btn" onClick={() => setShowAll((v) => !v)}>
              {showAll ? `Thu gọn (top ${TOP_PRODUCTS})` : `Xem tất cả ${rows.length} sản phẩm`}
              <ion-icon name={showAll ? "chevron-up-outline" : "chevron-down-outline"}></ion-icon>
            </button>
          )}
          <ChartLegend
            series={[{ key: "amount", label: "Tiền bánh của sản phẩm", color: CHART_COLORS.pink }]}
            caption="Số % là tỷ trọng trên tổng tiền bánh trong khoảng ngày đang lọc."
          />
        </>
      )}
    </div>
  );
}
