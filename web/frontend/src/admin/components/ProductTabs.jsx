import { useSearchParams } from "react-router-dom";

// Trang "Danh Mục Bánh" gộp 2 phần: bánh và loại bánh (giống trang Voucher & Khuyến Mãi).
// Chọn tab bằng ?tab= trên URL để tải lại trang vẫn giữ đúng tab.
const PRODUCT_TABS = [
  { key: "products", label: "Bánh", icon: "cafe-outline", hint: "Thêm, sửa bánh, giá & tồn kho theo kích cỡ" },
  { key: "categories", label: "Loại Bánh", icon: "layers-outline", hint: "Thêm, sửa, xóa, tìm loại bánh (Mousse, Croissant...)" },
];

export const useProductTab = () => {
  const [params, setParams] = useSearchParams();
  const tab = PRODUCT_TABS.some((t) => t.key === params.get("tab")) ? params.get("tab") : "products";
  const setTab = (key) => setParams(key === "products" ? {} : { tab: key }, { replace: true });
  return [tab, setTab];
};

export default function ProductTabs() {
  const [tab, setTab] = useProductTab();
  return (
    <div role="tablist" aria-label="Danh mục bánh" style={{ display: "flex", gap: "10px", flexWrap: "wrap", marginBottom: "18px" }}>
      {PRODUCT_TABS.map((t) => {
        const active = t.key === tab;
        return (
          <button
            key={t.key}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => setTab(t.key)}
            style={{
              display: "flex", alignItems: "center", gap: "10px", textAlign: "left", cursor: "pointer", fontFamily: "inherit",
              padding: "10px 16px", borderRadius: "12px", minWidth: "240px", flex: "1 1 240px", maxWidth: "360px",
              border: `1.5px solid ${active ? "#de5d7c" : "#e2e8f0"}`,
              background: active ? "#fff0f4" : "#fff",
              boxShadow: active ? "0 2px 10px rgba(222, 93, 124, 0.15)" : "none",
            }}
          >
            <ion-icon name={t.icon} style={{ fontSize: "22px", color: active ? "#de5d7c" : "#94a3b8", flexShrink: 0 }}></ion-icon>
            <span>
              <span style={{ display: "block", fontWeight: 800, fontSize: "13.5px", color: active ? "#be3a5c" : "#1e293b" }}>{t.label}</span>
              <span style={{ display: "block", fontSize: "11.5px", color: "#64748b", marginTop: "2px" }}>{t.hint}</span>
            </span>
          </button>
        );
      })}
    </div>
  );
}
