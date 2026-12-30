/**
 * DOM-free модель для раздела «Заказы» в панели администратора.
 * Можно тестировать напрямую в Node.
 */

export const ADMIN_ORDER_STATUSES = [
  { value: 'new', label: 'Новый' },
  { value: 'in_progress', label: 'В работе' },
  { value: 'confirmed', label: 'Подтверждён' },
  { value: 'shipped', label: 'Отправлен' },
  { value: 'completed', label: 'Завершён' },
  { value: 'cancelled', label: 'Отменён' },
];

export const ADMIN_PAYMENT_STATUSES = [
  { value: 'pending', label: 'Ожидает оплаты' },
  { value: 'paid', label: 'Оплачен' },
  { value: 'failed', label: 'Ошибка оплаты' },
  { value: 'cancelled', label: 'Отменён' },
  { value: 'refunded', label: 'Возвращён' },
];

export const ADMIN_ORDER_ITEM_TYPES = {
  rope_config: 'Канат с заделками',
  catalog: 'Товар каталога',
  service_loop: 'Услуга: петли',
  service_splice: 'Услуга: сращивание',
};

const ORDER_STATUS_LABEL = Object.fromEntries(ADMIN_ORDER_STATUSES.map((s) => [s.value, s.label]));
const PAYMENT_STATUS_LABEL = Object.fromEntries(ADMIN_PAYMENT_STATUSES.map((s) => [s.value, s.label]));

const round2 = (value) => Math.round((Number(value) || 0) * 100) / 100;

function parseMoney(raw, label) {
  const normalized = String(raw ?? '').trim().replace(',', '.');
  if (!normalized) throw new Error(`Укажите сумму для поля «${label}».`);
  const num = Number(normalized);
  if (!Number.isFinite(num) || num < 0) {
    throw new Error(`Поле «${label}» должно быть неотрицательным числом.`);
  }
  return round2(num);
}

export class AdminOrderModel {
  static statusLabel(status) {
    return ORDER_STATUS_LABEL[status] || status || '—';
  }

  static paymentStatusLabel(status) {
    return PAYMENT_STATUS_LABEL[status] || status || '—';
  }

  static itemTypeLabel(itemType) {
    return ADMIN_ORDER_ITEM_TYPES[itemType] || itemType || '—';
  }

  static formatEur(value) {
    const num = Number(value) || 0;
    return `${num.toFixed(2).replace('.', ',')} €`;
  }

  static formatWeight(grams) {
    const g = Math.max(0, Math.round(Number(grams) || 0));
    if (g >= 1000) return `${(g / 1000).toFixed(2).replace('.', ',')} кг`;
    return `${g} г`;
  }

  static listParams(filters = {}, { skip = 0, limit = 50 } = {}) {
    const params = {
      skip: Math.max(0, Math.floor(Number(skip) || 0)),
      limit: Math.max(1, Math.min(100, Math.floor(Number(limit) || 50))),
    };
    const textKeys = ['search', 'status', 'payment_status', 'customer_account_type', 'sort_by', 'sort_order', 'order_number', 'email'];
    for (const key of textKeys) {
      const value = String(filters[key] ?? '').trim();
      if (value) params[key] = value;
    }
    if (filters.is_urgent === 'true' || filters.is_urgent === true) params.is_urgent = 'true';
    else if (filters.is_urgent === 'false' || filters.is_urgent === false) params.is_urgent = 'false';

    if (filters.has_customer_rope === 'true' || filters.has_customer_rope === true) params.has_customer_rope = 'true';
    else if (filters.has_customer_rope === 'false' || filters.has_customer_rope === false) params.has_customer_rope = 'false';
    return params;
  }

  static updatePayload(values = {}, order = {}) {
    const payload = {};
    const isPaid = order?.payment_status === 'paid';

    if (values.status && values.status !== order.status) {
      payload.status = values.status;
    }

    if ('tracking_number' in values) {
      const nextTracking = String(values.tracking_number ?? '').trim() || null;
      const prevTracking = String(order.tracking_number ?? '').trim() || null;
      if (nextTracking !== prevTracking) {
        payload.tracking_number = nextTracking;
      }
    }

    if (!isPaid) {
      const prevShipping = round2(order.shipping_eur);
      const prevUrgent = round2(order.urgent_surcharge_eur);
      const subtotal = round2(order.subtotal_eur);

      const nextShipping = 'shipping_eur' in values
        ? parseMoney(values.shipping_eur, 'Доставка, €')
        : prevShipping;
      const nextUrgent = 'urgent_surcharge_eur' in values
        ? parseMoney(values.urgent_surcharge_eur, 'Срочность, €')
        : prevUrgent;

      if (nextShipping !== prevShipping) {
        payload.shipping_eur = nextShipping.toFixed(2);
      }
      if (nextUrgent !== prevUrgent) {
        payload.urgent_surcharge_eur = nextUrgent.toFixed(2);
      }
      if ('shipping_eur' in payload || 'urgent_surcharge_eur' in payload) {
        payload.total_eur = round2(subtotal + nextUrgent + nextShipping).toFixed(2);
      }
    }

    return payload;
  }

  static statusPayload(status, trackingNumber) {
    const payload = { status };
    if (trackingNumber !== undefined) {
      payload.tracking_number = String(trackingNumber ?? '').trim() || null;
    }
    return payload;
  }
}
