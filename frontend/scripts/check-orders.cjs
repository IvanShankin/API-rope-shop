const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const loadModule = require('./frontend-module.cjs');

function makeJwt(expOffsetSeconds) {
  const header = Buffer.from(JSON.stringify({ alg: 'HS256', typ: 'JWT' })).toString('base64url');
  const payload = Buffer.from(JSON.stringify({
    sub: '42',
    exp: Math.floor(Date.now() / 1000) + expOffsetSeconds,
  })).toString('base64url');
  return `${header}.${payload}.sig`;
}

function makeJsonResponse(status, data) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: (name) => (String(name).toLowerCase() === 'content-type' ? 'application/json' : null) },
    json: async () => data,
    text: async () => JSON.stringify(data),
  };
}

function setupEnv() {
  const store = new Map();
  const events = [];
  const win = {
    __API_BASE_URL__: '/api',
    location: {
      href: 'http://localhost/account/?lang=ru#orders',
      pathname: '/account/',
      search: '?lang=ru',
      hash: '#orders',
      hostname: 'localhost',
    },
    localStorage: {
      getItem: (k) => (store.has(k) ? store.get(k) : null),
      setItem: (k, v) => store.set(k, String(v)),
      removeItem: (k) => store.delete(k),
      clear: () => store.clear(),
    },
    dispatchEvent: (e) => events.push(e),
    addEventListener() {},
    removeEventListener() {},
  };
  class MockCustomEvent {
    constructor(type, opts = {}) {
      this.type = type;
      this.detail = opts.detail;
    }
  }
  global.window = win;
  global.localStorage = win.localStorage;
  global.document = { documentElement: { lang: 'ru' }, querySelector: () => null, querySelectorAll: () => [] };
  global.CustomEvent = MockCustomEvent;

  const validCustomerToken = makeJwt(3600);
  store.set('rope_access_token', 'ADMIN_ACCESS_TOKEN');
  store.set('rope_refresh_token', 'ADMIN_REFRESH_TOKEN');
  store.set('rpl_customer_access_token_v1', validCustomerToken);
  store.set('rpl_customer_refresh_token_v1', 'CUST_REFRESH_TOKEN');
  store.set('rpl_customer_session_v1', JSON.stringify({
    user_id: 42,
    auth_source: 'backend',
    user: { id: 42, email: 'buyer@example.de', account_type: 'b2c' },
  }));

  return { store, events, validCustomerToken };
}

const SAMPLE_ORDER_SUMMARY = {
  id: 101,
  order_number: 'RPL-2026-0101',
  status: 'new',
  payment_status: 'pending',
  locale: 'rus',
  customer_account_type: 'b2c',
  customer_name: 'Anna Mueller',
  customer_email: 'buyer@example.de',
  shipping_country_code: 'DE',
  is_urgent: true,
  has_customer_rope: false,
  items_count: 2,
  total_quantity: 3,
  currency: 'EUR',
  total_eur: '125.50',
  shipping_eur: '9.90',
  total_weight_g: 1500,
  can_pay_online: true,
  created_at: '2026-12-30T08:00:00Z',
  updated_at: '2026-12-30T08:00:00Z',
};

const SAMPLE_ORDER_DETAIL = {
  ...SAMPLE_ORDER_SUMMARY,
  user_id: 42,
  customer_phone: '+49 170 1112233',
  shipping_city: 'Hamburg',
  shipping_postal_code: '20457',
  shipping_street: 'Am Kaiserkai 18',
  shipping_zone_code: 'DE',
  shipping_zone_name: 'Deutschland',
  items_weight_g: 1200,
  packaging_weight_g: 300,
  parcels_count: 1,
  free_shipping_applied: false,
  free_shipping_threshold_eur: '500.00',
  subtotal_eur: '100.60',
  urgent_surcharge_eur: '15.00',
  vat_rate: '19.00',
  vat_amount_eur: '20.04',
  has_customer_rope: true,
  workshop_address_snapshot: null,
  items: [
    {
      id: 1,
      item_type: 'rope_config',
      title_snapshot: 'Dyneema <script>alert(1)</script>',
      quantity: 2,
      base_cost_eur: '45.30',
      extras_cost_eur: '5.00',
      unit_price_eur: '50.30',
      total_eur: '100.60',
      weight_g: 1200,
      details_snapshot: [{ label: 'Диаметр', value: '10 мм' }],
      extras: [{
        id: 7,
        code_snapshot: 'sleeve',
        name_snapshot: 'Защитный рукав',
        billing_type_snapshot: 'per_piece',
        quantity: 2,
        unit_price_eur: '2.50',
        total_eur: '5.00',
      }],
    },
  ],
};

(async () => {
  const { store, events, validCustomerToken } = setupEnv();
  const moduleAt = (file) => import(pathToFileURL(path.resolve(__dirname, '../js', file)));

  // 1. customerAuthApi orders integration + Decimal normalization + token isolation
  const { customerAuthApi, normalizeBackendOrder } = await loadModule('api/customerAuthApi.js');
  const calls = [];
  global.fetch = async (url, options = {}) => {
    calls.push({ url, options });
    if (url.startsWith('/api/orders/me?')) {
      return makeJsonResponse(200, { items: [SAMPLE_ORDER_SUMMARY], total: 1, skip: 0, limit: 100 });
    }
    if (url === '/api/orders/me/101') {
      return makeJsonResponse(200, SAMPLE_ORDER_DETAIL);
    }
    if (url.startsWith('/api/orders?locale=rus')) {
      return makeJsonResponse(201, SAMPLE_ORDER_DETAIL);
    }
    throw new Error(`Unexpected fetch: ${url}`);
  };

  const list = await customerAuthApi.getOrders({ status: 'new' });
  assert.equal(list.length, 1);
  assert.equal(list[0].total_eur, 125.5);
  assert.equal(list[0].shipping_eur, 9.9);
  assert.equal(list[0].items_count, 2);
  assert.equal(list[0].detailsLoaded, false);
  assert.equal(calls[0].options.headers.Authorization, `Bearer ${validCustomerToken}`);

  const detail = await customerAuthApi.getOrder(101);
  assert.equal(detail.detailsLoaded, true);
  assert.equal(detail.subtotal_eur, 100.6);
  assert.equal(detail.urgent_surcharge_eur, 15);
  assert.equal(detail.items[0].kind, 'rope');
  assert.equal(detail.items[0].unit_price_eur, 50.3);
  assert.equal(detail.items[0].extras[0].name, 'Защитный рукав');
  assert.equal(detail.items[0].extras[0].total_eur, 5);
  assert.equal(detail.shipping_address.city, 'Hamburg');

  const created = await customerAuthApi.createOrder({
    shipping_country_code: 'DE',
    shipping_city: 'Hamburg',
    shipping_postal_code: '20457',
    shipping_street: 'Am Kaiserkai 18',
  }, { locale: 'rus' });
  assert.equal(created.order_number, 'RPL-2026-0101');
  assert.equal(calls[2].options.method, 'POST');
  assert.equal(calls[2].options.headers.Authorization, `Bearer ${validCustomerToken}`);
  assert.equal(store.get('rope_access_token'), 'ADMIN_ACCESS_TOKEN');

  await assert.rejects(() => customerAuthApi.payOrderDemo('RPL-2026-0101'));

  // 2. cartApi backend mode + CartModel.applyBackendCart
  const { cartApi } = await loadModule('api/cartApi.js');
  const { CartModel } = await moduleAt('models/CartModel.js');
  const sampleBackendCart = {
    id: 5,
    is_guest: false,
    is_urgent: true,
    currency: 'EUR',
    items_count: 1,
    total_quantity: 2,
    total_splices: 2,
    urgent_max_splices: 4,
    has_customer_rope: false,
    is_shipping_estimated: false,
    has_unavailable_items: false,
    subtotal_eur: '100.00',
    urgent_surcharge_eur: '15.00',
    total_eur: '124.90',
    vat_rate: '19.00',
    vat_amount_eur: '19.94',
    total_weight_g: 1500,
    shipping_preview: {
      country_code: 'DE',
      zone_code: 'DE',
      zone_name: 'Deutschland',
      items_weight_g: 1200,
      packaging_weight_g: 300,
      total_weight_g: 1500,
      parcels_count: 1,
      shipping_eur: '9.90',
      free_shipping_applied: false,
      free_shipping_threshold_eur: '500.00',
      amount_to_free_shipping_eur: '385.00',
    },
    items: [{
      id: 9,
      item_type: 'rope_config',
      title: 'Test Rope',
      quantity: 2,
      unit_price_eur: '50.00',
      total_eur: '100.00',
      weight_g: 1200,
      is_available: true,
      details: [{ label: 'Диаметр', value: '10 мм' }],
      extras: [],
    }],
  };
  const cartCalls = [];
  global.fetch = async (url, options = {}) => {
    cartCalls.push({ url, options });
    return makeJsonResponse(200, sampleBackendCart);
  };
  const fetchedCart = await cartApi.fetchCart({ country_code: 'DE', locale: 'rus' });
  assert.equal(fetchedCart.total_eur, 124.9);
  assert.equal(store.get('rpl_cart_count'), '2');
  assert.equal(cartCalls[0].url, '/api/cart?country_code=DE&locale=rus');
  await cartApi.updateQuantityBackend(9, 3, { country_code: 'DE', locale: 'rus' });
  assert.equal(cartCalls[1].options.method, 'PATCH');
  assert.deepEqual(JSON.parse(cartCalls[1].options.body), { quantity: 3 });
  await cartApi.setUrgentBackend(false, { country_code: 'DE', locale: 'rus' });
  assert.deepEqual(JSON.parse(cartCalls[2].options.body), { is_urgent: false });
  await cartApi.removeItemBackend(9, { country_code: 'DE', locale: 'rus' });
  assert.equal(cartCalls[3].options.method, 'DELETE');
  await cartApi.clearBackend({ country_code: 'DE', locale: 'rus' });
  assert.equal(cartCalls[4].url, '/api/cart?country_code=DE&locale=rus');
  assert.equal(cartCalls[4].options.method, 'DELETE');
  cartApi.resetLocalCount();
  assert.equal(store.get('rpl_cart_count'), '0');
  assert.equal(events.some((e) => e.type === 'rpl:cart-change'), true);

  const cartModel = new CartModel();
  cartModel.applyBackendCart(fetchedCart);
  assert.equal(cartModel.getSubtotalEur(), 100);
  assert.equal(cartModel.getUrgentEur(), 15);
  assert.equal(cartModel.getShippingEur(), 9.9);
  assert.equal(cartModel.getTotalEur(), 124.9);
  assert.equal(cartModel.getVatRate(), 19);
  assert.equal(cartModel.getVatAmountEur(), 19.94);

  // 3. CustomerAccountModel stats/filters for backend statuses
  const { CustomerAccountModel } = await moduleAt('models/CustomerAccountModel.js');
  const accModel = new CustomerAccountModel();
  accModel.setOrders([
    normalizeBackendOrder({ ...SAMPLE_ORDER_SUMMARY, id: 1, order_number: 'O-1', status: 'new', payment_status: 'pending' }),
    normalizeBackendOrder({ ...SAMPLE_ORDER_SUMMARY, id: 2, order_number: 'O-2', status: 'cancelled', payment_status: 'cancelled' }),
    normalizeBackendOrder({ ...SAMPLE_ORDER_SUMMARY, id: 3, order_number: 'O-3', status: 'shipped', payment_status: 'paid' }),
  ]);
  assert.deepEqual(accModel.getStats(), { total: 3, unpaid: 1, shipped: 1 });
  accModel.orderFilter = 'unpaid';
  assert.deepEqual(accModel.getFilteredOrders().map((o) => o.order_number), ['O-1']);
  assert.equal(accModel.findOrderById(3).order_number, 'O-3');

  // 4. AccountOrdersView rendering & XSS escaping & workshop gating
  const { renderAccountOrders } = await loadModule('views/account/AccountOrdersView.js');
  accModel.orderFilter = 'all';
  const listHtml = renderAccountOrders(accModel);
  assert.equal(listHtml.includes('2 поз.'), true);

  accModel.setOrders([normalizeBackendOrder(SAMPLE_ORDER_DETAIL)]);
  accModel.selectedOrderNumber = 'RPL-2026-0101';
  const unpaidDetailHtml = renderAccountOrders(accModel);
  assert.equal(unpaidDetailHtml.includes('<script>'), false);
  assert.equal(unpaidDetailHtml.includes('&lt;script&gt;alert(1)&lt;/script&gt;'), true);
  assert.equal(unpaidDetailHtml.includes('Защитный рукав'), true);
  assert.equal(unpaidDetailHtml.includes('Срочное изготовление'), true);
  assert.equal(unpaidDetailHtml.includes('Адрес мастерской'), false);

  accModel.setOrders([normalizeBackendOrder({
    ...SAMPLE_ORDER_DETAIL,
    payment_status: 'paid',
    workshop_address_snapshot: {
      name: 'Workshop GmbH',
      street: 'Pier 1',
      postal_code: '20457',
      city: 'Hamburg',
      country: 'DE',
      hours: 'Mo-Fr 9-17',
    },
  })]);
  const paidDetailHtml = renderAccountOrders(accModel);
  assert.equal(paidDetailHtml.includes('Workshop GmbH'), true);

  // PaymentModalView hides demo confirm button for backend orders
  const { renderPaymentModal } = await loadModule('views/account/PaymentModalView.js');
  const backendPayHtml = renderPaymentModal(normalizeBackendOrder(SAMPLE_ORDER_SUMMARY));
  assert.equal(backendPayHtml.includes('data-confirm-pay'), false);

  // 5. AdminOrderModel & adminOrdersApi & AdminNavigation
  const { AdminOrderModel } = await moduleAt('models/AdminOrderModel.js');
  assert.deepEqual(
    AdminOrderModel.listParams({ search: ' RPL ', status: 'new', is_urgent: 'true', has_customer_rope: 'false' }, { skip: 50, limit: 50 }),
    { skip: 50, limit: 50, search: 'RPL', status: 'new', is_urgent: 'true', has_customer_rope: 'false' },
  );
  const unpaidPatch = AdminOrderModel.updatePayload(
    { status: 'confirmed', tracking_number: ' 003404 ', shipping_eur: '12,50', urgent_surcharge_eur: '15.00' },
    { status: 'new', payment_status: 'pending', tracking_number: null, subtotal_eur: '100.60', shipping_eur: '9.90', urgent_surcharge_eur: '15.00' },
  );
  assert.deepEqual(unpaidPatch, {
    status: 'confirmed',
    tracking_number: '003404',
    shipping_eur: '12.50',
    total_eur: '128.10',
  });
  const paidPatch = AdminOrderModel.updatePayload(
    { status: 'shipped', tracking_number: '003404', shipping_eur: '99.00', urgent_surcharge_eur: '99.00' },
    { status: 'confirmed', payment_status: 'paid', tracking_number: null, subtotal_eur: '100.60', shipping_eur: '9.90', urgent_surcharge_eur: '15.00' },
  );
  assert.deepEqual(paidPatch, { status: 'shipped', tracking_number: '003404' });
  assert.throws(() => AdminOrderModel.updatePayload(
    { shipping_eur: '-5' },
    { payment_status: 'pending', subtotal_eur: '10', shipping_eur: '5', urgent_surcharge_eur: '0' },
  ));

  const { adminOrdersApi } = await loadModule('api/adminOrdersApi.js');
  const adminCalls = [];
  global.fetch = async (url, options = {}) => {
    adminCalls.push({ url, options });
    return makeJsonResponse(200, { items: [], total: 0 });
  };
  await adminOrdersApi.list({ status: 'new', skip: 0, limit: 50 });
  assert.equal(adminCalls[0].url, '/api/orders/admin?status=new&skip=0&limit=50');
  assert.equal(adminCalls[0].options.headers.Authorization, 'Bearer ADMIN_ACCESS_TOKEN');
  await adminOrdersApi.get(101);
  assert.equal(adminCalls[1].url, '/api/orders/admin/101');
  await adminOrdersApi.update(101, { status: 'shipped', tracking_number: '003404' });
  assert.equal(adminCalls[2].options.method, 'PATCH');
  await adminOrdersApi.updateStatus(101, { status: 'shipped' });
  assert.equal(adminCalls[3].url, '/api/orders/admin/101/status');

  const { readAdminRoute, adminRouteUrl } = await moduleAt('core/AdminNavigation.js');
  assert.deepEqual(readAdminRoute('http://localhost/admin/?section=orders&record=101'), { section: 'orders', type: '', record: '101' });
  assert.equal(adminRouteUrl({ section: 'orders', type: '', record: '101' }, 'http://localhost/admin/'), '/admin/?section=orders&record=101');

  // 6. Guest & auth cartApi.addItem / fetchCount / mergeCart
  const addCalls = [];
  global.fetch = async (url, options = {}) => {
    addCalls.push({ url, options });
    if (url === '/api/cart/count') {
      return makeJsonResponse(200, { items_count: 1, total_quantity: 4 });
    }
    if (url.startsWith('/api/cart/merge')) {
      return makeJsonResponse(200, { ...sampleBackendCart, total_quantity: 5, merged_count: 1, skipped_items: [], warnings: [] });
    }
    return makeJsonResponse(201, { ...sampleBackendCart, total_quantity: 3 });
  };
  await cartApi.addItem({ item_type: 'catalog', product_id: 1, variant_id: 2, quantity: 1 }, { locale: 'rus' });
  assert.equal(addCalls[0].url, '/api/cart/items?locale=rus');
  assert.equal(addCalls[0].options.method, 'POST');
  assert.equal(addCalls[0].options.headers.Authorization, `Bearer ${validCustomerToken}`);
  assert.equal(store.get('rpl_cart_count'), '3');

  const count = await cartApi.fetchCount();
  assert.equal(count, 4);
  assert.equal(store.get('rpl_cart_count'), '4');

  const merged = await cartApi.mergeCart({ locale: 'rus' });
  assert.equal(merged.total_quantity, 5);
  assert.equal(addCalls[2].url, '/api/cart/merge?locale=rus');
  assert.deepEqual(JSON.parse(addCalls[2].options.body), { items: [] });

  // Guest mode sends credentials: 'same-origin' and no Authorization header
  const savedSession = store.get('rpl_customer_session_v1');
  store.delete('rpl_customer_session_v1');
  const guestCalls = [];
  global.fetch = async (url, options = {}) => {
    guestCalls.push({ url, options });
    return makeJsonResponse(201, { ...sampleBackendCart, is_guest: true, total_quantity: 1 });
  };
  await cartApi.addItem({ item_type: 'catalog', product_id: 1, variant_id: 2, quantity: 1 }, { locale: 'ger' });
  assert.equal(guestCalls[0].options.credentials, 'same-origin');
  assert.equal(guestCalls[0].options.headers.Authorization, undefined);
  assert.equal(await cartApi.mergeCart(), null);
  store.set('rpl_customer_session_v1', savedSession);

  // 7. ConfiguratorModel & ServiceConfiguratorModel toCartItemPayload
  const { ConfiguratorModel } = await moduleAt('models/ConfiguratorModel.js');
  const cfgModel = new ConfiguratorModel();
  cfgModel.settings = { min_length_m: 1, max_length_m: 100, splice_allowance_until_mm: 12, splice_allowance_until_m: 0.5, splice_allowance_over_m: 1, urgent_surcharge_per_splice: 10, urgent_max_splices: 4 };
  cfgModel.hasValidSelection = () => true;
  cfgModel.state.selectedProductId = 10;
  cfgModel.state.selectedColorId = 20;
  cfgModel.state.diameterMm = 12;
  cfgModel.state.lengthM = 15;
  cfgModel.state.quantity = 2;
  cfgModel.state.endA = { typeCode: 'eye', spliceTypeId: 3, eyeSizeCm: 25 };
  cfgModel.state.endB = { typeCode: 'cut', spliceTypeId: null, eyeSizeCm: 10 };
  cfgModel.state.selectedExtraIds = new Set([9, 4]);
  cfgModel.state.isUrgent = true;
  assert.deepEqual(cfgModel.toCartItemPayload(), {
    item_type: 'rope_config',
    product_id: 10,
    color_id: 20,
    diameter_mm: 12,
    length_m: 15,
    quantity: 2,
    end_a_type_id: 3,
    end_a_eye_size_cm: 25,
    end_b_type_id: null,
    end_b_eye_size_cm: null,
    extra_ids: [4, 9],
    is_urgent: true,
  });

  const { ServiceConfiguratorModel } = await moduleAt('models/ServiceConfiguratorModel.js');
  const loopModel = new ServiceConfiguratorModel('loop_only');
  loopModel.init({
    settings: { urgent_max_splices: 4, currency: 'EUR' },
    splice_materials: [{ id: 2 }],
    splice_types: [{ id: 5, category: 'loop', is_active: true }],
    extras: [{ id: 8, billing_type: 'fixed', is_active: true }],
  });
  loopModel.set('eye', 18);
  loopModel.set('extra', 8);
  loopModel.set('urgent', true);
  assert.deepEqual(loopModel.toCartItemPayload(), {
    item_type: 'service_loop',
    splice_type_id: 5,
    splice_material_id: 2,
    diameter_mm: 8,
    eye_size_cm: 18,
    quantity: 1,
    extra_ids: [8],
    is_urgent: true,
  });

  const spliceModel = new ServiceConfiguratorModel('splice_only');
  spliceModel.init({
    settings: { urgent_max_splices: 4, currency: 'EUR' },
    splice_materials: [{ id: 3 }],
    splice_types: [{ id: 6, category: 'splice', is_active: true }],
    extras: [],
  });
  assert.deepEqual(spliceModel.toCartItemPayload(), {
    item_type: 'service_splice',
    splice_type_id: 6,
    splice_material_id: 3,
    diameter_mm: 8,
    eye_size_cm: null,
    quantity: 1,
    extra_ids: [],
    is_urgent: false,
  });

  // 8. i18n dictionary coverage for new orders/checkout/cart keys
  const { dictionary } = await loadModule('i18n/dictionary.js');
  const dictKeys = new Set(dictionary.map((entry) => entry[0]));
  for (const key of [
    'Возвращён',
    'Загрузка деталей заказа…',
    'Не удалось загрузить детали заказа. Попробуйте ещё раз.',
    'Доп. опции',
    'Онлайн-оплата',
    'Позиция недоступна для заказа.',
    'Оформление заказа',
    'Индекс',
    'Город',
    'Улица и дом',
    'Компания',
    'Комментарий к заказу',
    'Оформляем заказ…',
    'Подтвердить заказ',
    'В корзину',
    'Добавить в корзину',
    'Добавляем…',
    'Добавлено в корзину',
    'Перейти в корзину',
    'Не удалось добавить в корзину',
  ]) {
    assert.equal(dictKeys.has(key), true, `Missing i18n key: ${key}`);
  }

  console.log('PASS: customer orders API, backend/guest cart API + merge/count, CartModel, configurator cart payloads, AccountOrdersView XSS/workshop gating, AdminOrderModel/API/navigation, i18n');
})().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
