-- Migration 008: Bổ sung hạn mức ngân sách (quota tiền) cho chương trình khuyến mãi
-- và gắn bắt buộc mã dùng 1 lần / ưu đãi sản phẩm vào chương trình promotions.

-- 1. Thêm cột budget (bắt buộc > 0) vào bảng promotions
ALTER TABLE promotions
    ADD COLUMN budget DECIMAL(15, 2) NOT NULL DEFAULT 10000000.00 CHECK (budget > 0) AFTER status;

-- 2. Bắt buộc max_discount_value (> 0) cho các bậc giảm theo % trong invoice_promotions
UPDATE invoice_promotions
SET max_discount_value = 50000.00
WHERE max_discount_value IS NULL OR max_discount_value <= 0;

ALTER TABLE invoice_promotions
    MODIFY COLUMN max_discount_value DECIMAL(15, 2) NOT NULL CHECK (max_discount_value > 0);

-- 3. Gắn product_promotions vào promotions (promotion_id NOT NULL)
ALTER TABLE product_promotions
    ADD COLUMN promotion_id INT NULL AFTER id;

UPDATE product_promotions
SET promotion_id = (SELECT promotion_id FROM promotions ORDER BY promotion_id ASC LIMIT 1)
WHERE promotion_id IS NULL;

ALTER TABLE product_promotions
    MODIFY COLUMN promotion_id INT NOT NULL,
    ADD CONSTRAINT fk_product_promotions_promotion
        FOREIGN KEY (promotion_id) REFERENCES promotions(promotion_id) ON DELETE RESTRICT;

-- 4. Gắn single_use_vouchers vào promotions (promotion_id NOT NULL)
ALTER TABLE single_use_vouchers
    ADD COLUMN promotion_id INT NULL AFTER voucher_id;

UPDATE single_use_vouchers
SET promotion_id = (SELECT promotion_id FROM promotions ORDER BY promotion_id ASC LIMIT 1)
WHERE promotion_id IS NULL;

ALTER TABLE single_use_vouchers
    MODIFY COLUMN promotion_id INT NOT NULL,
    ADD CONSTRAINT fk_single_use_vouchers_promotion
        FOREIGN KEY (promotion_id) REFERENCES promotions(promotion_id) ON DELETE RESTRICT;

-- Bổ sung max_discount_value mặc định cho mã giảm % cũ nếu đang để NULL
UPDATE single_use_vouchers
SET max_discount_value = 50000.00
WHERE discount_type = 'percent' AND (max_discount_value IS NULL OR max_discount_value <= 0);

-- 5. Lưu promotion_id trên order_detail để tính tiền giảm thực tế của ưu đãi sản phẩm vào ngân sách
ALTER TABLE order_detail
    ADD COLUMN promotion_id INT NULL AFTER original_price,
    ADD CONSTRAINT fk_order_detail_promotion
        FOREIGN KEY (promotion_id) REFERENCES promotions(promotion_id) ON DELETE SET NULL;

