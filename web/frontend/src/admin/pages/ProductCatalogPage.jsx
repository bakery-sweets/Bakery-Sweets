import ProductList from "./ProductList";
import CategoryList from "./CategoryList";
import { useProductTab } from "../components/ProductTabs";

// Gộp vào 1 trang "Danh Mục Bánh": danh sách bánh (bảng product) và loại bánh (bảng category)
export default function ProductCatalogPage() {
  const [tab] = useProductTab();
  return tab === "categories" ? <CategoryList /> : <ProductList />;
}
