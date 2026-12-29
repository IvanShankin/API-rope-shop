import { ORDER_STATUS_META, PAYMENT_STATUS_META } from '../../api/customerAuthApi.js';
import {
  escapeHtml,
  formatDate,
  formatDateTime,
  formatEur,
  formatWeight,
  getCountryLabel,
  t,
  withLang,
} from '../../utils/shopFormatters.js';

function statusBadge(meta) {
  return `<span class="status-badge status-badge--${meta.tone}">${escapeHtml(t(meta.label))}</span>`;
}

function renderOrderDetail(order) {
  const execMeta = ORDER_STATUS_META[order.status] || { label: order.status, tone: 'info' };
  const payMeta = PAYMENT_STATUS_META[order.payment_status] || { label: order.payment_status, tone: 'info' };
  const addr = order.shipping_address || {};
  const kindLabels = {
    rope: t('Канат с заделками'),
    hardware: t('Готовое изделие / фурнитура'),
    service: t('Услуга сращивания'),
  };

  return `
    <div class="order-detail">
      <button type="button" class="shop-btn shop-btn--ghost order-detail__back" data-order-back>
        ${t('← К списку заказов')}
      </button>

      <div class="order-detail__header">
        <div>
          <h2 class="account-panel__title">${escapeHtml(order.order_number)}</h2>
          <p class="account-panel__subtitle">${t('Оформлен')} ${formatDateTime(order.created_at)}</p>
        </div>
        <div class="order-card__badges">
          ${statusBadge(execMeta)}
          ${statusBadge(payMeta)}
        </div>
      </div>

      ${order.payment_status !== 'paid' ? `
        <div class="order-detail__callout order-detail__callout--warning">
          <div>
            <p class="order-detail__callout-title">${t('Заказ ожидает 100% предоплаты')}</p>
            <p class="order-detail__callout-text">${t('Заказ поступит в работу и отправку после подтверждения оплаты. Вы можете оплатить его сейчас онлайн.')}</p>
          </div>
          <button type="button" class="shop-btn shop-btn--pay" data-open-pay="${escapeHtml(order.order_number)}">
            ${t('Оплатить онлайн')} · ${formatEur(order.total_eur)}
          </button>
        </div>
      ` : ''}

      ${order.tracking_number ? `
        <div class="order-detail__callout order-detail__callout--tracking">
          <div>
            <p class="order-detail__callout-title">${t('Посылка отправлена службой DHL')}</p>
            <p class="order-detail__callout-text">${t('Используйте трек-номер для отслеживания доставки онлайн:')}</p>
            <span class="order-detail__tracking-code">${escapeHtml(order.tracking_number)}</span>
          </div>
          <div class="order-card__actions">
            <button type="button" class="shop-btn shop-btn--ghost" data-copy-track="${escapeHtml(order.tracking_number)}">${t('Копировать')}</button>
            <a class="shop-btn shop-btn--primary" href="${escapeHtml(order.tracking_url)}" target="_blank" rel="noopener noreferrer">${t('Отследить DHL')}</a>
          </div>
        </div>
      ` : ''}

      ${order.has_customer_rope && order.payment_status === 'paid' && order.workshop_address ? `
        <div class="order-detail__callout order-detail__callout--workshop">
          <div>
            <p class="order-detail__callout-title">${t('Адрес мастерской для отправки вашего каната')}</p>
            <p class="order-detail__callout-text">
              ${escapeHtml(order.workshop_address.name)}<br>
              ${escapeHtml(order.workshop_address.street)}, ${escapeHtml(order.workshop_address.postal_code)} ${escapeHtml(order.workshop_address.city)}, ${escapeHtml(order.workshop_address.country)}<br>
              ${t('Приём посылок')}: ${escapeHtml(order.workshop_address.hours)}. ${t('Укажите номер заказа на посылке:')} <strong>${escapeHtml(order.order_number)}</strong>
            </p>
          </div>
        </div>
      ` : ''}

      <div>
        <h3 class="order-info-card__title">${t('Состав заказа')}</h3>
        <div class="order-items">
          ${order.items.map((item) => `
            <article class="order-item">
              <div class="order-item__head">
                <div>
                  <h4 class="order-item__title">${escapeHtml(item.title)}</h4>
                  <div class="order-item__kind">${escapeHtml(kindLabels[item.kind] || '')} · ${formatWeight(item.weight_g)}</div>
                </div>
                <div class="order-item__price">
                  ${formatEur(item.total_eur)}
                  <div class="order-item__qty">${item.quantity} × ${formatEur(item.unit_price_eur)}</div>
                </div>
              </div>
              ${item.details?.length ? `
                <ul class="order-item__specs">
                  ${item.details.map((d) => `<li class="order-item__spec">${escapeHtml(t(d.label))}: <strong>${escapeHtml(d.value)}</strong></li>`).join('')}
                </ul>
              ` : ''}
            </article>
          `).join('')}
        </div>
      </div>

      <div class="order-summary-grid">
        <div class="order-info-card">
          <h3 class="order-info-card__title">${t('Доставка и контакты')}</h3>
          <div class="order-info-list">
            <div class="order-info-row"><span>${t('Получатель')}</span><strong>${escapeHtml(addr.recipient || '—')}</strong></div>
            <div class="order-info-row"><span>E-mail</span><strong>${escapeHtml(addr.email || '—')}</strong></div>
            <div class="order-info-row"><span>${t('Телефон')}</span><strong>${escapeHtml(addr.phone || '—')}</strong></div>
            <div class="order-info-row"><span>${t('Страна')}</span><strong>${escapeHtml(getCountryLabel(addr.country_code || 'DE'))}</strong></div>
            <div class="order-info-row"><span>${t('Адрес')}</span><strong>${escapeHtml([addr.street, addr.postal_code, addr.city].filter(Boolean).join(', ') || '—')}</strong></div>
            <div class="order-info-row"><span>${t('Общий вес посылки')}</span><strong>${formatWeight(order.weight_g)}</strong></div>
            ${order.comment ? `<div class="order-info-row"><span>${t('Комментарий')}</span><strong>${escapeHtml(order.comment)}</strong></div>` : ''}
          </div>
        </div>

        <div class="order-info-card">
          <h3 class="order-info-card__title">${t('Оплата и итог')}</h3>
          <div class="order-info-list">
            <div class="order-info-row"><span>${t('Товары и услуги')}</span><strong>${formatEur(order.subtotal_eur)}</strong></div>
            <div class="order-info-row">
              <span>${t('Доставка DHL')}</span>
              <strong>${order.shipping_eur === 0 ? t('Бесплатно (€0)') : formatEur(order.shipping_eur)}</strong>
            </div>
            <div class="order-info-row"><span>${t('В т.ч. MwSt.')} (${order.vat_rate}%)</span><strong>${formatEur(order.vat_amount_eur)}</strong></div>
            <div class="order-info-row"><span>${t('Провайдер')}</span><strong>${escapeHtml(order.payment_provider || 'Stripe Checkout')}</strong></div>
            ${order.transaction_id ? `<div class="order-info-row"><span>ID транзакции</span><strong>${escapeHtml(order.transaction_id)}</strong></div>` : ''}
            ${order.paid_at ? `<div class="order-info-row"><span>${t('Дата оплаты')}</span><strong>${formatDateTime(order.paid_at)}</strong></div>` : ''}
            <div class="order-info-row order-info-row--total">
              <span>${t('Итого')}</span>
              <strong>${formatEur(order.total_eur)}</strong>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;
}

export function renderAccountOrders(model) {
  const selected = model.getSelectedOrder();
  if (selected) return renderOrderDetail(selected);

  if (model.ordersLoading) {
    return `
      <div class="account-panel__head">
        <div>
          <h2 class="account-panel__title">${t('Мои заказы')}</h2>
        </div>
        <a class="shop-btn shop-btn--ghost" href="${withLang('/catalog/')}">${t('Перейти в каталог')}</a>
      </div>

      <div class="account-stats" aria-busy="true">
        <div class="shop-skeleton shop-skeleton--stat" aria-hidden="true"></div>
        <div class="shop-skeleton shop-skeleton--stat" aria-hidden="true"></div>
        <div class="shop-skeleton shop-skeleton--stat" aria-hidden="true"></div>
      </div>

      <div class="order-list" aria-busy="true">
        <div class="shop-skeleton shop-skeleton--card" aria-hidden="true"></div>
        <div class="shop-skeleton shop-skeleton--card" aria-hidden="true"></div>
      </div>
    `;
  }

  if (model.ordersError) {
    return `
      <div class="account-panel__head">
        <div>
          <h2 class="account-panel__title">${t('Мои заказы')}</h2>
        </div>
      </div>
      <div class="auth-alert auth-alert--error" role="alert" style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;">
        <span>${escapeHtml(model.ordersError)}</span>
        <button type="button" class="shop-btn shop-btn--ghost" data-retry-orders>${t('Повторить')}</button>
      </div>
    `;
  }

  const stats = model.getStats();
  const filtered = model.getFilteredOrders();

  return `
    <div class="account-panel__head">
      <div>
        <h2 class="account-panel__title">${t('Мои заказы')}</h2>
      </div>
      <a class="shop-btn shop-btn--ghost" href="${withLang('/catalog/')}">${t('Перейти в каталог')}</a>
    </div>

    <div class="account-stats">
      <div class="account-stat">
        <div class="account-stat__label">${t('Всего заказов')}</div>
        <div class="account-stat__value">${stats.total}</div>
      </div>
      <div class="account-stat">
        <div class="account-stat__label">${t('Ожидают оплаты')}</div>
        <div class="account-stat__value">${stats.unpaid}</div>
      </div>
      <div class="account-stat">
        <div class="account-stat__label">${t('Отправлено / завершено')}</div>
        <div class="account-stat__value">${stats.shipped}</div>
      </div>
    </div>

    <div class="order-filters" role="group" aria-label="${t('Фильтр заказов')}">
      ${[
        ['all', t('Все')],
        ['unpaid', t('Ожидают оплаты')],
        ['in_progress', t('В работе')],
        ['shipped', t('Отправлены')],
      ].map(([key, label]) => `
        <button type="button" class="order-filter-btn ${model.orderFilter === key ? 'order-filter-btn--active' : ''}" data-order-filter="${key}">
          ${label}
        </button>
      `).join('')}
    </div>

    ${filtered.length ? `
      <div class="order-list">
        ${filtered.map((order) => {
          const execMeta = ORDER_STATUS_META[order.status] || { label: order.status, tone: 'info' };
          const payMeta = PAYMENT_STATUS_META[order.payment_status] || { label: order.payment_status, tone: 'info' };
          return `
            <article class="order-card">
              <div class="order-card__top">
                <div>
                  <h3 class="order-card__number">${escapeHtml(order.order_number)}</h3>
                  <p class="order-card__date">${formatDate(order.created_at)} · ${order.items.length} ${t('поз.')}</p>
                </div>
                <div class="order-card__badges">
                  ${statusBadge(execMeta)}
                  ${statusBadge(payMeta)}
                </div>
              </div>
              <div class="order-card__meta">
                <div class="order-card__summary">
                  <span>${t('Сумма')}: <strong>${formatEur(order.total_eur)}</strong></span>
                  <span>${t('Доставка DHL')}: <strong>${order.shipping_eur === 0 ? t('Бесплатно') : formatEur(order.shipping_eur)}</strong></span>
                  ${order.tracking_number ? `<span>DHL: <strong>${escapeHtml(order.tracking_number)}</strong></span>` : ''}
                </div>
                <div class="order-card__actions">
                  ${order.payment_status !== 'paid' ? `
                    <button type="button" class="shop-btn shop-btn--pay" data-open-pay="${escapeHtml(order.order_number)}">
                      ${t('Оплатить онлайн')}
                    </button>
                  ` : ''}
                  <button type="button" class="shop-btn shop-btn--ghost" data-order-open="${escapeHtml(order.order_number)}">
                    ${t('Подробнее')}
                  </button>
                </div>
              </div>
            </article>
          `;
        }).join('')}
      </div>
    ` : `
      <div class="account-empty">${t('В этой категории пока нет заказов.')}</div>
    `}
  `;
}
