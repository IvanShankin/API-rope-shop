/**
 * DOM-free модель состояния личного кабинета покупателя (B2C / B2B).
 * Не обращается к document или window — можно тестировать напрямую в Node.
 */
export class CustomerAccountModel {
  constructor() {
    this.user = null;
    this.orders = [];
    this.ordersError = null;
    this.ordersLoading = false;
    this.orderDetailLoading = false;
    this.orderDetailError = null;
    this.tab = 'orders';
    this.orderFilter = 'all';
    this.selectedOrderNumber = null;
    this.showB2BInProfile = false;
    this.paymentOrder = null;
    this.paymentBusy = false;
    this.paymentError = null;
    this.profileAlert = null;
    this.securityAlert = null;
  }

  setUser(user) {
    this.user = user || null;
    this.showB2BInProfile = this.user?.account_type === 'b2b';
    return this.user;
  }

  setOrders(orders) {
    this.orders = Array.isArray(orders) ? orders : [];
    return this.orders;
  }

  replaceOrder(updated) {
    if (!updated?.order_number) return this.orders;
    this.orders = this.orders.map((o) =>
      o.order_number === updated.order_number ? updated : o,
    );
    return this.orders;
  }

  setTab(tab) {
    if (['orders', 'profile', 'security'].includes(tab)) {
      this.tab = tab;
    }
    if (this.tab !== 'orders') this.selectedOrderNumber = null;
    this.profileAlert = null;
    this.securityAlert = null;
    return this.tab;
  }

  isB2B() {
    return this.user?.account_type === 'b2b';
  }

  getDisplayName() {
    if (!this.user) return '';
    return this.isB2B() && this.user.company?.company_name
      ? this.user.company.company_name
      : (this.user.full_name || this.user.email || '');
  }

  getInitials() {
    const source = this.getDisplayName() || 'RP';
    const parts = source.trim().split(/\s+/);
    if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
    return source.slice(0, 2).toUpperCase();
  }

  getStats() {
    return {
      total: this.orders.length,
      unpaid: this.orders.filter((o) => o.payment_status !== 'paid' && o.status !== 'cancelled').length,
      shipped: this.orders.filter((o) =>
        o.status === 'shipped' || o.status === 'completed',
      ).length,
    };
  }

  getFilteredOrders() {
    if (this.orderFilter === 'unpaid') {
      return this.orders.filter((o) => o.payment_status !== 'paid' && o.status !== 'cancelled');
    }
    if (this.orderFilter === 'in_progress') {
      return this.orders.filter((o) =>
        ['in_progress', 'confirmed'].includes(o.status),
      );
    }
    if (this.orderFilter === 'shipped') {
      return this.orders.filter((o) =>
        ['shipped', 'completed'].includes(o.status),
      );
    }
    return this.orders;
  }

  getSelectedOrder() {
    if (!this.selectedOrderNumber) return null;
    return this.orders.find((o) => o.order_number === this.selectedOrderNumber) || null;
  }

  findOrder(orderNumber) {
    return this.orders.find((o) => o.order_number === orderNumber) || null;
  }

  findOrderById(id) {
    return this.orders.find((o) => String(o.id) === String(id)) || null;
  }

  buildProfilePayload(formData) {
    const hasCompanyData = Boolean(
      formData.company_name
      || formData.vat_id
      || formData.company_phone
      || formData.company_website,
    );
    return {
      full_name: formData.full_name,
      phone: formData.phone,
      account_type: this.showB2BInProfile && hasCompanyData
        ? 'b2b'
        : this.user?.account_type,
      address: {
        country_code: formData.country_code,
        postal_code: formData.postal_code,
        city: formData.city,
        street: formData.street,
      },
      company: this.showB2BInProfile
        ? {
            company_name: formData.company_name,
            vat_id: formData.vat_id,
            company_phone: formData.company_phone,
            company_website: formData.company_website,
          }
        : this.user?.company,
    };
  }

  validatePasswordChange(newPassword, confirmPassword) {
    if (String(newPassword || '').length < 8) {
      return { valid: false, error: 'Новый пароль должен содержать не менее 8 символов.' };
    }
    if (newPassword !== confirmPassword) {
      return { valid: false, error: 'Пароли не совпадают.' };
    }
    return { valid: true, error: null };
  }
}
