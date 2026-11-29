import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../auth/providers/auth_provider.dart';
import '../../../core/network/api_client.dart';
import '../../../core/network/api_exception.dart';
import '../models/promotion_model.dart';

// Provider danh sách Voucher (lấy 100% từ Server qua Backend API)
final promotionsProvider = FutureProvider<List<PromotionModel>>((ref) async {
  ref.watch(authProvider.select((s) => s.isAuthenticated));
  try {
    final response = await ApiClient().dio.get('/promotions');
    if (response.statusCode == 200 && response.data is List) {
      return (response.data as List)
          .map((p) => PromotionModel.fromJson(p as Map<String, dynamic>))
          .toList();
    }
    return [];
  } catch (e) {
    if (kDebugMode) {
      debugPrint('[API Promotions Error] $e');
    }
    rethrow;
  }
});

/// Ví voucher: mã dùng 1 lần khách đã nhập & lưu vào tài khoản (dùng chung với Web).
/// Chỉ gồm mã còn dùng được; chưa đăng nhập thì rỗng.
final savedVouchersProvider = FutureProvider<List<PromotionModel>>((ref) async {
  final loggedIn = ref.watch(authProvider.select((s) => s.isAuthenticated));
  if (!loggedIn) return [];
  try {
    final response = await ApiClient().dio.get('/promotions/saved');
    if (response.data is List) {
      return (response.data as List)
          .map((v) => PromotionModel.fromSavedJson(v as Map<String, dynamic>))
          .toList();
    }
    return [];
  } catch (e) {
    if (kDebugMode) {
      debugPrint('[API Saved Vouchers Error] $e');
    }
    rethrow;
  }
});

class VoucherApi {
  /// Kiểm tra mã khách nhập với tổng đơn hiện tại; lỗi (mã sai, đã dùng, chưa đủ tối thiểu...) ném [ApiException]
  static Future<Map<String, dynamic>> apply(String code, double orderAmount) async {
    try {
      final response = await ApiClient().dio.post('/promotions/apply', data: {
        'code': code,
        'order_amount': orderAmount,
      });
      return response.data as Map<String, dynamic>;
    } catch (e) {
      throw ApiException.from(e, 'Không kiểm tra được mã giảm giá, vui lòng thử lại');
    }
  }

  /// Lưu mã dùng 1 lần vào ví của tài khoản
  static Future<void> save(String code) async {
    try {
      await ApiClient().dio.post('/promotions/saved', data: {'code': code});
    } catch (e) {
      throw ApiException.from(e, 'Không lưu được mã vào tài khoản');
    }
  }

  /// Xóa mã khỏi ví
  static Future<void> remove(int voucherId) async {
    try {
      await ApiClient().dio.delete('/promotions/saved/$voucherId');
    } catch (e) {
      throw ApiException.from(e, 'Không xóa được mã, vui lòng thử lại');
    }
  }
}
