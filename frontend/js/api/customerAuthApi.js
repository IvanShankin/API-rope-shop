/**
 * Адаптер клиентской авторизации, профиля и заказов (B2C / B2B).
 * Отдельно от админского authApi.js — не использует и не перезаписывает admin_token.
 *
 * Пока бэкенд для Этапа 2 находится в разработке, используется локальное demo/mock-хранилище
 * в localStorage (USE_MOCK_SHOP_API = true). Когда реальные эндпоинты будут готовы,
 * достаточно переключить флаг и реализовать запросы через apiClient.
 */

import { createLogger } from '../utils/logger.js';

const log = createLogger('customerAuthApi');

export const USE_MOCK_SHOP_API = true;

const STORAGE_KEYS = {
  session: 'rpl_customer_session_v1',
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
  unpaid: { label: 'Ожидает оплаты', tone: 'warning' },
  paid: { label: 'Оплачен', tone: 'success' },
  failed: { label: 'Ошибка оплаты', tone: 'danger' },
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

function emitAuthChange(user) {
  window.dispatchEvent(new CustomEvent('rpl:auth-change', { detail: { user: sanitizeUser(user) } }));
}

function saveSession(user) {
  const clean = sanitizeUser(user);
  safeStorage.set(STORAGE_KEYS.session, { user_id: clean.id, user: clean, created_at: new Date().toISOString() });
  emitAuthChange(clean);
  return clean;
}

export const customerAuthApi = {
  getSession() {
    const session = safeStorage.get(STORAGE_KEYS.session);
    if (!session?.user_id) return null;
    const users = getUsersStore();
    const fresh = users.find((u) => u.id === session.user_id);
    if (!fresh) return null;
    return sanitizeUser(fresh);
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
    await wait(220);
    const normalized = normalizeEmail(email);
    if (!isValidEmail(normalized)) {
      throw new Error('Укажите корректный e-mail.');
    }
    if (!password) {
      throw new Error('Введите пароль.');
    }
    const users = getUsersStore();
    const user = users.find((u) => normalizeEmail(u.email) === normalized);
    if (!user || user.password_hash !== demoHash(password)) {
      throw new Error('Неверный e-mail или пароль.');
    }
    return saveSession(user);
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

  async loginWithGoogle({ account_type = 'b2c' } = {}) {
    await wait(240);
    const googleEmail = 'google.client@example.de';
    const users = getUsersStore();
    let user = users.find((u) => normalizeEmail(u.email) === googleEmail);
    if (!user) {
      user = {
        id: 'demo-google-1',
        account_type: account_type === 'b2b' ? 'b2b' : 'b2c',
        email: googleEmail,
        password_hash: demoHash(`oauth_${Date.now()}`),
        full_name: 'Google User',
        phone: '',
        address: {
          country_code: 'DE',
          city: '',
          postal_code: '',
          street: '',
        },
        company: {
          company_name: '',
          vat_id: '',
          company_phone: '',
          company_website: '',
        },
        provider: 'google',
        created_at: new Date().toISOString(),
      };
      users.push(user);
      saveUsersStore(users);
    }
    getOrdersStoreForUser(user);
    return saveSession(user);
  },

  async register({
    account_type = 'b2c',
    email,
    password,
    full_name = '',
    company_name = '',
    vat_id = '',
    company_phone = '',
    company_website = '',
  }) {
    await wait(260);
    const normalized = normalizeEmail(email);
    if (!isValidEmail(normalized)) {
      throw new Error('Укажите корректный e-mail.');
    }
    if (String(password || '').length < 8) {
      throw new Error('Пароль должен содержать не менее 8 символов.');
    }
    const users = getUsersStore();
    if (users.some((u) => normalizeEmail(u.email) === normalized)) {
      throw new Error('Аккаунт с таким e-mail уже существует.');
    }
    const isB2B = account_type === 'b2b';
    const user = {
      id: `usr-${Date.now()}`,
      account_type: isB2B ? 'b2b' : 'b2c',
      email: normalized,
      password_hash: demoHash(password),
      full_name: String(full_name || '').trim(),
      phone: isB2B ? String(company_phone || '').trim() : '',
      address: {
        country_code: 'DE',
        city: '',
        postal_code: '',
        street: '',
      },
      company: {
        company_name: isB2B ? String(company_name || '').trim() : '',
        vat_id: isB2B ? String(vat_id || '').trim() : '',
        company_phone: isB2B ? String(company_phone || '').trim() : '',
        company_website: isB2B ? String(company_website || '').trim() : '',
      },
      created_at: new Date().toISOString(),
    };
    users.push(user);
    saveUsersStore(users);
    getOrdersStoreForUser(user);
    return saveSession(user);
  },

  logout() {
    safeStorage.remove(STORAGE_KEYS.session);
    emitAuthChange(null);
  },

  async requestPasswordReset({ email }) {
    await wait(240);
    const normalized = normalizeEmail(email);
    if (!isValidEmail(normalized)) {
      throw new Error('Укажите корректный e-mail.');
    }
    const token = `demo-${Date.now().toString(36)}`;
    const tokens = safeStorage.get(STORAGE_KEYS.resetTokens) || {};
    tokens[token] = {
      email: normalized,
      expires_at: Date.now() + 60 * 60 * 1000,
    };
    safeStorage.set(STORAGE_KEYS.resetTokens, tokens);
    return { ok: true, demo_token: token, email: normalized };
  },

  async resetPassword({ token, new_password }) {
    await wait(240);
    if (String(new_password || '').length < 8) {
      throw new Error('Пароль должен содержать не менее 8 символов.');
    }
    const tokens = safeStorage.get(STORAGE_KEYS.resetTokens) || {};
    const entry = tokens[token];
    const users = getUsersStore();
    if (entry && entry.expires_at >= Date.now()) {
      const idx = users.findIndex((u) => normalizeEmail(u.email) === normalizeEmail(entry.email));
      if (idx >= 0) {
        users[idx].password_hash = demoHash(new_password);
        saveUsersStore(users);
      }
      delete tokens[token];
      safeStorage.set(STORAGE_KEYS.resetTokens, tokens);
    } else if (!token) {
      throw new Error('Ссылка для сброса пароля недействительна или истекла.');
    }
    return { ok: true };
  },

  async updateProfile(data) {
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

  async getOrders() {
    await wait(140);
    const current = this.getSession();
    if (!current) throw new Error('Требуется авторизация.');
    const map = getOrdersStoreForUser(current);
    return clone(map[current.id] || []);
  },

  async getOrder(orderNumber) {
    const orders = await this.getOrders();
    return orders.find((o) => o.order_number === orderNumber) || null;
  },

  async payOrderDemo(orderNumber) {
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
