import "../pages/OrderList.css";

// Thanh chọn số dòng mỗi trang và thanh chuyển trang dùng chung (cùng giao diện với trang Quản lý đơn hàng)

const PAGE_SIZE_OPTIONS = [5, 10, 20, 50];

export function PageSizeSelector({ value, onChange, unit = "dòng" }) {
  return (
    <div className="order-pagesize-selector">
      <span className="order-pagesize-label">Hiển thị:</span>
      <div className="order-pagesize-buttons">
        {PAGE_SIZE_OPTIONS.map((size) => (
          <button
            key={size}
            type="button"
            className={`order-pagesize-btn ${value === size ? "active" : ""}`}
            onClick={() => onChange(size)}
            title={`${size} ${unit} mỗi trang`}
          >
            {size}
          </button>
        ))}
      </div>
      <span className="order-pagesize-unit">{unit}/trang</span>
    </div>
  );
}

export function ListPagination({ page, totalPages, total, pageStart, count, unit = "dòng", onPage }) {
  if (totalPages <= 1 && total <= PAGE_SIZE_OPTIONS[0]) return null;
  return (
    <div className="order-pagination">
      <span className="order-pagination-info">
        Hiển thị {total === 0 ? 0 : pageStart + 1} - {pageStart + count} trên {total} {unit}
      </span>
      {totalPages > 1 && (
        <div className="order-pagination-controls">
          <button type="button" className="tab-pill-btn" disabled={page <= 1} onClick={() => onPage(page - 1)}>
            &larr; Trước
          </button>
          <span className="order-pagination-page">Trang {page} / {totalPages}</span>
          <button type="button" className="tab-pill-btn" disabled={page >= totalPages} onClick={() => onPage(page + 1)}>
            Sau &rarr;
          </button>
        </div>
      )}
    </div>
  );
}
