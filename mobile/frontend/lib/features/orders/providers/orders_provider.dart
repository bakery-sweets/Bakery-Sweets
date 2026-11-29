import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/network/api_client.dart';
import '../../../core/network/api_exception.dart';
import '../../auth/providers/auth_provider.dart';
import '../../cart/providers/cart_provider.dart';
import '../../promotions/providers/promotions_provider.dart';
import '../models/order_model.dart';

class OrdersState {
  final bool isLoading;
  final List<OrderModel> orders;
  final String? errorMessage;

  const OrdersState({
    this.isLoading = false,
    this.orders = const [],
    this.errorMessage,
  });

  OrdersState copyWith({
    bool? isLoading,
    List<OrderModel>? orders,
    String? errorMessage,
    bool clearError = false,
  }) {
    return OrdersState(
      isLoading: isLoading ?? this.isLoading,
      orders: orders ?? this.orders,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}

class OrdersNotifier extends Notifier<OrdersState> {
  @override
  OrdersState build() {
    // Tự động load orders nếu người dùng đã đăng nhập
    Future.microtask(() {
      final auth = ref.read(authProvider);
      if (auth.isAuthenticated) {
        fetchOrders();
      }
    });

    // Lắng nghe trạng thái đăng nhập để cập nhật danh sách đơn hàng
    ref.listen(authProvider, (prev, next) {
      if (prev?.isAuthenticated != next.isAuthenticated) {
        if (next.isAuthenticated) {
          fetchOrders();
        } else {
          state = const OrdersState();
        }
      }
    });

    return const OrdersState();
  }

  Future<void> fetchOrders() async {
    final auth = ref.read(authProvider);
    if (!auth.isAuthenticated) {
      state = state.copyWith(orders: [], isLoading: false, clearError: true);
      return;
    }

    state = state.copyWith(isLoading: true, clearError: true);
    try {
      final response = await ApiClient().dio.get('/orders');
      if (response.statusCode == 200) {
        final list = response.data as List<dynamic>;
        final orders = list.map((json) => OrderModel.fromJson(json as Map<String, dynamic>)).toList();
        state = state.copyWith(orders: orders, isLoading: false, clearError: true);
      } else {
        state = state.copyWith(isLoading: false, errorMessage: 'Không thể tải danh sách đơn hàng');
      }
    } catch (e) {
      if (kDebugMode) {
        debugPrint('[Orders Error] $e');
      }
      state = state.copyWith(isLoading: false, errorMessage: 'Lỗi kết nối khi tải đơn hàng');
    }
  }

  /// Đặt đơn từ các món đang có trong giỏ; trả về đơn vừa tạo, lỗi thì ném [ApiException].
  /// Chưa đăng nhập thì đặt không cần tài khoản (giống Web): gửi kèm họ tên & SĐT người đặt
  /// ([customerName], [customerPhone]); SĐT đã có tài khoản thì server báo lỗi mã `ACCOUNT_EXISTS`.
  Future<OrderModel> placeOrder({
    required String recipientName,
    required String recipientPhone,
    required DateTime pickupTime,
    required String paymentMethod,
    String? notes,
    String? voucherCode,
    String? customerName,
    String? customerPhone,
  }) async {
    final cartItems = ref.read(cartProvider);
    if (cartItems.isEmpty) {
      throw const ApiException('Giỏ hàng đang trống');
    }
    final isGuest = !ref.read(authProvider).isAuthenticated;

    try {
      final response = await ApiClient().dio.post(isGuest ? '/orders/guest' : '/orders', data: {
        if (isGuest) ...{
          'customer_name': customerName,
          'customer_phone': customerPhone,
        },
        'recipient_name': recipientName,
        'recipient_phone': recipientPhone,
        'pickup_time': pickupTime.toIso8601String(),
        'notes': notes,
        'payment_method': paymentMethod,
        // Mã chương trình hoặc mã dùng 1 lần, server tự nhận diện (giống Web)
        'voucher_code': voucherCode,
        'items': [
          for (final item in cartItems)
            {
              'product_id': item.productId,
              'size_id': item.sizeId,
              'quantity': item.quantity,
              'note': null,
            },
        ],
      });
      final order = OrderModel.fromJson(response.data as Map<String, dynamic>);

      ref.invalidate(promotionsProvider);
      if (isGuest) {
        // Khách chưa đăng nhập: giỏ tạm nằm trong App, đặt xong thì dọn (giống Web)
        ref.read(cartProvider.notifier).clearLocal();
        return order;
      }
      // Server đã tự xóa các món vừa đặt khỏi giỏ, tính thêm lượt dùng voucher / đánh dấu mã dùng 1 lần đã dùng
      ref.read(cartProvider.notifier).fetchCart();
      ref.invalidate(savedVouchersProvider);
      fetchOrders();
      return order;
    } catch (e) {
      throw ApiException.from(e, 'Không thể đặt hàng, vui lòng thử lại');
    }
  }
}

final ordersProvider = NotifierProvider<OrdersNotifier, OrdersState>(OrdersNotifier.new);

/// Lấy một đơn theo id từ API, dùng khi đơn chưa có trong danh sách đã tải
/// (VD: mở từ thông báo lúc danh sách chưa tải xong)
final orderDetailProvider = FutureProvider.autoDispose.family<OrderModel, int>((ref, orderId) async {
  try {
    final response = await ApiClient().dio.get('/orders/$orderId');
    return OrderModel.fromJson(response.data as Map<String, dynamic>);
  } catch (e) {
    throw ApiException.from(e, 'Không tải được thông tin đơn hàng');
  }
});
