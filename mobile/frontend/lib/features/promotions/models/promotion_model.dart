import '../../../core/utils/json_utils.dart';

/// Một mã giảm giá khách có thể áp cho đơn. Có 2 loại (giống Web):
/// - `promotion`: mã chương trình khuyến mãi (VD: SWEET10), giảm theo % với mức đơn tối thiểu
/// - `single_use`: mã dùng 1 lần 8 ký tự do tiệm phát, giảm theo % hoặc số tiền cố định
class PromotionModel {
  static const kindPromotion = 'promotion';
  static const kindSingleUse = 'single_use';

  final String kind;
  final int promotionId;
  final String promotionCode;
  final String promotionName;
  final String? description;
  final DateTime? startDate;
  final DateTime? endDate;
  final String status;
  final double minOrderValue;
  final double discountPercentage;
  final double? maxDiscountValue;
  final int usageLimitPerUser;
  final int? totalUsageLimit;
  final int usedByCurrentUser;
  final bool isUsed;
  final bool canUse;

  /// Chỉ dùng cho mã dùng 1 lần: 'percent' | 'fixed', mức giảm, id trong ví voucher
  final String discountType;
  final double discountValue;
  final int? voucherId;

  const PromotionModel({
    this.kind = kindPromotion,
    required this.promotionId,
    required this.promotionCode,
    required this.promotionName,
    this.description,
    this.startDate,
    this.endDate,
    this.status = 'Active',
    this.minOrderValue = 0.0,
    this.discountPercentage = 0.0,
    this.maxDiscountValue,
    this.usageLimitPerUser = 1,
    this.totalUsageLimit,
    this.usedByCurrentUser = 0,
    this.isUsed = false,
    this.canUse = true,
    this.discountType = 'percent',
    this.discountValue = 0.0,
    this.voucherId,
  });

  bool get isSingleUse => kind == kindSingleUse;

  /// Khóa so sánh mã đang chọn (mã dùng 1 lần không có promotion_id)
  String get key => isSingleUse ? 'su:${promotionCode.toUpperCase()}' : 'p:$promotionId';

  double calculateDiscount(double orderTotal) {
    if (isUsed || !canUse) return 0.0;
    if (orderTotal < minOrderValue) return 0.0;
    double discount;
    if (isSingleUse && discountType == 'fixed') {
      discount = discountValue;
    } else {
      discount = orderTotal * (discountPercentage / 100.0);
      if (maxDiscountValue != null && maxDiscountValue! > 0 && discount > maxDiscountValue!) {
        discount = maxDiscountValue!;
      }
    }
    return discount > orderTotal ? orderTotal : discount;
  }

  bool isEligible(double orderTotal) {
    if (isUsed || !canUse) return false;
    if (endDate != null && endDate!.isBefore(DateTime.now())) return false;
    return orderTotal >= minOrderValue;
  }

  factory PromotionModel.fromJson(Map<String, dynamic> json) {
    final limitPerUser = json['usage_limit_per_user'] as int? ?? 1;
    final usedCount = json['used_by_current_user'] as int? ?? 0;
    final isUsedFlag = json['is_used'] as bool? ?? (usedCount >= limitPerUser);
    final canUseFlag = json['can_use'] as bool? ?? (!isUsedFlag);

    return PromotionModel(
      promotionId: json['promotion_id'] as int? ?? 0,
      promotionCode: json['promotion_code'] as String? ?? '',
      promotionName: json['promotion_name'] as String? ?? '',
      description: json['description'] as String?,
      startDate: json['start_date'] != null ? DateTime.tryParse(json['start_date'].toString()) : null,
      endDate: json['end_date'] != null ? DateTime.tryParse(json['end_date'].toString()) : null,
      status: json['status'] as String? ?? 'Active',
      minOrderValue: parseDouble(json['min_order_value']),
      discountPercentage: parseDouble(json['discount_percentage']),
      maxDiscountValue: parseDoubleOrNull(json['max_discount_value']),
      usageLimitPerUser: limitPerUser,
      totalUsageLimit: json['total_usage_limit'] as int?,
      usedByCurrentUser: usedCount,
      isUsed: isUsedFlag,
      canUse: canUseFlag,
    );
  }

  /// Mã dùng 1 lần từ điều kiện `single_use` server trả về (ví voucher hoặc kết quả áp mã)
  factory PromotionModel.singleUse({
    required String code,
    required String name,
    String? description,
    required Map<String, dynamic> rule,
    int? voucherId,
  }) {
    final type = rule['discount_type'] as String? ?? 'percent';
    final value = parseDouble(rule['discount_value']);
    return PromotionModel(
      kind: kindSingleUse,
      promotionId: 0,
      promotionCode: code,
      promotionName: name,
      description: description,
      endDate: rule['expires_at'] != null ? DateTime.tryParse(rule['expires_at'].toString()) : null,
      minOrderValue: parseDouble(rule['min_order_value']),
      discountType: type,
      discountValue: value,
      discountPercentage: type == 'percent' ? value : 0.0,
      maxDiscountValue: parseDoubleOrNull(rule['max_discount_value']),
      voucherId: voucherId,
    );
  }

  /// Phần tử trong ví voucher (GET /promotions/saved)
  factory PromotionModel.fromSavedJson(Map<String, dynamic> json) {
    return PromotionModel.singleUse(
      code: json['code'] as String? ?? '',
      name: json['name'] as String? ?? 'Mã giảm giá dùng 1 lần',
      description: json['description'] as String?,
      rule: (json['single_use'] as Map?)?.cast<String, dynamic>() ?? const {},
      voucherId: json['voucher_id'] as int?,
    );
  }

  /// Kết quả kiểm tra mã khách tự nhập (POST /promotions/apply) khi đó là mã dùng 1 lần;
  /// mã chương trình thì trả null (App lấy thông tin mã từ danh sách chương trình đã tải)
  static PromotionModel? singleUseFromApplyJson(Map<String, dynamic> json) {
    final rule = json['single_use'];
    if (json['kind'] != kindSingleUse || rule is! Map) return null;
    return PromotionModel.singleUse(
      code: json['promotion_code'] as String? ?? '',
      name: json['promotion_name'] as String? ?? 'Mã giảm giá dùng 1 lần',
      description: json['description'] as String?,
      rule: rule.cast<String, dynamic>(),
    );
  }
}
