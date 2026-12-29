import { BaseController } from './BaseController.js';
import { cartApi } from '../api/cartApi.js';
import { customerAuthApi } from '../api/customerAuthApi.js';
import { CartModel } from '../models/CartModel.js';
import { renderCartPage } from '../views/cart/CartView.js';

export class CartController extends BaseController {
  constructor() {
    super();
    this.root = null;
    this.model = new CartModel();
    this.shippingRequestId = 0;
    this.onClickBound = (event) => this.handleClick(event);
    this.onChangeBound = (event) => this.handleChange(event);
    this.onKeyDownBound = (event) => this.handleKeyDown(event);
  }

  async init() {
    await super.init();
    this.root = document.querySelector('[data-cart-app]');
    if (!this.root) return;

    this.model.setUser(customerAuthApi.getSession());
    this.model.setItems(cartApi.getItems());

    this.root.addEventListener('click', this.onClickBound);
    this.root.addEventListener('change', this.onChangeBound);
    document.addEventListener('keydown', this.onKeyDownBound);

    this.render();
    await this.recalculateShipping();
  }

  destroy() {
    if (this.root) {
      this.root.removeEventListener('click', this.onClickBound);
      this.root.removeEventListener('change', this.onChangeBound);
    }
    document.removeEventListener('keydown', this.onKeyDownBound);
    super.destroy();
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
      const item = this.model.items.find((entry) => entry.id === id);
      if (item && item.quantity > 1) {
        this.model.setItems(cartApi.updateQuantity(id, item.quantity - 1));
        this.recalculateShipping();
      }
      return;
    }

    const incBtn = event.target.closest('[data-cart-inc]');
    if (incBtn) {
      const id = incBtn.dataset.cartInc;
      const item = this.model.items.find((entry) => entry.id === id);
      if (item && item.quantity < 99) {
        this.model.setItems(cartApi.updateQuantity(id, item.quantity + 1));
        this.recalculateShipping();
      }
      return;
    }

    const removeBtn = event.target.closest('[data-cart-remove]');
    if (removeBtn) {
      this.model.setItems(cartApi.removeItem(removeBtn.dataset.cartRemove));
      this.recalculateShipping();
      return;
    }

    if (event.target.closest('[data-cart-clear]')) {
      this.model.setItems(cartApi.clear());
      this.recalculateShipping();
      return;
    }

    if (event.target.closest('[data-cart-seed]')) {
      this.model.setItems(cartApi.seedDemo());
      this.recalculateShipping();
      return;
    }

    if (event.target.closest('[data-cart-checkout]')) {
      this.model.checkoutModalOpen = true;
      this.render();
      return;
    }

    if (event.target.closest('[data-cart-modal-close]')) {
      this.model.checkoutModalOpen = false;
      this.render();
      return;
    }

    if (event.target.matches('[data-cart-modal-backdrop]')) {
      this.model.checkoutModalOpen = false;
      this.render();
    }
  }

  handleChange(event) {
    if (event.target.matches('[data-cart-country]')) {
      this.model.countryCode = String(event.target.value || 'DE').toUpperCase();
      this.recalculateShipping();
      return;
    }

    if (event.target.matches('[data-cart-urgent]')) {
      this.model.isUrgent = Boolean(event.target.checked);
      this.recalculateShipping();
    }
  }

  handleKeyDown(event) {
    if (event.key === 'Escape' && this.model.checkoutModalOpen) {
      this.model.checkoutModalOpen = false;
      this.render();
    }
  }
}
