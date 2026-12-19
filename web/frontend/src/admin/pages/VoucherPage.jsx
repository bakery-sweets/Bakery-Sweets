import { useCallback, useEffect, useMemo, useState } from "react";
import AdminHeader from "../components/AdminHeader";
import {
  adminPromotionsApi,
  adminProductPromotionsApi,
  adminSingleUseVouchersApi,
  adminProductsApi,
} from "../../api/admin";
import { formatDate, formatDateTime, formatVND, apiErrorMessage, PROMO_STATUS, imageUrl } from "../../utils/format";
import { saveBlob } from "../../utils/download";
import popup from "../../utils/popup";
import "./OrderList.css";
import "./AdminModal.css";
import "./PromotionWorkspace.css";

const PAGE_SIZE = 10;

const DISPLAY_STATUS = {
  ...PROMO_STATUS,
  Upcoming: { label: "Sắp diễn ra", badge: "cyan" },
};

const PRODUCT_STATE = {
  Running: { label: "Đang áp dụng", badge: "mint" },
  Upcoming: { label: "Sắp diễn ra", badge: "cyan" },
  Paused: { label: "Tạm dừng", badge: "amber" },
  Ended: { label: "Đã kết thúc", badge: "gray" },
};

const VOUCHER_STATUS = {
  Unused: { label: "Chưa dùng", badge: "mint" },
  Used: { label: "Đã dùng", badge: "cyan" },
  Disabled: { label: "Vô hiệu hóa", badge: "gray" },
  Expired: { label: "Hết hạn", badge: "amber" },
};

const pad = (n) => String(n).padStart(2, "0");
const toInput = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
const endOfDay = (days) => {
  const d = new Date();
  d.setDate(d.getDate() + days);
  d.setHours(23, 59, 0, 0);
  return d;
};

const displayStatus = (p, now) => {
  if (p.status === "Expired" || new Date(p.end_date) < now) return "Expired";
  if (p.status === "Active" && new Date(p.start_date) > now) return "Upcoming";
  return p.status;
};

const emptyTier = () => ({ min_order_value: "", discount_percentage: "", max_discount_value: "" });

const toCampaignForm = (p) =>
  p
    ? {
        promotion_id: p.promotion_id,
        promotion_code: p.promotion_code,
        promotion_name: p.promotion_name,
        description: p.description || "",
        start_date: p.start_date.slice(0, 16),
        end_date: p.end_date.slice(0, 16),
        status: p.status,
        budget: Number(p.budget || 0),
        usage_limit_per_user: p.usage_limit_per_user ?? 1,
        total_usage_limit: p.total_usage_limit ?? "",
        tiers: (p.tiers || []).map((t) => ({
          min_order_value: Number(t.min_order_value),
          discount_percentage: Number(t.discount_percentage),
          max_discount_value: Number(t.max_discount_value || 0),
        })),
      }
    : {
        promotion_id: null,
        promotion_code: "",
        promotion_name: "",
        description: "",
        start_date: toInput(new Date()),
        end_date: toInput(endOfDay(30)),
        status: "Active",
        budget: 5000000,
        usage_limit_per_user: 1,
        total_usage_limit: "",
        tiers: [{ min_order_value: 200000, discount_percentage: 10, max_discount_value: 50000 }],
      };

const exportCsv = (vouchers, filename) => {
  const rows = [["Mã", "Mức giảm", "Hạn dùng", "Đợt phát hành"]].concat(
    vouchers.map((v) => [v.code, v.description, v.expires_at ? formatDateTime(v.expires_at) : "Không hết hạn", v.batch_name || ""])
  );
  const csv = rows.map((r) => r.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(",")).join("\r\n");
  saveBlob(new Blob(["\uFEFF" + csv], { type: "text/csv;charset=utf-8" }), filename);
};

export default function VoucherPage() {
  const [campaigns, setCampaigns] = useState([]);
  const [productPromos, setProductPromos] = useState([]);
  const [vouchers, setVouchers] = useState([]);
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Bộ lọc cột trái
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [hasKind, setHasKind] = useState("all");
  const [page, setPage] = useState(1);

  // Master-Detail state
  const [selectedId, setSelectedId] = useState(null);
  const [innerTab, setInnerTab] = useState("products"); // products | invoice | vouchers
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);

  // Modals con
  const [ppForm, setPpForm] = useState(null);
  const [voucherForm, setVoucherForm] = useState(null);
  const [generated, setGenerated] = useState(null);
  const [subSaving, setSubSaving] = useState(false);

  const now = new Date();

  const loadAll = useCallback(async (keepId) => {
    try {
      const [cRes, ppRes, vRes] = await Promise.all([
        adminPromotionsApi.getAll(),
        adminProductPromotionsApi.getAll(),
        adminSingleUseVouchersApi.getAll(),
      ]);
      const list = cRes.data || [];
      setCampaigns(list);
      setProductPromos(ppRes.data || []);
      setVouchers(vRes.data || []);
      setError("");

      setSelectedId((prev) => {
        const target = keepId !== undefined ? keepId : prev;
        if (target && list.some((c) => c.promotion_id === target)) return target;
        return list.length > 0 ? list[0].promotion_id : null;
      });
    } catch (err) {
      setError(apiErrorMessage(err, "Không tải được dữ liệu khuyến mãi"));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
    adminProductsApi.getAll().then((res) => setProducts(res.data || [])).catch(() => setProducts([]));
  }, [loadAll]);

  const selectedCampaign = useMemo(
    () => campaigns.find((c) => c.promotion_id === selectedId) || null,
    [campaigns, selectedId]
  );

  // Đồng bộ form khi đổi chương trình đang chọn
  useEffect(() => {
    if (selectedCampaign) {
      setForm(toCampaignForm(selectedCampaign));
    } else if (!loading && campaigns.length === 0) {
      setForm(toCampaignForm(null));
    }
  }, [selectedCampaign, loading, campaigns.length]);

  const filteredCampaigns = useMemo(() => {
    const q = search.trim().toLowerCase();
    return campaigns.filter((c) => {
      if (statusFilter !== "all" && displayStatus(c, now) !== statusFilter) return false;
      if (hasKind === "products" && !(c.product_count > 0)) return false;
      if (hasKind === "invoice" && !(c.tiers && c.tiers.length > 0)) return false;
      if (hasKind === "vouchers" && !(c.voucher_count > 0)) return false;
      if (!q) return true;
      return `${c.promotion_code} ${c.promotion_name}`.toLowerCase().includes(q);
    });
  }, [campaigns, search, statusFilter, hasKind, now]);

  const totalPages = Math.max(1, Math.ceil(filteredCampaigns.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pageItems = filteredCampaigns.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  // Mục con thuộc chương trình đang chọn
  const currentProducts = useMemo(
    () => productPromos.filter((p) => p.promotion_id === selectedId),
    [productPromos, selectedId]
  );
  const currentVouchers = useMemo(
    () => vouchers.filter((v) => v.promotion_id === selectedId),
    [vouchers, selectedId]
  );

  const handleSelectCampaign = (c) => {
    setSelectedId(c.promotion_id);
    setForm(toCampaignForm(c));
  };

  const handleNewCampaign = () => {
    setSelectedId(null);
    setForm(toCampaignForm(null));
    setInnerTab("invoice");
  };

  const updateTier = (idx, patch) =>
    setForm((f) => ({ ...f, tiers: f.tiers.map((t, i) => (i === idx ? { ...t, ...patch } : t)) }));

  const handleSaveCampaign = async () => {
    if (!form) return;
    if (!form.promotion_code.trim() || !form.promotion_name.trim()) return popup.error("Vui lòng nhập mã và tên chương trình");
    if (!form.start_date || !form.end_date) return popup.error("Vui lòng chọn thời gian áp dụng");
    if (new Date(form.end_date) <= new Date(form.start_date)) return popup.error("Ngày kết thúc phải sau ngày bắt đầu");
    if (!(Number(form.budget) > 0)) return popup.error("Vui lòng nhập ngân sách (quota tiền) > 0");
    if (!(Number(form.usage_limit_per_user) >= 1)) return popup.error("Số lần dùng mỗi khách phải >= 1");
    if (form.total_usage_limit !== "" && !(Number(form.total_usage_limit) >= 1)) return popup.error("Tổng lượt dùng phải >= 1 hoặc để trống");
    if (!form.tiers.length) return popup.error("Chương trình cần ít nhất 1 mức giảm theo hóa đơn");
    for (const t of form.tiers) {
      if (t.min_order_value === "" || Number(t.min_order_value) < 0) return popup.error("Đơn tối thiểu không hợp lệ");
      const pct = Number(t.discount_percentage);
      if (!(pct > 0 && pct <= 100)) return popup.error("% giảm phải từ >0 đến 100");
      if (t.max_discount_value === "" || !(Number(t.max_discount_value) > 0)) return popup.error("Giảm tối đa bắt buộc > 0");
      if (Number(t.max_discount_value) > Number(form.budget)) return popup.error("Giảm tối đa của bậc không được vượt ngân sách chương trình");
    }
    const mins = form.tiers.map((t) => Number(t.min_order_value));
    if (new Set(mins).size !== mins.length) return popup.error("Các mức giảm không được trùng đơn tối thiểu");

    const payload = {
      promotion_code: form.promotion_code.trim().toUpperCase(),
      promotion_name: form.promotion_name.trim(),
      description: form.description,
      start_date: form.start_date,
      end_date: form.end_date,
      status: form.status,
      budget: Number(form.budget),
      usage_limit_per_user: Number(form.usage_limit_per_user),
      total_usage_limit: form.total_usage_limit === "" ? null : Number(form.total_usage_limit),
      tiers: form.tiers.map((t) => ({
        min_order_value: Number(t.min_order_value),
        discount_percentage: Number(t.discount_percentage),
        max_discount_value: Number(t.max_discount_value),
      })),
    };

    setSaving(true);
    try {
      const res = form.promotion_id
        ? await adminPromotionsApi.update(form.promotion_id, payload)
        : await adminPromotionsApi.create(payload);
      popup.success(res.message);
      await loadAll(res.data.promotion_id);
    } catch (err) {
      popup.error(apiErrorMessage(err, "Không thể lưu chương trình"));
    } finally {
      setSaving(false);
    }
  };

  const handleToggleCampaign = async () => {
    if (!selectedCampaign) return;
    const pausing = selectedCampaign.status === "Active";
    const ok = await popup.confirm({
      title: pausing ? "Tạm dừng / kết thúc sớm?" : "Kích hoạt chương trình?",
      message: `${selectedCampaign.promotion_code} - ${selectedCampaign.promotion_name}`,
      confirmText: pausing ? "Tạm dừng" : "Kích hoạt",
      cancelText: "Hủy",
      type: pausing ? "warning" : "success",
      icon: pausing ? "pause" : "play",
    });
    if (!ok) return;
    try {
      await adminPromotionsApi.updateStatus(selectedCampaign.promotion_id, pausing ? "Paused" : "Active");
      popup.success(pausing ? "Đã tạm dừng chương trình" : "Đã kích hoạt chương trình");
      await loadAll(selectedCampaign.promotion_id);
    } catch (err) {
      popup.error(apiErrorMessage(err, "Không thể đổi trạng thái"));
    }
  };

  // ===== Ưu đãi sản phẩm (con) =====
  const openProductModal = (p = null) => {
    if (!selectedCampaign) return popup.error("Vui lòng lưu chương trình trước khi thêm ưu đãi sản phẩm");
    setPpForm(
      p
        ? {
            id: p.id,
            promotion_id: selectedCampaign.promotion_id,
            product_id: String(p.product_id),
            size_id: p.size_id != null ? String(p.size_id) : "",
            discount_percentage: Number(p.discount_percentage),
            start_date: p.start_date.slice(0, 16),
            end_date: p.end_date.slice(0, 16),
            status: p.status,
            note: p.note || "",
          }
        : {
            id: null,
            promotion_id: selectedCampaign.promotion_id,
            product_id: "",
            size_id: "",
            discount_percentage: 10,
            start_date: selectedCampaign.start_date.slice(0, 16),
            end_date: selectedCampaign.end_date.slice(0, 16),
            status: "Active",
            note: "",
          }
    );
  };

  const handleSaveProductPromo = async () => {
    if (!ppForm.product_id) return popup.error("Vui lòng chọn bánh");
    const pct = Number(ppForm.discount_percentage);
    if (!(pct > 0 && pct <= 90)) return popup.error("% giảm phải từ >0 đến 90");
    if (new Date(ppForm.end_date) <= new Date(ppForm.start_date)) return popup.error("Ngày kết thúc phải sau ngày bắt đầu");
    setSubSaving(true);
    try {
      const payload = {
        promotion_id: Number(ppForm.promotion_id),
        product_id: Number(ppForm.product_id),
        size_id: ppForm.size_id ? Number(ppForm.size_id) : null,
        discount_percentage: pct,
        start_date: ppForm.start_date,
        end_date: ppForm.end_date,
        status: ppForm.status,
        note: ppForm.note.trim() || null,
      };
      const res = ppForm.id
        ? await adminProductPromotionsApi.update(ppForm.id, payload)
        : await adminProductPromotionsApi.create(payload);
      popup.success(res.message);
      setPpForm(null);
      await loadAll(selectedId);
    } catch (err) {
      popup.error(apiErrorMessage(err, "Không thể lưu ưu đãi sản phẩm"));
    } finally {
      setSubSaving(false);
    }
  };

  const handleDeleteProductPromo = async (p) => {
    const ok = await popup.confirm({
      title: "Xóa ưu đãi sản phẩm?",
      message: `${p.product_name}${p.size_name ? ` (${p.size_name})` : ""} · -${+Number(p.discount_percentage)}%`,
      confirmText: "Xóa",
      cancelText: "Hủy",
      type: "danger",
      icon: "trash",
    });
    if (!ok) return;
    try {
      await adminProductPromotionsApi.delete(p.id);
      popup.success("Đã xóa ưu đãi sản phẩm");
      await loadAll(selectedId);
    } catch (err) {
      popup.error(apiErrorMessage(err, "Không thể xóa ưu đãi"));
    }
  };

  // ===== Mã voucher dùng 1 lần (con) =====
  const openVoucherModal = () => {
    if (!selectedCampaign) return popup.error("Vui lòng lưu chương trình trước khi sinh mã");
    setVoucherForm({
      promotion_id: selectedCampaign.promotion_id,
      quantity: 5,
      discount_type: "percent",
      discount_value: 10,
      max_discount_value: 30000,
      min_order_value: 100000,
      expires_at: selectedCampaign.end_date.slice(0, 16),
      batch_name: selectedCampaign.promotion_name,
    });
  };

  const handleGenerateVouchers = async () => {
    const qty = Number(voucherForm.quantity);
    const val = Number(voucherForm.discount_value);
    if (!Number.isInteger(qty) || qty < 1 || qty > 500) return popup.error("Số lượng mã từ 1 đến 500");
    if (!(val > 0)) return popup.error("Mức giảm phải > 0");
    if (voucherForm.discount_type === "percent" && val > 100) return popup.error("% giảm tối đa 100%");
    if (voucherForm.discount_type === "percent" && !(Number(voucherForm.max_discount_value) > 0)) {
      return popup.error("Giảm theo % bắt buộc nhập mức giảm tối đa (> 0)");
    }
    setSubSaving(true);
    try {
      const res = await adminSingleUseVouchersApi.generate({
        promotion_id: Number(voucherForm.promotion_id),
        quantity: qty,
        discount_type: voucherForm.discount_type,
        discount_value: val,
        max_discount_value: voucherForm.discount_type === "percent" ? Number(voucherForm.max_discount_value) : null,
        min_order_value: Number(voucherForm.min_order_value || 0),
        expires_at: voucherForm.expires_at || null,
        batch_name: voucherForm.batch_name.trim() || null,
      });
      popup.success(res.message);
      setVoucherForm(null);
      setGenerated(res.data.vouchers);
      await loadAll(selectedId);
    } catch (err) {
      popup.error(apiErrorMessage(err, "Không thể sinh mã"));
    } finally {
      setSubSaving(false);
    }
  };

  const handleToggleVoucher = async (v) => {
    const disabling = v.status === "Unused";
    try {
      const res = await adminSingleUseVouchersApi.updateStatus(v.voucher_id, disabling ? "Disabled" : "Unused");
      popup.success(res.message);
      await loadAll(selectedId);
    } catch (err) {
      popup.error(apiErrorMessage(err, "Không thể đổi trạng thái mã"));
    }
  };

  const selectedProductObj = useMemo(
    () => (ppForm ? products.find((p) => String(p.product_id) === ppForm.product_id) : null),
    [ppForm, products]
  );

  const budgetPct = (c) => {
    const b = Number(c?.budget || 0);
    if (b <= 0) return { spent: 0, committed: 0 };
    return {
      spent: Math.min(100, (Number(c.spent_amount || 0) / b) * 100),
      committed: Math.min(100, (Number(c.committed_amount || 0) / b) * 100),
    };
  };

  const detailStatus = selectedCampaign ? DISPLAY_STATUS[displayStatus(selectedCampaign, now)] || {} : {};
  const isNew = !form?.promotion_id;
  const pct = selectedCampaign ? budgetPct(selectedCampaign) : { spent: 0, committed: 0 };

  return (
    <>
      <AdminHeader />
      <div className="admin-page-container">
        <div className="admin-page-header-row">
          <div className="admin-page-title-group">
            <h1>Khuyến Mãi &amp; Voucher</h1>
            <p>Quản lý tập trung theo từng chương trình: ngân sách (quota tiền), ưu đãi sản phẩm, mức giảm hóa đơn &amp; mã voucher</p>
          </div>
          <div className="admin-page-actions">
            <button className="btn-pill-primary" type="button" onClick={handleNewCampaign}>
              <ion-icon name="add"></ion-icon>
              <span>Thêm Chương Trình</span>
            </button>
          </div>
        </div>

        {/* Thanh tìm kiếm & lọc */}
        <div className="promo-ws-toolbar">
          <div className="promo-ws-search">
            <ion-icon name="search-outline" style={{ color: "#94a3b8", fontSize: "17px" }}></ion-icon>
            <input
              type="text"
              placeholder="Tìm tên chương trình, mã CTKM..."
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
            />
          </div>
          <select className="promo-ws-select" value={hasKind} onChange={(e) => { setHasKind(e.target.value); setPage(1); }}>
            <option value="all">Có giảm theo: Tất cả</option>
            <option value="products">Có ưu đãi sản phẩm</option>
            <option value="invoice">Có mức hóa đơn</option>
            <option value="vouchers">Có mã voucher</option>
          </select>
          <select className="promo-ws-select" value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}>
            <option value="all">Trạng thái: Tất cả</option>
            <option value="Active">Đang chạy</option>
            <option value="Upcoming">Sắp diễn ra</option>
            <option value="Paused">Tạm dừng</option>
            <option value="Draft">Bản nháp</option>
            <option value="Expired">Hết hạn</option>
          </select>
          <button type="button" className="btn-pill-outline" onClick={() => loadAll(selectedId)}>
            <ion-icon name="refresh-outline"></ion-icon>
            <span>Làm mới</span>
          </button>
        </div>

        {error && <div style={{ color: "#b91c1c", fontWeight: "600", marginBottom: "12px" }}>{error}</div>}

        <div className="promo-ws-grid">
          {/* CỘT TRÁI: Danh sách chương trình */}
          <div className="promo-ws-master">
            <div className="promo-ws-list">
              {loading && <div style={{ padding: "24px", textAlign: "center", color: "#94a3b8", fontSize: "13px" }}>Đang tải...</div>}
              {!loading && pageItems.length === 0 && (
                <div style={{ padding: "24px", textAlign: "center", color: "#94a3b8", fontSize: "13px" }}>Không có chương trình nào.</div>
              )}
              {pageItems.map((c) => {
                const ds = displayStatus(c, now);
                const st = DISPLAY_STATUS[ds] || {};
                const active = selectedId === c.promotion_id && !isNew;
                const bp = budgetPct(c);
                return (
                  <button
                    key={c.promotion_id}
                    type="button"
                    className={`promo-ws-card ${active ? "active" : ""}`}
                    onClick={() => handleSelectCampaign(c)}
                  >
                    <div className="promo-ws-card-top">
                      <div className="promo-ws-card-title">{c.promotion_name}</div>
                      <span className={`badge-pill ${st.badge || ""}`} style={{ fontSize: "10.5px", whiteSpace: "nowrap" }}>
                        {st.label || c.status}
                      </span>
                    </div>
                    <div className="promo-ws-card-meta">
                      <strong>{c.promotion_code}</strong> · {formatDate(c.start_date)} – {formatDate(c.end_date)}
                    </div>
                    <div className="promo-ws-chips">
                      <span className="promo-ws-chip">{c.product_count} sản phẩm</span>
                      <span className="promo-ws-chip">{(c.tiers || []).length} mức HĐ</span>
                      <span className="promo-ws-chip">{c.voucher_count} voucher</span>
                    </div>
                    <div className="promo-ws-mini-bar" title={`Đã chi ${formatVND(c.spent_amount)} / ${formatVND(c.budget)}`}>
                      <div style={{ width: `${bp.spent}%` }} />
                    </div>
                  </button>
                );
              })}
            </div>

            <div className="promo-ws-pager">
              <span>{filteredCampaigns.length} chương trình</span>
              <div style={{ display: "flex", gap: "6px", alignItems: "center" }}>
                <button type="button" className="tab-pill-btn" disabled={safePage === 1} onClick={() => setPage(safePage - 1)} style={{ padding: "4px 10px" }}>‹</button>
                <strong style={{ color: "#1e293b" }}>{safePage}/{totalPages}</strong>
                <button type="button" className="tab-pill-btn" disabled={safePage === totalPages} onClick={() => setPage(safePage + 1)} style={{ padding: "4px 10px" }}>›</button>
              </div>
            </div>
          </div>

          {/* CỘT PHẢI: Chi tiết chương trình */}
          <div className="promo-ws-detail">
            {form && (
              <>
                <div className="promo-ws-detail-head">
                  <div className="promo-ws-detail-title">
                    <h2>{isNew ? "Chương trình mới" : form.promotion_name || selectedCampaign?.promotion_name}</h2>
                    {!isNew && (
                      <span className={`badge-pill ${detailStatus.badge || ""}`} style={{ fontSize: "11.5px" }}>
                        {detailStatus.label || selectedCampaign?.status}
                      </span>
                    )}
                  </div>
                  <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                    <button type="button" className="btn-pill-outline" onClick={handleNewCampaign}>Thêm mới</button>
                    <button type="button" className="btn-pill-primary" disabled={saving} onClick={handleSaveCampaign}>
                      {saving ? "Đang lưu..." : "Lưu"}
                    </button>
                    {!isNew && selectedCampaign && displayStatus(selectedCampaign, now) !== "Expired" && (
                      <button type="button" className="btn-pill-outline" onClick={handleToggleCampaign}>
                        {selectedCampaign.status === "Active" ? "Tạm dừng" : "Kích hoạt"}
                      </button>
                    )}
                  </div>
                </div>

                {/* Thông tin chung */}
                <div className="promo-ws-form-grid">
                  <div>
                    <label className="promo-ws-label">Mã chương trình *</label>
                    <input
                      className="promo-ws-input"
                      style={{ textTransform: "uppercase", fontWeight: "700" }}
                      value={form.promotion_code}
                      onChange={(e) => setForm({ ...form, promotion_code: e.target.value.toUpperCase() })}
                      placeholder="VD: TET2026"
                    />
                  </div>
                  <div>
                    <label className="promo-ws-label">Tên chương trình *</label>
                    <input
                      className="promo-ws-input"
                      value={form.promotion_name}
                      onChange={(e) => setForm({ ...form, promotion_name: e.target.value })}
                      placeholder="VD: Khuyến mãi cuối năm"
                    />
                  </div>
                  <div>
                    <label className="promo-ws-label">Ngân sách tối đa (đ) *</label>
                    <input
                      type="number"
                      min="1000"
                      step="10000"
                      className="promo-ws-input"
                      style={{ fontWeight: "700" }}
                      value={form.budget}
                      onChange={(e) => setForm({ ...form, budget: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className="promo-ws-label">Trạng thái</label>
                    <select className="promo-ws-input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                      {Object.entries(PROMO_STATUS).map(([k, s]) => (
                        <option key={k} value={k}>{s.label}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="promo-ws-label">Bắt đầu *</label>
                    <input type="datetime-local" className="promo-ws-input" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} />
                  </div>
                  <div>
                    <label className="promo-ws-label">Kết thúc *</label>
                    <input type="datetime-local" className="promo-ws-input" value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} />
                  </div>
                  <div>
                    <label className="promo-ws-label">Lượt dùng / khách *</label>
                    <input type="number" min="1" className="promo-ws-input" value={form.usage_limit_per_user} onChange={(e) => setForm({ ...form, usage_limit_per_user: e.target.value })} />
                  </div>
                  <div>
                    <label className="promo-ws-label">Tổng lượt dùng</label>
                    <input type="number" min="1" placeholder="Không giới hạn" className="promo-ws-input" value={form.total_usage_limit} onChange={(e) => setForm({ ...form, total_usage_limit: e.target.value })} />
                  </div>
                </div>

                {/* Hộp hiển thị Quota ngân sách */}
                {!isNew && selectedCampaign && (
                  <div className="promo-ws-budget-box">
                    <div className="promo-ws-budget-row">
                      <span>Đã chi thực tế: <strong style={{ color: "#de5d7c" }}>{formatVND(selectedCampaign.spent_amount)}</strong> / {formatVND(selectedCampaign.budget)}</span>
                      <span>Đang giữ mã: <strong style={{ color: "#d97706" }}>{formatVND(selectedCampaign.committed_amount)}</strong></span>
                      <span>Còn được phát hành: <strong style={{ color: "#0f766e" }}>{formatVND(selectedCampaign.available_to_issue)}</strong></span>
                    </div>
                    <div className="promo-ws-budget-bar">
                      <div className="promo-ws-budget-spent" style={{ width: `${pct.spent}%` }} />
                      <div className="promo-ws-budget-committed" style={{ width: `${Math.min(100 - pct.spent, pct.committed)}%` }} />
                    </div>
                  </div>
                )}

                {/* 3 tab con bên trong chương trình */}
                <div className="promo-ws-inner-tabs">
                  <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                    <button type="button" className={`promo-ws-tab-pill ${innerTab === "products" ? "active" : ""}`} onClick={() => setInnerTab("products")}>
                      Sản phẩm <span className="promo-ws-tab-count">{isNew ? 0 : currentProducts.length}</span>
                    </button>
                    <button type="button" className={`promo-ws-tab-pill ${innerTab === "invoice" ? "active" : ""}`} onClick={() => setInnerTab("invoice")}>
                      Hóa đơn <span className="promo-ws-tab-count">{form.tiers.length}</span>
                    </button>
                    <button type="button" className={`promo-ws-tab-pill ${innerTab === "vouchers" ? "active" : ""}`} onClick={() => setInnerTab("vouchers")}>
                      Voucher <span className="promo-ws-tab-count">{isNew ? 0 : currentVouchers.length}</span>
                    </button>
                  </div>

                  {!isNew && innerTab === "products" && (
                    <button type="button" className="btn-pill-primary" style={{ padding: "7px 14px", fontSize: "12.5px" }} onClick={() => openProductModal(null)}>
                      <ion-icon name="add"></ion-icon>
                      <span>Thêm SP giảm giá</span>
                    </button>
                  )}
                  {!isNew && innerTab === "vouchers" && (
                    <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                      {currentVouchers.some((v) => !v.is_expired && v.status === "Unused") && (
                        <button
                          type="button"
                          className="btn-pill-outline"
                          style={{ padding: "7px 12px", fontSize: "12.5px" }}
                          onClick={() => exportCsv(currentVouchers.filter((v) => !v.is_expired && v.status === "Unused"), `voucher-${selectedCampaign.promotion_code}.csv`)}
                        >
                          <ion-icon name="download-outline"></ion-icon>
                          <span>CSV</span>
                        </button>
                      )}
                      <button type="button" className="btn-pill-primary" style={{ padding: "7px 14px", fontSize: "12.5px" }} onClick={openVoucherModal}>
                        <ion-icon name="sparkles-outline"></ion-icon>
                        <span>Sinh mã hàng loạt</span>
                      </button>
                    </div>
                  )}
                </div>

                {isNew && innerTab !== "invoice" && (
                  <div className="promo-ws-banner">
                    Hãy bấm <strong>Lưu</strong> để tạo chương trình trước, sau đó bạn có thể thêm ưu đãi sản phẩm hoặc sinh mã voucher trong ngân sách của chương trình.
                  </div>
                )}

                {/* TAB 1: SẢN PHẨM */}
                {innerTab === "products" && !isNew && (
                  <div className="admin-table-clean-wrapper" style={{ marginTop: "12px" }}>
                    <table className="admin-table-clean">
                      <thead>
                        <tr>
                          <th>SẢN PHẨM</th>
                          <th>% GIẢM</th>
                          <th>GIÁ SAU GIẢM</th>
                          <th>TRẠNG THÁI</th>
                          <th style={{ textAlign: "right" }}>THAO TÁC</th>
                        </tr>
                      </thead>
                      <tbody>
                        {currentProducts.length === 0 && (
                          <tr><td colSpan="5" style={{ textAlign: "center", color: "#94a3b8" }}>Chưa có ưu đãi sản phẩm nào trong chương trình này.</td></tr>
                        )}
                        {currentProducts.map((p) => {
                          const st = PRODUCT_STATE[p.state] || {};
                          return (
                            <tr key={p.id}>
                              <td>
                                <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                                  <img
                                    src={imageUrl(p.image)}
                                    alt=""
                                    width="36"
                                    height="36"
                                    style={{ borderRadius: "8px", objectFit: "cover" }}
                                    onError={(e) => { e.target.onerror = null; e.target.src = "/assets/Img/Sweets1.png"; }}
                                  />
                                  <div>
                                    <div style={{ fontWeight: "700", color: "#1e293b", fontSize: "13px" }}>{p.product_name}</div>
                                    <div style={{ fontSize: "11.5px", color: "#64748b" }}>{p.size_name || "Mọi size"}</div>
                                  </div>
                                </div>
                              </td>
                              <td><span className="badge-pill pink">-{+Number(p.discount_percentage)}%</span></td>
                              <td style={{ fontSize: "12px" }}>
                                {p.prices.map((s) => (
                                  <div key={s.size_id}>
                                    <span style={{ color: "#64748b" }}>{s.size_name}: </span>
                                    <span style={{ textDecoration: "line-through", color: "#94a3b8" }}>{formatVND(s.price)}</span>{" "}
                                    <strong>{formatVND(s.sale_price)}</strong>
                                  </div>
                                ))}
                              </td>
                              <td><span className={`badge-pill ${st.badge || ""}`} style={{ fontSize: "11px" }}>{st.label || p.state}</span></td>
                              <td style={{ textAlign: "right" }}>
                                <div style={{ display: "inline-flex", gap: "6px" }}>
                                  <button type="button" className="btn-pill-outline" style={{ padding: "4px 10px", fontSize: "12px" }} onClick={() => openProductModal(p)}>Sửa</button>
                                  <button
                                    type="button"
                                    onClick={() => handleDeleteProductPromo(p)}
                                    style={{ padding: "4px 8px", border: "1px solid #fecdd3", background: "#fff1f2", color: "#e11d48", borderRadius: "9999px", cursor: "pointer" }}
                                  >
                                    <ion-icon name="trash-outline"></ion-icon>
                                  </button>
                                </div>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}

                {/* TAB 2: HÓA ĐƠN */}
                {innerTab === "invoice" && (
                  <div style={{ marginTop: "12px" }}>
                    <div className="promo-ws-banner" style={{ marginTop: 0, marginBottom: "12px" }}>
                      Khách áp dụng mức cao nhất mà tổng tiền đơn đạt tới. <strong>Giảm tối đa</strong> bắt buộc &gt; 0 và không vượt ngân sách chương trình.
                    </div>
                    <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
                      {form.tiers.map((t, idx) => (
                        <div key={idx} style={{ display: "grid", gridTemplateColumns: "80px 1.2fr 0.8fr 1.2fr 36px", gap: "8px", alignItems: "end" }}>
                          <div style={{ fontSize: "12.5px", fontWeight: "700", color: "#64748b", paddingBottom: "10px" }}>Mức {idx + 1}</div>
                          <div>
                            {idx === 0 && <label className="promo-ws-label">Hóa đơn từ (đ) *</label>}
                            <input type="number" min="0" step="1000" className="promo-ws-input" value={t.min_order_value} onChange={(e) => updateTier(idx, { min_order_value: e.target.value })} />
                          </div>
                          <div>
                            {idx === 0 && <label className="promo-ws-label">% Giảm *</label>}
                            <input type="number" min="1" max="100" step="0.5" className="promo-ws-input" value={t.discount_percentage} onChange={(e) => updateTier(idx, { discount_percentage: e.target.value })} />
                          </div>
                          <div>
                            {idx === 0 && <label className="promo-ws-label">Giảm tối đa (đ) *</label>}
                            <input type="number" min="1000" step="1000" className="promo-ws-input" value={t.max_discount_value} onChange={(e) => updateTier(idx, { max_discount_value: e.target.value })} />
                          </div>
                          <button
                            type="button"
                            disabled={form.tiers.length === 1}
                            onClick={() => setForm({ ...form, tiers: form.tiers.filter((_, i) => i !== idx) })}
                            style={{ height: "36px", border: "1px solid #fecdd3", background: "#fff1f2", color: "#e11d48", borderRadius: "10px", cursor: form.tiers.length === 1 ? "not-allowed" : "pointer", opacity: form.tiers.length === 1 ? 0.4 : 1 }}
                          >
                            <ion-icon name="trash-outline"></ion-icon>
                          </button>
                        </div>
                      ))}
                    </div>
                    <div style={{ marginTop: "12px", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px" }}>
                      <button type="button" className="btn-pill-outline" onClick={() => setForm({ ...form, tiers: [...form.tiers, emptyTier()] })}>
                        <ion-icon name="add"></ion-icon>
                        <span>Thêm mức giảm</span>
                      </button>
                      {!isNew && selectedCampaign && (
                        <span style={{ fontSize: "12.5px", color: "#64748b" }}>
                          Đã áp dụng cho <strong>{selectedCampaign.used_count}</strong> đơn hàng
                        </span>
                      )}
                    </div>
                  </div>
                )}

                {/* TAB 3: VOUCHER */}
                {innerTab === "vouchers" && !isNew && (
                  <div className="admin-table-clean-wrapper" style={{ marginTop: "12px" }}>
                    <table className="admin-table-clean">
                      <thead>
                        <tr>
                          <th>MÃ VOUCHER</th>
                          <th>TÊN ĐỢT / MỨC GIẢM</th>
                          <th>HẠN DÙNG</th>
                          <th>TÌNH TRẠNG</th>
                          <th style={{ textAlign: "right" }}>THAO TÁC</th>
                        </tr>
                      </thead>
                      <tbody>
                        {currentVouchers.length === 0 && (
                          <tr><td colSpan="5" style={{ textAlign: "center", color: "#94a3b8" }}>Chưa có mã voucher nào trong chương trình này.</td></tr>
                        )}
                        {currentVouchers.map((v) => {
                          const ds = v.is_expired ? "Expired" : v.status;
                          const st = VOUCHER_STATUS[ds] || {};
                          return (
                            <tr key={v.voucher_id}>
                              <td>
                                <button
                                  type="button"
                                  className="badge-pill pink promo-ws-code"
                                  style={{ border: "none", cursor: "pointer" }}
                                  onClick={() => navigator.clipboard?.writeText(v.code).then(() => popup.success(`Đã sao chép ${v.code}`))}
                                >
                                  {v.code}
                                </button>
                              </td>
                              <td style={{ fontSize: "12.5px" }}>
                                {v.batch_name && <div style={{ fontWeight: "700", color: "#1e293b" }}>{v.batch_name}</div>}
                                <div style={{ color: "#64748b" }}>{v.description}</div>
                              </td>
                              <td style={{ fontSize: "12px" }}>{v.expires_at ? formatDateTime(v.expires_at) : "Không hạn"}</td>
                              <td>
                                <span className={`badge-pill ${st.badge || ""}`} style={{ fontSize: "11px" }}>
                                  {v.status === "Used" ? `Đã dùng (${v.used_order_code || `#${v.used_order_id}`})` : st.label || v.status}
                                </span>
                              </td>
                              <td style={{ textAlign: "right" }}>
                                {v.status !== "Used" && (
                                  <button type="button" className="btn-pill-outline" style={{ padding: "4px 10px", fontSize: "12px" }} onClick={() => handleToggleVoucher(v)}>
                                    {v.status === "Unused" ? "Vô hiệu hóa" : "Kích hoạt lại"}
                                  </button>
                                )}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </>
            )}
          </div>
        </div>

        {/* Modal thêm/sửa ưu đãi sản phẩm */}
        {ppForm && (
          <div className="order-modal-overlay">
            <div className="order-modal" role="dialog" aria-modal="true" style={{ maxWidth: "600px" }}>
              <div className="order-modal-header">
                <div>
                  <span className="order-modal-eyebrow">{selectedCampaign?.promotion_code}</span>
                  <h3 className="order-modal-title">{ppForm.id ? "Sửa ưu đãi sản phẩm" : "Thêm ưu đãi sản phẩm"}</h3>
                </div>
                <button type="button" className="order-modal-close" onClick={() => setPpForm(null)}>
                  <ion-icon name="close-outline"></ion-icon>
                </button>
              </div>
              <div className="promo-ws-form-grid">
                <div>
                  <label className="promo-ws-label">Sản phẩm *</label>
                  <select className="promo-ws-input" value={ppForm.product_id} onChange={(e) => setPpForm({ ...ppForm, product_id: e.target.value, size_id: "" })}>
                    <option value="">-- Chọn bánh --</option>
                    {products.filter((p) => p.status === "Available" || String(p.product_id) === ppForm.product_id).map((p) => (
                      <option key={p.product_id} value={p.product_id}>{p.product_name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="promo-ws-label">Kích cỡ</label>
                  <select className="promo-ws-input" value={ppForm.size_id} onChange={(e) => setPpForm({ ...ppForm, size_id: e.target.value })} disabled={!selectedProductObj}>
                    <option value="">Mọi size</option>
                    {(selectedProductObj?.sizes || []).map((s) => (
                      <option key={s.size_id} value={s.size_id}>{s.size_name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="promo-ws-label">Giảm (%) *</label>
                  <input type="number" min="1" max="90" className="promo-ws-input" value={ppForm.discount_percentage} onChange={(e) => setPpForm({ ...ppForm, discount_percentage: e.target.value })} />
                </div>
                <div>
                  <label className="promo-ws-label">Trạng thái</label>
                  <select className="promo-ws-input" value={ppForm.status} onChange={(e) => setPpForm({ ...ppForm, status: e.target.value })}>
                    <option value="Active">Áp dụng</option>
                    <option value="Paused">Tạm dừng</option>
                  </select>
                </div>
                <div>
                  <label className="promo-ws-label">Bắt đầu *</label>
                  <input type="datetime-local" className="promo-ws-input" value={ppForm.start_date} onChange={(e) => setPpForm({ ...ppForm, start_date: e.target.value })} />
                </div>
                <div>
                  <label className="promo-ws-label">Kết thúc *</label>
                  <input type="datetime-local" className="promo-ws-input" value={ppForm.end_date} onChange={(e) => setPpForm({ ...ppForm, end_date: e.target.value })} />
                </div>
              </div>
              <div style={{ marginTop: "12px" }}>
                <label className="promo-ws-label">Ghi chú nội bộ</label>
                <input className="promo-ws-input" value={ppForm.note} onChange={(e) => setPpForm({ ...ppForm, note: e.target.value })} placeholder="VD: Mẻ bánh trong ngày" />
              </div>
              <div className="order-modal-footer">
                <div className="order-modal-footer-actions">
                  <button type="button" className="order-btn-secondary" onClick={() => setPpForm(null)}>Hủy</button>
                  <button type="button" className="btn-pill-primary order-btn-primary" disabled={subSaving} onClick={handleSaveProductPromo}>
                    {subSaving ? "Đang lưu..." : "Lưu ưu đãi"}
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Modal sinh mã voucher hàng loạt */}
        {voucherForm && selectedCampaign && (
          <div className="order-modal-overlay">
            <div className="order-modal" role="dialog" aria-modal="true" style={{ maxWidth: "580px" }}>
              <div className="order-modal-header">
                <div>
                  <span className="order-modal-eyebrow">{selectedCampaign.promotion_code} · còn phát hành {formatVND(selectedCampaign.available_to_issue)}</span>
                  <h3 className="order-modal-title">Sinh mã voucher hàng loạt</h3>
                </div>
                <button type="button" className="order-modal-close" onClick={() => setVoucherForm(null)}>
                  <ion-icon name="close-outline"></ion-icon>
                </button>
              </div>
              <div className="promo-ws-form-grid">
                <div>
                  <label className="promo-ws-label">Số lượng mã *</label>
                  <input type="number" min="1" max="500" className="promo-ws-input" value={voucherForm.quantity} onChange={(e) => setVoucherForm({ ...voucherForm, quantity: e.target.value })} />
                </div>
                <div>
                  <label className="promo-ws-label">Kiểu giảm *</label>
                  <select className="promo-ws-input" value={voucherForm.discount_type} onChange={(e) => setVoucherForm({ ...voucherForm, discount_type: e.target.value, discount_value: e.target.value === "percent" ? 10 : 20000 })}>
                    <option value="percent">Giảm theo %</option>
                    <option value="fixed">Giảm tiền cố định</option>
                  </select>
                </div>
                <div>
                  <label className="promo-ws-label">{voucherForm.discount_type === "percent" ? "Giảm (%) *" : "Số tiền giảm (đ) *"}</label>
                  <input type="number" min="1" className="promo-ws-input" value={voucherForm.discount_value} onChange={(e) => setVoucherForm({ ...voucherForm, discount_value: e.target.value })} />
                </div>
                {voucherForm.discount_type === "percent" && (
                  <div>
                    <label className="promo-ws-label">Giảm tối đa (đ) *</label>
                    <input type="number" min="1000" step="1000" className="promo-ws-input" value={voucherForm.max_discount_value} onChange={(e) => setVoucherForm({ ...voucherForm, max_discount_value: e.target.value })} />
                  </div>
                )}
                <div>
                  <label className="promo-ws-label">Đơn tối thiểu (đ)</label>
                  <input type="number" min="0" step="1000" className="promo-ws-input" value={voucherForm.min_order_value} onChange={(e) => setVoucherForm({ ...voucherForm, min_order_value: e.target.value })} />
                </div>
                <div>
                  <label className="promo-ws-label">Hạn dùng</label>
                  <input type="datetime-local" className="promo-ws-input" value={voucherForm.expires_at} onChange={(e) => setVoucherForm({ ...voucherForm, expires_at: e.target.value })} />
                </div>
              </div>
              <div style={{ marginTop: "12px" }}>
                <label className="promo-ws-label">Tên đợt phát hành</label>
                <input className="promo-ws-input" value={voucherForm.batch_name} onChange={(e) => setVoucherForm({ ...voucherForm, batch_name: e.target.value })} />
              </div>
              {(() => {
                const cap = voucherForm.discount_type === "fixed" ? Number(voucherForm.discount_value || 0) : Number(voucherForm.max_discount_value || 0);
                const est = cap * Number(voucherForm.quantity || 0);
                const over = est > Number(selectedCampaign.available_to_issue);
                return (
                  <div className="promo-ws-budget-box" style={{ background: over ? "#fff1f2" : "#f0fdf4", borderColor: over ? "#fecdd3" : "#bbf7d0" }}>
                    <span style={{ fontSize: "12.5px", color: over ? "#e11d48" : "#166534", fontWeight: "700" }}>
                      Dự kiến tối đa đợt này: {formatVND(est)} / còn phát hành: {formatVND(selectedCampaign.available_to_issue)}
                      {over && " — Vượt ngân sách!"}
                    </span>
                  </div>
                );
              })()}
              <div className="order-modal-footer">
                <div className="order-modal-footer-actions">
                  <button type="button" className="order-btn-secondary" onClick={() => setVoucherForm(null)}>Hủy</button>
                  <button type="button" className="btn-pill-primary order-btn-primary" disabled={subSaving} onClick={handleGenerateVouchers}>
                    {subSaving ? "Đang sinh..." : `Sinh ${voucherForm.quantity || 0} mã`}
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Kết quả vừa sinh */}
        {generated && (
          <div className="order-modal-overlay">
            <div className="order-modal" role="dialog" aria-modal="true" style={{ maxWidth: "520px" }}>
              <div className="order-modal-header">
                <div>
                  <span className="order-modal-eyebrow">ĐÃ SINH MÃ THÀNH CÔNG</span>
                  <h3 className="order-modal-title">{generated.length} mã mới</h3>
                </div>
                <button type="button" className="order-modal-close" onClick={() => setGenerated(null)}>
                  <ion-icon name="close-outline"></ion-icon>
                </button>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(110px, 1fr))", gap: "8px", maxHeight: "260px", overflowY: "auto" }}>
                {generated.map((v) => (
                  <span key={v.voucher_id} className="badge-pill pink promo-ws-code" style={{ justifyContent: "center" }}>{v.code}</span>
                ))}
              </div>
              <div className="order-modal-footer">
                <div className="order-modal-footer-actions">
                  <button type="button" className="order-btn-secondary" onClick={() => exportCsv(generated, `ma-giam-gia-${Date.now()}.csv`)}>Tải CSV</button>
                  <button type="button" className="btn-pill-primary order-btn-primary" onClick={() => navigator.clipboard?.writeText(generated.map((v) => v.code).join("\n")).then(() => popup.success("Đã sao chép tất cả mã"))}>
                    Sao chép tất cả
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
