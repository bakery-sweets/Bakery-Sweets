import '../models/product_model.dart';

/// Khuyến mãi theo sản phẩm (bảng product_promotions), đồng bộ với Web (web/frontend/src/utils/deal.js):
/// server đã trả sẵn giá sau giảm ở `price`, kèm `original_price`, `discount_percentage`, `promo_end_date`.
/// Khách chỉ thấy "Khuyến mãi" và mức giảm, không bao giờ thấy lý do khuyến mãi.

/// Giá gốc chỉ hiện khi thật sự lớn hơn giá bán
bool hasDeal(double price, double? originalPrice) => originalPrice != null && originalPrice > price;

String _pct(double pct) => pct == pct.roundToDouble() ? pct.toInt().toString() : pct.toString();

/// "-15%"
String dealLabel(double? pct) => (pct == null || pct <= 0) ? '' : '-${_pct(pct)}%';

String _pad2(int n) => n.toString().padLeft(2, '0');

/// "Khuyến mãi đến 23:59 26/11"
String dealEndText(DateTime? end) {
  if (end == null) return '';
  return 'Khuyến mãi đến ${_pad2(end.hour)}:${_pad2(end.minute)} ${_pad2(end.day)}/${_pad2(end.month)}';
}

/// "Size S (16cm)" -> "Size S" cho gọn
String _shortSizeName(String name) => name.replaceAll(RegExp(r'\s*\(.*?\)\s*'), ' ').trim();

/// "Size S (16cm)" -> "S"; tên không theo dạng "Size ..." giữ nguyên
String _tagSizeName(String name) => _shortSizeName(name).replaceFirst(RegExp(r'^Size\s+', caseSensitive: false), '');

List<ProductSizeModel> _inStock(ProductModel p) => p.sizes.where((s) => s.stockQuantity > 0).toList();

List<ProductSizeModel> _dealSizes(ProductModel p) => _inStock(p).where((s) => s.isDiscounted).toList();

List<String> _distinctPcts(List<ProductSizeModel> deals) =>
    deals.map((s) => _pct(s.discountPercentage ?? 0)).toSet().toList();

/// Dòng cho khách biết size nào đang khuyến mãi (chỉ tính size còn hàng), VD:
///   "Khuyến mãi -10% mọi size" | "Khuyến mãi -15%: Size M" | "Khuyến mãi: Size S -15%, Size M -10%"
String dealSizesText(ProductModel p) {
  final sizes = _inStock(p);
  final deals = _dealSizes(p);
  if (deals.isEmpty) return '';
  final pcts = _distinctPcts(deals);
  if (pcts.length == 1) {
    if (deals.length == sizes.length) {
      return sizes.length > 1 ? 'Khuyến mãi -${pcts[0]}% mọi size' : 'Khuyến mãi -${pcts[0]}%';
    }
    return 'Khuyến mãi -${pcts[0]}%: ${deals.map((s) => _shortSizeName(s.sizeName)).join(', ')}';
  }
  return 'Khuyến mãi: ${deals.map((s) => '${_shortSizeName(s.sizeName)} ${dealLabel(s.discountPercentage)}').join(', ')}';
}

/// Chữ trên nhãn khuyến mãi ở góc ảnh thẻ bánh, VD:
///   "-15% size M" | "-15% size S, M" | "-10% mọi size" | "S -15% · M -10%" | "-10%" (bánh chỉ có 1 size)
String dealTagText(ProductModel p) {
  final sizes = _inStock(p);
  final deals = _dealSizes(p);
  if (deals.isEmpty) return '';
  final pcts = _distinctPcts(deals);
  if (pcts.length == 1) {
    if (deals.length == sizes.length) return sizes.length > 1 ? '-${pcts[0]}% mọi size' : '-${pcts[0]}%';
    return '-${pcts[0]}% size ${deals.map((s) => _tagSizeName(s.sizeName)).join(', ')}';
  }
  return deals.map((s) => '${_tagSizeName(s.sizeName)} ${dealLabel(s.discountPercentage)}').join(' · ');
}

/// Size còn hàng đang được giảm nhiều nhất (null nếu không size nào được giảm)
ProductSizeModel? bestDealSize(ProductModel p) {
  ProductSizeModel? best;
  for (final s in _dealSizes(p)) {
    if (best == null || (s.discountPercentage ?? 0) > (best.discountPercentage ?? 0)) best = s;
  }
  return best;
}

class CardPrice {
  final double price;
  final double? original;

  /// Size đang khuyến mãi được hiện thay cho size mặc định (null nếu hiện giá size mặc định)
  final ProductSizeModel? dealSize;

  const CardPrice(this.price, this.original, this.dealSize);
}

/// Giá hiển thị trên thẻ bánh. Size mặc định không khuyến mãi nhưng size khác đang khuyến mãi
/// (VD: chỉ size M giảm) thì hiện giá size đang khuyến mãi để khớp với nhãn, giống Web.
CardPrice cardPrice(ProductModel p) {
  if (p.sizes.isEmpty) return const CardPrice(0, null, null);
  final first = p.sizes.first;
  final deal = bestDealSize(p);
  if (deal != null && !first.isDiscounted) {
    return CardPrice(deal.price, deal.originalPrice, deal);
  }
  return CardPrice(first.price, first.isDiscounted ? first.originalPrice : null, null);
}
