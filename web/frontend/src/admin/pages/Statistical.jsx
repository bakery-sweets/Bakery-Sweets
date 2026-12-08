// Trang Báo cáo doanh thu: giữ bộ lọc, tải báo cáo và ghép các mục thống kê.
// Biểu đồ, bảng và khung xem chi tiết (main - subform) hiện bên cạnh nằm trong admin/components/report/.
import { useCallback, useEffect, useState } from "react";
import AdminHeader from "../components/AdminHeader";
import { adminStatisticalApi } from "../../api/admin";
import { toLocalDateInput, apiErrorMessage } from "../../utils/format";
import { saveBlob, downloadErrorMessage } from "../../utils/download";
import popup from "../../utils/popup";
import { DateRangeFilter, GroupTabs, KpiTile, RangePresets, Section, YearFilter } from "../components/report/ReportControls";
import { EMPTY_REPORT, detailError, filterError, toParams, usesYear } from "../components/report/reportFilters";
import { TIME_GROUPS, count, dmy, groupLabel, groupTitle, money, quarterRange } from "../components/report/reportFormat";
import { periodDrilldown, pivotDrilldown, productDrilldown } from "../components/report/reportDrilldowns";
import OverviewProducts from "../components/report/OverviewProducts";
import TimeStats from "../components/report/TimeStats";
import TopProductsByQuarter from "../components/report/TopProductsByQuarter";
import PivotStats from "../components/report/PivotStats";
import ReportDrillPanel from "../components/report/ReportDrillPanel";
import "./Statistical.css";

// Các mục thống kê chi tiết: hiện mặc định, bấm nút để ẩn / hiện
const DETAIL_TABLES = [
  { key: "staff", label: "Theo nhân viên", icon: "people-outline", title: "Thống Kê Theo Nhân Viên", what: "Tổng tiền hóa đơn mỗi nhân viên lập" },
  { key: "customer", label: "Theo khách hàng", icon: "person-outline", title: "Thống Kê Theo Khách Hàng", what: "Tổng tiền hóa đơn của từng khách hàng" },
  { key: "product", label: "Theo sản phẩm", icon: "cube-outline", title: "Thống Kê Theo Sản Phẩm", what: "Tổng tiền bánh trên hóa đơn của từng sản phẩm" },
];

function initialFilter() {
  // Mặc định từ 01/01 năm nay đến hôm nay
  const now = new Date();
  const from = toLocalDateInput(new Date(now.getFullYear(), 0, 1));
  const to = toLocalDateInput(now);
  return {
    from_date: from,
    to_date: to,
    time_from_date: from,
    time_to_date: to,
    time_year: now.getFullYear(),
    group_by: "month",
    detail_from_date: from,
    detail_to_date: to,
    detail_group_by: "month",
  };
}

export default function Statistical() {
  const [filter, setFilter] = useState(initialFilter);
  const [report, setReport] = useState(EMPTY_REPORT);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState("");
  const [openDetails, setOpenDetails] = useState(DETAIL_TABLES.map((d) => d.key));
  // Khung chi tiết đang mở (cấu hình từ reportDrilldowns.js + source: mục chứa nó, selectedKey: dòng / cột vừa bấm), null = đóng
  const [drill, setDrill] = useState(null);
  const closeDrill = useCallback(() => setDrill(null), []);

  const toggleDetail = (key) =>
    setOpenDetails((list) => (list.includes(key) ? list.filter((k) => k !== key) : [...list, key]));
  const isOpen = (key) => openDetails.includes(key);
  const invalid = filterError(filter);

  // Bật trạng thái tải ngay lúc đổi bộ lọc (thay vì trong effect) để không render 2 lần
  const updateFilter = (patch) => {
    if (Object.keys(patch).every((k) => patch[k] === filter[k])) return;
    const next = { ...filter, ...patch };
    setFilter(next);
    setError("");
    if (!filterError(next)) setLoading(true);
  };

  useEffect(() => {
    if (invalid) return;
    let ignore = false;
    adminStatisticalApi
      .getReport(toParams(filter))
      .then((res) => !ignore && setReport(res.data))
      .catch((err) => !ignore && setError(apiErrorMessage(err, "Không tải được dữ liệu báo cáo")))
      .finally(() => !ignore && setLoading(false));
    return () => {
      ignore = true;
    };
  }, [filter, invalid]);

  const exportExcel = async () => {
    setExporting(true);
    try {
      const blob = await adminStatisticalApi.exportReport(toParams(filter));
      const compact = (s) => s.replaceAll("-", "");
      saveBlob(blob, `bao-cao-doanh-thu-${compact(filter.from_date)}-${compact(filter.to_date)}.xlsx`);
    } catch (err) {
      popup.error(await downloadErrorMessage(err, "Không xuất được file Excel"));
    } finally {
      setExporting(false);
    }
  };

  const s = report.summary;
  const rangeText = `từ ${dmy(filter.from_date)} đến ${dmy(filter.to_date)}`;
  const yearsText = !report.first_year
    ? "toàn bộ dữ liệu"
    : report.first_year === report.last_year
      ? `toàn bộ dữ liệu năm ${report.first_year}`
      : `toàn bộ dữ liệu từ năm ${report.first_year} đến năm ${report.last_year}`;
  // Các năm có dữ liệu để chọn khi xem thu - chi theo tháng / quý
  const firstYear = Math.min(report.first_year || filter.time_year, filter.time_year);
  const lastYear = Math.max(report.last_year || filter.time_year, filter.time_year);
  const years = Array.from({ length: lastYear - firstYear + 1 }, (_, i) => lastYear - i);
  const timeScopeText =
    filter.group_by === "day"
      ? `từ ${dmy(filter.time_from_date)} đến ${dmy(filter.time_to_date)}`
      : usesYear(filter)
        ? `năm ${filter.time_year}`
        : yearsText;
  const detailRangeText = `từ ${dmy(filter.detail_from_date)} đến ${dmy(filter.detail_to_date)}`;

  const show = (v, fmt = money) => (loading || !s ? "..." : fmt(v));
  const profitNeg = s && Number(s.profit) < 0;
  const kpis = [
    {
      label: "Tổng thu (tiền hóa đơn)",
      icon: "cash-outline",
      tone: "primary",
      value: show(s?.revenue),
      note: s && !loading ? `Tiền hàng ${money(s.gross_amount)} − voucher ${money(s.discount_amount)}` : "",
    },
    {
      label: "Tổng chi (nhập hàng)",
      icon: "cube-outline",
      value: show(s?.expense),
      note: s && !loading ? `${count(s.import_count)} phiếu nhập hoàn tất` : "",
    },
    {
      label: "Lợi nhuận",
      icon: profitNeg ? "trending-down-outline" : "trending-up-outline",
      tone: profitNeg ? "neg" : "good",
      value: show(s?.profit),
      note: "Tổng thu − tổng chi",
    },
    {
      label: "Số hóa đơn",
      icon: "receipt-outline",
      value: show(s?.invoice_count, count),
      note: s && !loading ? `${count(s.cancelled_count)} đơn bị hủy` : "",
    },
    {
      label: "Số bánh bán ra",
      icon: "basket-outline",
      value: show(s?.items_sold, count),
      note: s && !loading && s.invoice_count ? `TB ${money(Number(s.revenue) / s.invoice_count)} / hóa đơn` : "",
    },
  ];

  // Mở khung chi tiết bên cạnh mục `source` cho từng loại dòng thống kê
  const open = (source, selectedKey, config) => setDrill({ ...config, source, selectedKey });
  const openProduct = (p) => open("overview", String(p.product_id), productDrilldown(p, filter.from_date, filter.to_date));
  const openPeriod = (row) => open("time", row.label, periodDrilldown(row, filter.group_by));
  const openQuarterProduct = (r, year, quarter) => {
    const [from, to] = quarterRange(year, quarter);
    open(
      "top",
      String(r.product_id),
      productDrilldown(
        { product_id: r.product_id, name: r.product_name, category: r.category, amount: quarter ? r.quarters[quarter - 1] : r.total, quantity: r.quantity, quantityLabel: quarter ? `Số lượng bán cả năm ${year}` : "Số lượng bán", quarters: r.quarters, year },
        from,
        to,
      ),
    );
  };
  const reportKey = { staff: "by_staff", customer: "by_customer", product: "by_product" };
  const openPivot = (kind) => (row) =>
    open(kind, row.key, pivotDrilldown(kind, row, report[reportKey[kind]], filter.detail_group_by, filter.detail_from_date, filter.detail_to_date));
  // Khung chi tiết và dòng đang chọn của một mục (chỉ mục vừa bấm mới có)
  const detailOf = (source) => (drill?.source === source ? <ReportDrillPanel drill={drill} onClose={closeDrill} /> : null);
  const selectedOf = (source) => (drill?.source === source ? drill.selectedKey : undefined);

  return (
    <>
      <AdminHeader />

      <div className="admin-page-container">
        <div className="admin-page-header-row">
          <div className="admin-page-title-group">
            <h1>Báo Cáo Doanh Thu</h1>
            <p>Tổng tiền hóa đơn, thu – chi – lợi nhuận và thống kê theo nhân viên, khách hàng, sản phẩm. Bấm vào cột / dòng bất kỳ để xem chi tiết.</p>
          </div>

          <div className="admin-page-actions">
            <button className="btn-pill-primary" type="button" onClick={exportExcel} disabled={loading || exporting || !!invalid}>
              <ion-icon name={exporting ? "hourglass-outline" : "download-outline"}></ion-icon>
              <span>{exporting ? "Đang xuất..." : "Xuất Excel"}</span>
            </button>
          </div>
        </div>

        {error && (
          <div className="admin-card-box" style={{ color: "#b91c1c", fontWeight: "600" }}>
            {error}
          </div>
        )}

        {/* a) Tổng tiền hóa đơn từ ngày a đến ngày b: một bộ lọc ngày chung cho thẻ số liệu và biểu đồ */}
        <Section
          title="Tổng Quan"
          subtitle={`Các hóa đơn (đơn hoàn tất) ${rangeText}`}
          actions={<RangePresets from={filter.from_date} to={filter.to_date} onChange={(from_date, to_date) => updateFilter({ from_date, to_date })} />}
          detail={detailOf("overview")}
        >
          <DateRangeFilter from={filter.from_date} to={filter.to_date} onChange={(from_date, to_date) => updateFilter({ from_date, to_date })} />
          <div className="report-kpi-grid">
            {kpis.map((k) => (
              <KpiTile key={k.label} {...k} />
            ))}
          </div>
          <OverviewProducts sales={report.product_sales} loading={loading} onSelect={openProduct} selectedKey={selectedOf("overview")} />
        </Section>

        {/* b) Top 3 sản phẩm và thu - chi theo ngày / tháng / quý / năm */}
        <Section
          title={`Top 3 Sản Phẩm Bán Chạy Theo ${groupTitle(filter.group_by)}`}
          subtitle={`Mỗi ${groupLabel(filter.group_by)} là 3 bánh có tiền bán cao nhất (đơn giá × số lượng); bảng số liệu có thêm tổng thu – chi, ${timeScopeText}`}
          actions={<GroupTabs items={TIME_GROUPS} value={filter.group_by} onChange={(key) => updateFilter({ group_by: key })} />}
          detail={detailOf("time")}
        >
          {filter.group_by === "day" && (
            <DateRangeFilter
              from={filter.time_from_date}
              to={filter.time_to_date}
              onChange={(time_from_date, time_to_date) => updateFilter({ time_from_date, time_to_date })}
            />
          )}
          {usesYear(filter) && <YearFilter value={filter.time_year} years={years} onChange={(time_year) => updateFilter({ time_year })} />}
          <TimeStats rows={report.by_time} group={filter.group_by} loading={loading} onSelect={openPeriod} selectedKey={selectedOf("time")} />
        </Section>

        {/* c) Top N sản phẩm theo 4 quý của năm */}
        <TopProductsByQuarter years={years} onSelect={openQuarterProduct} selectedKey={selectedOf("top")} detail={detailOf("top")} />

        {/* d) Thống kê theo nhân viên / khách hàng / sản phẩm: dùng chung khoảng ngày và cách gom cột */}
        <div className="admin-card-box">
          <div className="report-detail-bar">
            <div className="card-title-group">
              <h3>Thống Kê Chi Tiết</h3>
              <p>Bấm để ẩn / hiện thống kê theo nhân viên, khách hàng, sản phẩm</p>
            </div>
            <div className="report-detail-buttons">
              {DETAIL_TABLES.map((d) => (
                <button
                  key={d.key}
                  type="button"
                  className={`tab-pill-btn ${isOpen(d.key) ? "active" : ""}`}
                  aria-expanded={isOpen(d.key)}
                  onClick={() => toggleDetail(d.key)}
                >
                  <ion-icon name={d.icon}></ion-icon>
                  <span>{d.label}</span>
                  <ion-icon name={isOpen(d.key) ? "chevron-up-outline" : "chevron-down-outline"}></ion-icon>
                </button>
              ))}
            </div>
          </div>

          {openDetails.length > 0 && (
            <div className="report-detail-controls">
              <div className="report-detail-control">
                <span>Chia theo</span>
                <GroupTabs items={TIME_GROUPS} value={filter.detail_group_by} onChange={(detail_group_by) => updateFilter({ detail_group_by })} />
              </div>
              <DateRangeFilter
                from={filter.detail_from_date}
                to={filter.detail_to_date}
                extraError={detailError(filter)}
                onChange={(detail_from_date, detail_to_date) => updateFilter({ detail_from_date, detail_to_date })}
              />
            </div>
          )}
        </div>

        {DETAIL_TABLES.filter((d) => isOpen(d.key)).map((d) => (
          <PivotStats
            key={d.key}
            kind={d.key}
            title={d.title}
            subtitle={`${d.what} theo từng ${groupLabel(filter.detail_group_by)}, ${detailRangeText}`}
            data={report[reportKey[d.key]]}
            group={filter.detail_group_by}
            loading={loading}
            onSelect={openPivot(d.key)}
            selectedKey={selectedOf(d.key)}
            detail={detailOf(d.key)}
          />
        ))}
      </div>

    </>
  );
}
