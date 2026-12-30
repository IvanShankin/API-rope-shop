import { AdminNotificationView } from './AdminNotificationView.js';
import { escapeHtml as esc } from '../../utils/text.js';
import {
  ADMIN_ORDER_STATUSES,
  ADMIN_PAYMENT_STATUSES,
  AdminOrderModel,
} from '../../models/AdminOrderModel.js';

const formatDateTime = (value) => {
  const raw = String(value ?? '').trim();
  const match = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/.exec(raw);
  if (match) return `${match[3]}.${match[2]}.${match[1]} ${match[4]}:${match[5]}`;
  const date = new Date(raw);
  if (!raw || Number.isNaN(date.getTime())) return '—';
  const pad = (n) => String(n).padStart(2, '0');
  return `${pad(date.getDate())}.${pad(date.getMonth() + 1)}.${date.getFullYear()} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
};

export class AdminOrdersView {
  constructor(root) {
    this.root = root;
    this.events = new AbortController();
    this.baseline = '';
    this.currentOrder = null;

    root.innerHTML = `
      <header class="panel__head">
        <div class="panel__heading"><h1 class="panel__title" id="orders-title">Заказы</h1></div>
        <button class="btn" type="button" data-orders-refresh>Обновить</button>
      </header>
      <p>Просмотр заказов клиентов, смена статуса исполнения, ввод трек-номера DHL и корректировка сумм неоплаченных заказов.</p>

      <details class="admin-disclosure" open>
        <summary>Поиск и фильтры заказов</summary>
        <form class="config-admin-toolbar" data-orders-filters>
          <label class="field" style="flex:1 0 100%;width:100%;grid-column:1 / -1;">Поиск
            <input class="field__input" name="search" placeholder="Номер, имя, почта, компания, трек" style="width:100%;">
          </label>
          <label class="field">Статус заказа
            <select class="field__input" name="status">
              <option value="">Все</option>
              ${ADMIN_ORDER_STATUSES.map((s) => `<option value="${s.value}">${esc(s.label)}</option>`).join('')}
            </select>
          </label>
          <label class="field">Оплата
            <select class="field__input" name="payment_status">
              <option value="">Все</option>
              ${ADMIN_PAYMENT_STATUSES.map((s) => `<option value="${s.value}">${esc(s.label)}</option>`).join('')}
            </select>
          </label>
          <label class="field">Тип клиента
            <select class="field__input" name="customer_account_type">
              <option value="">Все</option>
              <option value="b2c">B2C</option>
              <option value="b2b">B2B</option>
            </select>
          </label>
          <label class="field">Срочность
            <select class="field__input" name="is_urgent">
              <option value="">Все</option>
              <option value="true">Срочные</option>
              <option value="false">Обычные</option>
            </select>
          </label>
          <label class="field">Давальческий канат
            <select class="field__input" name="has_customer_rope">
              <option value="">Все</option>
              <option value="true">Да</option>
              <option value="false">Нет</option>
            </select>
          </label>
          <label class="field">Сортировать по
            <select class="field__input" name="sort_by">
              <option value="created_at">Дате создания</option>
              <option value="updated_at">Дате изменения</option>
              <option value="total_eur">Сумме</option>
              <option value="order_number">Номеру заказа</option>
              <option value="status">Статусу</option>
              <option value="payment_status">Статусу оплаты</option>
            </select>
          </label>
          <label class="field">Направление
            <select class="field__input" name="sort_order">
              <option value="desc">По убыванию</option>
              <option value="asc">По возрастанию</option>
            </select>
          </label>
          <div style="flex:1 0 100%;width:100%;grid-column:1 / -1;display:flex;justify-content:center;gap:12px;flex-wrap:wrap;margin-top:8px;">
            <button class="btn btn--primary btn--large" type="submit" style="min-width:220px;">Найти</button>
            <button class="btn btn--ghost btn--large" type="button" data-orders-reset style="min-width:160px;">Сбросить</button>
          </div>
        </form>
      </details>

      <p data-orders-status role="status" aria-live="polite"></p>
      <div class="requests-table" data-orders-list></div>
      <div data-order-editor hidden></div>
      <nav class="admin-orders-pagination" aria-label="Пагинация заказов" data-orders-pagination style="display:flex;align-items:center;gap:12px;margin-top:16px;flex-wrap:wrap;">
        <button class="btn" type="button" data-orders-prev>Назад</button>
        <button class="btn" type="button" data-orders-next>Далее</button>
        <span data-orders-page-status></span>
      </nav>
    `;
  }

  bind(actions) {
    const options = { signal: this.events.signal };
    this.root.querySelector('[data-orders-refresh]').addEventListener('click', () => actions.refresh(), options);
    this.root.querySelector('[data-orders-filters]').addEventListener('submit', (e) => {
      e.preventDefault();
      actions.search();
    }, options);
    this.root.querySelector('[data-orders-reset]').addEventListener('click', () => {
      const form = this.root.querySelector('[data-orders-filters]');
      if (form) form.reset();
      actions.search();
    }, options);
    this.root.querySelector('[data-orders-prev]').addEventListener('click', () => actions.prevPage(), options);
    this.root.querySelector('[data-orders-next]').addEventListener('click', () => actions.nextPage(), options);

    this.root.addEventListener('click', (e) => {
      const openBtn = e.target.closest('[data-order-detail]');
      if (openBtn) {
        actions.select(openBtn.dataset.orderDetail);
        return;
      }
      if (e.target.closest('[data-order-cancel]')) {
        if (!this.allowDiscard()) return;
        const form = this.root.querySelector('[data-order-edit]');
        if (form) {
          form.reset();
          this.baseline = JSON.stringify(this.formValues());
          this.editorMessage('Изменения отменены.', 'notice');
        }
      }
    }, options);

    this.root.addEventListener('submit', (e) => {
      if (e.target.matches('[data-order-edit]')) {
        e.preventDefault();
        if (e.target.reportValidity()) actions.save();
      }
    }, options);
  }

  destroy() {
    this.events.abort();
  }

  filters() {
    const form = this.root.querySelector('[data-orders-filters]');
    return form ? Object.fromEntries(new FormData(form).entries()) : {};
  }

  formValues() {
    const form = this.root.querySelector('[data-order-edit]');
    if (!form) return {};
    const out = {};
    for (const el of form.elements) {
      if (!el.name || el.disabled) continue;
      out[el.name] = el.value;
    }
    return out;
  }

  dirty() {
    return Boolean(this.baseline && JSON.stringify(this.formValues()) !== this.baseline);
  }

  allowDiscard() {
    return !this.dirty() || window.confirm('Не сохранять изменения заказа?');
  }

  message(text, type = 'info') {
    const el = this.root.querySelector('[data-orders-status]');
    if (!text) {
      el.textContent = '';
      el.className = '';
      return;
    }
    AdminNotificationView.message(el, text, type);
  }

  editorMessage(text, type = 'info') {
    const el = this.root.querySelector('[data-order-edit-status]');
    if (!el) return;
    if (!text) {
      el.textContent = '';
      el.className = '';
      return;
    }
    AdminNotificationView.message(el, text, type);
  }

  busy(value) {
    this.root.querySelectorAll('button, input, select, textarea').forEach((el) => {
      if (el.dataset.keepDisabled === 'true') {
        el.disabled = true;
        return;
      }
      el.disabled = Boolean(value);
    });
  }

  setPagination({ skip, limit, total, count }) {
    const page = Math.floor(skip / limit) + 1;
    const totalPages = Math.max(1, Math.ceil((total || 0) / limit));
    this.root.querySelector('[data-orders-prev]').disabled = skip <= 0;
    this.root.querySelector('[data-orders-next]').disabled = skip + count >= total;
    this.root.querySelector('[data-orders-page-status]').textContent = `Страница ${page} из ${totalPages} (всего: ${total})`;
  }

  renderList(items = [], selectedId = null) {
    const container = this.root.querySelector('[data-orders-list]');
    if (!items.length) {
      container.innerHTML = '<p style="padding:24px;color:#888;">Заказы не найдены</p>';
      return;
    }
    container.innerHTML = `
      <table class="admin-table" style="width:100%;border-collapse:collapse;">
        <thead>
          <tr style="border-bottom:2px solid #233446;text-align:left;">
            <th style="padding:10px;">Номер</th>
            <th style="padding:10px;">Дата</th>
            <th style="padding:10px;">Клиент</th>
            <th style="padding:10px;">Статус</th>
            <th style="padding:10px;">Оплата</th>
            <th style="padding:10px;">Сумма</th>
            <th style="padding:10px;">Трек DHL</th>
          </tr>
        </thead>
        <tbody>
          ${items.map((o) => {
            const isSelected = String(o.id) === String(selectedId);
            const customerLabel = o.customer_account_type === 'b2b' && o.company_name
              ? `${esc(o.company_name)} (${esc(o.customer_name)})`
              : esc(o.customer_name);
            return `
              <tr style="border-bottom:1px solid #1E2D3D;${isSelected ? 'background:rgba(255,255,255,0.04);' : ''}">
                <td data-label="Номер" style="padding:10px;font-weight:600;">
                  <button type="button" class="btn" data-order-detail="${Number(o.id)}">${esc(o.order_number)}</button>
                </td>
                <td data-label="Дата" style="padding:10px;">${esc(formatDateTime(o.created_at))}</td>
                <td data-label="Клиент" style="padding:10px;">
                  ${customerLabel}<br>
                  <small style="color:#888;">${esc(o.customer_email)} · ${esc(String(o.customer_account_type || 'b2c').toUpperCase())}</small>
                </td>
                <td data-label="Статус" style="padding:10px;">${esc(AdminOrderModel.statusLabel(o.status))}${o.is_urgent ? ' · Срочно' : ''}</td>
                <td data-label="Оплата" style="padding:10px;">${esc(AdminOrderModel.paymentStatusLabel(o.payment_status))}</td>
                <td data-label="Сумма" style="padding:10px;font-weight:600;">${esc(AdminOrderModel.formatEur(o.total_eur))}</td>
                <td data-label="Трек DHL" style="padding:10px;">${o.tracking_number ? esc(o.tracking_number) : '—'}</td>
              </tr>
            `;
          }).join('')}
        </tbody>
      </table>
    `;
  }

  clearEditor() {
    this.currentOrder = null;
    this.baseline = '';
    const editor = this.root.querySelector('[data-order-editor]');
    editor.hidden = true;
    editor.innerHTML = '';
  }

  renderEditor(order) {
    this.currentOrder = order;
    const editor = this.root.querySelector('[data-order-editor]');
    const isPaid = order.payment_status === 'paid';
    const ws = order.workshop_address_snapshot;
    const items = Array.isArray(order.items) ? order.items : [];

    editor.hidden = false;
    editor.className = 'admin-card admin-request-card';
    editor.innerHTML = `
      <h2>${esc(order.order_number)}</h2>
      <p>
        ${esc(AdminOrderModel.statusLabel(order.status))} ·
        Оплата: <strong>${esc(AdminOrderModel.paymentStatusLabel(order.payment_status))}</strong> ·
        Создан: ${esc(formatDateTime(order.created_at))}
        ${order.is_urgent ? ' · <strong>Срочное изготовление</strong>' : ''}
        ${order.has_customer_rope ? ' · <strong>Давальческий канат</strong>' : ''}
      </p>

      <div class="admin-fields" style="padding:0;">
        <div>
          <h3>Клиент (${esc(String(order.customer_account_type || 'b2c').toUpperCase())})</h3>
          <p>${esc(order.customer_name)}<br>${esc(order.customer_email)}${order.customer_phone ? `<br>${esc(order.customer_phone)}` : ''}</p>
          ${order.company_name || order.vat_id ? `<p>${esc(order.company_name || '')}${order.vat_id ? `<br>VAT ID: ${esc(order.vat_id)}` : ''}</p>` : ''}
        </div>
        <div>
          <h3>Адрес доставки DHL</h3>
          <p>
            ${esc(order.shipping_street)}<br>
            ${esc(order.shipping_postal_code)} ${esc(order.shipping_city)}, ${esc(order.shipping_country_code)}<br>
            Зона: ${esc(order.shipping_zone_name)} (${esc(order.shipping_zone_code)}) · Вес: ${esc(AdminOrderModel.formatWeight(order.total_weight_g))} · Посылок: ${Number(order.parcels_count) || 0}
          </p>
        </div>
      </div>

      ${ws ? `
        <p><strong>Адрес мастерской (снапшот):</strong> ${esc([ws.name, ws.street, ws.postal_code, ws.city, ws.country].filter(Boolean).join(', '))}${ws.hours ? ` (${esc(ws.hours)})` : ''}</p>
      ` : ''}

      ${order.comment ? `<p style="white-space:pre-wrap"><strong>Комментарий:</strong> ${esc(order.comment)}</p>` : ''}

      <h3>Состав заказа (${items.length})</h3>
      <ul>
        ${items.map((item) => {
          const details = Array.isArray(item.details_snapshot) && item.details_snapshot.length
            ? item.details_snapshot.map((d) => `${esc(d.label)}: ${esc(d.value)}`).join(' · ')
            : '';
          const extras = Array.isArray(item.extras) && item.extras.length
            ? `<br><small>Доп. опции: ${item.extras.map((ex) => `${esc(ex.name_snapshot)} × ${Number(ex.quantity) || 1} (${esc(AdminOrderModel.formatEur(ex.total_eur))})`).join(' · ')}</small>`
            : '';
          return `
            <li style="margin-bottom:8px;">
              <strong>${esc(item.title_snapshot)}</strong> × ${Number(item.quantity) || 1} — ${esc(AdminOrderModel.formatEur(item.total_eur))}
              <small>(${esc(AdminOrderModel.itemTypeLabel(item.item_type))}, ${esc(AdminOrderModel.formatWeight(item.weight_g))})</small>
              ${details ? `<br><small>${details}</small>` : ''}
              ${extras}
            </li>
          `;
        }).join('')}
      </ul>

      <p>
        Товары и услуги: <strong>${esc(AdminOrderModel.formatEur(order.subtotal_eur))}</strong> ·
        Срочность: <strong>${esc(AdminOrderModel.formatEur(order.urgent_surcharge_eur))}</strong> ·
        Доставка: <strong>${esc(AdminOrderModel.formatEur(order.shipping_eur))}</strong> ·
        MwSt. (${esc(order.vat_rate)}%): <strong>${esc(AdminOrderModel.formatEur(order.vat_amount_eur))}</strong> ·
        Итого: <strong>${esc(AdminOrderModel.formatEur(order.total_eur))}</strong>
      </p>

      ${order.paid_at || order.payment_transaction_id ? `
        <p><small>
          Провайдер: ${esc(order.payment_provider || '—')} ·
          Транзакция: ${esc(order.payment_transaction_id || '—')} ·
          Оплачен: ${esc(formatDateTime(order.paid_at))}
        </small></p>
      ` : ''}

      <h3>Управление заказом</h3>
      ${isPaid ? '<p class="admin-editor-hint">Заказ оплачен — финансовые поля заблокированы от изменений.</p>' : ''}
      <form data-order-edit class="product-editor admin-card">
        <div class="admin-fields" style="padding:0;">
          <label class="field">Статус исполнения
            <select class="field__input" name="status" required>
              ${ADMIN_ORDER_STATUSES.map((s) => `<option value="${s.value}" ${order.status === s.value ? 'selected' : ''}>${esc(s.label)}</option>`).join('')}
            </select>
          </label>
          <label class="field">Трек-номер DHL
            <input class="field__input" name="tracking_number" maxlength="100" value="${esc(order.tracking_number || '')}" placeholder="00340434161094042557">
          </label>
          <label class="field">Доставка, €
            <input class="field__input" name="shipping_eur" type="number" min="0" step="0.01" value="${esc(order.shipping_eur)}" ${isPaid ? 'disabled data-keep-disabled="true"' : ''}>
          </label>
          <label class="field">Срочность, €
            <input class="field__input" name="urgent_surcharge_eur" type="number" min="0" step="0.01" value="${esc(order.urgent_surcharge_eur)}" ${isPaid ? 'disabled data-keep-disabled="true"' : ''}>
          </label>
        </div>
        ${order.tracking_url ? `<p><a class="btn btn--ghost" href="${esc(order.tracking_url)}" target="_blank" rel="noopener noreferrer">Открыть трекинг DHL</a></p>` : ''}
        <div class="admin-form-actions">
          <button class="btn btn--primary" type="submit">Сохранить заказ</button>
          <button class="btn btn--ghost" type="button" data-order-cancel>Отменить изменения</button>
        </div>
      </form>
      <p role="status" data-order-edit-status></p>
    `;

    this.baseline = JSON.stringify(this.formValues());
  }
}
