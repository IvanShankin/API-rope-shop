/**
 * Адаптер клиентской авторизации, профиля и заказов (B2C / B2B).
 * Отдельно от админского authApi.js — не использует и не перезаписывает admin_token.
 *
 * Пока бэкенд для Этапа 2 находится в разработке, используется локальное demo/mock-хранилище
 * в localStorage (USE_MOCK_SHOP_API = true). Когда реальные эндпоинты будут готовы,
 * достаточно переключить флаг и реализовать запросы через apiClient.
 */

import { API_CONFIG } from './config.js';
import { createLogger } from '../utils/logger.js';

const log = createLogger('customerAuthApi');

export const USE_MOCK_SHOP_API = true;

const STORAGE_KEYS = {
  session: 'rpl_customer_session_v1',
  accessToken: 'rpl_customer_access_token_v1',
  refreshToken: 'rpl_customer_refresh_token_v1',
  users: 'rpl_customer_users_v1',
  orders: 'rpl_customer_orders_v1',
  resetTokens: 'rpl_customer_reset_tokens_v1',
  cartCount: 'rpl_cart_count',
};

export const WORKSHOP_ADDRESS = {
  name: 'Rope-Pro-Line Spleiße Atelier',
  street: 'Musterstraße 12',
  postal_code: '20457',
  city: 'Hamburg',
  country: 'Deutschland',
  hours: 'Mo–Fr, 09:00–17:00',
};

export const EU_COUNTRIES = [
  { code: 'DE', label: 'Германия' },
  { code: 'AT', label: 'Австрия' },
  { code: 'BE', label: 'Бельгия' },
  { code: 'BG', label: 'Болгария' },
  { code: 'HR', label: 'Хорватия' },
  { code: 'CY', label: 'Кипр' },
  { code: 'CZ', label: 'Чехия' },
  { code: 'DK', label: 'Дания' },
  { code: 'EE', label: 'Эстония' },
  { code: 'FI', label: 'Финляндия' },
  { code: 'FR', label: 'Франция' },
  { code: 'GR', label: 'Греция' },
  { code: 'HU', label: 'Венгрия' },
  { code: 'IE', label: 'Ирландия' },
  { code: 'IT', label: 'Италия' },
  { code: 'LV', label: 'Латвия' },
  { code: 'LT', label: 'Литва' },
  { code: 'LU', label: 'Люксембург' },
  { code: 'MT', label: 'Мальта' },
  { code: 'NL', label: 'Нидерланды' },
  { code: 'PL', label: 'Польша' },
  { code: 'PT', label: 'Португалия' },
  { code: 'RO', label: 'Румыния' },
  { code: 'SK', label: 'Словакия' },
  { code: 'SI', label: 'Словения' },
  { code: 'ES', label: 'Испания' },
  { code: 'SE', label: 'Швеция' },
];

export const ORDER_STATUS_META = {
  new: { label: 'Новый', tone: 'info' },
  in_progress: { label: 'В работе', tone: 'progress' },
  confirmed: { label: 'Подтверждён', tone: 'info' },
  shipped: { label: 'Отправлен', tone: 'success' },
  completed: { label: 'Завершён', tone: 'success' },
  cancelled: { label: 'Отменён', tone: 'danger' },
};

export const PAYMENT_STATUS_META = {
  pending: { label: 'Ожидает оплаты', tone: 'warning' },
  unpaid: { label: 'Ожидает оплаты', tone: 'warning' },
  paid: { label: 'Оплачен', tone: 'success' },
  failed: { label: 'Ошибка оплаты', tone: 'danger' },
  cancelled: { label: 'Отменён', tone: 'danger' },
  refunded: { label: 'Возвращён', tone: 'info' },
};

const safeStorage = {
  get(key) {
    try {
      const raw = window.localStorage.getItem(key);
      return raw ? JSON.parse(raw) : null;
    } catch (err) {
      log.warn(`Failed to read localStorage key "${key}"`, err);
      return null;
    }
  },
  set(key, value) {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch (err) {
      log.warn(`Failed to write localStorage key "${key}"`, err);
    }
  },
  remove(key) {
    try {
      window.localStorage.removeItem(key);
    } catch (err) {
      log.warn(`Failed to remove localStorage key "${key}"`, err);
    }
  },
};

const normalizeEmail = (email) => String(email || '').trim().toLowerCase();

const isValidEmail = (email) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizeEmail(email));

const clone = (value) => JSON.parse(JSON.stringify(value));

const wait = (ms = 180) => new Promise((resolve) => setTimeout(resolve, ms));

const sanitizeUser = (user) => {
  if (!user) return null;
  const { password_hash: _ignored, ...rest } = user;
  return clone(rest);
};

// Простой демонстрационный хэш только для mock-режима в localStorage
const demoHash = (str) => {
  let h = 5381;
  const s = `rpl:${String(str)}`;
  for (let i = 0; i < s.length; i += 1) {
    h = ((h << 5) + h + s.charCodeAt(i)) >>> 0;
  }
  return `demo_${h.toString(16)}`;
};

function createDemoUsers() {
  return [
    {
      id: 'demo-b2c-1',
      account_type: 'b2c',
      email: 'anna.mueller@example.de',
      password_hash: demoHash('demo1234'),
      full_name: 'Анна Мюллер',
      phone: '+49 170 4829104',
      address: {
        country_code: 'DE',
        city: 'Hamburg',
        postal_code: '20457',
        street: 'Am Kaiserkai 18',
      },
      company: {
        company_name: '',
        vat_id: '',
        company_phone: '',
        company_website: '',
      },
      created_at: '2026-10-12T09:15:00Z',
    },
    {
      id: 'demo-b2b-1',
      account_type: 'b2b',
      email: 'einkauf@nordsee-yachting.de',
      password_hash: demoHash('demo1234'),
      full_name: 'Маркус Вебер',
      phone: '+49 40 5550192',
      address: {
        country_code: 'DE',
        city: 'Kiel',
        postal_code: '24103',
        street: 'Werftstraße 42',
      },
      company: {
        company_name: 'Nordsee Yachting GmbH',
        vat_id: 'DE318492051',
        company_phone: '+49 40 5550100',
        company_website: 'https://nordsee-yachting.de',
      },
      created_at: '2026-09-03T14:22:00Z',
    },
  ];
}

function buildSeedOrdersForUser(user) {
  const isB2B = user.account_type === 'b2b';
  const recipient = isB2B && user.company?.company_name
    ? user.company.company_name
    : (user.full_name || user.email);
  const address = {
    recipient,
    email: user.email,
    phone: user.phone || user.company?.company_phone || '+49 40 5550192',
    country_code: user.address?.country_code || 'DE',
    city: user.address?.city || 'Hamburg',
    postal_code: user.address?.postal_code || '20457',
    street: user.address?.street || 'Am Kaiserkai 18',
  };

  return [
    {
      order_number: 'RPL-2026-0148',
      user_id: user.id,
      created_at: '2026-12-27T11:40:00Z',
      status: 'new',
      payment_status: 'unpaid',
      payment_provider: 'Stripe Checkout',
      transaction_id: null,
      paid_at: null,
      is_urgent: true,
      has_customer_rope: false,
      weight_g: 2840,
      subtotal_eur: 268.40,
      shipping_eur: 9.90,
      vat_rate: 19,
      vat_amount_eur: 44.43,
      total_eur: 278.30,
      free_shipping_threshold_eur: 500,
      tracking_number: null,
      tracking_url: null,
      comment: 'Пожалуйста, упакуйте в одну бухту с маркировкой длины.',
      shipping_address: address,
      items: [
        {
          id: 'item-1',
          kind: 'rope',
          title: 'Dyneema SK78 Race Фал',
          quantity: 1,
          unit_price_eur: 231.90,
          total_eur: 231.90,
          weight_g: 2680,
          details: [
            { label: 'Диаметр', value: '10 мм' },
            { label: 'Длина', value: '24 м' },
            { label: 'Цвет', value: 'Тёмно-синий' },
            { label: 'Конец A', value: 'Огон (петля) с коушем' },
            { label: 'Конец B', value: 'Терморез и оплётка' },
            { label: 'Срочность', value: 'Да (+1 заделка)' },
          ],
        },
        {
          id: 'item-2',
          kind: 'hardware',
          title: 'Мягкая скоба Soft Shackle Pro 8 мм',
          quantity: 2,
          unit_price_eur: 18.25,
          total_eur: 36.50,
          weight_g: 160,
          details: [
            { label: 'Вариант', value: '8 мм · 18 см' },
            { label: 'Цвет', value: 'Графитовый' },
          ],
        },
      ],
    },
    {
      order_number: 'RPL-2026-0142',
      user_id: user.id,
      created_at: '2026-12-19T08:12:00Z',
      status: 'shipped',
      payment_status: 'paid',
      payment_provider: 'Stripe Checkout',
      transaction_id: 'cs_live_b1R8k9X2pLq4mN7v',
      paid_at: '2026-12-19T08:14:32Z',
      is_urgent: false,
      has_customer_rope: false,
      weight_g: 6420,
      subtotal_eur: 584.00,
      shipping_eur: 0,
      vat_rate: 19,
      vat_amount_eur: 93.24,
      total_eur: 584.00,
      free_shipping_threshold_eur: 500,
      tracking_number: '00340434161094042557',
      tracking_url: 'https://www.dhl.de/de/privatkunden/pakete-empfangen/verfolgen.html?piececode=00340434161094042557',
      comment: 'Доставка в будние дни до 16:00.',
      shipping_address: address,
      items: [
        {
          id: 'item-3',
          kind: 'rope',
          title: 'Швартовый полиэстеровый канат DockLine',
          quantity: 2,
          unit_price_eur: 292.00,
          total_eur: 584.00,
          weight_g: 6420,
          details: [
            { label: 'Диаметр', value: '16 мм' },
            { label: 'Длина', value: '18 м (каждый)' },
            { label: 'Цвет', value: 'Морской синий' },
            { label: 'Конец A', value: 'Усиленный огон 40 см' },
            { label: 'Конец B', value: 'Заплетка конца' },
            { label: 'Доп. опция', value: 'Защитный рукав 1,5 м' },
          ],
        },
      ],
    },
    {
      order_number: 'RPL-2026-0135',
      user_id: user.id,
      created_at: '2026-12-08T16:05:00Z',
      status: 'in_progress',
      payment_status: 'paid',
      payment_provider: 'Stripe Checkout',
      transaction_id: 'cs_live_a9T2m4V8zKw1yP3c',
      paid_at: '2026-12-08T16:07:19Z',
      is_urgent: false,
      has_customer_rope: true,
      workshop_address: WORKSHOP_ADDRESS,
      weight_g: 1500,
      subtotal_eur: 96.00,
      shipping_eur: 6.99,
      vat_rate: 19,
      vat_amount_eur: 16.44,
      total_eur: 102.99,
      free_shipping_threshold_eur: 500,
      tracking_number: null,
      tracking_url: null,
      comment: 'Давальческий канат отправляю курьером DHL 10 декабря.',
      shipping_address: address,
      items: [
        {
          id: 'item-4',
          kind: 'service',
          title: 'Услуга «Только петли» (давальческий канат)',
          quantity: 2,
          unit_price_eur: 48.00,
          total_eur: 96.00,
          weight_g: 1500,
          details: [
            { label: 'Тип услуги', value: 'Изготовление огонов' },
            { label: 'Диаметр каната', value: '12 мм' },
            { label: 'Материал', value: 'Плетёный полиэстер с сердечником' },
            { label: 'Примечание', value: 'Обратная доставка DHL после выполнения' },
          ],
        },
      ],
    },
  ];
}

function getUsersStore() {
  const existing = safeStorage.get(STORAGE_KEYS.users);
  if (Array.isArray(existing) && existing.length) return existing;
  const seeded = createDemoUsers();
  safeStorage.set(STORAGE_KEYS.users, seeded);
  return seeded;
}

function saveUsersStore(users) {
  safeStorage.set(STORAGE_KEYS.users, users);
}

function getOrdersStoreForUser(user) {
  const all = safeStorage.get(STORAGE_KEYS.orders);
  const map = all && typeof all === 'object' ? all : {};
  if (!Array.isArray(map[user.id])) {
    map[user.id] = buildSeedOrdersForUser(user);
    safeStorage.set(STORAGE_KEYS.orders, map);
  }
  return map;
}

function getRawStorageItem(key) {
  try {
    return window.localStorage.getItem(key);
  } catch (err) {
    log.warn(`Failed to read localStorage key "${key}"`, err);
    return null;
  }
}

function setRawStorageItem(key, value) {
  try {
    window.localStorage.setItem(key, value);
  } catch (err) {
    log.warn(`Failed to write localStorage key "${key}"`, err);
  }
}

function getCustomerAccessToken() {
  return getRawStorageItem(STORAGE_KEYS.accessToken);
}

function getCustomerRefreshToken() {
  return getRawStorageItem(STORAGE_KEYS.refreshToken);
}

function setCustomerTokens(accessToken, refreshToken) {
  if (accessToken) setRawStorageItem(STORAGE_KEYS.accessToken, accessToken);
  if (refreshToken) setRawStorageItem(STORAGE_KEYS.refreshToken, refreshToken);
}

function clearCustomerTokens() {
  safeStorage.remove(STORAGE_KEYS.accessToken);
  safeStorage.remove(STORAGE_KEYS.refreshToken);
}

function isJwtExpiringSoon(token) {
  if (!token || typeof token !== 'string') return false;
  try {
    const part = token.split('.')[1];
    if (!part) return false;
    const base64 = part.replace(/-/g, '+').replace(/_/g, '/');
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), '=');
    const { exp } = JSON.parse(atob(padded));
    return typeof exp === 'number' && exp * 1000 <= Date.now() + 30000;
  } catch {
    return false;
  }
}

function normalizeBackendUser(raw, provider) {
  if (!raw) return null;
  const currentSession = safeStorage.get(STORAGE_KEYS.session);
  const resolvedProvider = provider || currentSession?.user?.provider || 'email';
  return {
    id: raw.id,
    account_type: raw.account_type === 'b2b' ? 'b2b' : 'b2c',
    role: raw.role || 'user',
    email: raw.email || '',
    username: raw.username ?? null,
    full_name: raw.full_name || '',
    phone: raw.phone || '',
    preferred_language: raw.preferred_language || null,
    email_verified: Boolean(raw.email_verified),
    has_password: typeof raw.has_password === 'boolean' ? raw.has_password : resolvedProvider !== 'google',
    google_linked: typeof raw.google_linked === 'boolean' ? raw.google_linked : resolvedProvider === 'google',
    address: {
      country_code: raw.default_country_code || 'DE',
      city: raw.default_city || '',
      postal_code: raw.default_postal_code || '',
      street: raw.default_street || '',
    },
    company: {
      company_name: raw.company_name || '',
      vat_id: raw.vat_id || '',
      company_phone: raw.company_phone || '',
      company_website: raw.company_website || '',
      company_info: raw.company_info || '',
    },
    provider: resolvedProvider,
    auth_source: 'backend',
    created_at: raw.created_at || new Date().toISOString(),
    last_login_at: raw.last_login_at || null,
  };
}

function emitAuthChange(user) {
  window.dispatchEvent(new CustomEvent('rpl:auth-change', { detail: { user: sanitizeUser(user) } }));
}

function saveSession(user) {
  const clean = sanitizeUser(user);
  safeStorage.set(STORAGE_KEYS.session, { user_id: clean.id, user: clean, created_at: new Date().toISOString() });
  emitAuthChange(clean);
  return clean;
}

function saveBackendSession({ access_token, refresh_token, user, provider }) {
  if (access_token || refresh_token) {
    setCustomerTokens(access_token, refresh_token);
  }
  const clean = sanitizeUser(normalizeBackendUser(user, provider));
  safeStorage.set(STORAGE_KEYS.session, {
    user_id: clean.id,
    user: clean,
    auth_source: 'backend',
    created_at: new Date().toISOString(),
  });
  emitAuthChange(clean);
  return clean;
}

function clearCustomerSession() {
  safeStorage.remove(STORAGE_KEYS.session);
  clearCustomerTokens();
  emitAuthChange(null);
}

function extractValidationFieldNames(body) {
  const list = Array.isArray(body?.errors)
    ? body.errors
    : (Array.isArray(body?.detail) ? body.detail : []);
  return list
    .map((item) => (Array.isArray(item?.loc) ? item.loc.map(String) : []))
    .flat()
    .filter((part) => part && part !== 'body')
    .map((part) => part.toLowerCase());
}

function customerErrorMessage(status, body, { requiresAuth = false } = {}) {
  const detail = typeof body?.detail === 'string' ? body.detail : '';
  const detailLower = detail.toLowerCase();

  if (status === 422) {
    const fields = extractValidationFieldNames(body);
    if (fields.includes('email')) return 'Укажите корректный e-mail.';
    if (fields.includes('password') || fields.includes('new_password')) {
      return 'Пароль должен содержать не менее 8 символов.';
    }
    return 'Проверьте заполнение полей.';
  }
  if (status === 429) return 'Слишком много попыток. Попробуйте позже.';
  if (status === 401) {
    if (!requiresAuth && detailLower.includes('invalid credentials')) {
      return 'Неверный e-mail или пароль.';
    }
    return 'Сессия истекла. Войдите заново.';
  }
  if (status === 403) {
    if (detailLower.includes('inactive')) {
      return 'Ваш аккаунт деактивирован. Обратитесь в поддержку.';
    }
    return detail || 'Недостаточно прав для этого действия.';
  }
  if (status === 409) {
    if (detailLower.includes('user already exists')) {
      return 'Аккаунт с таким e-mail уже существует.';
    }
    return detail || 'Конфликт данных.';
  }
  if (status === 400) {
    if (detailLower.includes('invalid or expired password reset token')) {
      return 'Ссылка для сброса пароля недействительна или истекла.';
    }
    if (detailLower.includes('incorrect current password')) {
      return 'Текущий пароль указан неверно.';
    }
    if (detailLower.includes('captcha verification failed')) {
      return 'Не удалось пройти проверку безопасности. Попробуйте ещё раз.';
    }
    return detail || 'Проверьте заполнение полей.';
  }
  if (status === 404) return detail || 'Запись не найдена.';
  if (status >= 500) return 'Ошибка на сервере, попробуйте позже.';
  return detail || `Ошибка запроса (${status})`;
}

let refreshingCustomer = null;

async function renewCustomerSession() {
  if (!refreshingCustomer) {
    const refreshToken = getCustomerRefreshToken();
    refreshingCustomer = (async () => {
      if (!refreshToken) {
        throw Object.assign(new Error('Сессия истекла. Войдите заново.'), { status: 401, sessionExpired: true });
      }
      const tokens = await customerRequest(API_CONFIG.ENDPOINTS.AUTH_REFRESH, {
        method: 'POST',
        data: { refresh_token: refreshToken },
        retried: true,
      });
      if (!tokens?.access_token || !tokens?.refresh_token) {
        throw new Error('Сервер не вернул обновлённую сессию.');
      }
      setCustomerTokens(tokens.access_token, tokens.refresh_token);
    })()
      .catch((error) => {
        log.warn('Customer session refresh failed', { status: error?.status, message: error?.message });
        if ([401, 403, 404].includes(error?.status)) {
          clearCustomerSession();
          throw Object.assign(new Error('Сессия истекла. Войдите заново.'), { status: 401, sessionExpired: true });
        }
        throw error;
      })
      .finally(() => {
        refreshingCustomer = null;
      });
  }
  return refreshingCustomer;
}

const ITEM_TYPE_TO_KIND = {
  rope_config: 'rope',
  catalog: 'hardware',
  service_loop: 'service',
  service_splice: 'service',
};

const toNumber = (value, fallback = 0) => {
  const n = Number(value);
  return Number.isFinite(n) ? n : fallback;
};

const toNullableNumber = (value) => {
  if (value === null || value === undefined || value === '') return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
};

export function normalizeBackendOrderItem(raw) {
  if (!raw) return null;
  return {
    ...raw,
    kind: ITEM_TYPE_TO_KIND[raw.item_type] || raw.kind || 'hardware',
    title: raw.title_snapshot ?? raw.title ?? '',
    image_url: raw.image_url_snapshot ?? raw.image_url ?? null,
    quantity: Math.max(1, Number(raw.quantity) || 1),
    base_cost_eur: toNumber(raw.base_cost_eur),
    extras_cost_eur: toNumber(raw.extras_cost_eur),
    unit_price_eur: toNumber(raw.unit_price_eur),
    total_eur: toNumber(raw.total_eur),
    weight_g: Math.max(0, Number(raw.weight_g) || 0),
    details: Array.isArray(raw.details_snapshot)
      ? raw.details_snapshot
      : (Array.isArray(raw.details) ? raw.details : []),
    extras: Array.isArray(raw.extras)
      ? raw.extras.map((ex) => ({
          ...ex,
          name: ex.name_snapshot ?? ex.name ?? '',
          code: ex.code_snapshot ?? ex.code ?? '',
          billing_type: ex.billing_type_snapshot ?? ex.billing_type ?? '',
          quantity: Math.max(1, Number(ex.quantity) || 1),
          unit_price_eur: toNumber(ex.unit_price_eur),
          total_eur: toNumber(ex.total_eur),
        }))
      : [],
  };
}

export function normalizeBackendOrder(raw) {
  if (!raw) return null;
  const hasItemsArray = Array.isArray(raw.items);
  const items = hasItemsArray ? raw.items.map(normalizeBackendOrderItem).filter(Boolean) : [];
  const recipient = raw.customer_account_type === 'b2b' && raw.company_name
    ? raw.company_name
    : (raw.customer_name || raw.customer_email || '');

  return {
    id: raw.id,
    order_number: raw.order_number,
    user_id: raw.user_id ?? null,
    status: raw.status || 'new',
    payment_status: raw.payment_status || 'pending',
    locale: raw.locale || 'ger',
    customer_account_type: raw.customer_account_type || 'b2c',
    customer_name: raw.customer_name || '',
    customer_email: raw.customer_email || '',
    customer_phone: raw.customer_phone || '',
    company_name: raw.company_name || null,
    vat_id: raw.vat_id || null,
    currency: raw.currency || 'EUR',
    is_urgent: Boolean(raw.is_urgent),
    has_customer_rope: Boolean(raw.has_customer_rope),
    is_shipping_estimated: Boolean(raw.is_shipping_estimated),
    free_shipping_applied: Boolean(raw.free_shipping_applied),
    free_shipping_threshold_eur: toNullableNumber(raw.free_shipping_threshold_eur),
    items_count: raw.items_count ?? (hasItemsArray ? items.length : 0),
    total_quantity: raw.total_quantity ?? items.reduce((s, it) => s + it.quantity, 0),
    weight_g: Math.max(0, Number(raw.total_weight_g ?? raw.weight_g) || 0),
    items_weight_g: Math.max(0, Number(raw.items_weight_g) || 0),
    packaging_weight_g: Math.max(0, Number(raw.packaging_weight_g) || 0),
    parcels_count: Math.max(0, Number(raw.parcels_count) || 0),
    subtotal_eur: toNumber(raw.subtotal_eur),
    urgent_surcharge_eur: toNumber(raw.urgent_surcharge_eur),
    shipping_eur: toNumber(raw.shipping_eur),
    vat_rate: toNumber(raw.vat_rate),
    vat_amount_eur: toNumber(raw.vat_amount_eur),
    vat_note: raw.vat_note || null,
    total_eur: toNumber(raw.total_eur),
    payment_provider: raw.payment_provider || null,
    payment_session_id: raw.payment_session_id || null,
    payment_transaction_id: raw.payment_transaction_id || null,
    transaction_id: raw.payment_transaction_id ?? raw.transaction_id ?? null,
    paid_at: raw.paid_at || null,
    can_pay_online: typeof raw.can_pay_online === 'boolean'
      ? raw.can_pay_online
      : (raw.payment_status !== 'paid' && raw.status !== 'cancelled'),
    tracking_number: raw.tracking_number || null,
    tracking_url: raw.tracking_url || null,
    shipped_at: raw.shipped_at || null,
    comment: raw.comment || null,
    workshop_address: raw.workshop_address_snapshot ?? raw.workshop_address ?? null,
    shipping_zone_code: raw.shipping_zone_code || null,
    shipping_zone_name: raw.shipping_zone_name || null,
    shipping_address: raw.shipping_address || {
      recipient,
      email: raw.customer_email || '',
      phone: raw.customer_phone || '',
      country_code: raw.shipping_country_code || 'DE',
      city: raw.shipping_city || '',
      postal_code: raw.shipping_postal_code || '',
      street: raw.shipping_street || '',
    },
    items,
    detailsLoaded: hasItemsArray,
    is_backend: true,
    created_at: raw.created_at || null,
    updated_at: raw.updated_at || null,
  };
}

export async function customerRequest(endpoint, options = {}) {
  const {
    method = 'GET',
    data = null,
    headers = {},
    requiresAuth = false,
    timeout = API_CONFIG.TIMEOUT_MS,
    retried = false,
  } = options;

  const baseUrl = API_CONFIG.BASE_URL || '/api';
  const url = `${baseUrl}${endpoint}`;
  const requestHeaders = {
    Accept: 'application/json',
    ...headers,
  };
  if (/ngrok/i.test(baseUrl)) {
    requestHeaders['ngrok-skip-browser-warning'] = 'true';
  }

  if (requiresAuth && !retried && endpoint !== API_CONFIG.ENDPOINTS.AUTH_REFRESH) {
    const currentAccess = getCustomerAccessToken();
    if (!currentAccess || isJwtExpiringSoon(currentAccess)) {
      await renewCustomerSession();
    }
  }

  const token = requiresAuth ? getCustomerAccessToken() : null;
  if (token) {
    requestHeaders.Authorization = `Bearer ${token}`;
  } else if (requiresAuth) {
    throw Object.assign(new Error('Требуется авторизация.'), { status: 401, sessionExpired: true });
  }

  let body = null;
  if (data !== null && data !== undefined) {
    if (data instanceof URLSearchParams) {
      requestHeaders['Content-Type'] = 'application/x-www-form-urlencoded';
      body = data.toString();
    } else {
      requestHeaders['Content-Type'] = 'application/json';
      body = JSON.stringify(data);
    }
  }

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeout);

  try {
    const response = await fetch(url, {
      method,
      headers: requestHeaders,
      body,
      signal: controller.signal,
    });

    if (response.status === 204) return null;

    const isJson = response.headers.get('content-type')?.includes('application/json');
    const responseData = isJson ? await response.json() : await response.text();

    if (!response.ok) {
      if (
        response.status === 401
        && requiresAuth
        && !retried
        && endpoint !== API_CONFIG.ENDPOINTS.AUTH_REFRESH
        && getCustomerRefreshToken()
      ) {
        if (token !== getCustomerAccessToken() && getCustomerAccessToken()) {
          return customerRequest(endpoint, { ...options, retried: true });
        }
        await renewCustomerSession();
        return customerRequest(endpoint, { ...options, retried: true });
      }
      const message = customerErrorMessage(response.status, isJson ? responseData : null, { requiresAuth });
      const error = new Error(message);
      error.status = response.status;
      error.data = responseData;
      if (response.status === 429) {
        const retryHeader = response.headers.get('retry-after');
        const parsedRetry = Number.parseInt(retryHeader, 10);
        if (Number.isFinite(parsedRetry) && parsedRetry > 0) {
          error.retryAfter = parsedRetry;
        }
      }
      if (requiresAuth && response.status === 401) {
        error.sessionExpired = true;
      }
      if (response.status >= 500) {
        log.error(`${method} ${endpoint} server error`, { method, endpoint, status: response.status, message });
      } else {
        log.warn(`${method} ${endpoint} failed`, {
          method,
          endpoint,
          status: response.status,
          ...(error.retryAfter ? { retryAfter: error.retryAfter } : {}),
          message,
        });
      }
      throw error;
    }

    return responseData;
  } catch (err) {
    if (err?.name === 'AbortError') {
      const timeoutErr = Object.assign(
        new Error('Сервер не ответил вовремя, проверьте соединение.'),
        { network: true },
      );
      log.error(`${method} ${endpoint} timed out`, { method, endpoint, status: null, message: timeoutErr.message });
      throw timeoutErr;
    }
    if (err instanceof TypeError) {
      const networkErr = Object.assign(
        new Error('Нет связи с сервером, проверьте подключение к интернету.'),
        { network: true, cause: err },
      );
      log.error(`${method} ${endpoint} network error`, { method, endpoint, status: null, message: networkErr.message });
      throw networkErr;
    }
    throw err;
  } finally {
    clearTimeout(timeoutId);
  }
}

export const customerAuthApi = {
  request: customerRequest,

  isBackendSession() {
    const session = safeStorage.get(STORAGE_KEYS.session);
    return session?.auth_source === 'backend'
      && Boolean(getCustomerAccessToken() || getCustomerRefreshToken());
  },

  getSession() {
    const session = safeStorage.get(STORAGE_KEYS.session);
    if (!session?.user_id) return null;
    if (session.auth_source === 'backend') {
      if (!getCustomerAccessToken() && !getCustomerRefreshToken()) return null;
      return sanitizeUser(session.user);
    }
    const users = getUsersStore();
    const fresh = users.find((u) => u.id === session.user_id);
    if (!fresh) return null;
    return sanitizeUser(fresh);
  },

  async syncSession() {
    if (!this.isBackendSession()) {
      return this.getSession();
    }
    try {
      const rawUser = await customerRequest(API_CONFIG.ENDPOINTS.USERS_ME, { requiresAuth: true });
      return saveBackendSession({ user: rawUser });
    } catch (err) {
      if (err?.status === 401) {
        clearCustomerSession();
        return null;
      }
      log.warn('Failed to sync customer session', err);
      return this.getSession();
    }
  },

  isAuthenticated() {
    return Boolean(this.getSession());
  },

  getCartCount() {
    try {
      const value = Number(window.localStorage.getItem(STORAGE_KEYS.cartCount) || 0);
      return Number.isFinite(value) && value > 0 ? Math.floor(value) : 0;
    } catch {
      return 0;
    }
  },

  async login({ email, password }) {
    const normalized = normalizeEmail(email);
    if (!isValidEmail(normalized)) {
      throw new Error('Укажите корректный e-mail.');
    }
    if (!password) {
      throw new Error('Введите пароль.');
    }
    const form = new URLSearchParams();
    form.set('username', normalized);
    form.set('password', String(password));

    const tokens = await customerRequest(API_CONFIG.ENDPOINTS.AUTH_LOGIN, {
      method: 'POST',
      data: form,
      requiresAuth: false,
    });
    if (!tokens?.access_token || !tokens?.refresh_token) {
      throw new Error('Ошибка на сервере, попробуйте позже.');
    }
    setCustomerTokens(tokens.access_token, tokens.refresh_token);
    try {
      const rawUser = await customerRequest(API_CONFIG.ENDPOINTS.USERS_ME, { requiresAuth: true });
      return saveBackendSession({ user: rawUser, provider: 'email' });
    } catch (err) {
      clearCustomerSession();
      throw err;
    }
  },

  async loginDemo(type = 'b2c') {
    await wait(160);
    const users = getUsersStore();
    const targetId = type === 'b2b' ? 'demo-b2b-1' : 'demo-b2c-1';
    let user = users.find((u) => u.id === targetId);
    if (!user) {
      const defaults = createDemoUsers();
      user = defaults.find((u) => u.id === targetId) || defaults[0];
      users.push(user);
      saveUsersStore(users);
    }
    getOrdersStoreForUser(user);
    return saveSession(user);
  },

  getGoogleLoginUrl({ account_type = 'b2c', next = '/account/', lang } = {}) {
    const baseUrl = API_CONFIG.BASE_URL || '/api';
    const params = new URLSearchParams();
    params.set('account_type', account_type === 'b2b' ? 'b2b' : 'b2c');
    const safeNext = (
      typeof next === 'string'
      && next.startsWith('/')
      && !next.startsWith('//')
      && !next.includes('\\')
      && !next.includes('\r')
      && !next.includes('\n')
    ) ? next : '/account/';
    params.set('next', safeNext);
    if (lang) params.set('lang', String(lang).trim().toLowerCase().slice(0, 10));
    return `${baseUrl}${API_CONFIG.ENDPOINTS.AUTH_GOOGLE_LOGIN}?${params.toString()}`;
  },

  startGoogleLogin(options = {}) {
    window.location.assign(this.getGoogleLoginUrl(options));
  },

  async exchangeGoogleCode(code) {
    const cleanCode = String(code || '').trim();
    if (!cleanCode) {
      throw new Error('Не удалось войти через Google. Попробуйте ещё раз.');
    }
    const res = await customerRequest(API_CONFIG.ENDPOINTS.AUTH_GOOGLE_EXCHANGE, {
      method: 'POST',
      data: { code: cleanCode },
    });
    if (!res?.access_token || !res?.refresh_token || !res?.user) {
      throw new Error('Не удалось войти через Google. Попробуйте ещё раз.');
    }
    const user = saveBackendSession({ ...res, provider: 'google' });
    return {
      user,
      next_url: res.next_url || '/account/',
      is_new_user: Boolean(res.is_new_user),
    };
  },

  async loginWithGoogle(options = {}) {
    this.startGoogleLogin(options);
  },

  async register({
    account_type = 'b2c',
    email,
    password,
    full_name = '',
    preferred_language,
    company_name = '',
    vat_id = '',
    company_phone = '',
    company_website = '',
    captcha_token,
  }) {
    const normalized = normalizeEmail(email);
    if (!isValidEmail(normalized)) {
      throw new Error('Укажите корректный e-mail.');
    }
    if (String(password || '').length < 8) {
      throw new Error('Пароль должен содержать не менее 8 символов.');
    }
    const isB2B = account_type === 'b2b';
    const payload = {
      email: normalized,
      password: String(password),
      account_type: isB2B ? 'b2b' : 'b2c',
    };
    const cleanFullName = String(full_name || '').trim();
    if (cleanFullName) payload.full_name = cleanFullName;
    if (preferred_language) payload.preferred_language = String(preferred_language).trim().toLowerCase().slice(0, 10);
    if (captcha_token) payload.captcha_token = String(captcha_token).trim();

    if (isB2B) {
      const cleanCompanyName = String(company_name || '').trim();
      const cleanVatId = String(vat_id || '').trim();
      const cleanCompanyPhone = String(company_phone || '').trim();
      const cleanCompanyWebsite = String(company_website || '').trim();
      if (cleanCompanyName) payload.company_name = cleanCompanyName;
      if (cleanVatId) payload.vat_id = cleanVatId;
      if (cleanCompanyPhone) payload.company_phone = cleanCompanyPhone;
      if (cleanCompanyWebsite) payload.company_website = cleanCompanyWebsite;
    }

    const res = await customerRequest(API_CONFIG.ENDPOINTS.AUTH_REGISTER, {
      method: 'POST',
      data: payload,
      requiresAuth: false,
    });
    if (!res?.access_token || !res?.refresh_token || !res?.user) {
      throw new Error('Ошибка на сервере, попробуйте позже.');
    }
    return saveBackendSession({ ...res, provider: 'email' });
  },

  async logout() {
    if (this.isBackendSession()) {
      const accessToken = getCustomerAccessToken();
      const refreshToken = getCustomerRefreshToken();
      clearCustomerSession();
      if (accessToken && refreshToken) {
        try {
          await customerRequest(API_CONFIG.ENDPOINTS.AUTH_LOGOUT, {
            method: 'POST',
            data: { refresh_token: refreshToken },
            headers: { Authorization: `Bearer ${accessToken}` },
            retried: true,
          });
        } catch (err) {
          log.warn('Backend logout request failed', err);
        }
      }
      return;
    }
    safeStorage.remove(STORAGE_KEYS.session);
    emitAuthChange(null);
  },

  async requestPasswordReset({ email, lang, captcha_token }) {
    const normalized = normalizeEmail(email);
    if (!isValidEmail(normalized)) {
      throw new Error('Укажите корректный e-mail.');
    }
    const payload = { email: normalized };
    if (lang) payload.lang = String(lang).trim().toLowerCase().slice(0, 10);
    if (captcha_token) payload.captcha_token = String(captcha_token).trim();

    const res = await customerRequest(API_CONFIG.ENDPOINTS.AUTH_FORGOT_PASSWORD, {
      method: 'POST',
      data: payload,
      requiresAuth: false,
    });
    return { ok: true, detail: res?.detail || '' };
  },

  async resetPassword({ token, new_password, confirm_password }) {
    const cleanToken = String(token || '').trim();
    if (!cleanToken) {
      throw new Error('Ссылка для сброса пароля недействительна или истекла.');
    }
    if (String(new_password || '').length < 8) {
      throw new Error('Пароль должен содержать не менее 8 символов.');
    }
    const res = await customerRequest(API_CONFIG.ENDPOINTS.AUTH_RESET_PASSWORD, {
      method: 'POST',
      data: {
        token: cleanToken,
        new_password: String(new_password),
        confirm_password: String(confirm_password ?? new_password),
      },
      requiresAuth: false,
    });
    return { ok: true, detail: res?.detail || '' };
  },

  async updateProfile(data) {
    if (this.isBackendSession()) {
      const payload = {
        full_name: String(data.full_name ?? '').trim() || null,
        phone: String(data.phone ?? '').trim() || null,
        default_country_code: String(data.address?.country_code ?? 'DE').trim().toUpperCase() || null,
        default_city: String(data.address?.city ?? '').trim() || null,
        default_postal_code: String(data.address?.postal_code ?? '').trim() || null,
        default_street: String(data.address?.street ?? '').trim() || null,
      };
      if (data.account_type === 'b2b' || data.account_type === 'b2c') {
        payload.account_type = data.account_type;
      }
      if (data.company) {
        payload.company_name = String(data.company.company_name ?? '').trim() || null;
        payload.vat_id = String(data.company.vat_id ?? '').trim() || null;
        payload.company_phone = String(data.company.company_phone ?? '').trim() || null;
        payload.company_website = String(data.company.company_website ?? '').trim() || null;
      }
      const updated = await customerRequest(API_CONFIG.ENDPOINTS.USERS_ME, {
        method: 'PATCH',
        data: payload,
        requiresAuth: true,
      });
      return saveBackendSession({ user: updated });
    }
    await wait(220);
    const current = this.getSession();
    if (!current) throw new Error('Требуется авторизация.');
    const users = getUsersStore();
    const idx = users.findIndex((u) => u.id === current.id);
    if (idx < 0) throw new Error('Пользователь не найден.');
    const next = users[idx];
    next.full_name = String(data.full_name ?? next.full_name ?? '').trim();
    next.phone = String(data.phone ?? next.phone ?? '').trim();
    next.address = {
      country_code: String(data.address?.country_code ?? next.address?.country_code ?? 'DE'),
      city: String(data.address?.city ?? next.address?.city ?? '').trim(),
      postal_code: String(data.address?.postal_code ?? next.address?.postal_code ?? '').trim(),
      street: String(data.address?.street ?? next.address?.street ?? '').trim(),
    };
    if (data.account_type === 'b2b' || data.account_type === 'b2c') {
      next.account_type = data.account_type;
    }
    if (data.company) {
      next.company = {
        company_name: String(data.company.company_name ?? '').trim(),
        vat_id: String(data.company.vat_id ?? '').trim(),
        company_phone: String(data.company.company_phone ?? '').trim(),
        company_website: String(data.company.company_website ?? '').trim(),
      };
    }
    users[idx] = next;
    saveUsersStore(users);
    return saveSession(next);
  },

  async changePassword({ current_password, new_password }) {
    if (this.isBackendSession()) {
      await customerRequest(API_CONFIG.ENDPOINTS.USERS_CHANGE_PASSWORD, {
        method: 'POST',
        data: { current_password, new_password },
        requiresAuth: true,
      });
      return { ok: true };
    }
    await wait(220);
    const current = this.getSession();
    if (!current) throw new Error('Требуется авторизация.');
    const users = getUsersStore();
    const idx = users.findIndex((u) => u.id === current.id);
    if (idx < 0) throw new Error('Пользователь не найден.');
    if (users[idx].password_hash !== demoHash(current_password)) {
      throw new Error('Текущий пароль указан неверно.');
    }
    if (String(new_password || '').length < 8) {
      throw new Error('Новый пароль должен содержать не менее 8 символов.');
    }
    users[idx].password_hash = demoHash(new_password);
    saveUsersStore(users);
    return { ok: true };
  },

  async getOrders({ status, payment_status, skip = 0, limit = 100 } = {}) {
    if (this.isBackendSession()) {
      const qs = new URLSearchParams();
      if (status) qs.set('status', status);
      if (payment_status) qs.set('payment_status', payment_status);
      if (skip) qs.set('skip', String(skip));
      if (limit) qs.set('limit', String(limit));
      const query = qs.toString();
      const res = await customerRequest(
        `${API_CONFIG.ENDPOINTS.ORDERS_ME}${query ? `?${query}` : ''}`,
        { requiresAuth: true },
      );
      return Array.isArray(res?.items) ? res.items.map(normalizeBackendOrder) : [];
    }
    await wait(140);
    const current = this.getSession();
    if (!current) throw new Error('Требуется авторизация.');
    const map = getOrdersStoreForUser(current);
    return clone(map[current.id] || []);
  },

  async getOrder(orderIdOrNumber) {
    if (this.isBackendSession()) {
      const res = await customerRequest(
        API_CONFIG.ENDPOINTS.ORDER_ME_DETAIL(orderIdOrNumber),
        { requiresAuth: true },
      );
      return normalizeBackendOrder(res);
    }
    const orders = await this.getOrders();
    return orders.find((o) => o.order_number === orderIdOrNumber || String(o.id) === String(orderIdOrNumber)) || null;
  },

  async createOrder(payload = {}, { locale } = {}) {
    const qs = locale ? `?locale=${encodeURIComponent(locale)}` : '';
    const res = await customerRequest(`${API_CONFIG.ENDPOINTS.ORDERS}${qs}`, {
      method: 'POST',
      data: payload,
      requiresAuth: true,
    });
    return normalizeBackendOrder(res);
  },

  async payOrderDemo(orderNumber) {
    if (this.isBackendSession()) {
      throw new Error('Онлайн-оплата через Stripe Checkout скоро будет подключена.');
    }
    await wait(550);
    const current = this.getSession();
    if (!current) throw new Error('Требуется авторизация.');
    const map = getOrdersStoreForUser(current);
    const list = map[current.id] || [];
    const idx = list.findIndex((o) => o.order_number === orderNumber);
    if (idx < 0) throw new Error('Заказ не найден.');
    const order = list[idx];
    order.payment_status = 'paid';
    if (order.status === 'new') order.status = 'confirmed';
    order.paid_at = new Date().toISOString();
    order.transaction_id = `cs_test_${Math.random().toString(36).slice(2, 14)}`;
    map[current.id] = list;
    safeStorage.set(STORAGE_KEYS.orders, map);
    return clone(order);
  },
};
