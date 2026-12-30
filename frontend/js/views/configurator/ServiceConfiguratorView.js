import { catalogLink, updateLoadState } from '../../ui/load-state.js';
import { escapeHtml as esc, displayName } from '../../utils/text.js';
import { attachPhoneMask, phoneValue } from '../../utils/phoneMask.js';
import { NotificationView } from '../common/NotificationView.js';
import { translate as t } from '../../i18n/translate.js';

export class ServiceConfiguratorView {
  constructor(root) {
    this.root = root;
    this.form = root.querySelector('form');
    this.abort = new AbortController();
    this.form.innerHTML = `
      <fieldset class="service-configurator__steps" data-service-fields>
        <div class="configurator__step"><label class="configurator__step-title" for="${root.id}-material">Материал и конструкция вашего каната</label>
          <select class="field__input" id="${root.id}-material" name="material" required></select></div>
        <div class="configurator__step"><label class="configurator__step-title" for="${root.id}-service">Вид работы</label>
          <select class="field__input" id="${root.id}-service" name="service" required></select></div>
        <div class="configurator__step"><label class="configurator__step-title" for="${root.id}-diameter">Диаметр каната, мм</label>
          <input class="field__input" id="${root.id}-diameter" name="diameter" type="number" min="0.1" step="0.1" value="8" required></div>
        <div class="configurator__step" data-eye><label class="configurator__step-title" for="${root.id}-eye">Внутренний диаметр петли, см</label>
          <input class="field__input" id="${root.id}-eye" name="eye" type="number" min="0.1" max="1000" step="0.1" value="10"></div>
        <div class="configurator__step"><label class="configurator__step-title" for="${root.id}-quantity">Количество работ</label>
          <input class="field__input" id="${root.id}-quantity" name="quantity" type="number" min="1" max="999" step="1" value="1" required>
          <p class="configurator__hint">Две петли — две работы. Замкнутое сращивание — одна работа на весь канат.</p></div>
        <fieldset class="configurator__step"><legend class="configurator__step-title">Дополнительные опции</legend><div data-extras></div></fieldset>
        <label class="check"><input class="check__input" name="urgent" type="checkbox"><span class="check__box"></span><span>Срочное изготовление</span></label>
      </fieldset>
      <div class="service-summary">
        <p class="service-summary__label">Предварительная стоимость</p>
        <p class="service-summary__total" data-total aria-live="polite">—</p><p data-breakdown></p>
        <p class="service-summary__alert" data-validation role="alert"></p>
        <p class="service-summary__note">Канат предоставляете вы — его стоимость не включена. Исполнение и окончательную цену подтвердим перед работой.</p>
        <fieldset class="summary__contacts" data-contact-fields><legend>Как с вами связаться</legend>
          <label class="field">Имя<input class="field__input" name="name" autocomplete="name" maxlength="255" required></label>
          <label class="field">E-mail<input class="field__input" name="email" type="email" autocomplete="email" maxlength="255" required></label>
          <label class="field">Телефон<input class="field__input" name="phone" type="tel" autocomplete="tel" inputmode="tel" maxlength="100"></label>
          <label class="field">Пожелания к работе<textarea class="field__input" name="comment" rows="3" maxlength="2000"></textarea></label>
          <label class="check check--light"><input class="check__input" type="checkbox" name="consent" required><span class="check__box"></span><span>Согласен(-на) на обработку данных для ответа на заявку <a href="/legal/?document=privacy" lang="de">Datenschutz</a></span></label>
        </fieldset>
        <button class="button button--ghost button--small" type="button" data-price-retry hidden>Обновить цену</button>
        <button class="button button--dark" type="button" data-service-add-cart style="width:100%;margin-top:16px;" disabled>${esc(t('Добавить в корзину'))}</button>
        <button class="button button--dark" type="submit" style="width:100%;margin-top:10px;" disabled>Отправить на проверку</button>
      </div>`;
    attachPhoneMask(this.form.elements.phone);
    this.status = document.createElement('p');
    this.status.setAttribute('role', 'status');
    this.retry = document.createElement('button');
    this.retry.type = 'button';
    this.retry.className = 'button button--ghost button--small';
    this.retry.textContent = 'Повторить загрузку';
    this.form.before(this.status, this.retry);
    this.form.hidden = true;
    this.retry.hidden = true;
  }

  bind({ change, submit, retry, priceRetry, addToCart }) {
    const options = { signal: this.abort.signal };
    this.form.addEventListener('input', event => {
      const el = event.target;
      if (['material', 'service', 'diameter', 'quantity', 'eye', 'urgent', 'extra'].includes(el.name)) change(el.name, el.type === 'checkbox' && el.name === 'urgent' ? el.checked : el.value);
    }, options);
    this.form.addEventListener('submit', event => {
      event.preventDefault();
      if (!this.form.reportValidity()) return;
      submit({ ...Object.fromEntries(new FormData(this.form)), phone: phoneValue(this.form.elements.phone) });
    }, options);
    this.retry.addEventListener('click', retry, options);
    this.form.querySelector('[data-price-retry]').addEventListener('click', priceRetry, options);
    this.form.querySelector('[data-service-add-cart]')?.addEventListener('click', () => addToCart?.(), options);
  }

  statusMessage(state, message = '') {
    this.status.textContent = message;
    updateLoadState(this.root, this.status, state);
    this.retry.hidden = !['error', 'empty'].includes(state);
    this.form.hidden = state !== 'ready';
  }

  populate(model) {
    for (const [name, items] of [['material', model.materials], ['service', model.services]]) {
      this.form.elements[name].innerHTML = items.map(item => `<option value="${esc(item.id)}">${esc(displayName(item))}</option>`).join('');
      this.form.elements[name].value = model.state[name];
    }
    this.form.querySelector('[data-extras]').innerHTML = model.extras.map(extra => `<label class="check"><input class="check__input" type="checkbox" name="extra" value="${esc(extra.id)}" ${model.state.extras.has(Number(extra.id)) ? 'checked' : ''}><span class="check__box"></span><span>${esc(displayName(extra))} · ${esc(extra.price)} ${esc(extra.currency || model.settings.currency)} ${extra.billing_type === 'fixed' ? 'за заказ' : 'за работу'}</span></label>`).join('') || '<p>Нет доступных опций.</p>';
  }

  // result — ServiceConfiguratorModel.summary(): суммы приходят с сервера.
  render(result) {
    const ready = result.status === 'ready';
    this.valid = ready;
    this.form.querySelector('[data-eye]').hidden = !result.needsEye;
    this.form.elements.eye.disabled = !result.needsEye;
    this.form.elements.eye.required = result.needsEye;
    this.form.querySelector('.service-summary').setAttribute('aria-busy', String(result.status === 'loading'));
    const total = this.form.querySelector('[data-total]');
    const failed = !ready && result.status !== 'loading' && Boolean(result.error);
    total.textContent = ready ? `${result.total.toFixed(2)} ${result.currency}`
      : result.status === 'loading' ? 'Считаем…' : failed ? 'Расчёт недоступен' : '—';
    total.classList.toggle('service-summary__total--error', failed);
    this.form.querySelector('[data-breakdown]').textContent = ready ? `Работы: ${result.work.toFixed(2)} · Опции: ${result.extras.toFixed(2)} · Срочность: ${result.urgent.toFixed(2)} ${result.currency}` : '';
    const alert = this.form.querySelector('[data-validation]');
    const inlineError = result.status === 'invalid' ? result.error || '' : '';
    if (alert.textContent !== inlineError) alert.textContent = inlineError;
    if (result.status === 'error' && result.error) {
      if (this.lastPriceWarning !== result.error) {
        this.lastPriceWarning = result.error;
        NotificationView.bar({ type: 'warning', title: t('Расчёт недоступен'), message: t(result.error), duration: 10000 });
      }
    } else if (ready) {
      this.lastPriceWarning = '';
    }
    this.form.querySelector('[data-price-retry]').hidden = !result.retry;
    this.setBusy(this.busy, this.sent);
  }

  setCartBusy(busy = false) {
    this.cartBusy = Boolean(busy);
    const cartBtn = this.form.querySelector('[data-service-add-cart]');
    if (cartBtn) {
      cartBtn.disabled = this.cartBusy || Boolean(this.busy) || !this.valid;
      cartBtn.textContent = this.cartBusy ? t('Добавляем…') : t('Добавить в корзину');
    }
  }

  setBusy(busy = false, sent = false) {
    this.busy = busy; this.sent = sent;
    this.form.querySelector('[data-service-fields]').disabled = busy || sent;
    this.form.querySelector('[data-contact-fields]').disabled = busy || sent;
    const button = this.form.querySelector('[type=submit]');
    button.disabled = busy || sent || !this.valid;
    button.textContent = sent ? 'Заявка отправлена' : busy ? 'Отправляем…' : 'Отправить на проверку';
    const cartBtn = this.form.querySelector('[data-service-add-cart]');
    if (cartBtn) {
      cartBtn.disabled = Boolean(this.cartBusy) || busy || !this.valid;
    }
  }

  destroy() { this.abort.abort(); }
}
