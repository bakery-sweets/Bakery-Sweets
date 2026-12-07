// Mục thống kê theo nhân viên / khách hàng / sản phẩm: biểu đồ cột top N + bảng thống kê chéo (ẩn sau nút).
// Bấm một cột hoặc một dòng của bảng để mở cửa sổ chi tiết của nhân viên / khách hàng / sản phẩm đó.
import { useState } from "react";
import ColumnChart from "./ColumnChart";
import PivotTable from "./PivotTable";
import { DataTableToggle, GroupTabs, Section } from "./ReportControls";
import { CHART_COLORS, count, money, percent } from "./reportFormat";

const TOP_LIMITS = [10, 20];

// Nhãn và chú thích riêng của từng loại bảng
const PIVOT_LABELS = {
  staff: {
    nameLabel: "Nhân viên",
    subLabel: "SĐT",
    countLabel: "Số hóa đơn",
    amountLabel: "Tổng tiền hóa đơn",
    note: "Nhân viên lập hóa đơn là người chuyển đơn sang trạng thái Hoàn tất.",
  },
  customer: {
    nameLabel: "Khách hàng",
    subLabel: "SĐT",
    countLabel: "Số hóa đơn",
    amountLabel: "Tổng tiền hóa đơn",
    note: "\"Khách vãng lai\" là hồ sơ dùng chung cho khách mua tại quầy không để lại số điện thoại.",
  },
  product: {
    nameLabel: "Sản phẩm",
    subLabel: "Danh mục",
    countLabel: "SL bán",
    amountLabel: "Tiền bánh",
    note: "Tiền bánh = đơn giá × số lượng trên hóa đơn (trước giảm giá voucher).",
  },
};

function PivotTip({ row, data, labels }) {
  const values = row.values.map(Number);
  const best = values.reduce((bi, v, i) => (v > values[bi] ? i : bi), 0);
  return (
    <>
      <b>{row.name}</b>
      <span>{labels.subLabel}: {row.sub || "—"}</span>
      <span>{labels.amountLabel}: {money(row.total)}</span>
      <span>{labels.countLabel}: {count(row.count)}</span>
      <span>Tỷ trọng: {percent(Number(row.total), Number(data.total))}</span>
      {values[best] > 0 && <span>Cao nhất: {data.columns[best]} ({money(values[best])})</span>}
    </>
  );
}

// kind: staff | customer | product; data: PivotTableOut của báo cáo; onSelect(row): mở chi tiết
export default function PivotStats({ kind, title, subtitle, data, loading, onSelect }) {
  const labels = PIVOT_LABELS[kind];
  const [limit, setLimit] = useState(TOP_LIMITS[0]);
  const [showTable, setShowTable] = useState(false);
  const shown = data.rows.slice(0, limit);
  const items = shown.map((r) => ({ key: r.key, label: r.name, short: r.name, values: [Number(r.total)], row: r }));
  const hasMore = data.rows.length > TOP_LIMITS[0];

  return (
    <Section
      title={title}
      subtitle={subtitle}
      actions={hasMore && <GroupTabs items={TOP_LIMITS.map((n) => ({ key: n, label: `Top ${n}` }))} value={limit} onChange={setLimit} />}
    >
      <ColumnChart
        items={items}
        series={[{ key: "total", label: `${labels.amountLabel} của mỗi ${labels.nameLabel.toLowerCase()}`, color: CHART_COLORS.pink }]}
        loading={loading}
        emptyText="Chưa có hóa đơn trong khoảng thời gian này."
        renderTip={(item) => <PivotTip row={item.row} data={data} labels={labels} />}
        onSelect={(item) => onSelect(item.row)}
        colWidth={84}
        wideLabels
        notes={[
          `Mỗi cột là một ${labels.nameLabel.toLowerCase()}, xếp giảm dần theo ${labels.amountLabel.toLowerCase()}` +
            (hasMore ? ` (đang hiện ${shown.length}/${data.rows.length}, xem đủ trong bảng số liệu).` : "."),
          labels.note,
        ]}
      />
      <DataTableToggle open={showTable} onToggle={() => setShowTable((v) => !v)}>
        <PivotTable data={data} nameLabel={labels.nameLabel} subLabel={labels.subLabel} countLabel={labels.countLabel} loading={loading} onSelect={onSelect} />
      </DataTableToggle>
    </Section>
  );
}
