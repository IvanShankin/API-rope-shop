import { BaseController } from './BaseController.js';
import { cartApi } from '../api/cartApi.js';
import { customerAuthApi } from '../api/customerAuthApi.js';
import { CartModel } from '../models/CartModel.js';
import { renderCartPage } from '../views/cart/CartView.js';
import { apiLocale } from '../i18n/locale.js';
import { t, withLang } from '../utils/shopFormatters.js';
import { createLogger } from '../utils/logger.js';

const log = createLogger('CartController');

export class CartController extends BaseController {
  constructor() {
    super();
    this.root = null;
    this.model = new CartModel();
    this.shippingRequestId = 0;
    this.onClickBound = (event) => this.handleClick(event);
    this.onChangeBound = (event) => this.handleChange(event);
    this.onSubmitBound = (event) => this.handleSubmit(event);
    this.onKeyDownBound = (event) => this.handleKeyDown(event);
  }

  cartQueryOpts() {
    return {
      country_code: this.model.countryCode,
      locale: apiLocale(),
    };
  }

  async init() {
    await super.init();
    this.root = document.querySelector('[data-cart-app]');
    if (!this.root) return;

    this.root.addEventListener('click', this.onClickBound);
    this.root.addEventListener('change', this.onChangeBound);
    this.root.addEventListener('submit', this.onSubmitBound);
    document.addEventListener('keydown', this.onKeyDownBound);

    this.model.cartLoading = true;
    this.render();
    if (customerAuthApi.isBackendSession()) {
      const user = await customerAuthApi.syncSession();
      this.model.setUser(user);
    } else {
      this.model.setUser(customerAuthApi.getSession());
    }

    const loaded = await this.loadBackendCart();
    if (!loaded) {
      this.model.setItems(cartApi.getItems());
      this.render();
      await this.recalculateShipping();
    }
  }

  destroy() {
    if (this.root) {
      this.root.removeEventListener('click', this.onClickBound);
      this.root.removeEventListener('change', this.onChangeBound);
      this.root.removeEventListener('submit', this.onSubmitBound);
    }
    document.removeEventListener('keydown', this.onKeyDownBound);
    super.destroy();
  }

  async loadBackendCart() {
    this.model.cartLoading = true;
    this.model.cartError = null;
    this.render();
    try {
      const cartDto = await cartApi.fetchCart(this.cartQueryOpts());
      this.model.applyBackendCart(cartDto);
      return true;
    } catch (err) {
      if (err?.network) {
        log.warn('Backend cart unreachable, falling back to localStorage', err);
        this.model.cartLoading = false;
        this.model.shippingLoading = false;
        return false;
      }
      log.error('Failed to load backend cart', err);
      this.model.isBackendCart = true;
      this.model.items = [];
      this.model.cartError = t(err.message || 'Не удалось загрузить корзину.');
      return true;
    } finally {
      this.model.cartLoading = false;
      this.model.shippingLoading = false;
      this.render();
    }
  }

  async runBackendMutation(task) {
    this.model.shippingLoading = true;
    this.model.cartError = null;
    this.render();
    try {
      const cartDto = await task();
      this.model.applyBackendCart(cartDto);
    } catch (err) {
      log.error('Cart backend mutation failed', err);
      this.model.cartError = t(err.message || 'Не удалось обновить корзину.');
    } finally {
      this.model.shippingLoading = false;
      this.render();
    }
  }

  async recalculateShipping() {
    const requestId = ++this.shippingRequestId;
    if (this.model.items.length === 0) {
      this.model.shipping = null;
      this.model.shippingLoading = false;
      this.render();
      return;
    }

    this.model.shippingLoading = true;
    this.render();

    const result = await cartApi.calculateShipping({
      country_code: this.model.countryCode,
      weight_g: this.model.getItemsWeightG(),
      subtotal_eur: this.model.getGoodsTotalEur(),
    });

    if (requestId !== this.shippingRequestId) return;
    this.model.shipping = result;
    this.model.shippingLoading = false;
    this.render();
  }

  render() {
    if (!this.root) return;
    this.root.innerHTML = renderCartPage(this.model);
  }

  handleClick(event) {
    const decBtn = event.target.closest('[data-cart-dec]');
    if (decBtn) {
      const id = decBtn.dataset.cartDec;
      const item = this.model.items.find((entry) => String(entry.id) === String(id));
      if (item && item.quantity > 1) {
        if (this.model.isBackendCart) {
          this.runBackendMutation(() => cartApi.updateQuantityBackend(item.id, item.quantity - 1, this.cartQueryOpts()));
        } else {
          this.model.setItems(cartApi.updateQuantity(id, item.quantity - 1));
          this.recalculateShipping();
        }
      }
      return;
    }

    const incBtn = event.target.closest('[data-cart-inc]');
    if (incBtn) {
      const id = incBtn.dataset.cartInc;
      const item = this.model.items.find((entry) => String(entry.id) === String(id));
      if (item && item.quantity < 99) {
        if (this.model.isBackendCart) {
          this.runBackendMutation(() => cartApi.updateQuantityBackend(item.id, item.quantity + 1, this.cartQueryOpts()));
        } else {
          this.model.setItems(cartApi.updateQuantity(id, item.quantity + 1));
          this.recalculateShipping();
        }
      }
      return;
    }

    const removeBtn = event.target.closest('[data-cart-remove]');
    if (removeBtn) {
      const id = removeBtn.dataset.cartRemove;
      if (this.model.isBackendCart) {
        this.runBackendMutation(() => cartApi.removeItemBackend(id, this.cartQueryOpts()));
      } else {
        this.model.setItems(cartApi.removeItem(id));
        this.recalculateShipping();
      }
      return;
    }

    if (event.target.closest('[data-cart-clear]')) {
      if (this.model.isBackendCart) {
        this.runBackendMutation(() => cartApi.clearBackend(this.cartQueryOpts()));
      } else {
        this.model.setItems(cartApi.clear());
        this.recalculateShipping();
      }
      return;
    }

    if (event.target.closest('[data-cart-seed]')) {
      this.model.setItems(cartApi.seedDemo());
      this.recalculateShipping();
      return;
    }

    if (event.target.closest('[data-cart-checkout]')) {
      this.model.checkoutError = null;
      this.model.checkoutModalOpen = true;
      this.render();
      return;
    }

    if (event.target.closest('[data-cart-modal-close]')) {
      if (this.model.checkoutSubmitting) return;
      this.model.checkoutModalOpen = false;
      this.model.checkoutError = null;
      this.render();
      return;
    }

    if (event.target.matches('[data-cart-modal-backdrop]')) {
      if (this.model.checkoutSubmitting) return;
      this.model.checkoutModalOpen = false;
      this.model.checkoutError = null;
      this.render();
    }
  }

  handleChange(event) {
    if (event.target.matches('[data-cart-country]')) {
      this.model.countryCode = String(event.target.value || 'DE').toUpperCase();
      if (this.model.isBackendCart) {
        this.runBackendMutation(() => cartApi.fetchCart(this.cartQueryOpts()));
      } else {
        this.recalculateShipping();
      }
      return;
    }

    if (event.target.matches('[data-cart-urgent]')) {
      const checked = Boolean(event.target.checked);
      this.model.isUrgent = checked;
      if (this.model.isBackendCart) {
        this.runBackendMutation(() => cartApi.setUrgentBackend(checked, this.cartQueryOpts()));
      } else {
        this.recalculateShipping();
      }
    }
  }

  async handleSubmit(event) {
    if (!event.target.matches('[data-cart-checkout-form]')) return;
    event.preventDefault();
    if (this.model.checkoutSubmitting || !this.model.isBackendCart) return;

    const formData = Object.fromEntries(new FormData(event.target).entries());
    const payload = {
      shipping_country_code: String(formData.shipping_country_code || this.model.countryCode).trim().toUpperCase(),
      shipping_postal_code: String(formData.shipping_postal_code || '').trim(),
      shipping_city: String(formData.shipping_city || '').trim(),
      shipping_street: String(formData.shipping_street || '').trim(),
      customer_name: String(formData.customer_name || '').trim() || undefined,
      customer_email: String(formData.customer_email || '').trim() || undefined,
      customer_phone: String(formData.customer_phone || '').trim() || undefined,
      comment: String(formData.comment || '').trim() || undefined,
    };
    if (formData.company_name !== undefined) payload.company_name = String(formData.company_name).trim() || undefined;
    if (formData.vat_id !== undefined) payload.vat_id = String(formData.vat_id).trim() || undefined;

    this.model.checkoutSubmitting = true;
    this.model.checkoutError = null;
    this.render();
    try {
      const created = await customerAuthApi.createOrder(payload, { locale: apiLocale() });
      cartApi.resetLocalCount();
      this.model.checkoutModalOpen = false;
      this.model.items = [];
      const orderRef = created?.id ?? created?.order_number;
      window.location.href = withLang(`/account/?order=${encodeURIComponent(orderRef)}#orders`);
    } catch (err) {
      log.error('Order creation failed', err);
      this.model.checkoutError = t(err.message || 'Не удалось оформить заказ. Проверьте данные и попробуйте ещё раз.');
    } finally {
      this.model.checkoutSubmitting = false;
      this.render();
    }
  }

  handleKeyDown(event) {
    if (event.key === 'Escape' && this.model.checkoutModalOpen && !this.model.checkoutSubmitting) {
      this.model.checkoutModalOpen = false;
      this.model.checkoutError = null;
      this.render();
    }
  }
}
