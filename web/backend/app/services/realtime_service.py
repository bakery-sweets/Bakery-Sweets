import json
import logging
import threading
import urllib.request
from typing import Iterable, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.core.config import settings
from thesweets_common.models.product import ProductSize

logger = logging.getLogger(__name__)

class RealtimeService:
    """
    Gửi sự kiện tới Realtime Server (WebSocket chạy riêng) qua API nội bộ,
    để các trang Web React đang mở cùng nhận được.
    Gửi ở thread nền ("bắn rồi quên"): Realtime Server không chạy cũng không làm hỏng nghiệp vụ.
    """

    @staticmethod
    def _post(payload: dict):
        """Gửi `POST /internal/events` kèm `X-Internal-Key` (chờ tối đa 3 giây); lỗi chỉ ghi log."""
        req = urllib.request.Request(
            f"{settings.REALTIME_URL.rstrip('/')}/internal/events",
            data=json.dumps(payload, default=str).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-Internal-Key": settings.INTERNAL_API_KEY},
            method="POST",
        )
        try:
            urllib.request.urlopen(req, timeout=3).close()
        except Exception as e:
            logger.warning("[Realtime] Không gửi được sự kiện '%s': %s", payload.get("event"), e)

    @staticmethod
    def _publish(target: str, event: str, data: Optional[dict] = None, phone: Optional[str] = None, disconnect: bool = False):
        """Đóng gói sự kiện (đích, SĐT, tên, dữ liệu, có ngắt kết nối không) rồi gửi ở thread nền."""
        payload = {
            "target": target,
            "phone": phone,
            "event": event,
            "data": data or {},
            "disconnect": disconnect,
        }
        threading.Thread(target=RealtimeService._post, args=(payload,), daemon=True).start()

    @staticmethod
    def to_user(phone: str, event: str, data: Optional[dict] = None):
        """Gửi sự kiện tới mọi kết nối đang mở của một tài khoản (theo SĐT)."""
        RealtimeService._publish("user", event, data, phone=phone)

    @staticmethod
    def to_staff(event: str, data: Optional[dict] = None):
        """Gửi sự kiện tới toàn bộ admin và nhân viên đang kết nối."""
        RealtimeService._publish("staff", event, data)

    @staticmethod
    def broadcast(event: str, data: Optional[dict] = None):
        """Gửi sự kiện tới mọi kết nối đang mở (khách, khách chưa đăng nhập và nhân viên)."""
        RealtimeService._publish("all", event, data)

    @staticmethod
    def kick_user(phone: str, event: str, data: Optional[dict] = None):
        """Gửi sự kiện rồi đóng mọi kết nối realtime của user (dùng khi khóa tài khoản)"""
        RealtimeService._publish("user", event, data, phone=phone, disconnect=True)

    @staticmethod
    def stock_changed(db: Session, pairs: Iterable[Tuple[int, int]]):
        """Phát tồn kho mới của các cặp (product_id, size_id) tới mọi người đang xem sản phẩm / giỏ hàng"""
        items: List[dict] = []
        for product_id, size_id in set(pairs):
            ps = db.query(ProductSize).filter(
                ProductSize.product_id == product_id,
                ProductSize.size_id == size_id,
            ).first()
            if ps:
                items.append({"product_id": product_id, "size_id": size_id, "stock_quantity": ps.stock_quantity})
        if items:
            RealtimeService.broadcast("stock_updated", {"items": items})

    @staticmethod
    def products_changed(product_id: int, action: str):
        """Phát `products_changed` khi bánh được thêm / sửa / ngừng kinh doanh để client tải lại danh sách."""
        RealtimeService.broadcast("products_changed", {"product_id": product_id, "action": action})
