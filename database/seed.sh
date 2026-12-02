#!/bin/sh
# ==============================================================================
# Nạp dữ liệu mẫu tự động — chạy bởi service db_seed mỗi lần `docker compose up`.
#
# So mã băm của createTable.sql + data.sql + data_recent.sql với lần nạp trước (bảng _seed_version):
#   - Khác (CSDL mới tinh, hoặc ai đó vừa cập nhật dữ liệu mẫu trên git): XÓA SẠCH và nạp lại đúng như repo.
#   - Giống: bỏ qua, dữ liệu bạn tự tạo khi chạy thử vẫn được giữ.
# Không muốn tự nạp lại: đặt SEED_AUTO_RESET=false trong .env (chỉ nạp khi CSDL còn trống).
# Ép nạp lại dù dữ liệu mẫu không đổi: docker compose run --rm -e SEED_FORCE=true db_seed
# ==============================================================================
set -eu

DB="mariadb -h ${DB_HOST:-db} -uroot -p${MYSQL_ROOT_PASSWORD} ${DB_NAME}"
FILES="/seed/createTable.sql /seed/data.sql /seed/data_recent.sql"

# Mã băm bỏ qua ký tự xuống dòng CR để máy Windows và máy Linux / Mac cùng một kết quả
SUM=$(cat $FILES | tr -d '\r' | sha256sum | cut -d' ' -f1)

$DB -e "CREATE TABLE IF NOT EXISTS _seed_version (
    id TINYINT PRIMARY KEY,
    checksum CHAR(64) NOT NULL,
    loaded_at DATETIME NOT NULL
) COMMENT = 'Phiên bản dữ liệu mẫu đã nạp (database/seed.sh)'"
CURRENT=$($DB -N -e "SELECT checksum FROM _seed_version WHERE id = 1")

if [ "$CURRENT" = "$SUM" ] && [ "${SEED_FORCE:-false}" != "true" ]; then
    echo "[seed] Dữ liệu mẫu đã là bản mới nhất, bỏ qua."
    exit 0
fi
if [ -n "$CURRENT" ] && [ "${SEED_AUTO_RESET:-true}" != "true" ] && [ "${SEED_FORCE:-false}" != "true" ]; then
    echo "[seed] Dữ liệu mẫu trên git đã đổi nhưng SEED_AUTO_RESET=false, giữ nguyên CSDL hiện tại."
    exit 0
fi

echo "[seed] Nạp lại dữ liệu mẫu (tạo bảng -> dữ liệu mẫu -> dữ liệu bán hàng), mất khoảng 1 phút..."
# Xóa mọi bảng cũ (kể cả bảng đã bị bỏ khỏi createTable.sql) để CSDL khớp đúng với repo
OLD_TABLES=$($DB -N -e "SELECT GROUP_CONCAT(table_name) FROM information_schema.tables
    WHERE table_schema = DATABASE() AND table_name <> '_seed_version'")
if [ "$OLD_TABLES" != "NULL" ]; then
    $DB -e "SET FOREIGN_KEY_CHECKS = 0; DROP TABLE IF EXISTS $OLD_TABLES; SET FOREIGN_KEY_CHECKS = 1"
fi
for f in $FILES; do
    echo "[seed]   $f"
    $DB < "$f"
done
$DB -e "REPLACE INTO _seed_version (id, checksum, loaded_at) VALUES (1, '$SUM', NOW())"
echo "[seed] Xong: $($DB -N -e "SELECT CONCAT(COUNT(*), ' đơn hàng, từ ', DATE(MIN(order_date)), ' đến ', DATE(MAX(order_date))) FROM orders")"
