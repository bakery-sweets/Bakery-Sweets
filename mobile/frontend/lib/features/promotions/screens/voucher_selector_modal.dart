import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/utils/date_format_utils.dart';
import '../../../core/widgets/no_internet_widget.dart';
import '../../auth/providers/auth_provider.dart';
import '../models/promotion_model.dart';
import '../providers/promotions_provider.dart';

class VoucherSelectorModal extends ConsumerStatefulWidget {
  final double orderTotal;
  final PromotionModel? selectedPromotion;

  const VoucherSelectorModal({
    super.key,
    required this.orderTotal,
    this.selectedPromotion,
  });

  static Future<PromotionModel?> show(
    BuildContext context, {
    required double orderTotal,
    PromotionModel? selectedPromotion,
  }) {
    return showModalBottomSheet<PromotionModel>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => VoucherSelectorModal(
        orderTotal: orderTotal,
        selectedPromotion: selectedPromotion,
      ),
    );
  }

  @override
  ConsumerState<VoucherSelectorModal> createState() => _VoucherSelectorModalState();
}

class _VoucherSelectorModalState extends ConsumerState<VoucherSelectorModal> {
  late PromotionModel? _selected;
  final _codeController = TextEditingController();
  bool _applying = false;
  final Set<int> _removing = {};

  @override
  void initState() {
    super.initState();
    _selected = widget.selectedPromotion;
  }

  @override
  void dispose() {
    _codeController.dispose();
    super.dispose();
  }

  void _showMessage(String text, {bool error = true}) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        backgroundColor: error ? Colors.red.shade700 : null,
        content: Text(text),
      ),
    );
  }

  void _pick(PromotionModel promo) {
    setState(() => _selected = promo);
    Navigator.pop(context, promo);
  }

  /// Khách tự nhập mã: server kiểm tra cả mã chương trình lẫn mã dùng 1 lần (giống Web).
  /// Mã dùng 1 lần hợp lệ được lưu vào ví của tài khoản để lần sau chọn lại.
  Future<void> _applyManualCode() async {
    final code = _codeController.text.trim().toUpperCase();
    if (code.isEmpty || _applying) return;
    FocusScope.of(context).unfocus();
    setState(() => _applying = true);

    try {
      final res = await VoucherApi.apply(code, widget.orderTotal);
      if (!mounted) return;

      final singleUse = PromotionModel.singleUseFromApplyJson(res);
      if (singleUse != null) {
        if (ref.read(authProvider).isAuthenticated) {
          try {
            await VoucherApi.save(singleUse.promotionCode);
            ref.invalidate(savedVouchersProvider);
          } catch (_) {
            // Lưu ví thất bại không ảnh hưởng việc áp mã cho đơn này
          }
        }
        if (mounted) _pick(singleUse);
        return;
      }

      // Mã chương trình: lấy đủ thông tin mã (mức tối thiểu, mức giảm) từ danh sách chương trình
      final id = res['promotion_id'];
      PromotionModel? found = _findPromotion(ref.read(promotionsProvider).asData?.value, id);
      if (found == null) {
        ref.invalidate(promotionsProvider);
        found = _findPromotion(await ref.read(promotionsProvider.future), id);
      }
      if (!mounted) return;
      if (found == null) {
        _showMessage('Mã voucher không hợp lệ, đã hết hạn hoặc bạn đã dùng hết lượt');
        return;
      }
      _pick(found);
    } on ApiException catch (e) {
      if (mounted) _showMessage(e.message);
    } finally {
      if (mounted) setState(() => _applying = false);
    }
  }

  PromotionModel? _findPromotion(List<PromotionModel>? promos, Object? id) {
    if (promos == null || id == null) return null;
    for (final p in promos) {
      if (p.promotionId == id) return p;
    }
    return null;
  }

  Future<void> _removeSaved(PromotionModel voucher) async {
    final id = voucher.voucherId;
    if (id == null) return;
    setState(() => _removing.add(id));
    try {
      await VoucherApi.remove(id);
      ref.invalidate(savedVouchersProvider);
      if (mounted && _selected?.key == voucher.key) setState(() => _selected = null);
    } on ApiException catch (e) {
      if (mounted) _showMessage(e.message);
    } finally {
      if (mounted) setState(() => _removing.remove(id));
    }
  }

  @override
  Widget build(BuildContext context) {
    final promosAsync = ref.watch(promotionsProvider);
    final savedAsync = ref.watch(savedVouchersProvider);
    final saved = savedAsync.asData?.value ?? const <PromotionModel>[];
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;

    return Container(
      constraints: BoxConstraints(
        maxHeight: MediaQuery.of(context).size.height * 0.8,
      ),
      padding: EdgeInsets.only(bottom: bottomInset),
      decoration: const BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      child: SafeArea(
        top: false,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            // Handle bar
            const SizedBox(height: 12),
            Container(
              width: 40,
              height: 4,
              decoration: BoxDecoration(
                color: AppColors.inputBorder,
                borderRadius: BorderRadius.circular(2),
              ),
            ),
            const SizedBox(height: 12),

            // Header
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 20),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text(
                    'Chọn Voucher Ưu Đãi',
                    style: TextStyle(
                      fontFamily: 'Poppins',
                      fontSize: 17,
                      fontWeight: FontWeight.w700,
                      color: AppColors.navy,
                    ),
                  ),
                  if (_selected != null)
                    TextButton(
                      onPressed: () {
                        setState(() => _selected = null);
                        Navigator.pop(context, null);
                      },
                      child: const Text('Bỏ chọn', style: TextStyle(color: AppColors.danger, fontSize: 13)),
                    ),
                ],
              ),
            ),

            // Ô nhập mã thủ công: mã chương trình (VD: SWEET10) hoặc mã dùng 1 lần 8 ký tự
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 8, 20, 12),
              child: Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _codeController,
                      textCapitalization: TextCapitalization.characters,
                      textInputAction: TextInputAction.done,
                      onSubmitted: (_) => _applyManualCode(),
                      decoration: InputDecoration(
                        hintText: 'Nhập mã voucher hoặc mã giảm giá',
                        hintStyle: const TextStyle(fontSize: 13, color: AppColors.textMuted),
                        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                        isDense: true,
                        filled: true,
                        fillColor: AppColors.surfaceVariant,
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(10),
                          borderSide: BorderSide.none,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  ElevatedButton(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppColors.primary,
                      foregroundColor: Colors.white,
                      elevation: 0,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 11),
                    ),
                    onPressed: _applying ? null : _applyManualCode,
                    child: _applying
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                          )
                        : const Text('Áp dụng', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
                  ),
                ],
              ),
            ),
            const Divider(height: 1),

            // Danh sách: mã đã lưu (ví voucher) + mã chương trình khuyến mãi
            Flexible(
              child: ListView(
                shrinkWrap: true,
                padding: const EdgeInsets.all(16),
                children: [
                  if (saved.isNotEmpty) ...[
                    const _SectionTitle(icon: Icons.wallet_outlined, text: 'Mã đã lưu của bạn'),
                    for (final v in saved) ...[
                      _VoucherTile(
                        promo: v,
                        orderTotal: widget.orderTotal,
                        isSelected: _selected?.key == v.key,
                        onTap: () => _pick(v),
                        removing: _removing.contains(v.voucherId),
                        onRemove: () => _removeSaved(v),
                      ),
                      const SizedBox(height: 12),
                    ],
                    const SizedBox(height: 4),
                    const _SectionTitle(icon: Icons.campaign_outlined, text: 'Chương trình khuyến mãi'),
                  ],
                  ...promosAsync.when(
                    loading: () => const [
                      Padding(
                        padding: EdgeInsets.symmetric(vertical: 32),
                        child: Center(child: CircularProgressIndicator(color: AppColors.primary)),
                      ),
                    ],
                    error: (e, s) => [
                      NoInternetWidget(
                        isCompact: true,
                        message: 'Không thể tải voucher. Vui lòng kết nối WiFi.',
                        onRetry: () => ref.invalidate(promotionsProvider),
                      ),
                    ],
                    data: (promos) {
                      if (promos.isEmpty) {
                        return const [
                          Padding(
                            padding: EdgeInsets.symmetric(vertical: 32),
                            child: Center(child: Text('Chưa có mã khuyến mãi nào')),
                          ),
                        ];
                      }
                      return [
                        for (var i = 0; i < promos.length; i++) ...[
                          if (i > 0) const SizedBox(height: 12),
                          _VoucherTile(
                            promo: promos[i],
                            orderTotal: widget.orderTotal,
                            isSelected: _selected?.key == promos[i].key,
                            onTap: () => _pick(promos[i]),
                          ),
                        ],
                      ];
                    },
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _SectionTitle extends StatelessWidget {
  final IconData icon;
  final String text;
  const _SectionTitle({required this.icon, required this.text});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Row(
        children: [
          Icon(icon, size: 16, color: AppColors.textSecondary),
          const SizedBox(width: 6),
          Text(
            text,
            style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: AppColors.textSecondary),
          ),
        ],
      ),
    );
  }
}

class _VoucherTile extends StatelessWidget {
  final PromotionModel promo;
  final double orderTotal;
  final bool isSelected;
  final VoidCallback onTap;
  final VoidCallback? onRemove;
  final bool removing;

  const _VoucherTile({
    required this.promo,
    required this.orderTotal,
    required this.isSelected,
    required this.onTap,
    this.onRemove,
    this.removing = false,
  });

  @override
  Widget build(BuildContext context) {
    final isUsed = promo.isUsed || !promo.canUse;
    final isEligible = !isUsed && promo.isEligible(orderTotal);
    final discountValue = promo.calculateDiscount(orderTotal);
    final defaultDescription = promo.isSingleUse && promo.discountType == 'fixed'
        ? 'Giảm ${AppTheme.formatCurrency(promo.discountValue)}'
        : 'Giảm ${promo.discountPercentage.toStringAsFixed(promo.discountPercentage % 1 == 0 ? 0 : 1)}%';

    return InkWell(
      onTap: isEligible ? onTap : null,
      borderRadius: BorderRadius.circular(14),
      child: Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: isUsed
              ? Colors.grey.shade100
              : (isEligible
                  ? (isSelected ? AppColors.primaryLight.withValues(alpha: 0.35) : Colors.white)
                  : AppColors.surfaceVariant.withValues(alpha: 0.5)),
          borderRadius: BorderRadius.circular(14),
          border: Border.all(
            color: isSelected ? AppColors.primary : (isEligible ? AppColors.cardBorder : Colors.grey.shade200),
            width: isSelected ? 1.5 : 1,
          ),
          boxShadow: isEligible
              ? [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: 0.03),
                    blurRadius: 6,
                    offset: const Offset(0, 2),
                  )
                ]
              : null,
        ),
        child: Row(
          children: [
            // Ticket badge icon
            Container(
              width: 44,
              height: 44,
              decoration: BoxDecoration(
                color: isEligible ? AppColors.primaryLight : AppColors.surfaceVariant,
                shape: BoxShape.circle,
              ),
              child: Center(
                child: Icon(
                  promo.isSingleUse ? Icons.local_activity_outlined : Icons.confirmation_num_outlined,
                  color: isEligible ? AppColors.primary : AppColors.textMuted,
                  size: 22,
                ),
              ),
            ),
            const SizedBox(width: 12),

            // Thông tin voucher
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Wrap(
                    spacing: 6,
                    runSpacing: 4,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                        decoration: BoxDecoration(
                          color: isEligible ? AppColors.primary : AppColors.textMuted,
                          borderRadius: BorderRadius.circular(4),
                        ),
                        child: Text(
                          promo.promotionCode,
                          style: const TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.white),
                        ),
                      ),
                      if (promo.isSingleUse)
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                          decoration: BoxDecoration(
                            color: AppColors.iceBlue.withValues(alpha: 0.5),
                            borderRadius: BorderRadius.circular(4),
                          ),
                          child: const Text(
                            'DÙNG 1 LẦN',
                            style: TextStyle(fontSize: 9.5, fontWeight: FontWeight.w700, color: AppColors.navy),
                          ),
                        ),
                    ],
                  ),
                  const SizedBox(height: 4),
                  Text(
                    promo.promotionName,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontSize: 13.5,
                      fontWeight: FontWeight.bold,
                      color: isEligible ? AppColors.navy : AppColors.textMuted,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    promo.description ?? defaultDescription,
                    style: TextStyle(
                      fontSize: 12,
                      color: isEligible ? AppColors.textSecondary : AppColors.textMuted,
                    ),
                  ),
                  if (promo.isSingleUse && promo.endDate != null) ...[
                    const SizedBox(height: 2),
                    Text(
                      'HSD: ${AppDateFormat.dateTime(promo.endDate!, pattern: 'HH:mm dd/MM/yyyy')}',
                      style: const TextStyle(fontSize: 11, color: AppColors.textMuted),
                    ),
                  ],
                  const SizedBox(height: 4),
                  if (isEligible)
                    Text(
                      'Tiết kiệm: ${AppTheme.formatCurrency(discountValue)}',
                      style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: AppColors.primary),
                    )
                  else if (!isUsed && orderTotal < promo.minOrderValue)
                    Text(
                      'Mua thêm ${AppTheme.formatCurrency(promo.minOrderValue - orderTotal)} để dùng',
                      style: const TextStyle(fontSize: 11.5, fontStyle: FontStyle.italic, color: AppColors.danger),
                    )
                  else
                    const Text(
                      'Mã không còn dùng được',
                      style: TextStyle(fontSize: 11.5, fontStyle: FontStyle.italic, color: AppColors.textMuted),
                    ),
                ],
              ),
            ),

            // Nút xóa khỏi ví (chỉ mã đã lưu) và chỉ báo đang chọn
            if (onRemove != null)
              removing
                  ? const Padding(
                      padding: EdgeInsets.all(8),
                      child: SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(strokeWidth: 2, color: AppColors.textMuted),
                      ),
                    )
                  : IconButton(
                      tooltip: 'Xóa khỏi mã đã lưu',
                      icon: const Icon(Icons.delete_outline, size: 20, color: AppColors.textMuted),
                      onPressed: onRemove,
                    ),
            if (isEligible)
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
                          decoration: const BoxDecoration(color: AppColors.primary, shape: BoxShape.circle),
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
