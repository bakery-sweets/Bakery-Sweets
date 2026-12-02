from decimal import Decimal
from typing import List, Optional
from sqlalchemy.orm import Session, joinedload
from app.core.exceptions import NotFoundError
from thesweets_common.models.product import Product, ProductSize, Category
from thesweets_common.pricing import PriceBook
from app.schemas.client.product import ClientProductOut, ClientProductSizeOut


def _stock_display(quantity: int) -> str:
    return "20+" if quantity > 20 else str(quantity)


def _size_out(s: ProductSize, book: PriceBook) -> ClientProductSizeOut:
    q = book.quote_size(s)
    return ClientProductSizeOut(
        id=s.id,
        size_id=s.size_id,
        size_name=s.size.size_name if s.size else "",
        price=q.price,
        stock_quantity=s.stock_quantity,
        stock_display=_stock_display(s.stock_quantity),
        original_price=q.original_price,
        discount_percentage=q.discount_percentage,
        promo_end_date=q.promo_end_date,
    )


def _product_out(p: Product, book: PriceBook) -> ClientProductOut:
    # Giữ thứ tự size theo giá niêm yết (S, M, L...), giá hiển thị là giá sau ưu đãi
    sizes_out = [_size_out(s, book) for s in sorted(p.sizes, key=lambda x: x.price)]
    cheapest = min(sizes_out, key=lambda s: s.price, default=None)
    best = max(
        (s for s in sizes_out if s.discount_percentage),
        key=lambda s: s.discount_percentage,
        default=None,
    )
    total_stock = sum(s.stock_quantity for s in p.sizes) if p.sizes else 0

    return ClientProductOut(
        product_id=p.product_id,
        product_name=p.product_name,
        category_id=p.category_id,
        category_name=p.category.category_name if p.category else None,
        status=p.status,
        ingredients=p.ingredients,
        expiration_date=p.expiration_date,
        storage_instructions=p.storage_instructions,
        image=p.image,
        min_price=cheapest.price if cheapest else Decimal("0.00"),
        min_original_price=cheapest.original_price if cheapest else None,
        max_discount_percentage=best.discount_percentage if best else None,
        promo_end_date=best.promo_end_date if best else None,
        stock_quantity=total_stock,
        stock_display=_stock_display(total_stock),
        created_at=p.created_at,
        sizes=sizes_out,
    )


class ClientProductService:
    # ===== Dữ liệu trả cho khách: giá bán thực tế (đã trừ ưu đãi sản phẩm), khớp với lúc đặt hàng =====

    @staticmethod
    def to_product_outs(db: Session, products: List[Product]) -> List[ClientProductOut]:
        # Một câu truy vấn ưu đãi cho cả danh sách
        book = PriceBook(db, [p.product_id for p in products])
        return [_product_out(p, book) for p in products]

    @staticmethod
    def list_products(db: Session, category_name: Optional[str] = None, search: Optional[str] = None) -> List[ClientProductOut]:
        products = ClientProductService.get_products(db, category_name=category_name, search=search)
        return ClientProductService.to_product_outs(db, products)

    @staticmethod
    def list_deals(db: Session) -> List[ClientProductOut]:
        outs = [o for o in ClientProductService.to_product_outs(db, ClientProductService.get_products(db)) if o.max_discount_percentage]
        # Mức giảm cao hơn lên trước
        outs.sort(key=lambda o: -(o.max_discount_percentage or 0))
        return outs

    @staticmethod
    def list_best_sellers(db: Session, limit: int = 4) -> List[ClientProductOut]:
        return ClientProductService.to_product_outs(db, ClientProductService.get_best_sellers(db, limit=limit))

    @staticmethod
    def get_product_detail(db: Session, product_id: int) -> ClientProductOut:
        product = ClientProductService.get_by_id(db, product_id)
        if not product:
            raise NotFoundError("Không tìm thấy món bánh này")
        return ClientProductService.to_product_outs(db, [product])[0]

    # ===== Truy vấn bánh đang bán =====

    @staticmethod
    def get_products(db: Session, category_name: Optional[str] = None, search: Optional[str] = None) -> List[Product]:
        query = (
            db.query(Product)
            .options(joinedload(Product.sizes).joinedload(ProductSize.size), joinedload(Product.category))
            .filter(Product.status == "Available")
        )
        if category_name and str(category_name).strip().upper() != "ALL":
            cat_str = str(category_name).strip()
            if cat_str.isdigit():
                query = query.filter(Product.category_id == int(cat_str))
            else:
                query = query.join(Product.category).filter(Category.category_name.ilike(f"%{cat_str}%"))
        if search and search.strip():
            query = query.filter(Product.product_name.ilike(f"%{search.strip()}%"))
        return query.order_by(Product.product_id.asc()).all()

    @staticmethod
    def get_by_id(db: Session, product_id: int) -> Optional[Product]:
        return (
            db.query(Product)
            .options(joinedload(Product.sizes).joinedload(ProductSize.size), joinedload(Product.category))
            .filter(Product.product_id == product_id, Product.status == "Available")
            .first()
        )

    @staticmethod
    def get_categories(db: Session) -> List[Category]:
        """Loại bánh cho trang khách: chỉ loại đang có ít nhất 1 bánh đang bán (loại trống không hiện thành nút lọc rỗng).
        Trang quản trị dùng GET /admin/categories để thấy đủ mọi loại."""
        return (
            db.query(Category)
            .filter(Category.products.any(Product.status == "Available"))
            .order_by(Category.category_id.asc())
            .all()
        )

    @staticmethod
    def get_best_sellers(db: Session, limit: int = 4) -> List[Product]:
        from thesweets_common.models.order import OrderDetail
        from sqlalchemy import func

        sales_subq = (
            db.query(OrderDetail.product_id, func.sum(OrderDetail.quantity).label("total_sold"))
            .group_by(OrderDetail.product_id)
            .subquery()
        )
        return (
            db.query(Product)
            .options(joinedload(Product.sizes).joinedload(ProductSize.size), joinedload(Product.category))
            .outerjoin(sales_subq, Product.product_id == sales_subq.c.product_id)
            .filter(Product.status == "Available")
            .order_by(func.coalesce(sales_subq.c.total_sold, 0).desc(), Product.product_id.asc())
            .limit(limit)
            .all()
        )
