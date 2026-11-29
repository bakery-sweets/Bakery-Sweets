import 'package:flutter/material.dart';
import 'package:flutter/cupertino.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/utils/date_format_utils.dart';
import '../../../core/utils/opening_hours.dart';
import '../../auth/providers/auth_provider.dart';
import '../../auth/screens/login_modal.dart';
import '../../orders/providers/orders_provider.dart';
import '../providers/cart_provider.dart';
import '../../navigation/screens/main_navigation_screen.dart';
import '../../promotions/models/promotion_model.dart';
import '../../promotions/screens/voucher_selector_modal.dart';
import '../../products/widgets/deal_widgets.dart';

class CheckoutModal extends ConsumerStatefulWidget {
  final double totalAmount;
  const CheckoutModal({super.key, required this.totalAmount});

  static Future<void> show(BuildContext context, double totalAmount, {WidgetRef? ref}) async {
    final result = await showModalBottomSheet<Map<String, dynamic>>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => CheckoutModal(totalAmount: totalAmount),
    );

    if (result != null && result['success'] == true && context.mounted) {
      final orderCode = result['order_code'] as String;
      final pickupDisplay = result['pickup_display'] as String;
      final paymentMethod = result['payment_method'] as String;
      final finalAmount = result['final_amount'] as double;
      final discountAmount = result['discount_amount'] as double;
      // Có khi khách đặt không đăng nhập: chưa có lịch sử đơn trong App, hướng dẫn đăng ký bằng SĐT này (giống Web)
      final guestPhone = result['guest_phone'] as String?;

      void navigateToOrders() {
        if (ref != null) {
          ref.read(navigationIndexProvider.notifier).setIndex(2);
        } else {
          try {
            ProviderScope.containerOf(context, listen: false)
                .read(navigationIndexProvider.notifier)
                .setIndex(2);
          } catch (_) {}
        }
      }

      // 1. Hiển thị Dialog thông báo thành công kèm nút xem lịch sử
      showDialog(
        context: context,
        barrierDismissible: false,
        builder: (dialogCtx) => AlertDialog(
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
          contentPadding: const EdgeInsets.fromLTRB(24, 28, 24, 20),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                padding: const EdgeInsets.all(16),
                decoration: const BoxDecoration(
                  color: AppColors.primaryLight,
                  shape: BoxShape.circle,
                ),
                child: const Icon(Icons.check_circle_rounded, color: AppColors.primary, size: 54),
              ),
              const SizedBox(height: 18),
              const Text(
                'Đặt bánh thành công!',
                style: TextStyle(
                  fontFamily: 'Poppins',
                  fontSize: 18,
                  fontWeight: FontWeight.w700,
                  color: AppColors.navy,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                'Mã đơn hàng: #$orderCode',
                style: const TextStyle(fontWeight: FontWeight.bold, color: AppColors.primary, fontSize: 14),
              ),
              const SizedBox(height: 12),
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: AppColors.surfaceVariant,
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const _InfoLine(icon: Icons.location_on_outlined, text: 'Địa chỉ: The Sweets Bakery', style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600, color: AppColors.navy)),
                    const SizedBox(height: 4),
                    _InfoLine(icon: Icons.access_time_rounded, text: 'Giờ nhận: $pickupDisplay', style: const TextStyle(fontSize: 12, color: AppColors.textSecondary)),
                    const SizedBox(height: 4),
                    _InfoLine(icon: Icons.credit_card_outlined, text: 'Hình thức: ${paymentMethod == 'COD' ? 'Tiền mặt khi nhận bánh' : 'Chuyển khoản ngân hàng'}', style: const TextStyle(fontSize: 12, color: AppColors.textSecondary)),
                    if (paymentMethod == 'Banking') ...[
                      const SizedBox(height: 4),
                      const _InfoLine(icon: Icons.verified_outlined, text: 'Đã thanh toán chuyển khoản thành công', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: AppColors.success)),
                    ],
                    if (discountAmount > 0) ...[
                      const SizedBox(height: 4),
                      _InfoLine(icon: Icons.confirmation_num_outlined, text: 'Giảm giá voucher: -${AppTheme.formatCurrency(discountAmount)}', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: AppColors.primary)),
                    ],
                    const SizedBox(height: 4),
                    _InfoLine(icon: Icons.payments_outlined, text: 'Thanh toán: ${AppTheme.formatCurrency(finalAmount)}', style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.bold, color: AppColors.navy)),
                  ],
                ),
              ),
              if (guestPhone != null) ...[
                const SizedBox(height: 12),
                Text(
                  'Hãy lưu lại mã đơn #$orderCode. Tiệm sẽ gọi số $guestPhone khi cần xác nhận. '
                  'Đăng ký tài khoản bằng số này để xem lại đơn và nhận thông báo khi bánh sẵn sàng.',
                  textAlign: TextAlign.center,
                  style: const TextStyle(fontSize: 12, color: AppColors.textSecondary, height: 1.4),
                ),
              ],
              const SizedBox(height: 20),
              // Đã đăng nhập: xem lịch sử đơn; khách vãng lai: đăng ký bằng SĐT vừa đặt để thấy lại đơn
              SizedBox(
                width: double.infinity,
                height: 46,
                child: ElevatedButton.icon(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppColors.primary,
                    elevation: 0,
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                  ),
                  icon: Icon(
                    guestPhone != null ? Icons.person_add_alt_1_outlined : Icons.receipt_long,
                    color: Colors.white,
                    size: 20,
                  ),
                  onPressed: () {
                    Navigator.pop(dialogCtx);
                    if (guestPhone != null) {
                      if (context.mounted) LoginModal.show(context, register: true, phone: guestPhone);
                    } else {
                      navigateToOrders();
                    }
                  },
                  label: Text(
                    guestPhone != null ? 'Đăng ký để theo dõi đơn' : 'Xem lịch sử đơn hàng',
                    style: const TextStyle(fontWeight: FontWeight.bold, color: Colors.white, fontSize: 14),
                  ),
                ),
              ),
              const SizedBox(height: 8),
              TextButton(
                onPressed: () => Navigator.pop(dialogCtx),
                child: Text(
                  guestPhone != null ? 'Đóng' : 'Ở lại giỏ hàng',
                  style: const TextStyle(color: AppColors.textSecondary, fontSize: 13),
                ),
              ),
            ],
          ),
        ),
      );

      // 2. Phát thông báo SnackBar nổi kèm nút [XEM LỊCH SỬ]
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          behavior: SnackBarBehavior.floating,
          backgroundColor: AppColors.navy,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
          margin: const EdgeInsets.all(16),
          duration: const Duration(seconds: 6),
          content: Row(
            children: [
              const Icon(Icons.check_circle, color: AppColors.success, size: 20),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  'Đặt bánh thành công (#$orderCode)',
                  style: const TextStyle(fontWeight: FontWeight.w600, color: Colors.white),
                  overflow: TextOverflow.ellipsis,
                ),
              ),
            ],
          ),
          action: guestPhone != null
              ? null
              : SnackBarAction(
                  label: 'XEM LỊCH SỬ',
                  textColor: AppColors.primaryLight,
                  onPressed: navigateToOrders,
                ),
        ),
      );
    }
  }

  @override
  ConsumerState<CheckoutModal> createState() => _CheckoutModalState();
}

/// SĐT Việt Nam: đúng 10 chữ số, bắt đầu bằng 0 (cùng luật với server)
final _phonePattern = RegExp(r'^0\d{9}$');

String _normalizePhone(String phone) => phone.replaceAll(RegExp(r'\s+'), '');

class _CheckoutModalState extends ConsumerState<CheckoutModal> {
  // Người nhận bánh (đã đăng nhập: điền sẵn thông tin tài khoản; khách vãng lai: chỉ dùng khi người khác nhận hộ)
  final _nameController = TextEditingController();
  final _phoneController = TextEditingController();
  final _notesController = TextEditingController();

  // Khách chưa đăng nhập: thông tin người đặt (thay cho thông tin tài khoản), giống trang thanh toán Web
  final _buyerNameController = TextEditingController();
  final _buyerPhoneController = TextEditingController();
  bool _otherRecipient = false;

  String _paymentMethod = 'COD'; // 'COD' hoặc 'Banking'
  DateTime _pickupTime = OpeningHours.nextValid(DateTime.now().add(const Duration(minutes: 45)));
  PromotionModel? _selectedPromotion;
  bool _isSubmitting = false;

  double get _discountAmount => _selectedPromotion?.calculateDiscount(widget.totalAmount) ?? 0.0;
  double get _finalAmount => (widget.totalAmount - _discountAmount).clamp(0.0, double.infinity);

  @override
  void initState() {
    super.initState();
    final user = ref.read(authProvider).user;
    if (user != null) {
      _nameController.text = user.fullName;
      _phoneController.text = user.phone ?? '';
    }
  }

  @override
  void dispose() {
    _nameController.dispose();
    _phoneController.dispose();
    _notesController.dispose();
    _buyerNameController.dispose();
    _buyerPhoneController.dispose();
    super.dispose();
  }

  void _showError(String message) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(backgroundColor: Colors.red.shade700, content: Text(message)),
    );
  }

  /// Đăng nhập ngay trong lúc đặt bánh. Giỏ tạm được đẩy lên tài khoản và gộp với giỏ đã có trên server
  /// nên tổng tiền có thể đổi: đóng màn này để khách xem lại giỏ rồi đặt tiếp bằng tài khoản.
  Future<void> _loginFromCheckout({String? phone}) async {
    final loggedIn = await LoginModal.show(context, phone: phone);
    if (loggedIn != true || !mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    Navigator.of(context).pop();
    messenger.showSnackBar(
      const SnackBar(
        content: Text('Đã đăng nhập. Các món trong giỏ được giữ nguyên, bạn kiểm tra lại giỏ rồi đặt bánh nhé'),
        duration: Duration(seconds: 4),
      ),
    );
  }

  /// SĐT khách vãng lai nhập đã có tài khoản: mời đăng nhập (giống Web)
  Future<void> _showAccountExistsDialog(String message, String phone) async {
    final goLogin = await showDialog<bool>(
      context: context,
      builder: (dialogCtx) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        icon: const Icon(Icons.lock_outline_rounded, color: AppColors.primary, size: 40),
        title: const Text('Số điện thoại đã có tài khoản', textAlign: TextAlign.center),
        content: Text(
          '$message\n\nCác món trong giỏ sẽ được giữ nguyên sau khi đăng nhập.',
          textAlign: TextAlign.center,
        ),
        actionsAlignment: MainAxisAlignment.center,
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogCtx).pop(false),
            child: const Text('Để sau', style: TextStyle(color: AppColors.textSecondary)),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: AppColors.primary, elevation: 0),
            onPressed: () => Navigator.of(dialogCtx).pop(true),
            child: const Text('Đăng nhập', style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold)),
          ),
        ],
      ),
    );
    if (goLogin == true && mounted) await _loginFromCheckout(phone: phone);
  }

  String _formatWeekday(DateTime dt) {
    const weekdays = ['', 'Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy', 'Chủ Nhật'];
    return weekdays[dt.weekday];
  }

  String _formatPickupDateDisplay(DateTime dt) {
    final now = DateTime.now();
    final isToday = DateUtils.isSameDay(dt, now);
    final isTomorrow = DateUtils.isSameDay(dt, now.add(const Duration(days: 1)));
    final weekday = _formatWeekday(dt);
    if (isToday) {
      return 'Hôm nay ($weekday)';
    } else if (isTomorrow) {
      return 'Ngày mai ($weekday)';
    }
    return '$weekday, ${dt.day}/${dt.month}/${dt.year}';
  }

  String _formatPickupTimeOnly(DateTime dt) => AppDateFormat.dateTime(dt, pattern: 'HH:mm');

  String _formatPickupDisplay(DateTime dt) {
    final hourStr = _formatPickupTimeOnly(dt);
    return '${_formatPickupDateDisplay(dt)} lúc $hourStr';
  }

  /// 1. CHỌN NGÀY & THỨ BẰNG BẢNG LỊCH (Material Calendar Grid)
  Future<void> _selectDateFromCalendar({bool autoOpenScrollTime = false}) async {
    final now = DateTime.now();
    final firstDate = now.isAfter(OpeningHours.closeOn(now)) ? now.add(const Duration(days: 1)) : now;
    final initialDate = _pickupTime.isBefore(firstDate) ? firstDate : _pickupTime;
    final picked = await showDatePicker(
      context: context,
      initialDate: initialDate,
      firstDate: DateUtils.dateOnly(firstDate),
      lastDate: now.add(const Duration(days: 30)),
      locale: const Locale('vi', 'VN'),
      helpText: 'CHỌN NGÀY VÀ THỨ NHẬN BÁNH',
      cancelText: 'HỦY',
      confirmText: 'CHỌN NGÀY',
      builder: (context, child) {
        return Theme(
          data: Theme.of(context).copyWith(
            colorScheme: const ColorScheme.light(
              primary: AppColors.primary,
              onPrimary: Colors.white,
              onSurface: AppColors.navy,
            ),
          ),
          child: child!,
        );
      },
    );

    if (picked != null) {
      setState(() {
        _pickupTime = DateTime(
          picked.year,
          picked.month,
          picked.day,
          _pickupTime.hour,
          _pickupTime.minute,
        );
      });
      // Nếu chọn ngày xong và cần cuộn giờ tiếp theo
      if (autoOpenScrollTime && mounted) {
        await _selectTimeFromScroll();
      }
    }
  }

  /// 2. CUỘN CHỌN GIỜ BẰNG BÁNH XE SCROLL (Cupertino Time Scroll Picker)
  Future<void> _selectTimeFromScroll() async {
    final minTime = OpeningHours.openOn(_pickupTime);
    final maxTime = OpeningHours.closeOn(_pickupTime);
    // Bỏ phần giây để giờ ban đầu nằm đúng trong khoảng cho phép của bánh xe cuộn
    DateTime tempTime = DateTime(
      _pickupTime.year, _pickupTime.month, _pickupTime.day, _pickupTime.hour, _pickupTime.minute,
    );
    if (tempTime.isBefore(minTime)) tempTime = minTime;
    if (tempTime.isAfter(maxTime)) tempTime = maxTime;

    await showModalBottomSheet<void>(
      context: context,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) {
        return SizedBox(
          height: 310,
          child: Column(
            children: [
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    TextButton(
                      onPressed: () => Navigator.pop(ctx),
                      child: const Text('Hủy', style: TextStyle(color: AppColors.textSecondary, fontSize: 15)),
                    ),
                    Column(
                      children: [
                        const Text(
                          'Cuộn chọn giờ nhận bánh',
                          style: TextStyle(
                            fontFamily: 'Poppins',
                            fontSize: 15.5,
                            fontWeight: FontWeight.w700,
                            color: AppColors.navy,
                          ),
                        ),
                        const SizedBox(height: 2),
                        const Text(
                          'Giờ mở cửa tiệm: ${OpeningHours.label}',
                          style: TextStyle(fontSize: 11.5, color: AppColors.textSecondary),
                        ),
                      ],
                    ),
                    TextButton(
                      onPressed: () {
                        setState(() => _pickupTime = tempTime);
                        Navigator.pop(ctx);
                      },
                      child: const Text(
                        'Xong',
                        style: TextStyle(
                          color: AppColors.primary,
                          fontWeight: FontWeight.bold,
                          fontSize: 15,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const Divider(height: 1),
              Expanded(
                child: CupertinoDatePicker(
                  mode: CupertinoDatePickerMode.time,
                  use24hFormat: true,
                  initialDateTime: tempTime,
                  minimumDate: minTime,
                  maximumDate: maxTime,
                  onDateTimeChanged: (newDateTime) {
                    tempTime = DateTime(
                      _pickupTime.year,
                      _pickupTime.month,
                      _pickupTime.day,
                      newDateTime.hour,
                      newDateTime.minute,
                    );
                  },
                ),
              ),
            ],
          ),
        );
      },
    );
  }

  /// Chọn cả ngày (bằng bảng lịch) rồi tự động cuộn giờ
  Future<void> _selectCustomDateTime() async {
    await _selectDateFromCalendar(autoOpenScrollTime: true);
  }

  Future<void> _handleConfirmOrder() async {
    // Không bắt đăng nhập (giống Web): khách vãng lai nhập thông tin người đặt thay cho tài khoản
    final isGuest = !ref.read(authProvider).isAuthenticated;
    String? buyerName;
    String? buyerPhone;
    if (isGuest) {
      buyerName = _buyerNameController.text.split(RegExp(r'\s+')).where((w) => w.isNotEmpty).join(' ');
      buyerPhone = _normalizePhone(_buyerPhoneController.text);
      if (buyerName.length < 2) {
        _showError('Vui lòng nhập họ tên của bạn (người đặt bánh, ít nhất 2 ký tự)');
        return;
      }
      if (!_phonePattern.hasMatch(buyerPhone)) {
        _showError('Số điện thoại của bạn phải gồm đúng 10 chữ số và bắt đầu bằng 0');
        return;
      }
    }

    // Khách vãng lai tự nhận bánh: người nhận chính là người đặt
    final useBuyerAsRecipient = isGuest && !_otherRecipient;
    final name = useBuyerAsRecipient ? buyerName! : _nameController.text.trim();
    final phone = useBuyerAsRecipient ? buyerPhone! : _normalizePhone(_phoneController.text);

    if (name.isEmpty) {
      _showError(isGuest ? 'Vui lòng nhập họ tên người nhận bánh hộ' : 'Vui lòng nhập họ tên người nhận bánh');
      return;
    }

    if (phone.isEmpty) {
      _showError('Vui lòng nhập số điện thoại liên hệ nhận bánh');
      return;
    }
    if (isGuest && !_phonePattern.hasMatch(phone)) {
      _showError('Số điện thoại người nhận phải gồm đúng 10 chữ số và bắt đầu bằng 0');
      return;
    }

    final pickupError = OpeningHours.validatePickup(_pickupTime);
    if (pickupError != null) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(backgroundColor: Colors.red.shade700, content: Text(pickupError)),
      );
      return;
    }

    setState(() => _isSubmitting = true);

    try {
      final notes = _notesController.text.trim();
      final order = await ref.read(ordersProvider.notifier).placeOrder(
            recipientName: name,
            recipientPhone: phone,
            pickupTime: _pickupTime,
            paymentMethod: _paymentMethod,
            notes: notes.isNotEmpty ? notes : null,
            voucherCode: _selectedPromotion?.promotionCode,
            customerName: buyerName,
            customerPhone: buyerPhone,
          );
      if (!mounted) return;

      // Số tiền lấy theo đơn server vừa tạo (server mới là nơi tính giảm giá chính thức)
      Navigator.of(context).pop({
        'success': true,
        'order_code': order.orderCode ?? '${order.orderId}',
        'pickup_display': _formatPickupDisplay(_pickupTime),
        'payment_method': _paymentMethod,
        'final_amount': order.finalCost,
        'discount_amount': order.totalCost - order.finalCost,
        // Khách vãng lai: SĐT người đặt, để màn thành công hướng dẫn đăng ký theo dõi đơn
        'guest_phone': buyerPhone,
      });
    } on ApiException catch (e) {
      if (mounted && e.isOutOfStock) {
        // Bánh vừa được khách khác mua trước: báo hết hàng thay vì báo lỗi, và tải lại giỏ để thấy tồn kho mới
        // (giỏ tạm của khách vãng lai đã có tồn kho mới qua realtime)
        ref.read(cartProvider.notifier).fetchCart();
        await _showOutOfStockDialog(e.message);
      } else if (mounted && e.code == 'ACCOUNT_EXISTS' && buyerPhone != null) {
        await _showAccountExistsDialog(e.message, buyerPhone);
      } else if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            backgroundColor: Colors.red.shade700,
            content: Text(e.message),
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _isSubmitting = false);
    }
  }

  Future<void> _showOutOfStockDialog(String message) {
    return showDialog(
      context: context,
      builder: (dialogCtx) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        icon: Icon(Icons.remove_shopping_cart_outlined, color: Colors.orange.shade700, size: 40),
        title: const Text('Sản phẩm đã hết', textAlign: TextAlign.center),
        content: Text(message, textAlign: TextAlign.center),
        actionsAlignment: MainAxisAlignment.center,
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogCtx).pop(),
            child: const Text('Đã hiểu'),
          ),
        ],
      ),
    );
  }

  Widget _inputField({
    required TextEditingController controller,
    required String label,
    required IconData icon,
    String? hint,
    bool phone = false,
    int? maxLength,
  }) {
    return TextField(
      controller: controller,
      keyboardType: phone ? TextInputType.phone : TextInputType.name,
      textCapitalization: phone ? TextCapitalization.none : TextCapitalization.words,
      maxLength: phone ? 11 : maxLength,
      decoration: InputDecoration(
        labelText: label,
        hintText: hint,
        counterText: '',
        prefixIcon: Icon(icon),
        filled: true,
        fillColor: AppColors.surfaceVariant,
        border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: BorderSide.none),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final isGuest = !ref.watch(authProvider).isAuthenticated;
    return Container(
      height: MediaQuery.of(context).size.height * 0.88,
      decoration: const BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      child: Column(
        children: [
          // Header kéo
          Container(
            padding: const EdgeInsets.fromLTRB(20, 12, 16, 12),
            decoration: const BoxDecoration(
              border: Border(bottom: BorderSide(color: AppColors.border, width: 1)),
            ),
            child: Column(
              children: [
                Center(
                  child: Container(
                    width: 38,
                    height: 4,
                    margin: const EdgeInsets.only(bottom: 12),
                    decoration: BoxDecoration(
                      color: Colors.grey.shade300,
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                ),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Row(
                      children: const [
                        Icon(Icons.shopping_bag_outlined, color: AppColors.primary, size: 22),
                        SizedBox(width: 8),
                        Text(
                          'Xác nhận đặt hàng (Pick-up)',
                          style: TextStyle(
                            fontSize: 16.5,
                            fontWeight: FontWeight.w700,
                            color: AppColors.navy,
                          ),
                        ),
                      ],
                    ),
                    IconButton(
                      icon: const Icon(Icons.close, color: AppColors.textSecondary, size: 20),
                      onPressed: () => Navigator.pop(context),
                    ),
                  ],
                ),
              ],
            ),
          ),

          // Nội dung cuộn
          Expanded(
            child: ListView(
              padding: const EdgeInsets.fromLTRB(20, 16, 20, 20),
              children: [
                // 1. THỜI GIAN NHẬN BÁNH TẠI TIỆM (PICK-UP)
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Expanded(
                      child: Text(
                        '1. Thời gian lấy bánh (Pick-up)',
                        style: TextStyle(fontSize: 14.5, fontWeight: FontWeight.w700, color: AppColors.navy),
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                    const SizedBox(width: 8),
                    InkWell(
                      onTap: _selectCustomDateTime,
                      borderRadius: BorderRadius.circular(6),
                      child: const Padding(
                        padding: EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                        child: Text(
                          'Đổi cả hai',
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                            color: AppColors.primary,
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: AppColors.primaryLight.withValues(alpha: 0.35),
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: AppColors.primary.withValues(alpha: 0.35)),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      // Hai ô chọn riêng biệt: Bảng ngày & thứ VÀ Cuộn giờ
                      Row(
                        children: [
                          // Ô 1: Bảng ngày & thứ
                          Expanded(
                            flex: 3,
                            child: InkWell(
                              onTap: () => _selectDateFromCalendar(autoOpenScrollTime: false),
                              borderRadius: BorderRadius.circular(10),
                              child: Container(
                                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                                decoration: BoxDecoration(
                                  color: Colors.white,
                                  borderRadius: BorderRadius.circular(10),
                                  border: Border.all(color: AppColors.border),
                                ),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Row(
                                      children: const [
                                        Icon(Icons.calendar_month, color: AppColors.primary, size: 15),
                                        SizedBox(width: 4),
                                        Text('Bảng ngày & thứ', style: TextStyle(fontSize: 11, color: AppColors.textSecondary)),
                                      ],
                                    ),
                                    const SizedBox(height: 3),
                                    Text(
                                      _formatPickupDateDisplay(_pickupTime),
                                      style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.bold, color: AppColors.navy),
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          ),
                          const SizedBox(width: 8),
                          // Ô 2: Cuộn giờ (scroll)
                          Expanded(
                            flex: 2,
                            child: InkWell(
                              onTap: _selectTimeFromScroll,
                              borderRadius: BorderRadius.circular(10),
                              child: Container(
                                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                                decoration: BoxDecoration(
                                  color: Colors.white,
                                  borderRadius: BorderRadius.circular(10),
                                  border: Border.all(color: AppColors.border),
                                ),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Row(
                                      children: const [
                                        Icon(Icons.access_time_filled, color: AppColors.primary, size: 15),
                                        SizedBox(width: 4),
                                        Text('Cuộn giờ', style: TextStyle(fontSize: 11, color: AppColors.textSecondary)),
                                      ],
                                    ),
                                    const SizedBox(height: 3),
                                    Row(
                                      children: [
                                        Text(
                                          _formatPickupTimeOnly(_pickupTime),
                                          style: const TextStyle(fontSize: 13, fontWeight: FontWeight.bold, color: AppColors.navy),
                                        ),
                                        const Spacer(),
                                        const Icon(Icons.unfold_more, size: 16, color: AppColors.textSecondary),
                                      ],
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 10),
                      // Nút chọn nhanh mốc giờ
                      Wrap(
                        spacing: 8,
                        runSpacing: 6,
                        children: [
                          _buildQuickTimeChip('Sau 30 phút', 30),
                          _buildQuickTimeChip('Sau 1 tiếng', 60),
                          _buildQuickTimeChip('Sau 2 tiếng', 120),
                        ],
                      ),
                      const SizedBox(height: 8),
                      Builder(builder: (context) {
                        final error = OpeningHours.validatePickup(_pickupTime);
                        return _InfoLine(
                          icon: error != null ? Icons.error_outline_rounded : Icons.schedule_rounded,
                          text: error ?? 'Giờ mở cửa tiệm: ${OpeningHours.label} (tất cả các ngày)',
                          style: TextStyle(
                            fontSize: 11.5,
                            fontWeight: error != null ? FontWeight.w600 : FontWeight.w400,
                            color: error != null ? AppColors.danger : AppColors.textSecondary,
                          ),
                        );
                      }),
                    ],
                  ),
                ),

                const SizedBox(height: 22),

                // 2. HÌNH THỨC THANH TOÁN (COD HOẶC CHUYỂN KHOẢN)
                const Text(
                  '2. Hình thức thanh toán',
                  style: TextStyle(fontSize: 14.5, fontWeight: FontWeight.w700, color: AppColors.navy),
                ),
                const SizedBox(height: 10),
                _buildPaymentOption(
                  value: 'COD',
                  title: 'Tiền mặt khi nhận bánh (COD)',
                  subtitle: 'Thanh toán trực tiếp bằng tiền mặt khi tới quầy lấy bánh',
                  icon: Icons.payments_outlined,
                ),
                const SizedBox(height: 8),
                _buildPaymentOption(
                  value: 'Banking',
                  title: 'Chuyển khoản ngân hàng (Banking)',
                  subtitle: 'Thanh toán ngay khi đặt, không cần trả tiền khi nhận bánh',
                  icon: Icons.account_balance_outlined,
                ),

                const SizedBox(height: 22),

                // 3. VOUCHER & ƯU ĐÃI
                const Text(
                  '3. Ưu đãi / Voucher',
                  style: TextStyle(fontSize: 14.5, fontWeight: FontWeight.w700, color: AppColors.navy),
                ),
                const SizedBox(height: 10),
                InkWell(
                  onTap: () async {
                    final picked = await VoucherSelectorModal.show(
                      context,
                      orderTotal: widget.totalAmount,
                      selectedPromotion: _selectedPromotion,
                    );
                    if (!mounted) return;
                    setState(() => _selectedPromotion = picked);
                  },
                  borderRadius: BorderRadius.circular(12),
                  child: Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: _selectedPromotion != null
                          ? AppColors.primaryLight.withValues(alpha: 0.35)
                          : Colors.white,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(
                        color: _selectedPromotion != null ? AppColors.primary : AppColors.cardBorder,
                        width: _selectedPromotion != null ? 1.5 : 1,
                      ),
                    ),
                    child: Row(
                      children: [
                        const Icon(Icons.confirmation_num_outlined, color: AppColors.primary, size: 22),
                        const SizedBox(width: 10),
                        Expanded(
                          child: _selectedPromotion != null
                              ? Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Row(
                                      children: [
                                        Container(
                                          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                          decoration: BoxDecoration(
                                            color: AppColors.primary,
                                            borderRadius: BorderRadius.circular(4),
                                          ),
                                          child: Text(
                                            _selectedPromotion!.promotionCode,
                                            style: const TextStyle(
                                              fontSize: 11,
                                              fontWeight: FontWeight.bold,
                                              color: Colors.white,
                                            ),
                                          ),
                                        ),
                                        const SizedBox(width: 8),
                                        Text(
                                          '-${AppTheme.formatCurrency(_discountAmount)}',
                                          style: const TextStyle(
                                            fontSize: 13,
                                            fontWeight: FontWeight.bold,
                                            color: AppColors.primary,
                                          ),
                                        ),
                                      ],
                                    ),
                                    const SizedBox(height: 2),
                                    Text(
                                      _selectedPromotion!.promotionName,
                                      style: const TextStyle(fontSize: 12, color: AppColors.textSecondary),
                                    ),
                                  ],
                                )
                              : const Text(
                                  'Chọn hoặc nhập mã ưu đãi (Voucher)',
                                  style: TextStyle(fontSize: 13.5, color: AppColors.textPrimary, fontWeight: FontWeight.w500),
                                ),
                        ),
                        if (_selectedPromotion != null)
                          IconButton(
                            icon: const Icon(Icons.close, size: 18, color: AppColors.textSecondary),
                            onPressed: () => setState(() => _selectedPromotion = null),
                            padding: EdgeInsets.zero,
                            constraints: const BoxConstraints(),
                          )
                        else
                          const Icon(Icons.arrow_forward_ios, size: 14, color: AppColors.textMuted),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 22),

                // 4. THÔNG TIN NGƯỜI ĐẶT (khách vãng lai) & NGƯỜI NHẬN
                Text(
                  isGuest ? '4. Thông tin người đặt & nhận bánh' : '4. Thông tin người nhận bánh',
                  style: const TextStyle(fontSize: 14.5, fontWeight: FontWeight.w700, color: AppColors.navy),
                ),
                const SizedBox(height: 10),
                if (isGuest) ...[
                  _GuestNotice(onLogin: () => _loginFromCheckout()),
                  const SizedBox(height: 10),
                  _inputField(
                    controller: _buyerNameController,
                    label: 'Họ tên của bạn *',
                    hint: 'VD: Nguyễn Văn An',
                    icon: Icons.person_outline,
                    maxLength: 100,
                  ),
                  const SizedBox(height: 10),
                  _inputField(
                    controller: _buyerPhoneController,
                    label: 'Số điện thoại của bạn *',
                    hint: 'VD: 0912345678',
                    icon: Icons.phone_outlined,
                    phone: true,
                  ),
                  CheckboxListTile(
                    value: _otherRecipient,
                    onChanged: (v) => setState(() => _otherRecipient = v ?? false),
                    contentPadding: EdgeInsets.zero,
                    dense: true,
                    controlAffinity: ListTileControlAffinity.leading,
                    activeColor: AppColors.primary,
                    title: const Text(
                      'Người khác nhận bánh hộ',
                      style: TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600, color: AppColors.navy),
                    ),
                    subtitle: const Text(
                      'Nhập họ tên & SĐT người sẽ tới quầy nhận bánh',
                      style: TextStyle(fontSize: 11.5, color: AppColors.textSecondary),
                    ),
                  ),
                ],
                if (!isGuest || _otherRecipient) ...[
                  _inputField(
                    controller: _nameController,
                    label: isGuest ? 'Họ tên người nhận hộ' : 'Họ tên người nhận',
                    icon: Icons.person_outline,
                    maxLength: 100,
                  ),
                  const SizedBox(height: 10),
                  _inputField(
                    controller: _phoneController,
                    label: isGuest ? 'Số điện thoại người nhận hộ' : 'Số điện thoại nhận bánh',
                    icon: Icons.phone_outlined,
                    phone: true,
                  ),
                  const SizedBox(height: 10),
                ],
                TextField(
                  controller: _notesController,
                  maxLines: 2,
                  decoration: InputDecoration(
                    labelText: 'Ghi chú cho tiệm bánh (tùy chọn)',
                    hintText: 'VD: Viết chữ Happy Birthday, thêm 1 bộ dao nĩa...',
                    prefixIcon: const Icon(Icons.edit_note_rounded),
                    filled: true,
                    fillColor: AppColors.surfaceVariant,
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: BorderSide.none),
                  ),
                ),
              ],
            ),
          ),

          // Footer thanh toán & Nút Xác nhận
          Container(
            padding: EdgeInsets.fromLTRB(
              20,
              12,
              20,
              MediaQuery.of(context).viewPadding.bottom + 12,
            ),
            decoration: BoxDecoration(
              color: Colors.white,
              border: const Border(top: BorderSide(color: AppColors.border)),
              boxShadow: [
                BoxShadow(
                  color: Colors.black.withValues(alpha: 0.05),
                  offset: const Offset(0, -3),
                  blurRadius: 10,
                ),
              ],
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (_selectedPromotion != null) ...[
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text('Tạm tính:', style: TextStyle(fontSize: 13, color: AppColors.textSecondary)),
                      Text(
                        AppTheme.formatCurrency(widget.totalAmount),
                        style: const TextStyle(fontSize: 13, color: AppColors.textSecondary),
                      ),
                    ],
                  ),
                  const SizedBox(height: 4),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text('Voucher (${_selectedPromotion!.promotionCode}):', style: const TextStyle(fontSize: 13, color: AppColors.primary)),
                      Text(
                        '-${AppTheme.formatCurrency(_discountAmount)}',
                        style: const TextStyle(fontSize: 13, fontWeight: FontWeight.bold, color: AppColors.primary),
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                ],
                Builder(builder: (context) {
                  // Giá các món đã là giá sau khuyến mãi bánh, dòng này chỉ để khách biết đã tiết kiệm bao nhiêu
                  final dealSavings = ref.watch(cartProvider).fold<double>(0, (sum, i) => sum + i.dealSavings);
                  if (dealSavings <= 0) return const SizedBox.shrink();
                  return Padding(
                    padding: const EdgeInsets.only(bottom: 6),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Text('Đã tiết kiệm nhờ khuyến mãi bánh:', style: TextStyle(fontSize: 12.5, color: dealColor)),
                        Text(
                          AppTheme.formatCurrency(dealSavings),
                          style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600, color: dealColor),
                        ),
                      ],
                    ),
                  );
                }),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text('Tổng thanh toán:', style: TextStyle(fontSize: 14.5, fontWeight: FontWeight.w600, color: AppColors.textSecondary)),
                    Text(
                      AppTheme.formatCurrency(_finalAmount),
                      style: const TextStyle(
                        fontFamily: 'Poppins',
                        fontSize: 18,
                        fontWeight: FontWeight.w800,
                        color: AppColors.primary,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                SizedBox(
                  width: double.infinity,
                  height: 48,
                  child: ElevatedButton(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppColors.primary,
                      elevation: 0,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                    ),
                    onPressed: _isSubmitting ? null : _handleConfirmOrder,
                    child: _isSubmitting
                        ? const SizedBox(width: 22, height: 22, child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2))
                        : const Text(
                            'Xác nhận đặt bánh',
                            style: TextStyle(fontSize: 15, fontWeight: FontWeight.bold, color: Colors.white),
                          ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildQuickTimeChip(String label, int minutesToAdd) {
    return InkWell(
      onTap: () {
        final target = DateTime.now().add(Duration(minutes: minutesToAdd));
        if (!OpeningHours.isWithin(target)) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text('Lúc đó tiệm đã đóng cửa (giờ mở cửa ${OpeningHours.label}), bạn chọn giờ khác nhé')),
          );
          return;
        }
        setState(() => _pickupTime = target);
      },
      borderRadius: BorderRadius.circular(8),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(8),
          border: Border.all(color: AppColors.primary.withValues(alpha: 0.3)),
        ),
        child: Text(
          label,
          style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w600, color: AppColors.primary),
        ),
      ),
    );
  }

  Widget _buildPaymentOption({
    required String value,
    required String title,
    required String subtitle,
    required IconData icon,
  }) {
    final isSelected = _paymentMethod == value;
    return InkWell(
      onTap: () => setState(() => _paymentMethod = value),
      borderRadius: BorderRadius.circular(14),
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: isSelected ? AppColors.primaryLight.withValues(alpha: 0.4) : Colors.white,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(
            color: isSelected ? AppColors.primary : AppColors.cardBorder,
            width: isSelected ? 1.5 : 1,
          ),
        ),
        child: Row(
          children: [
            Icon(icon, color: isSelected ? AppColors.primary : AppColors.navy, size: 24),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    title,
                    style: TextStyle(
                      fontSize: 13.5,
                      fontWeight: isSelected ? FontWeight.w700 : FontWeight.w600,
                      color: AppColors.navy,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(subtitle, style: const TextStyle(fontSize: 11.5, color: AppColors.textSecondary)),
                ],
              ),
            ),
            Container(
              width: 22,
              height: 22,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                border: Border.all(
                  color: isSelected ? AppColors.primary : AppColors.inputBorder,
                  width: 2,
                ),
              ),
              child: isSelected
                  ? Center(
                      child: Container(
                        width: 12,
                        height: 12,
                        decoration: const BoxDecoration(
                          color: AppColors.primary,
                          shape: BoxShape.circle,
                        ),
                      ),
                    )
                  : null,
            ),
          ],
        ),
      ),
    );
  }
}

/// Nhắc khách vãng lai: đặt được không cần tài khoản, đăng nhập để dùng thông tin đã lưu & theo dõi đơn
class _GuestNotice extends StatelessWidget {
  final VoidCallback onLogin;
  const _GuestNotice({required this.onLogin});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.fromLTRB(12, 10, 8, 10),
      decoration: BoxDecoration(
        color: const Color(0xFFFEF3C7),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(
        children: [
          const Icon(Icons.info_outline_rounded, color: Color(0xFFD97706), size: 18),
          const SizedBox(width: 8),
          const Expanded(
            child: Text(
              'Bạn đang đặt bánh không cần tài khoản. Đăng nhập để dùng thông tin đã lưu và theo dõi đơn hàng.',
              style: TextStyle(fontSize: 12, color: Color(0xFF92400E), height: 1.35),
            ),
          ),
          TextButton(
            onPressed: onLogin,
            style: TextButton.styleFrom(padding: const EdgeInsets.symmetric(horizontal: 8)),
            child: const Text(
              'Đăng nhập',
              style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.bold, color: AppColors.primary),
            ),
          ),
        ],
      ),
    );
  }
}

/// Một dòng thông tin có icon đứng trước (thay cho emoji để đồng bộ bộ icon của app)
class _InfoLine extends StatelessWidget {
  final IconData icon;
  final String text;
  final TextStyle style;

  const _InfoLine({required this.icon, required this.text, required this.style});

  @override
  Widget build(BuildContext context) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.only(top: 1),
          child: Icon(icon, size: 15, color: style.color ?? AppColors.navy),
        ),
        const SizedBox(width: 6),
        Expanded(child: Text(text, style: style)),
      ],
    );
  }
}
