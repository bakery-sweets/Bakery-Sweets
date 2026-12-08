// Mục "Top N sản phẩm bán chạy theo năm / quý": bảng 4 quý bên trái + biểu đồ "Top 5 theo quý" bên phải.
// Dữ liệu từ API riêng (gom nhóm bằng SQL). Biểu đồ lấy top 5 của TỪNG quý bằng cùng API (tham số quarter),
// nên một bánh chỉ mạnh trong một quý vẫn hiện ở quý đó dù không vào top cả năm.
// Bấm một dòng của bảng hoặc một cột của biểu đồ để mở chi tiết ở khung bên cạnh.
import { useEffect, useState } from "react";
import { adminStatisticalApi } from "../../../api/admin";
import { apiErrorMessage } from "../../../utils/format";
import popup from "../../../utils/popup";
import PeriodTopChart from "./PeriodTopChart";
import PivotTable from "./PivotTable";
import { GroupTabs, Section, YearFilter } from "./ReportControls";

const TOP_LIMITS = [5, 10];
const CHART_LIMIT = 5;
const QUARTERS = [1, 2, 3, 4];
// 0 = xếp hạng theo cả năm, 1..4 = theo từng quý
const RANK_PERIODS = [{ key: 0, label: "Cả năm" }, ...QUARTERS.map((q) => ({ key: q, label: `Quý ${q}` }))];

// onSelect(row, year, quarter): mở chi tiết một sản phẩm trong năm / quý đang xem
// selectedKey: mã sản phẩm đang mở chi tiết; detail: khung chi tiết hiện bên cạnh
export default function TopProductsByQuarter({ years, onSelect, selectedKey, detail }) {
  const [year, setYear] = useState(years[0]);
  const [limit, setLimit] = useState(10);
  const [quarter, setQuarter] = useState(0);
  const [data, setData] = useState(null);
  // Đang tải khi dữ liệu hiện có chưa phải của năm / quý / top đang chọn
  const [loadedKey, setLoadedKey] = useState("");
  const key = `${year}-${quarter}-${limit}`;
  const loading = loadedKey !== key;
  // Top 5 của từng quý cho biểu đồ: { year, lists: [rows quý 1, ..., rows quý 4] }
  const [quarterTops, setQuarterTops] = useState(null);
  const chartLoading = quarterTops?.year !== year;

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

  useEffect(() => {
    let ignore = false;
    Promise.all(QUARTERS.map((q) => adminStatisticalApi.getTopProductsByQuarter({ year, limit: CHART_LIMIT, quarter: q })))
      .then((res) => !ignore && setQuarterTops({ year, lists: res.map((r) => r.data.rows) }))
      .catch((err) => !ignore && popup.error(apiErrorMessage(err, "Không tải được biểu đồ top sản phẩm từng quý")));
    return () => {
      ignore = true;
    };
  }, [year]);

  const rows = data?.rows || [];
  // Đưa về dạng bảng chéo để dùng lại PivotTable
  const pivot = {
    columns: QUARTERS.map((q) => `Quý ${q}/${year}`),
    rows: rows.map((r) => ({ key: String(r.product_id), name: r.product_name, sub: r.category, values: r.quarters, total: r.total, count: r.quantity, source: r })),
    column_totals: data?.quarter_totals || [0, 0, 0, 0],
    total: data?.total || 0,
    count: rows.reduce((sum, r) => sum + r.quantity, 0),
  };
  const periods = QUARTERS.map((q, i) => ({
    key: q,
    label: `Quý ${q}`,
    short: `Quý ${q}`,
    top: (quarterTops?.lists[i] || []).map((r) => ({ key: String(r.product_id), name: r.product_name, value: Number(r.quarters[q - 1]), row: r })),
  }));
  const select = (r) => onSelect(r, year, quarter);

  return (
    <Section
      title={`Top ${limit} Sản Phẩm Bán Chạy ${quarter ? `Quý ${quarter}/${year}` : `Năm ${year}`}`}
      subtitle="Xếp hạng theo tiền bán cả năm hoặc từng quý (chỉ tính hóa đơn đã hoàn tất). Bấm một sản phẩm để xem chi tiết và hóa đơn"
      detail={detail}
      actions={<GroupTabs items={TOP_LIMITS.map((n) => ({ key: n, label: `Top ${n}` }))} value={limit} onChange={setLimit} />}
    >
      <div className="rank-filters">
        <YearFilter value={year} years={years} onChange={setYear} />
        <div className="rank-period">
          <span>Xếp hạng theo</span>
          <GroupTabs items={RANK_PERIODS} value={quarter} onChange={setQuarter} />
        </div>
      </div>
      <div className="stat-split">
        <div className="stat-split-table">
          <PivotTable
            data={pivot}
            nameLabel="Sản phẩm"
            subLabel="Danh mục"
            countLabel="SL bán"
            loading={loading}
            highlightCol={quarter - 1}
            selectedKey={selectedKey}
            onSelect={(r) => select(r.source)}
            compact
            shortColumns={QUARTERS.map((q) => `Quý ${q}`)}
          />
          <p className="stat-split-note">Dòng tổng cộng là tổng của {rows.length} sản phẩm trong bảng. Số lượng bán tính cả năm {year}.</p>
        </div>
        <PeriodTopChart
          title={`Top ${CHART_LIMIT} sản phẩm theo quý`}
          subtitle={`Xếp theo tiền bán trong từng quý năm ${year} · đơn vị VND`}
          periods={periods}
          limit={CHART_LIMIT}
          loading={chartLoading}
          emptyText={`Chưa bán được bánh nào trong năm ${year}.`}
          caption={`Mỗi quý gồm ${CHART_LIMIT} cột: ${CHART_LIMIT} bánh có tiền bán cao nhất của chính quý đó, màu theo thứ hạng.`}
          onSelect={(entry, period) => onSelect(entry.row, year, period.key)}
        />
      </div>
    </Section>
  );
}
