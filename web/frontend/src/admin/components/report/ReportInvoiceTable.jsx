// Form phụ của cửa sổ xem chi tiết: danh sách hóa đơn (phân trang ở máy chủ) đứng sau dòng thống kê vừa bấm.
// Bấm một hóa đơn để mở các món trên hóa đơn đó ngay bên dưới.
import { Fragment, useState } from "react";
import useServerList from "../../hooks/useServerList";
import { ListPagination, PageSizeSelector } from "../ListPagination";
import { adminStatisticalApi } from "../../../api/admin";
import { PAYMENT_METHOD } from "../../../utils/format";
import { count, dateTime, money } from "./reportFormat";

function InvoiceItems({ invoice, focusId }) {
  return (
    <table className="drill-items">
      <thead>
        <tr>
          <th>Sản phẩm</th>
          <th>Kích cỡ</th>
          <th className="num">SL</th>
          <th className="num">Đơn giá</th>
          <th className="num">Thành tiền</th>
        </tr>
      </thead>
      <tbody>
        {invoice.items.map((it) => (
          <tr key={`${it.product_id}-${it.size_name}`} className={String(it.product_id) === focusId ? "is-focus" : ""}>
            <td>{it.product_name}</td>
            <td>{it.size_name || "—"}</td>
            <td className="num">{it.quantity}</td>
            <td className="num">
              {money(it.price)}
              {it.original_price && Number(it.original_price) > Number(it.price) && <s>{money(it.original_price)}</s>}
            </td>
            <td className="num">{money(it.amount)}</td>
          </tr>
        ))}
      </tbody>
      <tfoot>
        <tr>
          <td colSpan="4">Tiền hàng</td>
          <td className="num">{money(invoice.total_cost)}</td>
        </tr>
        {Number(invoice.discount_amount) > 0 && (
          <tr>
            <td colSpan="4">Giảm giá voucher</td>
            <td className="num">− {money(invoice.discount_amount)}</td>
          </tr>
        )}
        <tr className="strong">
          <td colSpan="4">Tiền hóa đơn</td>
          <td className="num">{money(invoice.final_cost)}</td>
        </tr>
      </tfoot>
    </table>
  );
}

export default function ReportInvoiceTable({ query, focusLabel }) {
  const list = useServerList(adminStatisticalApi.getReportInvoices, { query, errorText: "Không tải được danh sách hóa đơn" });
  const [openId, setOpenId] = useState(null);
  const isProduct = query.dimension === "product";
  const s = list.summary;
  const colSpan = isProduct ? 8 : 7;
  const toggle = (id) => setOpenId((cur) => (cur === id ? null : id));

  return (
    <div className="drill-sub">
      <div className="drill-sub-head">
        <h4>
          <ion-icon name="receipt-outline"></ion-icon> Danh sách hóa đơn
        </h4>
        {s && (
          <span>
            <b>{count(s.invoice_count)}</b> hóa đơn · tổng <b>{money(s.revenue)}</b>
            {isProduct && (
              <>
                {" "}· {focusLabel}: <b>{count(s.quantity)}</b> cái, <b>{money(s.product_amount)}</b>
              </>
            )}
          </span>
        )}
      </div>
      {list.error && <div className="drill-error">{list.error}</div>}
      <div className={`admin-table-clean-wrapper report-table-scroll ${list.refreshing ? "is-refreshing" : ""}`}>
        <table className="admin-table-clean report-table drill-table">
          <thead>
            <tr>
              <th style={{ width: "28px" }}></th>
              <th>Mã đơn</th>
              <th>Ngày đặt</th>
              <th>Khách hàng</th>
              <th>Nhân viên lập</th>
              {isProduct && <th className="num">SL {focusLabel}</th>}
              <th className="num">Số bánh</th>
              <th className="num">Tiền hóa đơn</th>
            </tr>
          </thead>
          <tbody>
            {list.items.length === 0 && (
              <tr>
                <td colSpan={colSpan} style={{ textAlign: "center", color: "#8c9ba5" }}>
                  {list.loading ? "Đang tải..." : "Không có hóa đơn nào."}
                </td>
              </tr>
            )}
            {list.items.map((o) => {
              const open = openId === o.order_id;
              return (
                <Fragment key={o.order_id}>
                  <tr
                    className={`is-clickable ${open ? "is-open" : ""}`}
                    tabIndex={0}
                    aria-expanded={open}
                    title="Bấm để xem các món trên hóa đơn"
                    onClick={() => toggle(o.order_id)}
                    onKeyDown={(e) => e.key === "Enter" && toggle(o.order_id)}
                  >
                    <td>
                      <ion-icon name={open ? "chevron-down-outline" : "chevron-forward-outline"}></ion-icon>
                    </td>
                    <td style={{ fontWeight: 700 }}>{o.order_code || `#${o.order_id}`}</td>
                    <td>{dateTime(o.order_date)}</td>
                    <td>
                      {o.customer_name}
                      <small className="drill-muted">{o.customer_phone}</small>
                    </td>
                    <td>{o.staff_name}</td>
                    {isProduct && <td className="num">{count(o.focus_quantity)}</td>}
                    <td className="num">{count(o.total_quantity)}</td>
                    <td className="num strong">{money(o.final_cost)}</td>
                  </tr>
                  {open && (
                    <tr className="drill-items-row">
                      <td colSpan={colSpan}>
                        <div className="drill-items-meta">
                          Thanh toán: {PAYMENT_METHOD[o.payment_method] || o.payment_method || "—"}
                        </div>
                        <InvoiceItems invoice={o} focusId={isProduct ? query.key : null} />
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="drill-pager">
        <PageSizeSelector value={list.pageSize} onChange={list.setPageSize} unit="hóa đơn" />
        <ListPagination
          page={list.page}
          totalPages={list.totalPages}
          total={list.total}
          pageStart={list.pageStart}
          count={list.items.length}
          unit="hóa đơn"
          onPage={list.setPage}
        />
      </div>
    </div>
  );
}
