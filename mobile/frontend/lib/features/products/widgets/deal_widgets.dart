import 'package:flutter/material.dart';
import '../../../core/theme/app_theme.dart';

/// Màu nhãn khuyến mãi sản phẩm (đỏ cam, tách biệt với màu hồng thương hiệu để khách dễ thấy)
const Color dealColor = Color(0xFFE53935);
const Color dealBg = Color(0xFFFFEBEE);

/// Nhãn "Khuyến mãi -15%" (dạng viên), dùng ở ảnh thẻ bánh, chi tiết bánh, giỏ hàng
class DealTag extends StatelessWidget {
  final String text;
  final bool solid;
  final double fontSize;

  const DealTag(this.text, {super.key, this.solid = false, this.fontSize = 10});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2.5),
      decoration: BoxDecoration(
        color: solid ? dealColor : dealBg,
        borderRadius: BorderRadius.circular(6),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.local_offer, size: fontSize + 1, color: solid ? Colors.white : dealColor),
          const SizedBox(width: 3),
          Flexible(
            child: Text(
              text,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                fontSize: fontSize,
                fontWeight: FontWeight.w700,
                color: solid ? Colors.white : dealColor,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Giá gốc gạch ngang (chỉ hiện khi đang khuyến mãi)
class StrikePrice extends StatelessWidget {
  final double amount;
  final double fontSize;

  const StrikePrice(this.amount, {super.key, this.fontSize = 11.5});

  @override
  Widget build(BuildContext context) {
    return Text(
      AppTheme.formatCurrency(amount),
      style: TextStyle(
        fontSize: fontSize,
        color: AppColors.textMuted,
        decoration: TextDecoration.lineThrough,
        decorationColor: AppColors.textMuted,
      ),
    );
  }
}
