import { escapeHtml, formatEur, t } from '../../utils/shopFormatters.js';

export function renderPaymentModal(order, busy = false, error = null) {
  if (!order) return '';
  const isBackend = Boolean(order.is_backend);
  return `
    <div class="shop-modal" role="dialog" aria-modal="true" aria-labelledby="pay-modal-title">
      <div class="shop-modal__card">
        <div class="shop-modal__head">
          <div>
            <h2 class="shop-modal__title" id="pay-modal-title">${t(isBackend ? 'Онлайн-оплата' : 'Онлайн-оплата (демо)')}</h2>
            <p class="account-panel__subtitle">${escapeHtml(order.order_number)}</p>
          </div>
          <button type="button" class="shop-modal__close" data-close-pay aria-label="${t('Закрыть')}">×</button>
        </div>
        <p class="account-panel__subtitle" style="margin:0;">
          ${t(isBackend
            ? 'Подключение Stripe Checkout в процессе. После активации оплата заказа будет происходить на защищённой странице провайдера.'
            : 'В рабочей версии кнопка перенаправит на защищённую страницу провайдера (Stripe Checkout). Данные карт на сервере сайта не хранятся.')}
        </p>
        <div class="shop-modal__methods">
          <span class="shop-modal__method">Visa / Mastercard</span>
          <span class="shop-modal__method">Apple Pay</span>
          <span class="shop-modal__method">Google Pay</span>
          <span class="shop-modal__method">SEPA</span>
          <span class="shop-modal__method">Klarna</span>
        </div>
        <div class="shop-modal__total">
          <span>${t('К оплате (100% предоплата)')}</span>
          <strong>${formatEur(order.total_eur)}</strong>
        </div>
        ${error ? `<div class="auth-alert auth-alert--error" role="alert">${escapeHtml(error)}</div>` : ''}
        <div class="shop-modal__actions">
          <button type="button" class="shop-btn shop-btn--ghost" data-close-pay ${busy ? 'disabled' : ''}>${t(isBackend ? 'Закрыть' : 'Отмена')}</button>
          ${isBackend ? '' : `
            <button type="button" class="shop-btn shop-btn--primary" data-confirm-pay="${escapeHtml(order.order_number)}" ${busy ? 'disabled' : ''}>
              ${busy ? t('Обработка оплаты…') : t('Подтвердить оплату (демо)')}
            </button>
          `}
        </div>
      </div>
    </div>
  `;
}
