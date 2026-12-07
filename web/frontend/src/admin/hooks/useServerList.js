import { useEffect, useRef, useState } from "react";
import { apiErrorMessage } from "../../utils/format";

// Danh sách phân trang ở máy chủ (giống trang Quản lý đơn hàng): mỗi lần chỉ tải đúng trang đang xem.
//   fetchPage(params) -> Promise<{ data: { items, total, page, page_size, total_pages, counts, summary? } }>
//   query:    tham số lọc (tab, vai trò...); đổi thì về trang 1
//   keyword:  ô tìm kiếm, gửi lên máy chủ sau khi ngừng gõ 300ms
//   onLoaded: gọi sau mỗi lần tải xong (đồng bộ dòng đang mở, chuyển dòng sang trang khác...)
export default function useServerList(fetchPage, { query = {}, keyword = "", errorText = "Không tải được danh sách", onLoaded } = {}) {
  const [pageSize, setPageSizeState] = useState(10);
  const [page, setPage] = useState(1);
  const [debouncedKeyword, setDebouncedKeyword] = useState("");
  const [data, setData] = useState({ items: [], total: 0, total_pages: 1, counts: {} });
  const [loading, setLoading] = useState(true);
  const [loadedKey, setLoadedKey] = useState(null);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const seq = useRef(0);
  const fetchRef = useRef(fetchPage);
  const onLoadedRef = useRef(onLoaded);
  useEffect(() => {
    fetchRef.current = fetchPage;
    onLoadedRef.current = onLoaded;
  });

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedKeyword(keyword.trim()), 300);
    return () => clearTimeout(timer);
  }, [keyword]);

  // Đổi bộ lọc / từ khóa thì quay về trang 1
  const filterKey = JSON.stringify([query, debouncedKeyword]);
  const [lastFilterKey, setLastFilterKey] = useState(filterKey);
  if (filterKey !== lastFilterKey) {
    setLastFilterKey(filterKey);
    setPage(1);
  }

  const requestKey = JSON.stringify([filterKey, page, pageSize]);
  useEffect(() => {
    const s = ++seq.current;
    const params = { ...JSON.parse(filterKey)[0], keyword: JSON.parse(filterKey)[1] || undefined, page, page_size: pageSize };
    fetchRef.current(params)
      .then((res) => {
        if (s !== seq.current) return;
        setData(res.data);
        setLoadedKey(requestKey);
        setError("");
        if (res.data.page !== page) setPage(res.data.page);
        onLoadedRef.current?.(res.data.items);
      })
      .catch((err) => {
        if (s === seq.current) setError(apiErrorMessage(err, errorText));
      })
      .finally(() => {
        if (s === seq.current) setLoading(false);
      });
  }, [filterKey, page, pageSize, requestKey, reloadKey, errorText]);

  return {
    items: data.items,
    total: data.total,
    totalPages: Math.max(1, data.total_pages || 1),
    counts: data.counts || {},
    // Phần tổng máy chủ trả kèm (nếu có), VD tổng tiền của mọi hóa đơn khớp bộ lọc
    summary: data.summary || null,
    page,
    setPage,
    pageSize,
    // Đổi số dòng mỗi trang: tải lại từ trang 1 với đúng số dòng đã chọn
    setPageSize: (size) => {
      setPageSizeState(size);
      setPage(1);
    },
    pageStart: (page - 1) * pageSize,
    loading,
    // Đã có dữ liệu nhưng đang tải trang / bộ lọc mới
    refreshing: loadedKey !== null && loadedKey !== requestKey && !error,
    error,
    reload: () => setReloadKey((k) => k + 1),
  };
}
