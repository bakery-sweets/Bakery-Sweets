import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/app_image.dart';
import '../providers/cart_provider.dart';
import '../../products/utils/deal.dart';
import '../../products/widgets/deal_widgets.dart';
import '../../auth/providers/auth_provider.dart';
import '../../auth/screens/login_modal.dart';
import 'checkout_modal.dart';

/// Chạy thao tác giỏ hàng, báo lỗi (hết hàng, mất kết nối...) bằng SnackBar
Future<void> _runCartAction(BuildContext context, Future<void> Function() action) async {
  try {
    await action();
  } on ApiException catch (e) {
    if (!context.mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        backgroundColor: AppColors.danger,
        content: Text(e.message),
        duration: const Duration(seconds: 2),
      ),
    );
  }
}

class CartScreen extends ConsumerWidget {
  final VoidCallback? onBackToHome;
  const CartScreen({super.key, this.onBackToHome});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final cart = ref.watch(cartProvider);
    final total = ref.watch(cartTotalProvider);
    // Tiền khách đã được giảm nhờ khuyến mãi sản phẩm (giá trong giỏ đã là giá sau giảm)
    final dealSavings = ref.watch(cartProvider).fold<double>(0, (sum, i) => sum + i.dealSavings);
    final count = ref.watch(cartCountProvider);
    final auth = ref.watch(authProvider);

    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(
        leading: Navigator.canPop(context)
            ? IconButton(
                icon: const Icon(Icons.arrow_back_ios_new, size: 20),
                onPressed: () => Navigator.pop(context),
              )
            : null,
        title: Text('Giỏ hàng ($count)'),
        actions: [
          if (cart.isNotEmpty)
            TextButton(
              onPressed: () {
                showDialog(
                  context: context,
                  builder: (ctx) => AlertDialog(
                    title: const Text('Xóa giỏ hàng?'),
                    content: const Text('Bạn có chắc chắn muốn xóa toàn bộ món bánh trong giỏ không?'),
                    actions: [
                      TextButton(
                        onPressed: () => Navigator.pop(ctx),
                        child: const Text('Hủy', style: TextStyle(color: AppColors.textSecondary)),
                      ),
                      TextButton(
                        onPressed: () {
                          Navigator.pop(ctx);
                          _runCartAction(context, () => ref.read(cartProvider.notifier).clearCart());
                        },
                        child: const Text('Xóa hết', style: TextStyle(color: AppColors.danger, fontWeight: FontWeight.bold)),
                      ),
                    ],
                  ),
                );
              },
              child: const Text('Xóa hết', style: TextStyle(color: AppColors.danger, fontSize: 13)),
            ),
        ],
      ),
      body: cart.isEmpty
          ? _EmptyCartView(onBackToHome: onBackToHome)
          : Column(
              children: [
                // Chưa đăng nhập vẫn đặt được (giống Web); đăng nhập để dùng thông tin đã lưu & theo dõi đơn
                if (!auth.isAuthenticated)
                  InkWell(
                    onTap: () => LoginModal.show(context),
                    child: Container(
                      width: double.infinity,
                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                      color: const Color(0xFFFEF3C7),
                      child: Row(
                        children: const [
                          Icon(Icons.person_outline, color: Color(0xFFD97706), size: 16),
                          SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              'Bạn có thể đặt bánh không cần tài khoản. Nhấn để đăng nhập và theo dõi đơn hàng.',
                              style: TextStyle(
                                fontSize: 12,
                                color: Color(0xFF92400E),
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ),
                          Icon(Icons.arrow_forward_ios, size: 12, color: Color(0xFFD97706)),
                        ],
                      ),
                    ),
                  ),

                // Thông báo phương thức nhận tại tiệm
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                  color: AppColors.primaryLight,
                  child: Row(
                    children: const [
                      Icon(Icons.storefront, color: AppColors.primary, size: 18),
                      SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          'Mô hình Pick-up: Bạn sẽ nhận bánh trực tiếp tại quầy The Sweets.',
                          style: TextStyle(
                            fontSize: 12,
                            color: AppColors.primaryDark,
                            fontWeight: FontWeight.w500,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),

                // Danh sách món trong giỏ (kéo xuống để tải lại, đồng bộ thay đổi từ Web)
                Expanded(
                  child: RefreshIndicator(
                    color: AppColors.primary,
                    onRefresh: () => ref.read(cartProvider.notifier).fetchCart(),
                    child: ListView.separated(
                      padding: const EdgeInsets.all(16),
                      itemCount: cart.length,
                      separatorBuilder: (context, index) => const SizedBox(height: 12),
                      itemBuilder: (context, index) {
                        final item = cart[index];
                        return Container(
                          padding: const EdgeInsets.all(12),
                          decoration: BoxDecoration(
                            color: Colors.white,
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(color: AppColors.cardBorder),
                            boxShadow: [
                              BoxShadow(
                                color: Colors.black.withValues(alpha: 0.02),
                                blurRadius: 8,
                                offset: const Offset(0, 2),
                              ),
                            ],
                          ),
                          child: Row(
                            crossAxisAlignment: CrossAxisAlignment.center,
                            children: [
                              // Ảnh sản phẩm
                              ClipRRect(
                                borderRadius: BorderRadius.circular(8),
                                child: SizedBox(
                                  width: 68,
                                  height: 68,
                                  child: AppImage(
                                    imagePath: item.image,
                                    fit: BoxFit.cover,
                                    placeholder: Container(color: AppColors.surfaceVariant),
                                    errorWidget: Container(
                                      color: AppColors.primaryLight,
                                      child: const Center(child: Icon(Icons.cake_outlined, size: 26, color: AppColors.primary)),
                                    ),
                                  ),
                                ),
                              ),
                              const SizedBox(width: 12),

                              // Tên, Size & Giá
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      item.productName,
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                      style: const TextStyle(
                                        fontFamily: 'Poppins',
                                        fontSize: 14,
                                        fontWeight: FontWeight.w600,
                                        color: AppColors.textPrimary,
                                      ),
                                    ),
                                    const SizedBox(height: 3),
                                    Wrap(
                                      spacing: 6,
                                      runSpacing: 4,
                                      children: [
                                        Container(
                                          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                          decoration: BoxDecoration(
                                            color: AppColors.surfaceVariant,
                                            borderRadius: BorderRadius.circular(4),
                                          ),
                                          child: Text(
                                            item.sizeName,
                                            style: const TextStyle(
                                              fontSize: 11,
                                              fontWeight: FontWeight.w500,
                                              color: AppColors.textSecondary,
                                            ),
                                          ),
                                        ),
                                        if (item.isDiscounted)
                                          DealTag('Khuyến mãi ${dealLabel(item.discountPercentage)}', fontSize: 10),
                                      ],
                                    ),
                                    const SizedBox(height: 4),
                                    // Thành tiền của dòng (đổi theo số lượng) + đơn giá để khách biết giá 1 cái
                                    Text(
                                      AppTheme.formatCurrency(item.subtotal),
                                      style: TextStyle(
                                        fontFamily: 'Poppins',
                                        fontSize: 14,
                                        fontWeight: FontWeight.w700,
                                        color: item.isDiscounted ? dealColor : AppColors.primary,
                                      ),
                                    ),
                                    Wrap(
                                      crossAxisAlignment: WrapCrossAlignment.center,
                                      spacing: 4,
                                      children: [
                                        if (item.isDiscounted) StrikePrice(item.originalPrice!, fontSize: 11),
                                        Text(
                                          '${AppTheme.formatCurrency(item.price)} × ${item.quantity}',
                                          style: const TextStyle(
                                            fontSize: 11.5,
                                            color: AppColors.textSecondary,
                                          ),
                                        ),
                                      ],
                                    ),
                                  ],
                                ),
                              ),

                              // Bộ điều khiển số lượng (- [qty] +) & Nút xóa
                              Column(
                                crossAxisAlignment: CrossAxisAlignment.end,
                                children: [
                                  IconButton(
                                    icon: const Icon(Icons.delete_outline, color: AppColors.danger, size: 20),
                                    padding: EdgeInsets.zero,
                                    constraints: const BoxConstraints(),
                                    onPressed: () => _runCartAction(
                                      context,
                                      () => ref.read(cartProvider.notifier).removeItem(item.productId, item.sizeId),
                                    ),
                                  ),
                                  const SizedBox(height: 8),
                                  Container(
                                    height: 32,
                                    decoration: BoxDecoration(
                                      border: Border.all(color: AppColors.inputBorder),
                                      borderRadius: BorderRadius.circular(6),
                                    ),
                                    child: Row(
                                      mainAxisSize: MainAxisSize.min,
                                      children: [
                                        InkWell(
                                          onTap: () => _runCartAction(
                                            context,
                                            () => ref.read(cartProvider.notifier).decrementQty(item.productId, item.sizeId),
                                          ),
                                          child: const Padding(
                                            padding: EdgeInsets.symmetric(horizontal: 8),
                                            child: Icon(Icons.remove, size: 14),
                                          ),
                                        ),
                                        Text(
                                          '${item.quantity}',
                                          style: const TextStyle(fontSize: 13, fontWeight: FontWeight.bold),
                                        ),
                                        InkWell(
                                          onTap: () => _runCartAction(
                                            context,
                                            () => ref.read(cartProvider.notifier).incrementQty(item.productId, item.sizeId),
                                          ),
                                          child: const Padding(
                                            padding: EdgeInsets.symmetric(horizontal: 8),
                                            child: Icon(Icons.add, size: 14),
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                ],
                              ),
                            ],
                          ),
                        );
                      },
                    ),
                  ),
                ),

                // Footer Tổng thanh toán & Nút Checkout
                Container(
                  padding: const EdgeInsets.all(20),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: const BorderRadius.vertical(top: Radius.circular(16)),
                    border: Border.all(color: AppColors.border),
                    boxShadow: [
                      BoxShadow(
                        color: Colors.black.withValues(alpha: 0.05),
                        blurRadius: 15,
                        offset: const Offset(0, -3),
                      ),
                    ],
                  ),
                  child: SafeArea(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            const Text(
                              'Tạm tính:',
                              style: TextStyle(fontSize: 14, color: AppColors.textSecondary),
                            ),
                            Text(
                              AppTheme.formatCurrency(total),
                              style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: AppColors.textPrimary),
                            ),
                          ],
                        ),
                        if (dealSavings > 0) ...[
                          const SizedBox(height: 6),
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              // Chỉ để khách biết, tạm tính ở trên đã là giá sau khuyến mãi
                              const Text(
                                'Đã tiết kiệm nhờ khuyến mãi:',
                                style: TextStyle(fontSize: 13, color: dealColor),
                              ),
                              Text(
                                AppTheme.formatCurrency(dealSavings),
                                style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600, color: dealColor),
                              ),
                            ],
                          ),
                        ],
                        const SizedBox(height: 6),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: const [
                            Text(
                              'Nhận tại tiệm (Pick-up):',
                              style: TextStyle(fontSize: 14, color: AppColors.textSecondary),
                            ),
                            Text(
                              'Miễn phí',
                              style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: AppColors.success),
                            ),
                          ],
                        ),
                        const Divider(height: 18),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            const Text(
                              'Tổng thanh toán:',
                              style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: AppColors.textPrimary),
                            ),
                            Text(
                              AppTheme.formatCurrency(total),
                              style: const TextStyle(
                                fontFamily: 'Poppins',
                                fontSize: 19,
                                fontWeight: FontWeight.w800,
                                color: AppColors.primary,
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 16),
                        SizedBox(
                          width: double.infinity,
                          height: 50,
                          child: ElevatedButton(
                            style: ElevatedButton.styleFrom(
                              backgroundColor: AppColors.primary, // #d4845a
                              foregroundColor: Colors.white,
                              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                              elevation: 2,
                            ),
                            // Không bắt đăng nhập: khách vãng lai nhập họ tên & SĐT trong màn xác nhận đặt hàng
                            onPressed: () => CheckoutModal.show(context, total, ref: ref),
                            child: const Text(
                              'Tiến hành đặt bánh (Pick-up)',
                              style: TextStyle(
                                fontFamily: 'Poppins',
                                fontSize: 15,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
    );
  }
}

class _EmptyCartView extends StatelessWidget {
  final VoidCallback? onBackToHome;
  const _EmptyCartView({this.onBackToHome});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32.0),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Container(
              padding: const EdgeInsets.all(24),
              decoration: BoxDecoration(
                color: AppColors.primaryLight,
                shape: BoxShape.circle,
              ),
              child: const Icon(Icons.shopping_bag_outlined, size: 56, color: AppColors.primary),
            ),
            const SizedBox(height: 20),
            const Text(
              'Giỏ hàng của bạn đang trống',
              style: TextStyle(
                fontFamily: 'Poppins',
                fontSize: 18,
                fontWeight: FontWeight.w700,
                color: AppColors.textPrimary,
              ),
            ),
            const SizedBox(height: 8),
            const Text(
              'Hãy khám phá thực đơn bánh ngọt tuyệt hảo của The Sweets và chọn những món bạn yêu thích!',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: 13.5,
                color: AppColors.textSecondary,
                height: 1.5,
              ),
            ),
            const SizedBox(height: 24),
            ElevatedButton(
              onPressed: onBackToHome ?? (Navigator.canPop(context) ? () => Navigator.pop(context) : null),
              style: ElevatedButton.styleFrom(
                backgroundColor: AppColors.primary,
                padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 12),
              ),
              child: const Text('Khám phá menu ngay', style: TextStyle(fontWeight: FontWeight.w700)),
            ),
          ],
        ),
      ),
    );
  }
}
