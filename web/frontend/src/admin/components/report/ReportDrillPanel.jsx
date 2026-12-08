// Khung xem chi tiết dạng main - subform, hiện ngay bên phải mục thống kê vừa bấm:
//   form chính : thông tin dòng thống kê vừa bấm (thẻ số liệu + biểu đồ cột)
//   form phụ   : danh sách hóa đơn của dòng đó, bấm hóa đơn để xem các món
// drill: cấu hình lấy từ reportDrilldowns.js
import { useEffect, useRef } from "react";
import ColumnChart from "./ColumnChart";
import ReportInvoiceTable from "./ReportInvoiceTable";
import "./ReportDrilldown.css";

export default function ReportDrillPanel({ drill, onClose }) {
  const ref = useRef(null);
  const queryKey = JSON.stringify(drill.query);

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  // Mở dòng khác thì cuộn cho khung chi tiết lọt vào màn hình
  useEffect(() => {
    ref.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [queryKey]);

  return (
    <aside ref={ref} className="drill-panel" aria-labelledby="drill-title">
      <div className="drill-panel-head">
        <div>
          <span className="drill-eyebrow">{drill.eyebrow}</span>
          <h3 id="drill-title">{drill.title}</h3>
          <p className="drill-subtitle">{drill.subtitle}</p>
        </div>
        <button type="button" className="drill-close" aria-label="Đóng chi tiết (Esc)" title="Đóng (Esc)" onClick={onClose}>
          <ion-icon name="close-outline"></ion-icon>
        </button>
      </div>

      {/* Form chính */}
      <section className="drill-main">
        <div className="drill-stats">
          {drill.stats.map((st) => (
            <div key={st.label} className={`drill-stat ${st.tone || ""}`}>
              <span>{st.label}</span>
              <b>{st.value}</b>
              {st.note && <small>{st.note}</small>}
            </div>
          ))}
        </div>
        {drill.chart && (
          <div className="drill-chart">
            <h4>{drill.chart.title}</h4>
            <ColumnChart
              items={drill.chart.items}
              series={drill.chart.series}
              caption={drill.chart.caption}
              height={150}
              colWidth={drill.chart.items.length > 6 ? 30 : 64}
              wideLabels={drill.chart.items.length <= 6}
            />
          </div>
        )}
      </section>

      {/* Form phụ: đổi dòng thống kê thì tạo lại bảng (về trang 1, đóng hóa đơn đang mở) */}
      <ReportInvoiceTable key={queryKey} query={drill.query} focusLabel={drill.focusLabel} />
    </aside>
  );
}
