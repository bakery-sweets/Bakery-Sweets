import { useCallback, useEffect, useState } from "react";
import AdminHeader from "../components/AdminHeader";
import ProductTabs from "../components/ProductTabs";
import { adminCategoriesApi } from "../../api/admin";
import { apiErrorMessage } from "../../utils/format";
import popup from "../../utils/popup";
import "./OrderList.css";
import "./AdminModal.css";

const labelStyle = { display: "block", fontSize: "13px", fontWeight: "600", color: "#334155", marginBottom: "6px" };
const inputStyle = { width: "100%", padding: "10px 12px", border: "1px solid #cbd5e1", borderRadius: "8px", fontSize: "13.5px", boxSizing: "border-box", background: "#fff", fontFamily: "inherit" };

const emptyForm = () => ({ category_id: null, category_name: "", description: "" });

// Quản lý danh mục (loại bánh): thêm / sửa / xóa / tìm kiếm. Tìm kiếm chạy ở backend (GET /admin/categories?search=)
export default function CategoryList() {
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);

  const loadData = useCallback(async (keyword) => {
    setLoading(true);
    try {
      const res = await adminCategoriesApi.getAll(keyword ? { search: keyword } : undefined);
      setCategories(res.data);
      setError("");
    } catch (err) {
      setError(apiErrorMessage(err, "Không tải được danh sách danh mục"));
    } finally {
      setLoading(false);
    }
  }, []);

  // Gõ xong 300ms mới gọi API để không gửi request theo từng phím
  useEffect(() => {
    const timer = setTimeout(() => loadData(search.trim()), 300);
    return () => clearTimeout(timer);
  }, [search, loadData]);

  const handleSubmit = async () => {
    const name = form.category_name.trim();
    if (!name) return popup.error("Vui lòng nhập tên danh mục");

    const payload = { category_name: name, description: form.description.trim() || null };
    setSaving(true);
    try {
      const res = form.category_id
        ? await adminCategoriesApi.update(form.category_id, payload)
        : await adminCategoriesApi.create(payload);
      popup.success(res.message);
      setForm(null);
      await loadData(search.trim());
    } catch (err) {
      popup.error(apiErrorMessage(err, "Không thể lưu danh mục"));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (c) => {
    if (c.product_count > 0) {
      return popup.error(`Danh mục "${c.category_name}" còn ${c.product_count} bánh. Hãy chuyển các bánh sang danh mục khác trước khi xóa.`);
    }
    const confirmed = await popup.confirm({
      title: "Xóa danh mục?",
      message: c.category_name,
      subtitle: "Danh mục sẽ bị xóa vĩnh viễn.",
      confirmText: "Xóa",
      cancelText: "Hủy bỏ",
      type: "danger",
    });
    if (!confirmed) return;
    try {
      const res = await adminCategoriesApi.delete(c.category_id);
      popup.success(res.message);
      await loadData(search.trim());
    } catch (err) {
      popup.error(apiErrorMessage(err, "Không thể xóa danh mục"));
    }
  };

  return (
    <>
      <AdminHeader />

      <div className="admin-page-container">
        <div className="admin-page-header-row">
          <div className="admin-page-title-group">
            <h1>Danh Mục Bánh</h1>
            <p>Loại bánh dùng để phân loại bánh trên cửa hàng và trong báo cáo</p>
          </div>
          <div className="admin-page-actions">
            <button className="btn-pill-primary" type="button" onClick={() => setForm(emptyForm())}>
              <ion-icon name="add"></ion-icon>
              <span>Thêm Danh Mục</span>
            </button>
          </div>
        </div>

        {/* Bánh | Loại bánh */}
        <ProductTabs />

        <div className="admin-card-box">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "20px", flexWrap: "wrap", gap: "12px" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "10px", background: "#f8fafc", padding: "8px 16px", borderRadius: "9999px", border: "1px solid #f1f2f4", width: "320px", maxWidth: "100%", boxSizing: "border-box" }}>
              <ion-icon name="search-outline" style={{ color: "#94a3b8", fontSize: "17px" }}></ion-icon>
              <input
                type="text"
                placeholder="Tìm theo tên hoặc mô tả..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                style={{ border: "none", background: "transparent", outline: "none", fontSize: "13px", width: "100%", color: "#1e293b", fontFamily: "inherit" }}
              />
            </div>
            <div style={{ fontSize: "13px", color: "#8c9ba5", fontWeight: "600" }}>
              Hiển thị <span style={{ color: "#1e293b", fontWeight: "800" }}>{categories.length}</span> danh mục
            </div>
          </div>

          {error && <div style={{ color: "#b91c1c", fontWeight: "600", marginBottom: "12px" }}>{error}</div>}

          <div className="admin-table-clean-wrapper">
            <table className="admin-table-clean">
              <thead>
                <tr>
                  <th>MÃ</th>
                  <th>TÊN DANH MỤC</th>
                  <th>MÔ TẢ</th>
                  <th>SỐ BÁNH</th>
                  <th style={{ textAlign: "right" }}>THAO TÁC</th>
                </tr>
              </thead>
              <tbody>
                {categories.length === 0 && (
                  <tr>
                    <td colSpan="5" style={{ textAlign: "center", color: "#8c9ba5" }}>
                      {loading ? "Đang tải..." : search.trim() ? `Không có danh mục nào khớp "${search.trim()}".` : "Chưa có danh mục nào."}
                    </td>
                  </tr>
                )}
                {categories.map((c) => (
                  <tr key={c.category_id}>
                    <td style={{ fontWeight: "700", color: "#8c9ba5" }}>#{c.category_id}</td>
                    <td>
                      <span className="badge-pill pink" style={{ fontSize: "12px", fontWeight: "700" }}>{c.category_name}</span>
                    </td>
                    <td style={{ fontSize: "12.5px", color: "#475569", maxWidth: "380px" }}>{c.description || "—"}</td>
                    <td style={{ fontWeight: "700", color: "#1e293b" }}>{c.product_count}</td>
                    <td style={{ textAlign: "right" }}>
                      <div style={{ display: "inline-flex", gap: "6px" }}>
                        <button
                          type="button"
                          className="btn-pill-outline"
                          style={{ padding: "5px 12px", fontSize: "12px" }}
                          onClick={() => setForm({ category_id: c.category_id, category_name: c.category_name, description: c.description || "" })}
                        >
                          Sửa
                        </button>
                        <button
                          type="button"
                          className="btn-pill-outline"
                          style={{ padding: "5px 12px", fontSize: "12px", color: "#e11d48", borderColor: "#fecdd3" }}
                          title={c.product_count > 0 ? "Danh mục còn bánh, không thể xóa" : "Xóa danh mục"}
                          onClick={() => handleDelete(c)}
                        >
                          Xóa
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {form && (
          <div className="order-modal-overlay">
            <div className="order-modal" role="dialog" aria-modal="true" aria-labelledby="category-form-title" style={{ maxWidth: "520px" }}>
              <div className="order-modal-header">
                <div>
                  <span className="order-modal-eyebrow">{form.category_id ? "CẬP NHẬT DANH MỤC" : "THÊM DANH MỤC"}</span>
                  <h3 id="category-form-title" className="order-modal-title">{form.category_name.trim() || "Danh mục mới"}</h3>
                </div>
                <button type="button" className="order-modal-close" aria-label="Đóng" onClick={() => setForm(null)}>
                  <ion-icon name="close-outline"></ion-icon>
                </button>
              </div>

              <div>
                <label style={labelStyle}>Tên danh mục *</label>
                <input
                  type="text"
                  maxLength="255"
                  placeholder="VD: Bánh Kem Sinh Nhật"
                  value={form.category_name}
                  onChange={(e) => setForm({ ...form, category_name: e.target.value })}
                  style={inputStyle}
                  autoFocus
                />
              </div>
              <div style={{ marginTop: "14px" }}>
                <label style={labelStyle}>Mô tả</label>
                <textarea
                  rows="3"
                  placeholder="Mô tả ngắn hiển thị cho khách"
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  style={inputStyle}
                ></textarea>
              </div>

              <div className="order-modal-footer">
                <div className="order-modal-footer-actions">
                  <button type="button" className="order-btn-secondary" onClick={() => setForm(null)}>
                    <span>Hủy bỏ</span>
                  </button>
                  <button type="button" className="btn-pill-primary order-btn-primary" disabled={saving} onClick={handleSubmit}>
                    <ion-icon name="checkmark-circle-outline"></ion-icon>
                    <span>{form.category_id ? "Lưu Thay Đổi" : "Thêm Danh Mục"}</span>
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
