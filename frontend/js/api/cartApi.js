/**
 * Временный клиентский адаптер корзины (localStorage).
 * Пока на бэкенде нет модуля /cart и /orders, позиции хранятся локально,
 * а расчёт доставки запрашивается у реального POST /shipping/calculate
 * (с локальным fallback при недоступности API).
 */

import { API_CONFIG } from './config.js';
import { createLogger } from '../utils/logger.js';

const log = createLogger('cartApi');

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
