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
    return round2(
      this.items.reduce(
        (sum, item) => sum + (Number(item.unit_price_eur) || 0) * Math.max(0, Number(item.quantity) || 0),
        0
      )
    );
  }

  getUrgentEur() {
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
    return round2(this.getGoodsTotalEur() + this.getShippingEur());
  }

  getVatAmountEur() {
    const total = this.getTotalEur();
    if (total <= 0) return 0;
    return round2(total - total / 1.19);
  }

  hasCustomerRope() {
    return this.items.some((item) => Boolean(item.is_customer_rope));
  }
}
