/**
 * Адаптер корзины:
 * - Для авторизованного пользователя (backend-сессия) работает с реальным /cart API.
 * - Для гостя / demo-сессии хранит позиции локально в localStorage, а расчёт доставки
 *   запрашивает у POST /shipping/calculate (с локальным fallback при недоступности API).
 */

import { API_CONFIG } from './config.js';
import { customerAuthApi } from './customerAuthApi.js';
import { createLogger } from '../utils/logger.js';

const log = createLogger('cartApi');

const ITEM_TYPE_TO_KIND = {
  rope_config: 'rope',
  catalog: 'hardware',
  service_loop: 'service',
  service_splice: 'service',
};

const toNum = (value, fallback = 0) => {
  const n = Number(value);
  return Number.isFinite(n) ? n : fallback;
};

const toNullableNum = (value) => {
  if (value === null || value === undefined || value === '') return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
};

function buildCartQuery({ country_code, locale } = {}) {
  const qs = new URLSearchParams();
  if (country_code) qs.set('country_code', String(country_code).trim().toUpperCase());
  if (locale) qs.set('locale', String(locale).trim().toLowerCase());
  const str = qs.toString();
  return str ? `?${str}` : '';
}

function syncCartCount(count) {
  const safeCount = Math.max(0, Math.floor(Number(count) || 0));
  try {
    window.localStorage.setItem(STORAGE_KEYS.cartCount, String(safeCount));
  } catch (err) {
    log.warn('Failed to sync cart count', err);
  }
  window.dispatchEvent(new CustomEvent('rpl:cart-change', { detail: { count: safeCount } }));
}

async function cartRequest(endpoint, { method = 'GET', data = null } = {}) {
  if (customerAuthApi.isBackendSession()) {
    return customerAuthApi.request(endpoint, { method, data, requiresAuth: true });
  }
  const baseUrl = (API_CONFIG.BASE_URL || '/api').replace(/\/$/, '');
  const url = `${baseUrl}${endpoint}`;
  const headers = { Accept: 'application/json' };
  if (/ngrok/i.test(baseUrl)) headers['ngrok-skip-browser-warning'] = 'true';
  let body = null;
  if (data !== null && data !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(data);
  }
  let response;
  try {
    response = await fetch(url, {
      method,
      headers,
      body,
      credentials: 'same-origin',
    });
  } catch (cause) {
    throw Object.assign(new Error('Нет связи с сервером, проверьте подключение к интернету.'), { network: true, cause });
  }
  if (response.status === 204) return null;
  const isJson = response.headers.get('content-type')?.includes('application/json');
  const payload = isJson ? await response.json() : await response.text();
  if (!response.ok) {
    const detail = typeof payload?.detail === 'string' ? payload.detail : '';
    const err = new Error(detail || `Ошибка запроса (${response.status})`);
    err.status = response.status;
    err.data = payload;
    throw err;
  }
  return payload;
}

export function normalizeBackendCartItem(raw) {
  if (!raw) return null;
  return {
    ...raw,
    id: raw.id,
    kind: ITEM_TYPE_TO_KIND[raw.item_type] || raw.kind || 'hardware',
    title: raw.title || '',
    quantity: Math.max(1, Number(raw.quantity) || 1),
    base_cost_eur: toNum(raw.base_cost_eur),
    extras_cost_eur: toNum(raw.extras_cost_eur),
    unit_price_eur: toNum(raw.unit_price_eur),
    total_eur: toNum(raw.total_eur),
    weight_g: Math.max(0, Number(raw.weight_g) || 0),
    is_customer_rope: Boolean(raw.is_customer_rope),
    is_available: raw.is_available !== false,
    unavailable_reason: raw.unavailable_reason || null,
    details: Array.isArray(raw.details) ? raw.details : [],
    extras: Array.isArray(raw.extras)
      ? raw.extras.map((ex) => ({
          ...ex,
          quantity: Math.max(1, Number(ex.quantity) || 1),
          unit_price_eur: toNum(ex.unit_price_eur),
          total_eur: toNum(ex.total_eur),
        }))
      : [],
  };
}

export function normalizeBackendCart(raw) {
  if (!raw) return null;
  const items = Array.isArray(raw.items) ? raw.items.map(normalizeBackendCartItem).filter(Boolean) : [];
  const shippingRaw = raw.shipping_preview;
  const shipping = shippingRaw
    ? {
        ...shippingRaw,
        shipping_eur: toNum(shippingRaw.shipping_eur),
        free_shipping_threshold_eur: toNullableNum(shippingRaw.free_shipping_threshold_eur),
        amount_to_free_shipping_eur: toNullableNum(shippingRaw.amount_to_free_shipping_eur),
        is_estimate: Boolean(raw.is_shipping_estimated),
      }
    : null;
  const totalQuantity = raw.total_quantity ?? items.reduce((sum, item) => sum + item.quantity, 0);
  return {
    ...raw,
    is_guest: Boolean(raw.is_guest),
    is_urgent: Boolean(raw.is_urgent),
    items_count: raw.items_count ?? items.length,
    total_quantity: totalQuantity,
    total_splices: Math.max(0, Number(raw.total_splices) || 0),
    urgent_max_splices: raw.urgent_max_splices ?? null,
    has_customer_rope: Boolean(raw.has_customer_rope),
    is_shipping_estimated: Boolean(raw.is_shipping_estimated),
    has_unavailable_items: Boolean(raw.has_unavailable_items),
    has_missing_weights: Boolean(raw.has_missing_weights),
    subtotal_eur: toNum(raw.subtotal_eur),
    urgent_surcharge_eur: toNum(raw.urgent_surcharge_eur),
    total_eur: toNum(raw.total_eur),
    vat_rate: toNum(raw.vat_rate),
    vat_amount_eur: toNum(raw.vat_amount_eur),
    vat_note: raw.vat_note || null,
    total_weight_g: Math.max(0, Number(raw.total_weight_g) || 0),
    shipping_preview: shipping,
    items,
  };
}

const STORAGE_KEYS = {
  items: 'rpl_cart_items_v1',
  cartCount: 'rpl_cart_count',
};

const FALLBACK_PACKAGING_WEIGHT_G = 350;

export const DEMO_CART_ITEMS = [
  {
    id: 'demo-rope-1',
    kind: 'rope',
    title: 'Dyneema SK78 Race Фал',
    quantity: 1,
    unit_price_eur: 231.9,
    weight_g: 2680,
    swatch_hex: '#1E3A5F',
    is_customer_rope: false,
    details: [
      { label: 'Диаметр', value: '10 мм' },
      { label: 'Длина', value: '24 м' },
      { label: 'Цвет', value: 'Тёмно-синий' },
      { label: 'Конец A', value: 'Огон (петля) с коушем' },
      { label: 'Конец B', value: 'Терморез и оплётка' },
    ],
  },
  {
    id: 'demo-hardware-1',
    kind: 'hardware',
    title: 'Мягкая скоба Soft Shackle Pro 8 мм',
    quantity: 2,
    unit_price_eur: 18.25,
    weight_g: 80,
    swatch_hex: '#4B5563',
    is_customer_rope: false,
    details: [
      { label: 'Вариант', value: '8 мм · 18 см' },
      { label: 'Цвет', value: 'Графитовый' },
    ],
  },
  {
    id: 'demo-service-1',
    kind: 'service',
    title: 'Сращивание петли (огон) на вашем канате',
    quantity: 1,
    unit_price_eur: 49.0,
    weight_g: 0,
    swatch_hex: '#6366F1',
    is_customer_rope: true,
    details: [
      { label: 'Материал', value: 'Полиэстер с оплёткой' },
      { label: 'Диаметр', value: '12 мм' },
      { label: 'Размер петли', value: '20 см' },
    ],
  },
];

function cloneItems(items) {
  return items.map((item) => ({
    ...item,
    details: Array.isArray(item.details) ? item.details.map((d) => ({ ...d })) : [],
  }));
}

function readRawItems() {
  try {
    return window.localStorage.getItem(STORAGE_KEYS.items);
  } catch (err) {
    log.warn('Failed to read cart items', err);
    return null;
  }
}

function writeItems(items) {
  const safe = Array.isArray(items) ? items : [];
  const count = safe.reduce((sum, item) => sum + Math.max(0, Number(item.quantity) || 0), 0);
  try {
    window.localStorage.setItem(STORAGE_KEYS.items, JSON.stringify(safe));
    window.localStorage.setItem(STORAGE_KEYS.cartCount, String(count));
  } catch (err) {
    log.warn('Failed to write cart items', err);
  }
  window.dispatchEvent(new CustomEvent('rpl:cart-change', { detail: { count } }));
  return safe;
}

function fallbackCalculateShipping({ country_code, weight_g, subtotal_eur }) {
  const code = String(country_code || 'DE').toUpperCase();
  const isDE = code === 'DE';
  const itemsWeight = Math.max(0, Math.round(Number(weight_g) || 0));
  const totalWeight = itemsWeight > 0 ? itemsWeight + FALLBACK_PACKAGING_WEIGHT_G : 0;
  const subtotal = Math.max(0, Number(subtotal_eur) || 0);
  const threshold = isDE ? 500 : 750;
  const freeApplied = subtotal >= threshold;

  const tariffs = isDE
    ? [
        { max: 2000, price: 6.9 },
        { max: 5000, price: 9.9 },
        { max: 10000, price: 14.9 },
        { max: 31500, price: 19.9 },
      ]
    : [
        { max: 2000, price: 14.9 },
        { max: 5000, price: 19.9 },
        { max: 10000, price: 26.9 },
        { max: 31500, price: 34.9 },
      ];

  let shippingEur = 0;
  let parcelsCount = 0;
  if (!freeApplied && totalWeight > 0) {
    const maxSingle = tariffs[tariffs.length - 1].max;
    parcelsCount = Math.max(1, Math.ceil(totalWeight / maxSingle));
    const perParcel = totalWeight / parcelsCount;
    const match = tariffs.find((t) => perParcel <= t.max) || tariffs[tariffs.length - 1];
    shippingEur = Number((match.price * parcelsCount).toFixed(2));
  } else if (totalWeight > 0) {
    parcelsCount = Math.max(1, Math.ceil(totalWeight / 31500));
  }

  return {
    country_code: code,
    zone_code: isDE ? 'DE' : 'EU',
    zone_name: isDE ? 'Deutschland' : 'EU',
    items_weight_g: itemsWeight,
    packaging_weight_g: totalWeight - itemsWeight,
    total_weight_g: totalWeight,
    parcels_count: parcelsCount,
    shipping_eur: shippingEur,
    free_shipping_applied: freeApplied,
    free_shipping_threshold_eur: threshold,
    amount_to_free_shipping_eur: freeApplied ? 0 : Number((threshold - subtotal).toFixed(2)),
    is_estimate: true,
  };
}

export const cartApi = {
  getItems() {
    const raw = readRawItems();
    if (raw === null) {
      return writeItems(cloneItems(DEMO_CART_ITEMS));
    }
    try {
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : [];
    } catch (err) {
      log.warn('Corrupted cart storage, resetting to demo items', err);
      return writeItems(cloneItems(DEMO_CART_ITEMS));
    }
  },

  getCount() {
    return this.getItems().reduce((sum, item) => sum + Math.max(0, Number(item.quantity) || 0), 0);
  },

  updateQuantity(id, quantity) {
    const nextQty = Math.max(1, Math.min(99, Math.floor(Number(quantity) || 1)));
    const items = this.getItems().map((item) =>
      item.id === id ? { ...item, quantity: nextQty } : item
    );
    return writeItems(items);
  },

  removeItem(id) {
    const items = this.getItems().filter((item) => item.id !== id);
    return writeItems(items);
  },

  clear() {
    return writeItems([]);
  },

  seedDemo() {
    return writeItems(cloneItems(DEMO_CART_ITEMS));
  },

  resetLocalCount() {
    syncCartCount(0);
  },

  async fetchCart({ country_code, locale } = {}) {
    const res = await cartRequest(
      `${API_CONFIG.ENDPOINTS.CART}${buildCartQuery({ country_code, locale })}`,
    );
    const normalized = normalizeBackendCart(res);
    syncCartCount(normalized?.total_quantity ?? 0);
    return normalized;
  },

  async fetchCount() {
    try {
      const res = await cartRequest(API_CONFIG.ENDPOINTS.CART_COUNT);
      const count = Math.max(0, Math.floor(Number(res?.total_quantity) || 0));
      syncCartCount(count);
      return count;
    } catch (err) {
      log.warn('Failed to fetch server cart count', err);
      return this.getCount();
    }
  },

  async addItem(itemPayload, opts = {}) {
    const res = await cartRequest(
      `${API_CONFIG.ENDPOINTS.CART_ITEMS}${buildCartQuery(opts)}`,
      { method: 'POST', data: itemPayload },
    );
    const normalized = normalizeBackendCart(res);
    syncCartCount(normalized?.total_quantity ?? 0);
    return normalized;
  },

  async mergeCart(opts = {}) {
    if (!customerAuthApi.isBackendSession()) return null;
    const res = await cartRequest(
      `${API_CONFIG.ENDPOINTS.CART_MERGE}${buildCartQuery(opts)}`,
      { method: 'POST', data: { items: [] } },
    );
    const normalized = normalizeBackendCart(res);
    syncCartCount(normalized?.total_quantity ?? 0);
    return normalized;
  },

  async updateQuantityBackend(itemId, quantity, opts = {}) {
    const nextQty = Math.max(1, Math.min(10000, Math.floor(Number(quantity) || 1)));
    const res = await cartRequest(
      `${API_CONFIG.ENDPOINTS.CART_ITEM_DETAIL(itemId)}${buildCartQuery(opts)}`,
      { method: 'PATCH', data: { quantity: nextQty } },
    );
    const normalized = normalizeBackendCart(res);
    syncCartCount(normalized?.total_quantity ?? 0);
    return normalized;
  },

  async removeItemBackend(itemId, opts = {}) {
    const res = await cartRequest(
      `${API_CONFIG.ENDPOINTS.CART_ITEM_DETAIL(itemId)}${buildCartQuery(opts)}`,
      { method: 'DELETE' },
    );
    const normalized = normalizeBackendCart(res);
    syncCartCount(normalized?.total_quantity ?? 0);
    return normalized;
  },

  async clearBackend(opts = {}) {
    const res = await cartRequest(
      `${API_CONFIG.ENDPOINTS.CART}${buildCartQuery(opts)}`,
      { method: 'DELETE' },
    );
    const normalized = normalizeBackendCart(res);
    syncCartCount(normalized?.total_quantity ?? 0);
    return normalized;
  },

  async setUrgentBackend(is_urgent, opts = {}) {
    const res = await cartRequest(
      `${API_CONFIG.ENDPOINTS.CART}${buildCartQuery(opts)}`,
      { method: 'PATCH', data: { is_urgent: Boolean(is_urgent) } },
    );
    const normalized = normalizeBackendCart(res);
    syncCartCount(normalized?.total_quantity ?? 0);
    return normalized;
  },

  async calculateShipping({ country_code, weight_g, subtotal_eur }) {
    const payload = {
      country_code: String(country_code || 'DE').toUpperCase(),
      weight_g: Math.max(0, Math.round(Number(weight_g) || 0)),
      subtotal_eur: Number(Math.max(0, Number(subtotal_eur) || 0).toFixed(2)),
    };

    try {
      const url = `${API_CONFIG.BASE_URL.replace(/\/$/, '')}/shipping/calculate`;
      const response = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      const data = await response.json();
      return {
        ...data,
        shipping_eur: Number(data.shipping_eur || 0),
        free_shipping_threshold_eur: data.free_shipping_threshold_eur != null ? Number(data.free_shipping_threshold_eur) : null,
        amount_to_free_shipping_eur: data.amount_to_free_shipping_eur != null ? Number(data.amount_to_free_shipping_eur) : null,
        is_estimate: false,
      };
    } catch (err) {
      log.warn('Falling back to local DHL shipping estimate', err);
      return fallbackCalculateShipping(payload);
    }
  },
};
