import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/app_image.dart';
import '../models/product_model.dart';
import '../providers/product_provider.dart';
import '../utils/deal.dart';
import '../widgets/deal_widgets.dart';
import '../../cart/providers/cart_provider.dart';
import '../../cart/screens/cart_screen.dart';
import '../../navigation/screens/main_navigation_screen.dart';

class ProductDetailScreen extends ConsumerStatefulWidget {
  final int productId;
  const ProductDetailScreen({super.key, required this.productId});

  @override
  ConsumerState<ProductDetailScreen> createState() => _ProductDetailScreenState();
}

class _ProductDetailScreenState extends ConsumerState<ProductDetailScreen> {
  int _selectedSizeIndex = 0;
  int _quantity = 1;
  bool _sizeInitialized = false;

  @override
  Widget build(BuildContext context) {
    final product = ref.watch(productDetailProvider(widget.productId));
    final suggestedProducts = ref.watch(suggestedProductsProvider(widget.productId));
    final cartCount = ref.watch(cartCountProvider);

    if (product == null) {
      return Scaffold(
        appBar: AppBar(title: const Text('Chi tiết bánh')),
        body: const Center(child: Text('Không tìm thấy thông tin sản phẩm!')),
      );
    }

    final sizes = product.sizes;
    // Lần đầu mở: chọn sẵn size đầu tiên còn hàng
    if (!_sizeInitialized && sizes.isNotEmpty) {
      _sizeInitialized = true;
      final firstInStock = sizes.indexWhere((s) => s.stockQuantity > 0);
      if (firstInStock > 0) _selectedSizeIndex = firstInStock;
    }
    final selectedSize = sizes.isNotEmpty
        ? sizes[_selectedSizeIndex.clamp(0, sizes.length - 1)]
        : ProductSizeModel(
            id: 0,
            sizeId: 0,
            sizeName: 'Tiêu chuẩn',
            price: product.defaultPrice,
            stockQuantity: 0,
          );

    final currentPrice = selectedSize.price;
    final currentStock = selectedSize.stockQuantity;
    final canAdd = currentStock > 0;

    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_ios_new, size: 20),
          onPressed: () => Navigator.pop(context),
        ),
        title: Text(
          product.categoryName ?? 'Chi tiết bánh',
          style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600),
        ),
        actions: [
          Stack(
            alignment: Alignment.center,
            children: [
              IconButton(
                icon: const Icon(Icons.shopping_bag_outlined, color: AppColors.navy, size: 24),
                onPressed: () {
                  Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (_) => CartScreen(
                        onBackToHome: () {
                          ref.read(navigationIndexProvider.notifier).setIndex(0);
                          Navigator.of(context).popUntil((route) => route.isFirst);
                        },
                      ),
                    ),
                  );
                },
              ),
              if (cartCount > 0)
                Positioned(
                  right: 8,
                  top: 8,
                  child: Container(
                    padding: const EdgeInsets.all(4),
                    decoration: const BoxDecoration(
                      color: AppColors.primary,
                      shape: BoxShape.circle,
                    ),
                    constraints: const BoxConstraints(minWidth: 16, minHeight: 16),
                    child: Text(
                      '$cartCount',
                      style: const TextStyle(color: Colors.white, fontSize: 9, fontWeight: FontWeight.bold),
                      textAlign: TextAlign.center,
                    ),
                  ),
                ),
            ],
          ),
          const SizedBox(width: 8),
        ],
      ),
      body: SingleChildScrollView(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // 1. HÌNH ẢNH SẢN PHẨM (Cao 260px như mobile web)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(16),
                child: SizedBox(
                  height: 260,
                  width: double.infinity,
                  child: AppImage(
                    imagePath: product.image,
                    fit: BoxFit.cover,
                    placeholder: Container(
                      color: AppColors.surfaceVariant,
                      child: const Center(child: CircularProgressIndicator(color: AppColors.primary)),
                    ),
                    errorWidget: Container(
                      color: AppColors.primaryLight,
                      child: const Center(child: Icon(Icons.cake_outlined, size: 60, color: AppColors.primary)),
                    ),
                  ),
                ),
              ),
            ),

            // 2. THÔNG TIN CƠ BẢN (Tên, Giá, Mô tả)
            Padding(
              padding: const EdgeInsets.all(16.0),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  // Breadcrumb
                  Row(
                    children: [
                      const Text('Trang chủ', style: TextStyle(fontSize: 12, color: AppColors.textSecondary)),
                      const Text(' > ', style: TextStyle(fontSize: 12, color: AppColors.textMuted)),
                      Text(
                        product.categoryName ?? 'Menu Bánh',
                        style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: AppColors.primary),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),

                  // Tên bánh
                  Text(
                    product.productName,
                    style: const TextStyle(
                      fontFamily: 'Poppins',
                      fontSize: 22,
                      fontWeight: FontWeight.w700,
                      color: AppColors.textPrimary,
                    ),
                  ),
                  const SizedBox(height: 6),

                  // Giá tiền lớn; đang khuyến mãi thì kèm giá gốc gạch ngang và nhãn -x% (giống Web)
                  Wrap(
                    crossAxisAlignment: WrapCrossAlignment.center,
                    spacing: 8,
                    runSpacing: 4,
                    children: [
                      Text(
                        AppTheme.formatCurrency(currentPrice),
                        style: TextStyle(
                          fontFamily: 'Poppins',
                          fontSize: 22,
                          fontWeight: FontWeight.w800,
                          color: selectedSize.isDiscounted ? dealColor : AppColors.primary,
                        ),
                      ),
                      if (selectedSize.isDiscounted) ...[
                        StrikePrice(selectedSize.originalPrice!, fontSize: 14),
                        DealTag('Khuyến mãi ${dealLabel(selectedSize.discountPercentage)}', fontSize: 11),
                      ],
                    ],
                  ),
                  // Size nào đang khuyến mãi (khách đang chọn size không giảm vẫn biết để đổi size)
                  if (dealSizesText(product).isNotEmpty) ...[
                    const SizedBox(height: 6),
                    Text(
                      dealSizesText(product),
                      style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600, color: dealColor),
                    ),
                  ],
                  if (selectedSize.isDiscounted && selectedSize.promoEndDate != null) ...[
                    const SizedBox(height: 4),
                    Row(
                      children: [
                        const Icon(Icons.schedule, size: 14, color: AppColors.textSecondary),
                        const SizedBox(width: 4),
                        Text(
                          dealEndText(selectedSize.promoEndDate),
                          style: const TextStyle(fontSize: 12, color: AppColors.textSecondary),
                        ),
                      ],
                    ),
                  ],
                  const SizedBox(height: 10),

                  // Cảnh báo tồn kho (không hiện số tồn thật, chỉ báo khi sắp hết / hết hàng)
                  if (product.isSoldOut)
                    const _StockAlert(
                      icon: Icons.remove_shopping_cart_outlined,
                      text: 'Tạm hết hàng',
                      color: AppColors.danger,
                      background: AppColors.dangerBg,
                    )
                  else if (!canAdd)
                    const _StockAlert(
                      icon: Icons.info_outline,
                      text: 'Size này tạm hết hàng, bạn chọn size khác nhé',
                      color: AppColors.danger,
                      background: AppColors.dangerBg,
                    )
                  else if (isLowStock(currentStock))
                    _StockAlert(
                      icon: Icons.local_fire_department_outlined,
                      text: 'Sắp hết hàng, chỉ còn $currentStock bánh',
                      color: const Color(0xFFD97706),
                      background: const Color(0xFFFEF3C7),
                    ),
                  const SizedBox(height: 12),

                  // Mô tả sản phẩm
                  Text(
                    product.ingredients ??
                        'Bánh được làm từ các nguyên liệu thượng hạng, tươi mới mỗi ngày để mang đến trải nghiệm hương vị thơm ngon nhất.',
                    style: const TextStyle(
                      fontSize: 14,
                      color: Color(0xFF475569),
                      height: 1.6,
                    ),
                  ),
                  const SizedBox(height: 20),

                  // 3. CHỌN KÍCH CỠ / SIZE (Style nút web .product-size-btn)
                  if (sizes.isNotEmpty) ...[
                    const Text(
                      'Chọn kích thước:',
                      style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: AppColors.textPrimary),
                    ),
                    const SizedBox(height: 10),
                    Wrap(
                      spacing: 10,
                      runSpacing: 10,
                      children: List.generate(sizes.length, (idx) {
                        final size = sizes[idx];
                        final isSelected = _selectedSizeIndex == idx;
                        final sizeSoldOut = size.stockQuantity <= 0;
                        return GestureDetector(
                          onTap: () {
                            setState(() {
                              _selectedSizeIndex = idx;
                              _quantity = 1;
                            });
                          },
                          child: AnimatedContainer(
                            duration: const Duration(milliseconds: 200),
                            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                            decoration: BoxDecoration(
                              color: isSelected ? AppColors.primaryLight : Colors.white,
                              borderRadius: BorderRadius.circular(10),
                              border: Border.all(
                                color: isSelected ? AppColors.primary : AppColors.inputBorder,
                                width: isSelected ? 1.5 : 1,
                              ),
                              boxShadow: isSelected
                                  ? [
                                      BoxShadow(
                                        color: AppColors.primary.withValues(alpha: 0.15),
                                        blurRadius: 6,
                                        offset: const Offset(0, 2),
                                      )
                                    ]
                                  : null,
                            ),
                            child: Column(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Text(
                                  size.sizeName,
                                  style: TextStyle(
                                    fontSize: 13,
                                    fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500,
                                    color: isSelected ? AppColors.primary : AppColors.textPrimary,
                                  ),
                                ),
                                const SizedBox(height: 2),
                                Text(
                                  sizeSoldOut ? 'Hết hàng' : AppTheme.formatCurrency(size.price),
                                  style: TextStyle(
                                    fontSize: 11,
                                    fontWeight: isSelected ? FontWeight.w600 : FontWeight.w400,
                                    color: sizeSoldOut
                                        ? AppColors.danger
                                        : (isSelected ? AppColors.primaryDark : AppColors.textSecondary),
                                  ),
                                ),
                                if (!sizeSoldOut && size.isDiscounted) ...[
                                  const SizedBox(height: 2),
                                  Text(
                                    dealLabel(size.discountPercentage),
                                    style: const TextStyle(fontSize: 10.5, fontWeight: FontWeight.w700, color: dealColor),
                                  ),
                                ],
                              ],
                            ),
                          ),
                        );
                      }),
                    ),
                    const SizedBox(height: 20),
                  ],

                  // 4. CHỌN SỐ LƯỢNG (- / +)
                  const Text(
                    'Số lượng:',
                    style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: AppColors.textPrimary),
                  ),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Container(
                        decoration: BoxDecoration(
                          border: Border.all(color: AppColors.inputBorder),
                          borderRadius: BorderRadius.circular(8),
                          color: Colors.white,
                        ),
                        child: Row(
                          children: [
                            IconButton(
                              icon: const Icon(Icons.remove, size: 18),
                              onPressed: () {
                                if (_quantity > 1) {
                                  setState(() => _quantity--);
                                }
                              },
                              constraints: const BoxConstraints(minWidth: 38, minHeight: 38),
                              padding: EdgeInsets.zero,
                            ),
                            SizedBox(
                              width: 40,
                              child: Text(
                                '$_quantity',
                                textAlign: TextAlign.center,
                                style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
                              ),
                            ),
                            IconButton(
                              icon: const Icon(Icons.add, size: 18),
                              onPressed: _quantity < currentStock
                                  ? () => setState(() => _quantity++)
                                  : null,
                              constraints: const BoxConstraints(minWidth: 38, minHeight: 38),
                              padding: EdgeInsets.zero,
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(width: 14),
                      Text(
                        'Tổng: ${AppTheme.formatCurrency(currentPrice * _quantity)}',
                        style: const TextStyle(
                          fontSize: 14,
                          fontWeight: FontWeight.w600,
                          color: AppColors.textSecondary,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 24),

                  // 5. NÚT THÊM VÀO GIỎ HÀNG (Style .product-detail-add-btn của web)
                  SizedBox(
                    width: double.infinity,
                    height: 52,
                    child: ElevatedButton(
                      style: ElevatedButton.styleFrom(
                        backgroundColor: AppColors.primary, // #d4845a
                        foregroundColor: Colors.white,
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                        elevation: 4,
                        shadowColor: AppColors.primary.withValues(alpha: 0.4),
                      ),
                      onPressed: !canAdd ? null : () async {
                        final messenger = ScaffoldMessenger.of(context);
                        try {
                          await ref.read(cartProvider.notifier).addToCart(
                                product,
                                selectedSize,
                                _quantity,
                              );
                        } on ApiException catch (e) {
                          messenger.showSnackBar(
                            SnackBar(
                              backgroundColor: AppColors.danger,
                              behavior: SnackBarBehavior.floating,
                              content: Text(e.message),
                              duration: const Duration(seconds: 2),
                            ),
                          );
                          return;
                        }
                        messenger.showSnackBar(
                          SnackBar(
                            backgroundColor: AppColors.navy,
                            behavior: SnackBarBehavior.floating,
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                            content: Row(
                              children: [
                                const Icon(Icons.check_circle, color: AppColors.success, size: 20),
                                const SizedBox(width: 10),
                                Expanded(
                                  child: Text(
                                    'Đã thêm $_quantity x ${product.productName} vào giỏ!',
                                    style: const TextStyle(fontSize: 13, color: Colors.white),
                                  ),
                                ),
                              ],
                            ),
                            duration: const Duration(seconds: 2),
                          ),
                        );
                      },
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          const Icon(Icons.shopping_bag_outlined, size: 20),
                          const SizedBox(width: 8),
                          Text(
                            canAdd ? 'Thêm vào giỏ hàng' : 'Tạm hết hàng',
                            style: TextStyle(
                              fontFamily: 'Poppins',
                              fontSize: 16,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),

                  const SizedBox(height: 24),

                  // 6. THÔNG TIN NGUYÊN LIỆU & BẢO QUẢN
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: AppColors.surfaceVariant,
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: AppColors.border),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        if (product.expirationDate != null) ...[
                          Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Icon(Icons.timer_outlined, size: 18, color: AppColors.primary),
                              const SizedBox(width: 8),
                              Expanded(
                                child: Text(
                                  'Hạn sử dụng: ${product.expirationDate}',
                                  style: const TextStyle(fontSize: 13, color: AppColors.textPrimary),
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(height: 8),
                        ],
                        if (product.storageInstructions != null) ...[
                          Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Icon(Icons.ac_unit, size: 18, color: AppColors.primary),
                              const SizedBox(width: 8),
                              Expanded(
                                child: Text(
                                  'Bảo quản: ${product.storageInstructions}',
                                  style: const TextStyle(fontSize: 13, color: AppColors.textPrimary),
                                ),
                              ),
                            ],
                          ),
                        ],
                      ],
                    ),
                  ),
                ],
              ),
            ),

            const Divider(height: 30, thickness: 8, color: AppColors.surfaceVariant),

            // 7. SẢN PHẨM GỢI Ý / LIÊN QUAN (SUGGESTED PRODUCTS)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: const [
                      Row(
                        children: [
                          Icon(Icons.auto_awesome_outlined, size: 18, color: AppColors.primary),
                          SizedBox(width: 6),
                          Text(
                            'Gợi ý cho bạn',
                            style: TextStyle(
                              fontFamily: 'Poppins',
                              fontSize: 17,
                              fontWeight: FontWeight.w700,
                              color: AppColors.textPrimary,
                            ),
                          ),
                        ],
                      ),
                      Text(
                        'Có thể bạn thích',
                        style: TextStyle(fontSize: 12, color: AppColors.textSecondary),
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  GridView.builder(
                    physics: const NeverScrollableScrollPhysics(),
                    shrinkWrap: true,
                    itemCount: suggestedProducts.length,
                    gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                      crossAxisCount: 2,
                      childAspectRatio: 0.75,
                      crossAxisSpacing: 12,
                      mainAxisSpacing: 12,
                    ),
                    itemBuilder: (context, idx) {
                      final item = suggestedProducts[idx];
                      return GestureDetector(
                        onTap: () {
                          // Điều hướng mở chi tiết sản phẩm được gợi ý
                          Navigator.pushReplacement(
                            context,
                            MaterialPageRoute(
                              builder: (_) => ProductDetailScreen(productId: item.productId),
                            ),
                          );
                        },
                        child: Container(
                          decoration: BoxDecoration(
                            color: Colors.white,
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(color: AppColors.cardBorder),
                            boxShadow: [
                              BoxShadow(
                                color: Colors.black.withValues(alpha: 0.03),
                                blurRadius: 8,
                                offset: const Offset(0, 2),
                              ),
                            ],
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Expanded(
                                child: ClipRRect(
                                  borderRadius: const BorderRadius.vertical(top: Radius.circular(12)),
                                  child: AppImage(
                                    imagePath: item.image,
                                    fit: BoxFit.cover,
                                    width: double.infinity,
                                    placeholder: Container(color: AppColors.surfaceVariant),
                                    errorWidget: Container(
                                      color: AppColors.primaryLight,
                                      child: const Center(child: Icon(Icons.cake_outlined, size: 22, color: AppColors.primary)),
                                    ),
                                  ),
                                ),
                              ),
                              Padding(
                                padding: const EdgeInsets.all(8.0),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      item.productName,
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                      style: const TextStyle(
                                        fontSize: 13,
                                        fontWeight: FontWeight.w600,
                                        color: AppColors.textPrimary,
                                      ),
                                    ),
                                    const SizedBox(height: 4),
                                    Builder(builder: (context) {
                                      final cp = cardPrice(item);
                                      return Row(
                                        children: [
                                          Text(
                                            AppTheme.formatCurrency(cp.price),
                                            style: TextStyle(
                                              fontSize: 13.5,
                                              fontWeight: FontWeight.w700,
                                              color: cp.original != null ? dealColor : AppColors.primary,
                                            ),
                                          ),
                                          if (cp.original != null) ...[
                                            const SizedBox(width: 4),
                                            Flexible(
                                              child: Text(
                                                AppTheme.formatCurrency(cp.original!),
                                                maxLines: 1,
                                                overflow: TextOverflow.ellipsis,
                                                style: const TextStyle(
                                                  fontSize: 10.5,
                                                  color: AppColors.textMuted,
                                                  decoration: TextDecoration.lineThrough,
                                                ),
                                              ),
                                            ),
                                          ],
                                        ],
                                      );
                                    }),
                                  ],
                                ),
                              ),
                            ],
                          ),
                        ),
                      );
                    },
                  ),
                ],
              ),
            ),

            const SizedBox(height: 30),
          ],
        ),
      ),
    );
  }
}

/// Dòng cảnh báo tồn kho ở trang chi tiết
class _StockAlert extends StatelessWidget {
  final IconData icon;
  final String text;
  final Color color;
  final Color background;

  const _StockAlert({required this.icon, required this.text, required this.color, required this.background});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 7),
      decoration: BoxDecoration(color: background, borderRadius: BorderRadius.circular(8)),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 16, color: color),
          const SizedBox(width: 6),
          Flexible(
            child: Text(text, style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600, color: color)),
          ),
        ],
      ),
    );
  }
}
