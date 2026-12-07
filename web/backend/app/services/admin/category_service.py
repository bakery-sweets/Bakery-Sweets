from typing import List, Optional, Tuple
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.exceptions import BadRequestError, NotFoundError
from thesweets_common.models.product import Category, Product
from app.schemas.admin.category import CategoryIn

class AdminCategoryService:
    @staticmethod
    def list(db: Session, search: Optional[str] = None) -> List[Tuple[Category, int]]:
        """Danh sách danh mục kèm số bánh của từng danh mục; tìm theo tên hoặc mô tả"""
        # LEFT JOIN để danh mục chưa có bánh nào vẫn hiện (số bánh = 0)
        query = (
            db.query(Category, func.count(Product.product_id))
            .outerjoin(Product, Product.category_id == Category.category_id)
            .group_by(Category.category_id)
        )
        if search and search.strip():
            kw = f"%{search.strip()}%"
            query = query.filter(Category.category_name.ilike(kw) | Category.description.ilike(kw))
        return query.order_by(Category.category_name).all()

    @staticmethod
    def get(db: Session, category_id: int) -> Tuple[Category, int]:
        """Lấy một danh mục kèm số bánh của nó; không có thì ném `NotFoundError`."""
        category = db.query(Category).filter(Category.category_id == category_id).first()
        if not category:
            raise NotFoundError("Không tìm thấy danh mục")
        return category, AdminCategoryService._product_count(db, category_id)

    @staticmethod
    def _product_count(db: Session, category_id: int) -> int:
        """Đếm số bánh thuộc danh mục (kể cả bánh đã ngừng bán)."""
        return db.query(func.count(Product.product_id)).filter(Product.category_id == category_id).scalar() or 0

    @staticmethod
    def _ensure_unique_name(db: Session, name: str, exclude_id: Optional[int] = None):
        """Ném `BadRequestError` nếu đã có danh mục khác trùng tên (bỏ qua `exclude_id` khi sửa)."""
        # So sánh không phân biệt hoa thường: "Mousse" và "mousse" coi là trùng
        query = db.query(Category.category_id).filter(func.lower(Category.category_name) == name.lower())
        if exclude_id is not None:
            query = query.filter(Category.category_id != exclude_id)
        if query.first():
            raise BadRequestError(f"Danh mục \"{name}\" đã tồn tại")

    @staticmethod
    def _commit(db: Session):
        """Commit; nếu vướng ràng buộc UNIQUE tên thì rollback và ném `BadRequestError`."""
        try:
            db.commit()
        except IntegrityError:
            # Hai request cùng tên gửi đồng thời vượt qua bước kiểm tra: ràng buộc UNIQUE của CSDL chặn lại
            db.rollback()
            raise BadRequestError("Tên danh mục đã tồn tại")

    @staticmethod
    def create(db: Session, data: CategoryIn) -> Tuple[Category, int]:
        """Thêm danh mục mới sau khi kiểm tra trùng tên; trả về danh mục và số bánh (0)."""
        AdminCategoryService._ensure_unique_name(db, data.category_name)
        category = Category(category_name=data.category_name, description=data.description)
        db.add(category)
        AdminCategoryService._commit(db)
        db.refresh(category)
        return category, 0

    @staticmethod
    def update(db: Session, category_id: int, data: CategoryIn) -> Tuple[Category, int]:
        """Đổi tên và mô tả danh mục, không cho trùng tên với danh mục khác."""
        category, count = AdminCategoryService.get(db, category_id)
        AdminCategoryService._ensure_unique_name(db, data.category_name, exclude_id=category_id)
        category.category_name = data.category_name
        category.description = data.description
        AdminCategoryService._commit(db)
        db.refresh(category)
        return category, count

    @staticmethod
    def delete(db: Session, category_id: int) -> str:
        """Xóa hẳn danh mục, chỉ khi không còn bánh nào; trả về tên danh mục đã xóa."""
        category, count = AdminCategoryService.get(db, category_id)
        # Không xóa danh mục còn bánh: tránh bánh bị mất danh mục (khóa ngoại product.category_id là ON DELETE SET NULL)
        if count > 0:
            raise BadRequestError(
                f"Danh mục \"{category.category_name}\" còn {count} bánh. Hãy chuyển các bánh sang danh mục khác trước khi xóa"
            )
        name = category.category_name
        db.delete(category)
        db.commit()
        return name
