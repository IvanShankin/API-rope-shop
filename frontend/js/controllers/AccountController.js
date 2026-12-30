import { BaseController } from './BaseController.js';
import { customerAuthApi } from '../api/customerAuthApi.js';
import { CustomerAccountModel } from '../models/CustomerAccountModel.js';
import { renderAccountOrders } from '../views/account/AccountOrdersView.js';
import { renderAccountProfile, renderAccountSecurity } from '../views/account/AccountProfileView.js';
import { renderPaymentModal } from '../views/account/PaymentModalView.js';
import { t, withLang } from '../utils/shopFormatters.js';
import { bindPhoneMasks } from '../utils/phoneMask.js';
import { createLogger } from '../utils/logger.js';

const log = createLogger('AccountController');

const mHasOrders = (model) => Array.isArray(model?.orders) && model.orders.length > 0;

export class AccountController extends BaseController {
  constructor() {
    super();
    this.root = null;
    this.model = new CustomerAccountModel();
  }

  async init() {
    await super.init();
    this.root = document.querySelector('[data-account-app]');
    if (!this.root) return;

    const session = customerAuthApi.getSession();
    if (!session) {
      window.location.replace(withLang('/auth/?next=/account/'));
      return;
    }

    this.model.setUser(session);

    const hashTab = window.location.hash.replace('#', '');
    if (['orders', 'profile', 'security'].includes(hashTab)) {
      this.model.setTab(hashTab);
    }

    this.model.ordersLoading = true;
    this.render();
    if (customerAuthApi.isBackendSession()) {
      const freshUser = await customerAuthApi.syncSession();
      if (!freshUser) {
        window.location.replace(withLang('/auth/?next=/account/'));
        return;
      }
      this.model.setUser(freshUser);
    }
    await this.loadOrders();
    const orderParam = new URLSearchParams(window.location.search).get('order');
    if (orderParam) {
      const target = mHasOrders(this.model)
        ? (this.model.findOrderById(orderParam) || this.model.findOrder(orderParam))
        : null;
      if (target) {
        this.model.setTab('orders');
        this.model.selectedOrderNumber = target.order_number;
        await this.ensureOrderDetails(target);
      } else if (customerAuthApi.isBackendSession()) {
        await this.fetchOrderById(orderParam);
      }
    }
    this.render();
  }

  async ensureOrderDetails(order) {
    if (!order || !customerAuthApi.isBackendSession() || order.detailsLoaded || !order.id) return;
    this.model.orderDetailLoading = true;
    this.model.orderDetailError = null;
    this.render();
    try {
      const detailed = await customerAuthApi.getOrder(order.id);
      if (detailed) {
        this.model.replaceOrder(detailed);
        this.model.selectedOrderNumber = detailed.order_number;
      }
    } catch (err) {
      log.error('Failed to load order detail', err);
      this.model.orderDetailError = t(err.message || 'Не удалось загрузить детали заказа. Попробуйте ещё раз.');
    } finally {
      this.model.orderDetailLoading = false;
    }
  }

  async fetchOrderById(orderId) {
    this.model.setTab('orders');
    this.model.orderDetailLoading = true;
    this.model.orderDetailError = null;
    this.render();
    try {
      const detailed = await customerAuthApi.getOrder(orderId);
      if (detailed) {
        this.model.setOrders([detailed, ...this.model.orders.filter((o) => o.order_number !== detailed.order_number)]);
        this.model.selectedOrderNumber = detailed.order_number;
      }
    } catch (err) {
      log.warn('Requested order query param not found', err);
    } finally {
      this.model.orderDetailLoading = false;
    }
  }

  async loadOrders() {
    this.model.ordersLoading = true;
    this.model.ordersError = null;
    try {
      this.model.setOrders(await customerAuthApi.getOrders());
    } catch (err) {
      log.error('Failed to load orders', err);
      this.model.setOrders([]);
      this.model.ordersError = t('Не удалось загрузить список заказов. Попробуйте ещё раз.');
    } finally {
      this.model.ordersLoading = false;
    }
  }

  setTab(tab) {
    this.model.setTab(tab);
    window.history.replaceState({}, '', `${window.location.pathname}${window.location.search}#${this.model.tab}`);
    this.render();
  }

  render() {
    if (!this.root) return;
    const m = this.model;
    const stats = m.getStats();

    let panelHtml = '';
    if (m.tab === 'profile') panelHtml = renderAccountProfile(m);
    else if (m.tab === 'security') panelHtml = renderAccountSecurity(m);
    else panelHtml = renderAccountOrders(m);

    this.root.innerHTML = `
      <div class="shop-page">
        <div class="shop-page__inner" data-no-translate>
          <div class="account-layout">
            <aside class="account-nav" aria-label="${t('Разделы личного кабинета')}">
              <button type="button" class="account-nav__btn ${m.tab === 'orders' ? 'account-nav__btn--active' : ''}" data-account-tab="orders">
                <span class="account-nav__left">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/></svg>
                  <span>${t('Мои заказы')}</span>
                </span>
                <span class="account-nav__count">${stats.total}</span>
              </button>
              <button type="button" class="account-nav__btn ${m.tab === 'profile' ? 'account-nav__btn--active' : ''}" data-account-tab="profile">
                <span class="account-nav__left">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
                  <span>${t('Профиль и реквизиты')}</span>
                </span>
              </button>
              <button type="button" class="account-nav__btn ${m.tab === 'security' ? 'account-nav__btn--active' : ''}" data-account-tab="security">
                <span class="account-nav__left">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
                  <span>${t('Безопасность')}</span>
                </span>
              </button>
              <div class="account-nav__divider"></div>
              <a class="account-nav__btn account-nav__extra" href="${withLang('/catalog/')}">
                <span class="account-nav__left">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M4 6h16M4 12h16M4 18h10"/></svg>
                  <span>${t('Каталог товаров')}</span>
                </span>
              </a>
              ${stats.unpaid > 0 ? `
                <button type="button" class="account-nav__btn account-nav__extra" data-quick-unpaid>
                  <span class="account-nav__left">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20"/></svg>
                    <span>${t('Ожидают оплаты')}</span>
                  </span>
                  <span class="account-nav__count">${stats.unpaid}</span>
                </button>
              ` : ''}
              <button type="button" class="account-nav__btn account-nav__btn--logout" data-logout>
                <span class="account-nav__left">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
                  <span>${t('Выйти')}</span>
                </span>
              </button>
            </aside>

            <section class="account-panel">
              ${panelHtml}
            </section>
          </div>
        </div>
      </div>
      ${renderPaymentModal(m.paymentOrder, m.paymentBusy, m.paymentError)}
    `;

    this.bindEvents();
  }

  bindEvents() {
    const m = this.model;
    bindPhoneMasks(this.root);

    this.root.querySelectorAll('[data-account-tab]').forEach((btn) => {
      btn.addEventListener('click', () => this.setTab(btn.dataset.accountTab));
    });

    this.root.querySelector('[data-logout]')?.addEventListener('click', async () => {
      await customerAuthApi.logout();
      window.location.href = withLang('/auth/');
    });

    this.root.querySelector('[data-quick-unpaid]')?.addEventListener('click', () => {
      m.setTab('orders');
      m.orderFilter = 'unpaid';
      m.selectedOrderNumber = null;
      this.render();
    });

    this.root.querySelectorAll('[data-order-filter]').forEach((btn) => {
      btn.addEventListener('click', () => {
        m.orderFilter = btn.dataset.orderFilter;
        this.render();
      });
    });

    this.root.querySelectorAll('[data-order-open]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const orderNumber = btn.dataset.orderOpen;
        const order = m.findOrder(orderNumber);
        m.selectedOrderNumber = orderNumber;
        m.orderDetailError = null;
        this.render();
        window.scrollTo({ top: 0, behavior: 'smooth' });
        if (order) {
          await this.ensureOrderDetails(order);
          this.render();
        }
      });
    });

    this.root.querySelector('[data-retry-order-detail]')?.addEventListener('click', async (event) => {
      const order = m.findOrder(event.currentTarget.dataset.retryOrderDetail);
      if (order) {
        await this.ensureOrderDetails(order);
        this.render();
      }
    });

    this.root.querySelector('[data-order-back]')?.addEventListener('click', () => {
      m.selectedOrderNumber = null;
      m.orderDetailError = null;
      m.orderDetailLoading = false;
      this.render();
    });

    this.root.querySelector('[data-retry-orders]')?.addEventListener('click', async () => {
      m.ordersLoading = true;
      this.render();
      await this.loadOrders();
      this.render();
    });

    this.root.querySelectorAll('[data-copy-track]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const value = btn.dataset.copyTrack;
        const prev = btn.textContent;
        let copied = false;
        try {
          if (navigator.clipboard?.writeText) {
            await navigator.clipboard.writeText(value);
            copied = true;
          }
        } catch (err) {
          log.warn('Clipboard API copy failed', err);
        }
        if (!copied) {
          try {
            const area = document.createElement('textarea');
            area.value = value;
            area.style.position = 'fixed';
            area.style.opacity = '0';
            document.body.append(area);
            area.select();
            copied = document.execCommand('copy');
            area.remove();
          } catch (err) {
            log.warn('Fallback copy failed', err);
          }
        }
        btn.textContent = copied ? t('Скопировано') : t('Выделите вручную');
        setTimeout(() => { btn.textContent = prev; }, 2200);
      });
    });

    this.root.querySelectorAll('[data-open-pay]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const order = m.findOrder(btn.dataset.openPay);
        if (order) {
          m.paymentOrder = order;
          m.paymentError = null;
          this.render();
        }
      });
    });

    this.root.querySelectorAll('[data-close-pay]').forEach((btn) => {
      btn.addEventListener('click', () => {
        if (m.paymentBusy) return;
        m.paymentOrder = null;
        m.paymentError = null;
        this.render();
      });
    });

    this.root.querySelector('[data-confirm-pay]')?.addEventListener('click', async (event) => {
      const orderNumber = event.currentTarget.dataset.confirmPay;
      const existing = m.findOrder(orderNumber);
      if (existing?.is_backend) return;
      m.paymentBusy = true;
      m.paymentError = null;
      this.render();
      try {
        const updated = await customerAuthApi.payOrderDemo(orderNumber);
        m.replaceOrder(updated);
        m.selectedOrderNumber = updated.order_number;
        m.paymentOrder = null;
      } catch (err) {
        log.error('Payment failed', err);
        m.paymentError = t(err.message || 'Не удалось выполнить оплату. Попробуйте ещё раз.');
      } finally {
        m.paymentBusy = false;
        this.render();
      }
    });

    this.root.querySelector('[data-toggle-b2b]')?.addEventListener('click', () => {
      m.showB2BInProfile = !m.showB2BInProfile;
      this.render();
    });

    this.root.querySelector('[data-profile-form]')?.addEventListener('submit', async (event) => {
      event.preventDefault();
      const formData = Object.fromEntries(new FormData(event.currentTarget).entries());
      try {
        const updatedUser = await customerAuthApi.updateProfile(m.buildProfilePayload(formData));
        m.setUser(updatedUser);
        m.profileAlert = { tone: 'success', message: t('Данные профиля сохранены.') };
      } catch (err) {
        log.error('Profile update failed', err);
        m.profileAlert = { tone: 'error', message: t(err.message || 'Не удалось сохранить профиль.') };
      }
      this.render();
    });

    this.root.querySelector('[data-security-form]')?.addEventListener('submit', async (event) => {
      event.preventDefault();
      const formData = Object.fromEntries(new FormData(event.currentTarget).entries());
      const check = m.validatePasswordChange(formData.new_password, formData.confirm_password);
      if (!check.valid) {
        m.securityAlert = { tone: 'error', message: t(check.error) };
        this.render();
        return;
      }
      try {
        await customerAuthApi.changePassword({
          current_password: formData.current_password,
          new_password: formData.new_password,
        });
        m.securityAlert = { tone: 'success', message: t('Пароль успешно изменён.') };
      } catch (err) {
        log.error('Password change failed', err);
        m.securityAlert = { tone: 'error', message: t(err.message || 'Не удалось изменить пароль.') };
      }
      this.render();
    });
  }
}
