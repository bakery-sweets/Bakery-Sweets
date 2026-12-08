// Cửa sổ xem chi tiết dạng main - subform:
//   form chính : thông tin dòng thống kê vừa bấm (thẻ số liệu + biểu đồ cột)
//   form phụ   : danh sách hóa đơn của dòng đó, bấm hóa đơn để xem các món
// drill: cấu hình lấy từ reportDrilldowns.js
import { useEffect } from "react";
import ColumnChart from "./ColumnChart";
import ReportInvoiceTable from "./ReportInvoiceTable";
import "../../pages/AdminModal.css";
import "./ReportDrilldown.css";

export default function ReportDrilldownModal({ drill, onClose }) {
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="order-modal-overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="order-modal drill-modal" role="dialog" aria-modal="true" aria-labelledby="drill-title">
        <div className="order-modal-header">
          <div>
            <span className="order-modal-eyebrow">{drill.eyebrow}</span>
            <h3 id="drill-title" className="order-modal-title">{drill.title}</h3>
            <p className="drill-subtitle">{drill.subtitle}</p>
          </div>
          <button type="button" className="order-modal-close" aria-label="Đóng (Esc)" onClick={onClose}>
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
                notes={drill.chart.notes}
                height={170}
                colWidth={drill.chart.items.length > 6 ? 36 : 90}
                wideLabels={drill.chart.items.length <= 6}
              />
            </div>
          )}
        </section>

        {/* Form phụ: đổi dòng thống kê thì tạo lại bảng (về trang 1, đóng hóa đơn đang mở) */}
        <ReportInvoiceTable key={JSON.stringify(drill.query)} query={drill.query} focusLabel={drill.focusLabel} />
      </div>
    </div>
  );
}
