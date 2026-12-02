-- ==============================================================================
-- Migration 007: bỏ bảng notifications — thông báo cho khách chỉ gửi realtime (WebSocket),
-- lịch sử trạng thái đơn đã có trong order_status_logs.
-- Chạy:  docker exec -i thesweets_db sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" thesweets_db' < database/migrations/007_drop_notifications.sql
-- ==============================================================================
DROP TABLE IF EXISTS notifications;
