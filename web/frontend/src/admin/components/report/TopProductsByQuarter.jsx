// Mục "Top N sản phẩm bán chạy theo năm / quý": biểu đồ xếp hạng + bảng 4 quý (ẩn sau nút).
// Dữ liệu từ API riêng (gom nhóm bằng SQL). Bấm một sản phẩm để mở cửa sổ chi tiết.
import { useEffect, useState } from "react";
import { adminStatisticalApi } from "../../../api/admin";
import { apiErrorMessage } from "../../../utils/format";
import popup from "../../../utils/popup";
import { ChartLegend } from "./ColumnChart";
import PivotTable from "./PivotTable";
import { DataTableToggle, GroupTabs, Section, YearFilter } from "./ReportControls";
import { CHART_COLORS, count, money, percent } from "./reportFormat";

const TOP_LIMITS = [5, 10];
const QUARTERS = [1, 2, 3, 4];
// 0 = xếp hạng theo cả năm, 1..4 = theo từng quý
const RANK_PERIODS = [{ key: 0, label: "Cả năm" }, ...QUARTERS.map((q) => ({ key: q, label: `Quý ${q}` }))];

// Biểu đồ thanh ngang xếp hạng: mỗi dòng một bánh, thanh dài theo tiền bán trong kỳ đang xem (cả năm hoặc 1 quý).
// Cột "4 quý" là 4 cột nhỏ cho thấy bánh bán mạnh vào quý nào. Rê chuột / Tab vào dòng để xem tiền từng quý.
function TopProductsChart({ rows, quarter, year, loading, onSelect }) {
  const data = rows.map((r) => {
    const quarters = r.quarters.map(Number);
    return { ...r, quarters, value: quarter ? quarters[quarter - 1] : Number(r.total) };
  });
  const max = Math.max(0, ...data.map((r) => r.value));
  const sum = data.reduce((t, r) => t + r.value, 0);
  const periodLabel = quarter ? `quý ${quarter}/${year}` : `năm ${year}`;
  if (max === 0) {
    return <div className="product-chart-empty">{loading ? "Đang tải..." : `Chưa bán được bánh nào trong ${periodLabel}.`}</div>;
  }
  return (
    <div className={`rank-chart ${loading ? "is-loading" : ""}`}>
      <div className="rank-row rank-head" aria-hidden="true">
        <span>#</span>
        <span>Sản phẩm</span>
        <span>Tiền bán {periodLabel}</span>
        <span className="rank-quarters">
          {QUARTERS.map((q) => (
            <i key={q} className={q === quarter ? "is-on" : ""}>Q{q}</i>
          ))}
        </span>
      </div>
      <ol className="rank-rows">
        {data.map((r, idx) => {
          const peak = Math.max(...r.quarters);
          return (
            <li
              key={r.product_id}
              className="rank-row is-clickable"
              tabIndex={0}
              role="button"
              aria-label={`Hạng ${idx + 1}: ${r.product_name}, ${money(r.value)}. Bấm để xem chi tiết`}
              onClick={() => onSelect(r)}
              onKeyDown={(e) => e.key === "Enter" && onSelect(r)}
            >
              <span className={`rank-no ${idx < 3 ? "is-top" : ""}`}>{idx + 1}</span>
              <span className="rank-name">
                <b title={r.product_name}>{r.product_name}</b>
                <small>{r.category}</small>
              </span>
              <span className="rank-track">
                <span className="rank-bar" style={{ width: `${(r.value / max) * 100}%` }} />
              </span>
              <span className="rank-value">{money(r.value)}</span>
              <span className="rank-quarters" aria-hidden="true">
                {r.quarters.map((v, i) => (
                  <i key={i} className={i + 1 === quarter ? "is-on" : ""} style={{ height: `${peak ? (v / peak) * 100 : 0}%` }} />
                ))}
              </span>
              <div className={`trend-tip rank-tip ${idx >= data.length / 2 ? "is-up" : ""}`} role="tooltip">
                <b>{idx + 1}. {r.product_name}</b>
                {QUARTERS.map((q, i) => (
                  <span key={q} className={q === quarter ? "is-on" : ""}>Quý {q}: {money(r.quarters[i])}</span>
                ))}
                <hr />
                <span>Cả năm: {money(r.total)} · {count(r.quantity)} cái</span>
                <span>Chiếm {percent(r.value, sum)} tiền bán của top {data.length} trong {periodLabel}</span>
                <em className="trend-tip-hint">Bấm để xem chi tiết</em>
              </div>
            </li>
          );
        })}
      </ol>
      <ChartLegend
        clickable
        series={[
          { key: "bar", label: `Thanh ngang: tiền bán trong ${periodLabel}`, color: CHART_COLORS.pink },
          { key: "q", label: "Cột nhỏ Q1–Q4: tiền bán từng quý của chính bánh đó", color: "#f2b3c3" },
        ]}
        notes={[
          "Xếp hạng theo tiền bánh (đơn giá × số lượng, trước voucher), chỉ tính hóa đơn đã hoàn tất.",
          "Cột nhỏ đậm màu là quý đang dùng để xếp hạng; cột cao nhất là quý bánh bán mạnh nhất.",
        ]}
      />
    </div>
  );
}

// onSelect(row, year, quarter): mở chi tiết một sản phẩm trong năm / quý đang xem
export default function TopProductsByQuarter({ years, onSelect }) {
  const [year, setYear] = useState(years[0]);
  const [limit, setLimit] = useState(10);
  const [quarter, setQuarter] = useState(0);
  const [data, setData] = useState(null);
  const [showTable, setShowTable] = useState(false);
  // Đang tải khi dữ liệu hiện có chưa phải của năm / quý / top đang chọn
  const [loadedKey, setLoadedKey] = useState("");
  const key = `${year}-${quarter}-${limit}`;
  const loading = loadedKey !== key;

  useEffect(() => {
    let ignore = false;
    adminStatisticalApi
      .getTopProductsByQuarter({ year, limit, quarter: quarter || undefined })
      .then((res) => !ignore && setData(res.data))
      .catch((err) => !ignore && popup.error(apiErrorMessage(err, "Không tải được top sản phẩm theo quý")))
      .finally(() => !ignore && setLoadedKey(`${year}-${quarter}-${limit}`));
    return () => {
      ignore = true;
    };
  }, [year, quarter, limit]);

  const rows = data?.rows || [];
  // Đưa về dạng bảng chéo để dùng lại PivotTable
  const pivot = {
    columns: QUARTERS.map((q) => `Quý ${q}/${year}`),
    rows: rows.map((r) => ({ key: String(r.product_id), name: r.product_name, sub: r.category, values: r.quarters, total: r.total, count: r.quantity, source: r })),
    column_totals: data?.quarter_totals || [0, 0, 0, 0],
    total: data?.total || 0,
    count: rows.reduce((sum, r) => sum + r.quantity, 0),
  };
  const select = (r) => onSelect(r, year, quarter);

  return (
    <Section
      title={`Top ${limit} Sản Phẩm Bán Chạy ${quarter ? `Quý ${quarter}/${year}` : `Năm ${year}`}`}
      subtitle="Xếp hạng theo tiền bán cả năm hoặc từng quý (chỉ tính hóa đơn đã hoàn tất). Bấm một sản phẩm để xem chi tiết và hóa đơn"
      actions={<GroupTabs items={TOP_LIMITS.map((n) => ({ key: n, label: `Top ${n}` }))} value={limit} onChange={setLimit} />}
    >
      <div className="rank-filters">
        <YearFilter value={year} years={years} onChange={setYear} />
        <div className="rank-period">
          <span>Xếp hạng theo</span>
          <GroupTabs items={RANK_PERIODS} value={quarter} onChange={setQuarter} />
        </div>
      </div>
      <TopProductsChart rows={rows} quarter={quarter} year={year} loading={loading} onSelect={select} />
      <DataTableToggle open={showTable} onToggle={() => setShowTable((v) => !v)}>
        <PivotTable
          data={pivot}
          nameLabel="Sản phẩm"
          subLabel="Danh mục"
          countLabel="SL bán"
          loading={loading}
          highlightCol={quarter - 1}
          onSelect={(r) => select(r.source)}
        />
      </DataTableToggle>
    </Section>
  );
}
