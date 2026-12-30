import { EU_COUNTRIES } from '../../api/customerAuthApi.js';
import {
  escapeHtml,
  formatEur,
  formatWeight,
  getCountryLabel,
  t,
  withLang,
} from '../../utils/shopFormatters.js';

const KIND_LABELS = {
  rope: 'Канат с заделками',
  hardware: 'Готовое изделие',
  service: 'Услуга сращивания',
};

function renderCartItem(item) {
  const kindLabel = KIND_LABELS[item.kind] || KIND_LABELS.rope;
  const qty = Math.max(1, Number(item.quantity) || 1);
  const unitPrice = Number(item.unit_price_eur) || 0;
  const lineTotal = item.total_eur != null ? Number(item.total_eur) : unitPrice * qty;
  const lineWeight = Math.max(0, Number(item.weight_g) || 0);
  const weightDisplay = item.total_eur != null ? lineWeight : lineWeight * qty;
  const kickerParts = [t(kindLabel), weightDisplay > 0 ? formatWeight(weightDisplay) : t('Ваш канат')];
  const specsLine = Array.isArray(item.details) && item.details.length
    ? item.details.map((d) => `${t(d.label)}: ${d.value}`).join(' · ')
    : '';
  const extrasLine = Array.isArray(item.extras) && item.extras.length
    ? item.extras.map((ex) => `${escapeHtml(ex.name ?? ex.name_snapshot ?? '')} × ${Math.max(1, Number(ex.quantity) || 1)} (${formatEur(ex.total_eur)})`).join(' · ')
    : '';

  return `
    <article class="cart-item" data-cart-item="${escapeHtml(item.id)}">
      <div class="cart-item__row">
        <span class="cart-item__kicker">${escapeHtml(kickerParts.join(' · '))}</span>
        <button type="button" class="cart-item__remove" data-cart-remove="${escapeHtml(item.id)}" aria-label="${escapeHtml(t('Удалить позицию'))}">×</button>
      </div>

      <h2 class="cart-item__title">${escapeHtml(item.title)}</h2>
      ${specsLine ? `<p class="cart-item__specs">${escapeHtml(specsLine)}</p>` : ''}
      ${extrasLine ? `<p class="cart-item__specs">${escapeHtml(t('Доп. опции'))}: ${extrasLine}</p>` : ''}
      ${item.is_available === false ? `<p class="auth-alert auth-alert--error" role="alert">${escapeHtml(item.unavailable_reason || t('Позиция недоступна для заказа.'))}</p>` : ''}

      <div class="cart-item__bottom">
        <div class="cart-qty" role="group" aria-label="${escapeHtml(t('Количество'))}">
          <button type="button" class="cart-qty__btn" data-cart-dec="${escapeHtml(item.id)}" ${qty <= 1 ? 'disabled' : ''} aria-label="${escapeHtml(t('Уменьшить количество'))}">−</button>
          <span class="cart-qty__value" aria-live="polite">${qty}</span>
          <button type="button" class="cart-qty__btn" data-cart-inc="${escapeHtml(item.id)}" ${qty >= 99 ? 'disabled' : ''} aria-label="${escapeHtml(t('Увеличить количество'))}">+</button>
        </div>

        <div class="cart-item__price">
          ${formatEur(lineTotal)}
          ${qty > 1 ? `<span class="cart-item__unit">${qty} × ${formatEur(unitPrice)}</span>` : ''}
        </div>
      </div>
    </article>
  `;
}

function renderSummary(model) {
  const subtotal = model.getSubtotalEur();
  const urgentFee = model.getUrgentEur();
  const shippingEur = model.getShippingEur();
  const total = model.getTotalEur();
  const vat = model.getVatAmountEur();
  const shipping = model.shipping;
  const weightG = shipping?.total_weight_g ?? model.getItemsWeightG();
  const parcels = shipping?.parcels_count || 0;

  let shippingValueHtml = escapeHtml(t('Расчёт…'));
  if (!model.shippingLoading && shipping) {
    shippingValueHtml = shipping.free_shipping_applied
      ? escapeHtml(t('Бесплатно'))
      : formatEur(shippingEur);
  }

  let shippingHint = '';
  if (shipping && shipping.free_shipping_threshold_eur) {
    if (shipping.free_shipping_applied) {
      shippingHint = `${escapeHtml(t('Бесплатно от'))} ${formatEur(shipping.free_shipping_threshold_eur)}`;
    } else {
      const remaining = Math.max(0, Number(shipping.free_shipping_threshold_eur) - model.getGoodsTotalEur());
      shippingHint = `${escapeHtml(t('До бесплатной доставки'))}: ${formatEur(remaining)}`;
    }
  }

  const shippingMetaParts = [
    escapeHtml(getCountryLabel(model.countryCode)),
    formatWeight(weightG),
  ];
  if (parcels > 1) shippingMetaParts.push(`${parcels} ${escapeHtml(t('посылок'))}`);
  if (shipping?.is_estimate) shippingMetaParts.push(escapeHtml(t('предварительно')));

  return `
    <aside class="cart-summary" aria-label="${escapeHtml(t('Итого'))}">
      <h2 class="cart-summary__title">${escapeHtml(t('Итого'))}</h2>

      <div class="cart-summary__field">
        <label class="cart-summary__label" for="cart-country">${escapeHtml(t('Страна доставки (DHL)'))}</label>
        <select id="cart-country" class="auth-input" data-cart-country>
          ${EU_COUNTRIES.map((country) => `
            <option value="${escapeHtml(country.code)}" ${country.code === model.countryCode ? 'selected' : ''}>
              ${escapeHtml(t(country.label))}
            </option>
          `).join('')}
        </select>
      </div>

      <label class="cart-urgent">
        <input class="cart-urgent__input" type="checkbox" data-cart-urgent ${model.isUrgent ? 'checked' : ''}>
        <span class="cart-urgent__text">${escapeHtml(t('Срочное изготовление (+15%)'))}</span>
      </label>

      <div class="cart-summary__rows">
        <div class="cart-summary__row">
          <span>${escapeHtml(t('Товары'))} (${model.getTotalCount()})</span>
          <strong>${formatEur(subtotal)}</strong>
        </div>

        ${model.isUrgent ? `
          <div class="cart-summary__row">
            <span>${escapeHtml(t('Срочное изготовление'))}</span>
            <strong>${formatEur(urgentFee)}</strong>
          </div>
        ` : ''}

        <div class="cart-summary__row">
          <span>
            ${escapeHtml(t('Доставка DHL'))}
            <span class="cart-summary__sub">${shippingMetaParts.join(' · ')}</span>
            ${shippingHint ? `<span class="cart-summary__sub">${shippingHint}</span>` : ''}
          </span>
          <strong>${shippingValueHtml}</strong>
        </div>
      </div>

      <div class="cart-summary__divider"></div>

      <div class="cart-summary__total">
        <span>${escapeHtml(t('К оплате'))}</span>
        <strong>${formatEur(total)}</strong>
      </div>
      <p class="cart-summary__vat">${escapeHtml(t('В т.ч. MwSt.'))} (${model.getVatRate ? model.getVatRate() : 19}%): ${formatEur(vat)}</p>

      <button type="button" class="shop-btn shop-btn--primary cart-summary__cta" data-cart-checkout ${model.hasUnavailableItems ? 'disabled' : ''}>
        ${escapeHtml(t('Оформить заказ'))}
      </button>

      <p class="cart-summary__meta">100% ${escapeHtml(t('предоплата'))} · Stripe · DHL Paket</p>
    </aside>
  `;
}

function renderEmptyState(model) {
  return `
    <div class="cart-empty">
      <h2 class="cart-empty__title">${escapeHtml(t('Корзина пуста'))}</h2>
      <p class="cart-empty__text">${escapeHtml(t('Соберите канат в конфигураторе или выберите готовое изделие в каталоге.'))}</p>
      <div class="cart-empty__actions">
        <a class="shop-btn shop-btn--primary" href="${withLang('/configurator/')}">${escapeHtml(t('Конфигуратор'))}</a>
        <a class="shop-btn shop-btn--ghost" href="${withLang('/catalog/')}">${escapeHtml(t('Каталог'))}</a>
      </div>
      ${model?.isBackendCart ? '' : `<button type="button" class="auth-link cart-empty__demo" data-cart-seed>${escapeHtml(t('Загрузить пример'))}</button>`}
    </div>
  `;
}

function renderCheckoutModal(model) {
  if (!model.checkoutModalOpen) return '';
  const user = model.user;
  const isBackend = Boolean(model.isBackendCart && user && user.auth_source === 'backend');
  const recipient = user
    ? (user.account_type === 'b2b' && user.company?.company_name ? user.company.company_name : (user.full_name || user.email))
    : null;
  const address = user?.address || {};
  const company = user?.company || {};

  if (!isBackend) {
    const addressLine = user?.address
      ? [address.street, address.postal_code, address.city].filter(Boolean).join(', ')
      : '';
    return `
      <div class="shop-modal" role="dialog" aria-modal="true" aria-labelledby="cart-checkout-title" data-cart-modal-backdrop>
        <div class="shop-modal__card">
          <div class="shop-modal__head">
            <div>
              <h2 class="shop-modal__title" id="cart-checkout-title">${escapeHtml(t('Оформление заказа'))}</h2>
              <p class="account-panel__subtitle">${model.getTotalCount()} ${escapeHtml(t('поз.'))} · ${escapeHtml(getCountryLabel(model.countryCode))}</p>
            </div>
            <button type="button" class="shop-modal__close" data-cart-modal-close aria-label="${escapeHtml(t('Закрыть'))}">×</button>
          </div>

          <div class="cart-modal__section">
            ${user ? `
              <div><strong>${escapeHtml(recipient)}</strong></div>
              <div>${escapeHtml(user.email || '')}</div>
              ${addressLine ? `<div>${escapeHtml(addressLine)}</div>` : ''}
            ` : `
              <div><strong>${escapeHtml(t('Вы не авторизованы'))}</strong></div>
              <div>${escapeHtml(t('Войдите в личный кабинет, чтобы оформить заказ.'))}</div>
              <div><a class="auth-link" href="${withLang('/auth/?next=/cart/')}">${escapeHtml(t('Войти в аккаунт'))}</a></div>
            `}
          </div>

          <div class="shop-modal__total">
            <span>${escapeHtml(t('К оплате'))}</span>
            <strong>${formatEur(model.getTotalEur())}</strong>
          </div>

          <div class="shop-modal__actions">
            ${user ? '' : `<a class="shop-btn shop-btn--primary" href="${withLang('/auth/?next=/cart/')}">${escapeHtml(t('Войти в аккаунт'))}</a>`}
            <button type="button" class="shop-btn shop-btn--ghost" data-cart-modal-close>${escapeHtml(t('Закрыть'))}</button>
          </div>
        </div>
      </div>
    `;
  }

  const busy = Boolean(model.checkoutSubmitting);
  return `
    <div class="shop-modal" role="dialog" aria-modal="true" aria-labelledby="cart-checkout-title" data-cart-modal-backdrop>
      <div class="shop-modal__card">
        <div class="shop-modal__head">
          <div>
            <h2 class="shop-modal__title" id="cart-checkout-title">${escapeHtml(t('Оформление заказа'))}</h2>
            <p class="account-panel__subtitle">${model.getTotalCount()} ${escapeHtml(t('поз.'))} · ${escapeHtml(getCountryLabel(model.countryCode))}</p>
          </div>
          <button type="button" class="shop-modal__close" data-cart-modal-close aria-label="${escapeHtml(t('Закрыть'))}" ${busy ? 'disabled' : ''}>×</button>
        </div>

        <form data-cart-checkout-form class="cart-modal__form">
          <div class="auth-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;">
            <label class="cart-summary__field">
              <span class="cart-summary__label">${escapeHtml(t('Получатель'))}</span>
              <input class="auth-input" name="customer_name" required maxlength="500" value="${escapeHtml(user.full_name || company.company_name || '')}">
            </label>
            <label class="cart-summary__field">
              <span class="cart-summary__label">E-mail</span>
              <input class="auth-input" name="customer_email" type="email" required value="${escapeHtml(user.email || '')}">
            </label>
            <label class="cart-summary__field">
              <span class="cart-summary__label">${escapeHtml(t('Телефон'))}</span>
              <input class="auth-input" name="customer_phone" maxlength="100" value="${escapeHtml(user.phone || company.company_phone || '')}">
            </label>
            <label class="cart-summary__field">
              <span class="cart-summary__label">${escapeHtml(t('Страна'))}</span>
              <select class="auth-input" name="shipping_country_code" required>
                ${EU_COUNTRIES.map((country) => `
                  <option value="${escapeHtml(country.code)}" ${country.code === model.countryCode ? 'selected' : ''}>
                    ${escapeHtml(t(country.label))}
                  </option>
                `).join('')}
              </select>
            </label>
            <label class="cart-summary__field">
              <span class="cart-summary__label">${escapeHtml(t('Индекс'))}</span>
              <input class="auth-input" name="shipping_postal_code" required maxlength="50" value="${escapeHtml(address.postal_code || '')}">
            </label>
            <label class="cart-summary__field">
              <span class="cart-summary__label">${escapeHtml(t('Город'))}</span>
              <input class="auth-input" name="shipping_city" required maxlength="255" value="${escapeHtml(address.city || '')}">
            </label>
            <label class="cart-summary__field" style="grid-column:1/-1;">
              <span class="cart-summary__label">${escapeHtml(t('Улица и дом'))}</span>
              <input class="auth-input" name="shipping_street" required maxlength="500" value="${escapeHtml(address.street || '')}">
            </label>
            ${user.account_type === 'b2b' ? `
              <label class="cart-summary__field">
                <span class="cart-summary__label">${escapeHtml(t('Компания'))}</span>
                <input class="auth-input" name="company_name" maxlength="1000" value="${escapeHtml(company.company_name || '')}">
              </label>
              <label class="cart-summary__field">
                <span class="cart-summary__label">VAT ID</span>
                <input class="auth-input" name="vat_id" maxlength="50" value="${escapeHtml(company.vat_id || '')}">
              </label>
            ` : ''}
            <label class="cart-summary__field" style="grid-column:1/-1;">
              <span class="cart-summary__label">${escapeHtml(t('Комментарий к заказу'))}</span>
              <textarea class="auth-input" name="comment" rows="2" maxlength="2000"></textarea>
            </label>
          </div>

          <div class="shop-modal__total">
            <span>${escapeHtml(t('К оплате'))}</span>
            <strong>${formatEur(model.getTotalEur())}</strong>
          </div>

          ${model.checkoutError ? `<div class="auth-alert auth-alert--error" role="alert">${escapeHtml(model.checkoutError)}</div>` : ''}

          <div class="shop-modal__actions">
            <button type="button" class="shop-btn shop-btn--ghost" data-cart-modal-close ${busy ? 'disabled' : ''}>${escapeHtml(t('Отмена'))}</button>
            <button type="submit" class="shop-btn shop-btn--primary" ${busy ? 'disabled' : ''}>
              ${escapeHtml(busy ? t('Оформляем заказ…') : t('Подтвердить заказ'))}
            </button>
          </div>
        </form>
      </div>
    </div>
  `;
}

export function renderCartPage(model) {
  const hasItems = model.items.length > 0;
  const count = model.getTotalCount();
  const weightG = model.getItemsWeightG();

  if (model.cartLoading) {
    return `
      <div class="shop-page">
        <div class="shop-page__inner" data-no-translate>
          <div class="cart-head">
            <div class="cart-head__left">
              <h1 class="cart-head__title">${escapeHtml(t('Корзина'))}</h1>
              <p class="cart-head__subtitle">${escapeHtml(t('Загрузка…'))}</p>
            </div>
          </div>
        </div>
      </div>
    `;
  }

  return `
    <div class="shop-page">
      <div class="shop-page__inner" data-no-translate>
        <div class="cart-head">
          <div class="cart-head__left">
            <h1 class="cart-head__title">${escapeHtml(t('Корзина'))}</h1>
            ${hasItems ? `<p class="cart-head__subtitle">${count} ${escapeHtml(t('поз.'))} · ${formatWeight(weightG)}</p>` : ''}
          </div>
          ${hasItems ? `<button type="button" class="cart-clear-btn" data-cart-clear>${escapeHtml(t('Очистить'))}</button>` : ''}
        </div>

        ${model.cartError ? `<div class="auth-alert auth-alert--error" role="alert">${escapeHtml(model.cartError)}</div>` : ''}

        ${hasItems ? `
          <div class="cart-layout">
            <div class="cart-main">
              <div class="cart-list">
                ${model.items.map(renderCartItem).join('')}
              </div>

              ${model.hasCustomerRope() ? `
                <p class="cart-note">${escapeHtml(t('После оплаты вы получите адрес мастерской в Гамбурге и номер заказа для отправки вашего каната.'))}</p>
              ` : ''}

              <div class="cart-links">
                <a class="cart-links__item" href="${withLang('/catalog/')}">${escapeHtml(t('← Каталог'))}</a>
                <a class="cart-links__item" href="${withLang('/configurator/')}">${escapeHtml(t('Конфигуратор'))}</a>
              </div>
            </div>

            ${renderSummary(model)}
          </div>
        ` : renderEmptyState(model)}
      </div>
    </div>

    ${renderCheckoutModal(model)}
  `;
}
