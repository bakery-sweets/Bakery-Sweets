// Bộ lọc của trang Báo cáo doanh thu: kiểm tra khoảng ngày và đổi thành tham số gửi lên API (không có giao diện)

export const rangeError = (from, to) =>
  !from || !to ? "Vui lòng chọn đủ Từ ngày và Đến ngày." : from > to ? "Từ ngày phải nhỏ hơn hoặc bằng Đến ngày." : "";

// Bảng thu - chi: theo ngày lọc khoảng ngày, theo tháng / quý chọn năm, theo năm liệt kê mọi năm
export const usesYear = (f) => ["month", "quarter"].includes(f.group_by);

// Bảng chi tiết xem theo ngày thì mỗi ngày một cột nên giới hạn số ngày (khớp backend)
export const MAX_DETAIL_DAYS = 92;
const dayCount = (from, to) => Math.round((new Date(to) - new Date(from)) / 86400000) + 1;

export const detailError = (f) =>
  rangeError(f.detail_from_date, f.detail_to_date) ||
  (f.detail_group_by === "day" && dayCount(f.detail_from_date, f.detail_to_date) > MAX_DETAIL_DAYS
    ? `Xem theo ngày chỉ chọn tối đa ${MAX_DETAIL_DAYS} ngày, hãy rút ngắn khoảng ngày hoặc xem theo tháng.`
    : "");

export const filterError = (f) =>
  rangeError(f.from_date, f.to_date) ||
  (f.group_by === "day" ? rangeError(f.time_from_date, f.time_to_date) : "") ||
  detailError(f);

export const toParams = ({ time_from_date, time_to_date, time_year, ...rest }) => ({
  ...rest,
  ...(rest.group_by === "day" && { time_from_date, time_to_date }),
  ...(usesYear(rest) && { time_year }),
});

export const EMPTY_PIVOT = { columns: [], rows: [], column_totals: [], count: 0, total: 0 };
export const EMPTY_REPORT = {
  first_year: null,
  last_year: null,
  summary: null,
  product_sales: [],
  by_time: [],
  by_staff: EMPTY_PIVOT,
  by_customer: EMPTY_PIVOT,
  by_product: EMPTY_PIVOT,
};
