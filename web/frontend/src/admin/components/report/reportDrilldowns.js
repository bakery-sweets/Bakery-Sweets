// Cấu hình cửa sổ xem chi tiết (main - subform) cho từng loại dòng thống kê (không có giao diện).
// Mỗi hàm trả về { eyebrow, title, subtitle, stats, chart, query, focusLabel }:
//   stats : thẻ số liệu ở form chính
//   chart : biểu đồ cột ở form chính ({ title, items, series, notes }), null nếu không có
//   query : tham số gọi GET /admin/statistical/report/invoices cho form phụ (danh sách hóa đơn)
import { CHART_COLORS, count, dmy, groupLabel, money, percent, shortPeriod } from "./reportFormat";

const rangeText = (from, to) => (from === to ? `ngày ${dmy(from)}` : `từ ${dmy(from)} đến ${dmy(to)}`);

// Một kỳ của biểu đồ Top 3 sản phẩm theo ngày / tháng / quý / năm
export function periodDrilldown(row, group) {
  const profit = Number(row.profit);
  return {
    eyebrow: `Chi tiết theo ${groupLabel(group)}`,
    title: row.label,
    subtitle: `Hóa đơn hoàn tất ${rangeText(row.from_date, row.to_date)}`,
    stats: [
      { label: "Tổng thu", value: money(row.revenue), tone: "primary" },
      { label: "Tổng chi (nhập hàng)", value: money(row.expense), note: `${count(row.import_count)} phiếu nhập` },
      { label: "Lợi nhuận", value: money(profit), tone: profit < 0 ? "neg" : "good" },
      { label: "Số hóa đơn", value: count(row.invoice_count) },
    ],
    chart: row.top_products?.length
      ? {
          title: `Top ${row.top_products.length} sản phẩm bán chạy của ${row.label.toLowerCase()}`,
          items: row.top_products.map((p) => ({
            key: p.product_id,
            label: `${p.name} (${count(p.quantity)} cái)`,
            short: p.name,
            values: [Number(p.amount)],
          })),
          series: [{ key: "amount", label: "Tiền bánh (đơn giá × số lượng)", color: CHART_COLORS.pink }],
          notes: ["Mỗi cột là một sản phẩm; chiều cao cột là tiền bánh bán được trong kỳ."],
        }
      : null,
    query: { dimension: "period", from_date: row.from_date, to_date: row.to_date },
  };
}

const PIVOT_KINDS = {
  staff: { eyebrow: "Chi tiết nhân viên", subName: "SĐT", countName: "Số hóa đơn", amountName: "Tổng tiền hóa đơn" },
  customer: { eyebrow: "Chi tiết khách hàng", subName: "SĐT", countName: "Số hóa đơn", amountName: "Tổng tiền hóa đơn" },
  product: { eyebrow: "Chi tiết sản phẩm", subName: "Danh mục", countName: "Số lượng bán", amountName: "Tiền bánh" },
};

// Một dòng của bảng thống kê chéo theo nhân viên / khách hàng / sản phẩm
export function pivotDrilldown(kind, row, data, group, from, to) {
  const k = PIVOT_KINDS[kind];
  const values = row.values.map(Number);
  const best = values.reduce((bi, v, i) => (v > values[bi] ? i : bi), 0);
  return {
    eyebrow: k.eyebrow,
    title: row.name,
    subtitle: `${k.subName}: ${row.sub || "—"} · hóa đơn hoàn tất ${rangeText(from, to)}`,
    stats: [
      { label: k.amountName, value: money(row.total), tone: "primary" },
      { label: k.countName, value: count(row.count) },
      { label: "Tỷ trọng", value: percent(Number(row.total), Number(data.total)), note: `trên tổng ${money(data.total)}` },
      { label: `${groupLabel(group).replace(/^./, (c) => c.toUpperCase())} cao nhất`, value: values[best] ? data.columns[best] : "—", note: values[best] ? money(values[best]) : "" },
    ],
    chart: {
      title: `${k.amountName} theo từng ${groupLabel(group)}`,
      items: data.columns.map((c, i) => ({ key: c, label: c, short: shortPeriod(group, c), values: [values[i]] })),
      series: [{ key: "amount", label: k.amountName, color: CHART_COLORS.pink }],
      notes: [`Mỗi cột là một ${groupLabel(group)}; cột trống là kỳ không phát sinh hóa đơn.`],
    },
    query: { dimension: kind, key: row.key, from_date: from, to_date: to },
    focusLabel: kind === "product" ? row.name : null,
  };
}

// Một sản phẩm trong "Sản phẩm bán chạy" (khoảng ngày của phần Tổng quan) hoặc trong Top N theo quý
export function productDrilldown({ product_id, name, category, amount, quantity, quantityLabel = "Số lượng bán", share, quarters, year }, from, to) {
  return {
    eyebrow: "Chi tiết sản phẩm",
    title: name,
    subtitle: `Danh mục: ${category} · hóa đơn hoàn tất ${rangeText(from, to)}`,
    stats: [
      { label: "Tiền bánh", value: money(amount), tone: "primary" },
      { label: quantityLabel, value: count(quantity) },
      ...(share ? [{ label: "Tỷ trọng", value: share }] : []),
    ],
    chart: quarters
      ? {
          title: `Tiền bánh theo từng quý năm ${year}`,
          items: quarters.map((v, i) => ({ key: i + 1, label: `Quý ${i + 1}/${year}`, short: `Q${i + 1}`, values: [Number(v)] })),
          series: [{ key: "amount", label: "Tiền bánh", color: CHART_COLORS.pink }],
          notes: ["Mỗi cột là một quý của năm đang xem."],
        }
      : null,
    query: { dimension: "product", key: String(product_id), from_date: from, to_date: to },
    focusLabel: name,
  };
}
