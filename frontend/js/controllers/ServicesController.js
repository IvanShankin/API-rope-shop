import { loadErrorMessage } from '../ui/load-state.js';
import { configuratorApi } from '../api/configuratorApi.js';
import { cartApi } from '../api/cartApi.js';
import { quoteApi } from '../api/quoteApi.js';
import { QuoteCalculator, submitErrorMessage } from '../api/quoteCalculator.js';
import { ServiceConfiguratorModel } from '../models/ServiceConfiguratorModel.js';
import { ServiceConfiguratorView } from '../views/configurator/ServiceConfiguratorView.js';
import { NotificationView } from '../views/common/NotificationView.js';
import { trackingPath } from '../utils/tracking.js';
import { apiLocale } from '../i18n/locale.js';
import { translate as t } from '../i18n/translate.js';
import { withLang } from '../utils/shopFormatters.js';
import { createLogger } from '../utils/logger.js';

const log = createLogger('ServicesController');

class ServiceController {
  constructor(root) {
    this.model = new ServiceConfiguratorModel(root.dataset.serviceMode === 'loops' ? 'loop_only' : 'splice_only');
    this.view = new ServiceConfiguratorView(root);
    this.calculator = new QuoteCalculator({
      onResult: (quote, key) => { this.model.setQuote(quote, key); this.render(); },
      onError: (error, key) => {
        log.error('Service price calculation failed', error);
        this.model.setPriceError(error, key);
        this.render();
      },
    });
    this.view.bind({ change: (name, value) => {
      if (this.busy || this.sent) return;
      this.model.set(name, value); this.update();
    }, submit: customer => this.submit(customer), addToCart: () => this.addToCart(), retry: () => this.load(),
    priceRetry: () => this.calculator.retry(this.model.calcPayload()) });
  }
  render() { this.view.render(this.model.summary()); }
  // Перерисовать сразу и попросить у сервера цену для новых параметров.
  update() {
    this.render();
    if (!this.sent) this.calculator.schedule(this.model.summary().status === 'loading' ? this.model.calcPayload() : null);
  }
  async load() {
    if (this.loading || this.busy || this.sent || this.destroyed) return;
    this.loading = true;
    this.view.statusMessage('loading', 'Загружаем материалы, работы и цены…');
    try {
      const refresh = Boolean(this.attempted);
      this.attempted = true;
      const data = await configuratorApi.getData(this.model.type, undefined, { refresh });
      if (this.destroyed) return;
      this.model.init(data);
      if (!this.model.materials.length || !this.model.services.length) {
        this.view.statusMessage('empty', 'Нет доступных материалов или услуг.'); return;
      }
      this.view.populate(this.model);
      this.view.statusMessage('ready');
      this.update();
    } catch (error) {
      log.error('Failed to load service configurator data', error);
      if (!this.destroyed) this.view.statusMessage('error', loadErrorMessage(error));
    }
    finally { this.loading = false; }
  }
  async addToCart() {
    if (this.cartBusy || this.busy || this.loading || this.destroyed) return;
    let payload;
    try {
      payload = this.model.toCartItemPayload();
    } catch (error) {
      NotificationView.bar({
        type: 'error',
        title: t('Не удалось добавить в корзину'),
        message: t(error.message || 'Проверьте параметры услуги.'),
      });
      return;
    }
    this.cartBusy = true;
    this.view.setCartBusy(true);
    try {
      await cartApi.addItem(payload, { locale: apiLocale() });
      NotificationView.bar({
        type: 'success',
        title: t('Добавлено в корзину'),
        link: { href: withLang('/cart/'), label: t('Перейти в корзину') },
      });
    } catch (error) {
      log.error('Failed to add service item to cart', error);
      NotificationView.bar({
        type: 'error',
        title: t('Не удалось добавить в корзину'),
        message: t(error?.message || 'Проверьте соединение и попробуйте ещё раз.'),
      });
    } finally {
      this.cartBusy = false;
      this.view.setCartBusy(false);
    }
  }

  async submit(customer) {
    if (this.busy || this.sent || this.loading || this.destroyed) return;
    this.busy = true;
    this.view.setBusy(true);
    try {
      const response = await quoteApi.createQuoteRequest(this.model.payload(customer));
      this.sent = true;
      if (response?.request_number) {
        const message = [
          response.total_price != null ? t(`Сумма в ответе сервера: ${response.total_price} ${response.currency || 'EUR'}.`) : '',
          t('Окончательную стоимость и срок подтвердит менеджер.'),
        ].filter(Boolean).join('\n');
        NotificationView.bar({
          type: 'success',
          title: `${t('Заявка принята! Номер:')} ${response.request_number}`,
          message,
          link: { href: trackingPath(response), label: t('Посмотреть заявку') },
        });
      } else {
        NotificationView.bar({
          type: 'error',
          title: t('Не удалось отправить заявку'),
          message: t('Сервер обработал запрос, но не вернул номер. Уточните результат у менеджера перед повторной отправкой.'),
        });
      }
    } catch (error) {
      log.error('Failed to submit service quote request', error);
      NotificationView.bar({ type: 'error', title: t('Не удалось отправить заявку'), message: t(submitErrorMessage(error)) });
    } finally { this.busy = false; this.view.setBusy(false, this.sent); }
  }
  destroy() { this.destroyed = true; this.calculator.cancel(); this.view.destroy(); }
}

export class ServicesController {
  constructor(roots) { this.controllers = Array.from(roots?.nodeType ? [roots] : roots || []).map(root => new ServiceController(root)); }
  async init() { await Promise.all(this.controllers.map(controller => controller.load())); }
  destroy() { this.controllers.forEach(controller => controller.destroy()); }
}
