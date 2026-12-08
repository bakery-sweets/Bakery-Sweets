// Mục thống kê theo nhân viên / khách hàng / sản phẩm: bảng thống kê chéo bên trái (mỗi cột một kỳ)
// + biểu đồ "Top N theo kỳ" bên phải (mỗi kỳ có top N riêng). Đổi ngày / tháng / quý / năm thì cả hai vẽ lại.
// Bấm một dòng của bảng hoặc một cột của biểu đồ để mở chi tiết ở khung bên cạnh.
import { useState } from "react";
import PeriodTopChart from "./PeriodTopChart";
import PivotTable from "./PivotTable";
import { GroupTabs, Section } from "./ReportControls";
import { count, groupLabel, shortPeriod } from "./reportFormat";

const TOP_LIMITS = [3, 5];
// Bảng hiện 10 dòng đầu, mỗi lần "Xem thêm" thêm 10 dòng
const TABLE_STEP = 10;

// Nhãn riêng của từng loại bảng
const PIVOT_LABELS = {
  staff: { nameLabel: "Nhân viên", subLabel: "SĐT", countLabel: "Số hóa đơn", amountLabel: "tổng tiền hóa đơn" },
  customer: { nameLabel: "Khách hàng", subLabel: "SĐT", countLabel: "Số hóa đơn", amountLabel: "tổng tiền hóa đơn" },
  product: { nameLabel: "Sản phẩm", subLabel: "Danh mục", countLabel: "SL bán", amountLabel: "tiền bánh" },
};

// Top `limit` dòng có giá trị cao nhất của từng kỳ (cột) trong bảng thống kê chéo
function topByPeriod(data, group, limit) {
  return data.columns.map((c, ci) => ({
    key: c,
    label: c,
    short: shortPeriod(group, c),
    top: data.rows
      .map((r) => ({ key: r.key, name: r.name, value: Number(r.values[ci] || 0), row: r }))
      .filter((e) => e.value > 0)
      .sort((a, b) => b.value - a.value)
      .slice(0, limit),
  }));
}

// kind: staff | customer | product; data: PivotTableOut của báo cáo (dòng đã xếp giảm dần theo tổng); group: cách gom cột;
// onSelect(row): mở chi tiết; selectedKey: dòng đang mở; detail: khung chi tiết hiện bên cạnh
export default function PivotStats({ kind, title, subtitle, data, group, loading, onSelect, selectedKey, detail }) {
  const labels = PIVOT_LABELS[kind];
  const name = labels.nameLabel.toLowerCase();
  const unit = groupLabel(group);
  const [limit, setLimit] = useState(TOP_LIMITS[1]);
  const [shown, setShown] = useState(TABLE_STEP);

  const total = data.rows.length;
  const visible = Math.min(shown, total);

  return (
    <Section
      title={title}
      subtitle={subtitle}
      detail={detail}
      actions={<GroupTabs items={TOP_LIMITS.map((n) => ({ key: n, label: `Biểu đồ top ${n}` }))} value={limit} onChange={setLimit} />}
    >
      <div className="stat-split">
        <div className="stat-split-table">
          <PivotTable
            data={{ ...data, rows: data.rows.slice(0, visible) }}
            nameLabel={labels.nameLabel}
            subLabel={labels.subLabel}
            countLabel={labels.countLabel}
            loading={loading}
            selectedKey={selectedKey}
            onSelect={onSelect}
            compact
            shortColumns={data.columns.map((c) => shortPeriod(group, c))}
          />
          {total > 0 && (
            <div className="stat-split-more">
              <span>
                Đang hiển thị {count(visible)} / {count(total)} {name} dẫn đầu theo {labels.amountLabel}. Dòng tổng cộng tính tất cả.
              </span>
              <div>
                {visible < total && (
                  <button type="button" className="btn-pill-outline" onClick={() => setShown(visible + TABLE_STEP)}>
                    Xem thêm · Top {Math.min(visible + TABLE_STEP, total)}
                  </button>
                )}
                {visible > TABLE_STEP && (
                  <button type="button" className="btn-pill-outline" onClick={() => setShown(TABLE_STEP)}>
                    Thu gọn
                  </button>
                )}
              </div>
            </div>
          )}
        </div>
        <PeriodTopChart
          title={`Top ${limit} ${name} theo ${unit}`}
          subtitle={`Xếp theo ${labels.amountLabel} trong từng ${unit} · đơn vị VND`}
          periods={topByPeriod(data, group, limit)}
          limit={limit}
          loading={loading}
          emptyText="Chưa có hóa đơn trong khoảng thời gian này."
          caption={`Mỗi ${unit} gồm ${limit} cột: ${limit} ${name} có ${labels.amountLabel} cao nhất của chính ${unit} đó, màu theo thứ hạng.`}
          onSelect={(entry) => onSelect(entry.row)}
        />
      </div>
    </Section>
  );
}
