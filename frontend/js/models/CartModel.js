const round2 = (value) => Math.round((Number(value) || 0) * 100) / 100;

export class CartModel {
  constructor() {
    this.items = [];
    this.countryCode = 'DE';
    this.isUrgent = false;
    this.shipping = null;
    this.shippingLoading = false;
    this.user = null;
    this.checkoutModalOpen = false;
    this.checkoutSubmitting = false;
    this.checkoutError = null;
    this.cartLoading = false;
    this.cartError = null;
    this.isBackendCart = false;
    this.backendTotals = null;
    this.hasUnavailableItems = false;
    this.totalSplices = 0;
    this.urgentMaxSplices = null;
    this.vatNote = null;
    this.notice = null;
  }

  setUser(user) {
    this.user = user || null;
    const preferred = user?.address?.country_code;
    if (preferred && typeof preferred === 'string' && preferred.length === 2) {
      this.countryCode = preferred.toUpperCase();
    }
  }

  setItems(items) {
    this.items = Array.isArray(items) ? items : [];
    this.backendTotals = null;
    this.isBackendCart = false;
  }

  applyBackendCart(cartDto) {
    this.isBackendCart = true;
    this.items = Array.isArray(cartDto?.items) ? cartDto.items : [];
    this.isUrgent = Boolean(cartDto?.is_urgent);
    this.shipping = cartDto?.shipping_preview || null;
    this.hasUnavailableItems = Boolean(cartDto?.has_unavailable_items);
    this.totalSplices = Math.max(0, Number(cartDto?.total_splices) || 0);
    this.urgentMaxSplices = cartDto?.urgent_max_splices ?? null;
    this.vatNote = cartDto?.vat_note || null;
    this.backendTotals = {
      subtotal_eur: round2(cartDto?.subtotal_eur ?? 0),
      urgent_surcharge_eur: round2(cartDto?.urgent_surcharge_eur ?? 0),
      total_eur: round2(cartDto?.total_eur ?? 0),
      vat_rate: round2(cartDto?.vat_rate ?? 19),
      vat_amount_eur: round2(cartDto?.vat_amount_eur ?? 0),
      total_weight_g: Math.max(0, Number(cartDto?.total_weight_g) || 0),
      has_customer_rope: Boolean(cartDto?.has_customer_rope),
    };
  }

  getTotalCount() {
    return this.items.reduce((sum, item) => sum + Math.max(0, Number(item.quantity) || 0), 0);
  }

  getItemsWeightG() {
    return this.items.reduce(
      (sum, item) => sum + Math.max(0, Number(item.weight_g) || 0) * Math.max(0, Number(item.quantity) || 0),
      0
    );
  }

  getSubtotalEur() {
    if (this.isBackendCart && this.backendTotals) return this.backendTotals.subtotal_eur;
    return round2(
      this.items.reduce(
        (sum, item) => sum + (Number(item.unit_price_eur) || 0) * Math.max(0, Number(item.quantity) || 0),
        0
      )
    );
  }

  getUrgentEur() {
    if (this.isBackendCart && this.backendTotals) return this.backendTotals.urgent_surcharge_eur;
    if (!this.isUrgent) return 0;
    const eligible = this.items.reduce((sum, item) => {
      if (item.kind !== 'rope' && item.kind !== 'service') return sum;
      return sum + (Number(item.unit_price_eur) || 0) * Math.max(0, Number(item.quantity) || 0);
    }, 0);
    return round2(eligible * 0.15);
  }

  getGoodsTotalEur() {
    return round2(this.getSubtotalEur() + this.getUrgentEur());
  }

  getShippingEur() {
    if (this.items.length === 0 || !this.shipping) return 0;
    if (this.shipping.free_shipping_applied) return 0;
    return round2(this.shipping.shipping_eur);
  }

  getTotalEur() {
    if (this.isBackendCart && this.backendTotals) return this.backendTotals.total_eur;
    return round2(this.getGoodsTotalEur() + this.getShippingEur());
  }

  getVatRate() {
    if (this.isBackendCart && this.backendTotals) return this.backendTotals.vat_rate;
    return 19;
  }

  getVatAmountEur() {
    if (this.isBackendCart && this.backendTotals) return this.backendTotals.vat_amount_eur;
    const total = this.getTotalEur();
    if (total <= 0) return 0;
    return round2(total - total / 1.19);
  }

  hasCustomerRope() {
    if (this.isBackendCart && this.backendTotals) return this.backendTotals.has_customer_rope;
    return this.items.some((item) => Boolean(item.is_customer_rope));
  }
}
