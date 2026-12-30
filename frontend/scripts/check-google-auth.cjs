const assert = require('node:assert/strict');
const loadModule = require('./frontend-module.cjs');

function makeJwt(expOffsetSeconds) {
  const header = Buffer.from(JSON.stringify({ alg: 'HS256', typ: 'JWT' })).toString('base64url');
  const payload = Buffer.from(JSON.stringify({
    sub: '42',
    exp: Math.floor(Date.now() / 1000) + expOffsetSeconds,
  })).toString('base64url');
  return `${header}.${payload}.sig`;
}

function makeJsonResponse(status, data, extraHeaders = {}) {
  const normalized = { 'content-type': 'application/json' };
  for (const [k, v] of Object.entries(extraHeaders)) {
    normalized[String(k).toLowerCase()] = String(v);
  }
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: (name) => normalized[String(name).toLowerCase()] || null },
    json: async () => data,
    text: async () => JSON.stringify(data),
  };
}

function makeMockEnv() {
  const store = new Map();
  const events = [];
  const historyCalls = [];
  const locationState = {
    href: 'http://localhost/auth/?lang=de',
    pathname: '/auth/',
    search: '?lang=de',
    assigned: [],
    replaced: [],
    assign(url) {
      this.assigned.push(url);
    },
    replace(url) {
      this.replaced.push(url);
    },
  };

  function setHref(href) {
    const u = new URL(href, 'http://localhost');
    locationState.href = u.href;
    locationState.pathname = u.pathname;
    locationState.search = u.search;
  }

  const rootEl = {
    innerHTML: '',
    querySelector: () => null,
    querySelectorAll: () => [],
  };

  const doc = {
    documentElement: { lang: 'de' },
    querySelector: (selector) => (selector === '[data-customer-auth]' ? rootEl : null),
    querySelectorAll: () => [],
  };

  const win = {
    __API_BASE_URL__: '/api',
    location: locationState,
    history: {
      replaceState(_state, _title, url) {
        historyCalls.push(url);
        setHref(url);
      },
    },
    localStorage: {
      getItem: (k) => (store.has(k) ? store.get(k) : null),
      setItem: (k, v) => store.set(k, String(v)),
      removeItem: (k) => store.delete(k),
      clear: () => store.clear(),
    },
    dispatchEvent(event) {
      events.push(event);
    },
    addEventListener() {},
    removeEventListener() {},
  };

  class MockCustomEvent {
    constructor(type, options = {}) {
      this.type = type;
      this.detail = options.detail;
    }
  }

  global.window = win;
  global.document = doc;
  global.CustomEvent = MockCustomEvent;

  return {
    store,
    events,
    historyCalls,
    locationState,
    rootEl,
    setHref,
    seedAdminTokens() {
      store.set('rope_access_token', 'ADMIN_ACCESS_KEEP');
      store.set('rope_refresh_token', 'ADMIN_REFRESH_KEEP');
      store.set('rope_user_info', '{"role":"admin","id":1}');
    },
    assertAdminTokensIntact() {
      assert.equal(store.get('rope_access_token'), 'ADMIN_ACCESS_KEEP');
      assert.equal(store.get('rope_refresh_token'), 'ADMIN_REFRESH_KEEP');
      assert.equal(store.get('rope_user_info'), '{"role":"admin","id":1}');
    },
  };
}

const SAMPLE_BACKEND_USER = {
  id: 42,
  email: 'client@example.de',
  username: null,
  role: 'user',
  account_type: 'b2b',
  full_name: 'Max Mustermann',
  phone: '+49 40 123456',
  default_country_code: 'DE',
  default_city: 'Hamburg',
  default_postal_code: '20457',
  default_street: 'Am Kaiserkai 18',
  preferred_language: 'de',
  company_name: 'Nordsee Yachting GmbH',
  vat_id: 'DE318492051',
  company_phone: '+49 40 999000',
  company_website: 'https://nordsee-yachting.de',
  company_info: 'Marine rigging',
  email_verified: true,
  created_at: '2026-12-29T06:00:00Z',
  last_login_at: '2026-12-29T06:00:00Z',
};

const EXPECTED_GOOGLE_I18N_KEYS = [
  'Войти с помощью Google',
  'Завершаем вход через Google…',
  'Вход через Google был отменён.',
  'Сессия входа через Google истекла. Попробуйте ещё раз.',
  'E-mail в аккаунте Google не подтверждён.',
  'Вход через Google недоступен для этого аккаунта.',
  'Ваш аккаунт деактивирован. Обратитесь в поддержку.',
  'Не удалось войти через Google. Попробуйте ещё раз.',
  'Если аккаунт с таким e-mail существует, мы отправили ссылку для сброса пароля.',
  'Слишком много попыток. Попробуйте позже.',
  'Не удалось пройти проверку безопасности. Попробуйте ещё раз.',
  'Проверьте заполнение полей.',
  'Подтвердите, что вы не робот.',
  'Вход через Google',
  'Подключён',
  'Аккаунт связан с Google.',
  'Локальный пароль не задан',
  'Вы входите через Google. При желании можно задать пароль для входа по e-mail через ссылку восстановления.',
  'Задать пароль по e-mail',
  'Способы входа в личный кабинет.',
];

(async () => {
  const env = makeMockEnv();
  const { customerAuthApi } = await loadModule('api/customerAuthApi.js');
  const { CustomerAuthController } = await loadModule('controllers/CustomerAuthController.js');
  const { AuthView } = await loadModule('views/account/AuthView.js');
  const { dictionary } = await loadModule('i18n/dictionary.js');

  // 1. Open Redirect protection & parameter sanitization
  const badRedirects = [
    'https://evil.com',
    '//evil.com/phish',
    '/\\evil.com',
    'javascript:alert(1)',
    '/account/\r\nSet-Cookie:x=1',
  ];
  const controller = new CustomerAuthController();
  for (const bad of badRedirects) {
    const loginUrl = customerAuthApi.getGoogleLoginUrl({
      account_type: 'b2b',
      next: bad,
      lang: 'de',
    });
    const parsed = new URL(loginUrl, 'http://localhost');
    assert.equal(parsed.pathname, '/api/auth/google/login');
    assert.equal(parsed.searchParams.get('next'), '/account/', `getGoogleLoginUrl must sanitize: ${JSON.stringify(bad)}`);
    assert.equal(controller.safeNextUrl(bad), '/account/', `safeNextUrl must sanitize: ${JSON.stringify(bad)}`);
  }
  assert.equal(controller.safeNextUrl('/catalog/?cat=ropes'), '/catalog/?cat=ropes');

  for (const invalidType of ['official', 'admin', '<script>']) {
    const u = new URL(customerAuthApi.getGoogleLoginUrl({ account_type: invalidType }), 'http://localhost');
    assert.equal(u.searchParams.get('account_type'), 'b2c');
  }
  const b2bUrl = new URL(customerAuthApi.getGoogleLoginUrl({ account_type: 'b2b', lang: '  DE_EXTRA_LONG  ' }), 'http://localhost');
  assert.equal(b2bUrl.searchParams.get('account_type'), 'b2b');
  assert.equal(b2bUrl.searchParams.get('lang'), 'de_extra_l');

  // 2 & 3. Admin token isolation, exchange validation & profile normalization
  env.seedAdminTokens();
  let fetchCalls = [];
  global.fetch = async (url, options = {}) => {
    fetchCalls.push({ url, options });
    throw new Error(`Unexpected fetch call: ${url}`);
  };

  await assert.rejects(() => customerAuthApi.exchangeGoogleCode('   '));
  assert.equal(fetchCalls.length, 0, 'Empty code must fail before calling fetch');

  global.fetch = async (url, options = {}) => {
    fetchCalls.push({ url, options });
    return makeJsonResponse(200, { access_token: 'only_access' });
  };
  await assert.rejects(() => customerAuthApi.exchangeGoogleCode('partial_code'));
  assert.equal(customerAuthApi.getSession(), null);
  assert.equal(env.store.get('rpl_customer_access_token_v1'), undefined);
  env.assertAdminTokensIntact();

  const validAccess = makeJwt(3600);
  fetchCalls = [];
  env.events.length = 0;
  global.fetch = async (url, options = {}) => {
    fetchCalls.push({ url, options });
    if (url === '/api/auth/google/exchange') {
      return makeJsonResponse(200, {
        access_token: validAccess,
        refresh_token: 'cust_ref_1',
        token_type: 'bearer',
        is_new_user: true,
        next_url: '/account/',
        user: SAMPLE_BACKEND_USER,
      });
    }
    throw new Error(`Unexpected fetch: ${url}`);
  };

  const exchanged = await customerAuthApi.exchangeGoogleCode('one_time_code');
  assert.equal(exchanged.is_new_user, true);
  assert.equal(exchanged.next_url, '/account/');
  assert.equal(fetchCalls[0].options.method, 'POST');
  assert.deepEqual(JSON.parse(fetchCalls[0].options.body), { code: 'one_time_code' });
  assert.equal(env.store.get('rpl_customer_access_token_v1'), validAccess);
  assert.equal(env.store.get('rpl_customer_refresh_token_v1'), 'cust_ref_1');
  assert.equal(customerAuthApi.isBackendSession(), true);
  const session = customerAuthApi.getSession();
  assert.equal(session.id, 42);
  assert.equal(session.account_type, 'b2b');
  assert.deepEqual(session.address, {
    country_code: 'DE',
    city: 'Hamburg',
    postal_code: '20457',
    street: 'Am Kaiserkai 18',
  });
  assert.deepEqual(session.company, {
    company_name: 'Nordsee Yachting GmbH',
    vat_id: 'DE318492051',
    company_phone: '+49 40 999000',
    company_website: 'https://nordsee-yachting.de',
    company_info: 'Marine rigging',
  });
  assert.equal(env.events.some((e) => e.type === 'rpl:auth-change'), true);
  env.assertAdminTokensIntact();

  // 4. Expired JWT auto-refresh, 500 retains session, updateProfile, changePassword, logout, 404 refresh clears session
  const expiredAccess = makeJwt(-60);
  const refreshedAccess = makeJwt(3600);
  env.store.set('rpl_customer_access_token_v1', expiredAccess);
  fetchCalls = [];
  global.fetch = async (url, options = {}) => {
    fetchCalls.push({ url, options });
    assert.notEqual(options.headers?.Authorization, 'Bearer ADMIN_ACCESS_KEEP');
    if (url === '/api/auth/refresh_tokens') {
      assert.deepEqual(JSON.parse(options.body), { refresh_token: 'cust_ref_1' });
      return makeJsonResponse(200, {
        access_token: refreshedAccess,
        refresh_token: 'cust_ref_2',
        token_type: 'bearer',
      });
    }
    if (url === '/api/users/me' && options.method === 'GET') {
      assert.equal(options.headers.Authorization, `Bearer ${refreshedAccess}`);
      return makeJsonResponse(200, { ...SAMPLE_BACKEND_USER, full_name: 'Updated Name' });
    }
    throw new Error(`Unexpected fetch: ${url}`);
  };
  const synced = await customerAuthApi.syncSession();
  assert.equal(synced.full_name, 'Updated Name');
  assert.equal(env.store.get('rpl_customer_access_token_v1'), refreshedAccess);
  assert.equal(env.store.get('rpl_customer_refresh_token_v1'), 'cust_ref_2');
  assert.deepEqual(fetchCalls.map((c) => c.url), ['/api/auth/refresh_tokens', '/api/users/me']);
  env.assertAdminTokensIntact();

  // Temporary 500 keeps session intact
  global.fetch = async () => makeJsonResponse(500, { detail: 'Internal error' });
  const retained = await customerAuthApi.syncSession();
  assert.equal(retained.id, 42);
  assert.equal(customerAuthApi.isBackendSession(), true);
  env.assertAdminTokensIntact();

  // updateProfile sends flat UpdateUserProfileRequestDTO fields
  fetchCalls = [];
  global.fetch = async (url, options = {}) => {
    fetchCalls.push({ url, options });
    return makeJsonResponse(200, {
      ...SAMPLE_BACKEND_USER,
      full_name: 'New Name',
      default_city: 'Kiel',
      company_name: 'Kiel Rope AG',
    });
  };
  const updated = await customerAuthApi.updateProfile({
    full_name: 'New Name',
    phone: '+49 431 111',
    account_type: 'b2b',
    address: { country_code: 'de', city: 'Kiel', postal_code: '24103', street: 'Hafen 1' },
    company: { company_name: 'Kiel Rope AG', vat_id: 'DE111', company_phone: '+49 431 222', company_website: 'https://kiel.de' },
  });
  assert.equal(fetchCalls[0].url, '/api/users/me');
  assert.equal(fetchCalls[0].options.method, 'PATCH');
  assert.equal(fetchCalls[0].options.headers.Authorization, `Bearer ${refreshedAccess}`);
  assert.deepEqual(JSON.parse(fetchCalls[0].options.body), {
    full_name: 'New Name',
    phone: '+49 431 111',
    default_country_code: 'DE',
    default_city: 'Kiel',
    default_postal_code: '24103',
    default_street: 'Hafen 1',
    account_type: 'b2b',
    company_name: 'Kiel Rope AG',
    vat_id: 'DE111',
    company_phone: '+49 431 222',
    company_website: 'https://kiel.de',
  });
  assert.equal(updated.address.city, 'Kiel');
  assert.equal(customerAuthApi.getSession().company.company_name, 'Kiel Rope AG');

  // changePassword posts to /users/change-password
  fetchCalls = [];
  global.fetch = async (url, options = {}) => {
    fetchCalls.push({ url, options });
    return makeJsonResponse(200, { detail: 'Password changed successfully' });
  };
  await customerAuthApi.changePassword({ current_password: 'oldPassword1', new_password: 'newPassword2' });
  assert.equal(fetchCalls[0].url, '/api/users/change-password');
  assert.equal(fetchCalls[0].options.method, 'POST');
  assert.deepEqual(JSON.parse(fetchCalls[0].options.body), {
    current_password: 'oldPassword1',
    new_password: 'newPassword2',
  });

  // logout clears local session immediately and best-effort posts /auth/logout even on network failure
  fetchCalls = [];
  global.fetch = async (url, options = {}) => {
    fetchCalls.push({ url, options });
    assert.equal(customerAuthApi.getSession(), null, 'Local session must be cleared before logout request resolves');
    throw new TypeError('Network down');
  };
  await customerAuthApi.logout();
  assert.equal(fetchCalls[0].url, '/api/auth/logout');
  assert.equal(fetchCalls[0].options.method, 'POST');
  assert.equal(fetchCalls[0].options.headers.Authorization, `Bearer ${refreshedAccess}`);
  assert.deepEqual(JSON.parse(fetchCalls[0].options.body), { refresh_token: 'cust_ref_2' });
  assert.equal(customerAuthApi.isBackendSession(), false);
  env.assertAdminTokensIntact();

  // Refresh 404 clears customer session, leaves admin intact
  env.store.set('rpl_customer_access_token_v1', makeJwt(-60));
  env.store.set('rpl_customer_refresh_token_v1', 'dead_ref');
  env.store.set('rpl_customer_session_v1', JSON.stringify({ user_id: 42, auth_source: 'backend', user: { id: 42 } }));
  global.fetch = async (url) => {
    if (url === '/api/auth/refresh_tokens') return makeJsonResponse(404, { detail: 'Not found' });
    throw new Error(`Unexpected fetch: ${url}`);
  };
  const clearedAfter404 = await customerAuthApi.syncSession();
  assert.equal(clearedAfter404, null);
  assert.equal(customerAuthApi.getSession(), null);
  assert.equal(customerAuthApi.isBackendSession(), false);
  assert.equal(env.store.get('rpl_customer_access_token_v1'), undefined);
  assert.equal(env.store.get('rpl_customer_refresh_token_v1'), undefined);
  env.assertAdminTokensIntact();

  // 5. CustomerAuthController callback handling & XSS escaping
  // 5a. google_code cleared before exchange completes, lang preserved, prioritized over active session
  env.store.set('rpl_customer_access_token_v1', validAccess);
  env.store.set('rpl_customer_refresh_token_v1', 'cust_ref_active');
  env.store.set('rpl_customer_session_v1', JSON.stringify({ user_id: 42, auth_source: 'backend', user: { id: 42 } }));
  env.historyCalls.length = 0;
  env.locationState.replaced.length = 0;
  env.setHref('http://localhost/auth/?google_code=abc123&lang=en');
  let urlWasCleanedBeforeExchange = false;
  global.fetch = async (url) => {
    if (url === '/api/auth/google/exchange') {
      urlWasCleanedBeforeExchange = !env.locationState.search.includes('google_code')
        && env.locationState.search.includes('lang=en');
      return makeJsonResponse(200, {
        access_token: validAccess,
        refresh_token: 'cust_ref_new',
        token_type: 'bearer',
        is_new_user: false,
        next_url: '//evil.com/hijack',
        user: SAMPLE_BACKEND_USER,
      });
    }
    throw new Error(`Unexpected fetch: ${url}`);
  };
  const cbController = new CustomerAuthController();
  await cbController.init();
  assert.equal(urlWasCleanedBeforeExchange, true, 'google_code must be stripped before exchange finishes');
  assert.equal(env.historyCalls[0], '/auth/?lang=en');
  assert.equal(env.locationState.replaced[0], '/account/?lang=en', 'Unsafe next_url from server must fall back to /account/ (preserving lang)');

  // 5b. google_error clears URL, does not call exchange, prioritized over active session
  env.historyCalls.length = 0;
  env.locationState.replaced.length = 0;
  env.setHref('http://localhost/auth/?google_error=access_denied&lang=de');
  let exchangeCalledOnError = false;
  global.fetch = async () => {
    exchangeCalledOnError = true;
    throw new Error('Must not fetch on google_error');
  };
  const errController = new CustomerAuthController();
  await errController.init();
  assert.equal(exchangeCalledOnError, false);
  assert.equal(env.historyCalls[0], '/auth/?lang=de');
  assert.equal(errController.state.alert?.tone, 'error');
  assert.equal(env.locationState.replaced.length, 0);

  // 5c. XSS escaping in AuthView alerts
  const xssView = new AuthView(env.rootEl);
  xssView.render(
    {
      mode: 'login',
      accountType: 'b2c',
      alert: { tone: 'error', message: '<img src=x onerror=alert(1)>' },
      demoResetToken: '',
      busy: false,
    },
    { onSwitchMode() {}, onOpenReset() {}, onAccountTypeChange() {}, onGoogleAuth() {}, onSubmit() {} },
  );
  assert.equal(env.rootEl.innerHTML.includes('<img'), false, 'Raw <img tag must not appear in AuthView');
  assert.equal(env.rootEl.innerHTML.includes('&lt;img src=x onerror=alert(1)&gt;'), true);

  // 5d. handleGoogleAuth forwards account_type, next, lang
  env.locationState.assigned.length = 0;
  env.setHref('http://localhost/auth/?lang=fr&next=%2Faccount%2F%23orders');
  const startController = new CustomerAuthController();
  startController.state.accountType = 'b2b';
  startController.nextUrl = '/account/#orders';
  startController.view = { render() {} };
  startController.handleGoogleAuth();
  assert.equal(env.locationState.assigned.length, 1);
  const startUrl = new URL(env.locationState.assigned[0], 'http://localhost');
  assert.equal(startUrl.pathname, '/api/auth/google/login');
  assert.equal(startUrl.searchParams.get('account_type'), 'b2b');
  assert.equal(startUrl.searchParams.get('next'), '/account/#orders');
  assert.equal(startUrl.searchParams.get('lang'), 'fr');

  // 6. Email/password login, register, forgot-password, reset-password & secret-free logging
  // 6a. login: form-urlencoded + /users/me + provider='email', admin tokens intact
  fetchCalls = [];
  env.seedAdminTokens();
  const emailAccess = makeJwt(3600);
  global.fetch = async (url, options = {}) => {
    fetchCalls.push({ url, options });
    if (url === '/api/auth/login') {
      assert.equal(options.method, 'POST');
      assert.equal(options.headers['Content-Type'], 'application/x-www-form-urlencoded');
      const form = new URLSearchParams(options.body);
      assert.equal(form.get('username'), 'user@example.de');
      assert.equal(form.get('password'), 'Pass12345!');
      return makeJsonResponse(200, {
        access_token: emailAccess,
        refresh_token: 'email_ref_1',
        token_type: 'bearer',
      });
    }
    if (url === '/api/users/me') {
      assert.equal(options.headers.Authorization, `Bearer ${emailAccess}`);
      return makeJsonResponse(200, { ...SAMPLE_BACKEND_USER, email: 'user@example.de', account_type: 'b2c' });
    }
    throw new Error(`Unexpected fetch: ${url}`);
  };
  const loggedIn = await customerAuthApi.login({ email: '  USER@Example.de ', password: 'Pass12345!' });
  assert.equal(loggedIn.provider, 'email');
  assert.equal(customerAuthApi.isBackendSession(), true);
  assert.equal(env.store.get('rpl_customer_access_token_v1'), emailAccess);
  env.assertAdminTokensIntact();

  // 6b. login error mapping (401, 403 inactive, 429 Retry-After) & rollback on /users/me failure
  const origWarn = console.warn;
  const origError = console.error;
  const capturedLogs = [];
  console.warn = (...args) => capturedLogs.push(args.map((a) => (typeof a === 'string' ? a : JSON.stringify(a))).join(' '));
  console.error = (...args) => capturedLogs.push(args.map((a) => (typeof a === 'string' ? a : JSON.stringify(a))).join(' '));

  try {
    global.fetch = async () => makeJsonResponse(401, { detail: 'Invalid credentials' });
    await assert.rejects(
      () => customerAuthApi.login({ email: 'secret.user@example.de', password: 'SuperSecretPass999!' }),
      (err) => err.status === 401 && err.message === 'Неверный e-mail или пароль.',
    );

    global.fetch = async () => makeJsonResponse(403, { detail: 'User account is inactive' });
    await assert.rejects(
      () => customerAuthApi.login({ email: 'u@example.de', password: 'Pass12345!' }),
      (err) => err.status === 403 && err.message === 'Ваш аккаунт деактивирован. Обратитесь в поддержку.',
    );

    global.fetch = async () => makeJsonResponse(429, { detail: 'Too many login attempts' }, { 'Retry-After': '900' });
    await assert.rejects(
      () => customerAuthApi.login({ email: 'u@example.de', password: 'Pass12345!' }),
      (err) => err.status === 429 && err.retryAfter === 900 && err.message === 'Слишком много попыток. Попробуйте позже.',
    );

    // rollback when /users/me fails after /auth/login succeeds
    global.fetch = async (url) => {
      if (url === '/api/auth/login') {
        return makeJsonResponse(200, {
          access_token: emailAccess,
          refresh_token: 'email_ref_rollback',
          token_type: 'bearer',
        });
      }
      return makeJsonResponse(500, { detail: 'DB down' });
    };
    await assert.rejects(() => customerAuthApi.login({ email: 'u@example.de', password: 'Pass12345!' }));
    assert.equal(customerAuthApi.getSession(), null, 'Session must be rolled back if /users/me fails');
    assert.equal(env.store.get('rpl_customer_access_token_v1'), undefined);
    assert.equal(env.store.get('rpl_customer_refresh_token_v1'), undefined);
    env.assertAdminTokensIntact();

    // 6c. register: validation without fetch, B2C, B2B, 409, 400 captcha
    fetchCalls = [];
    global.fetch = async (url, options = {}) => {
      fetchCalls.push({ url, options });
      throw new Error('Must not call fetch on invalid register input');
    };
    await assert.rejects(() => customerAuthApi.register({ email: 'bad-email', password: 'Password123' }));
    await assert.rejects(() => customerAuthApi.register({ email: 'ok@example.de', password: 'short' }));
    assert.equal(fetchCalls.length, 0);

    fetchCalls = [];
    global.fetch = async (url, options = {}) => {
      fetchCalls.push({ url, options });
      const body = JSON.parse(options.body);
      return makeJsonResponse(201, {
        access_token: emailAccess,
        refresh_token: 'reg_ref_1',
        token_type: 'bearer',
        is_new_user: true,
        user: { ...SAMPLE_BACKEND_USER, email: body.email, account_type: body.account_type },
      });
    };
    const b2cUser = await customerAuthApi.register({
      account_type: 'b2c',
      email: 'newb2c@example.de',
      password: 'Password123!',
      preferred_language: 'DE',
      company_name: 'Should Not Be Sent',
    });
    assert.equal(b2cUser.provider, 'email');
    assert.deepEqual(JSON.parse(fetchCalls[0].options.body), {
      email: 'newb2c@example.de',
      password: 'Password123!',
      account_type: 'b2c',
      preferred_language: 'de',
    });

    await customerAuthApi.register({
      account_type: 'b2b',
      email: 'newb2b@example.de',
      password: 'Password123!',
      preferred_language: 'en',
      company_name: 'Acme GmbH',
      vat_id: 'DE999888777',
      company_phone: '+49 40 123',
      company_website: 'https://acme.de',
    });
    assert.deepEqual(JSON.parse(fetchCalls[1].options.body), {
      email: 'newb2b@example.de',
      password: 'Password123!',
      account_type: 'b2b',
      preferred_language: 'en',
      company_name: 'Acme GmbH',
      vat_id: 'DE999888777',
      company_phone: '+49 40 123',
      company_website: 'https://acme.de',
    });

    global.fetch = async () => makeJsonResponse(409, { detail: 'conflict user already exists' });
    await assert.rejects(
      () => customerAuthApi.register({ email: 'dup@example.de', password: 'Password123!' }),
      (err) => err.status === 409 && err.message === 'Аккаунт с таким e-mail уже существует.',
    );

    global.fetch = async () => makeJsonResponse(400, { detail: 'Captcha verification failed' });
    await assert.rejects(
      () => customerAuthApi.register({ email: 'cap@example.de', password: 'Password123!' }),
      (err) => err.status === 400 && err.message === 'Не удалось пройти проверку безопасности. Попробуйте ещё раз.',
    );

    // 6d. forgot-password & reset-password (no demo_token, 400 expired, token stripped from URL)
    fetchCalls = [];
    global.fetch = async (url, options = {}) => {
      fetchCalls.push({ url, options });
      return makeJsonResponse(200, { detail: 'If an account with that email exists, a password reset link has been sent.' });
    };
    const forgotRes = await customerAuthApi.requestPasswordReset({ email: 'reset@example.de', lang: 'fr' });
    assert.equal(forgotRes.ok, true);
    assert.equal('demo_token' in forgotRes, false);
    assert.equal(fetchCalls[0].url, '/api/auth/forgot-password');
    assert.deepEqual(JSON.parse(fetchCalls[0].options.body), { email: 'reset@example.de', lang: 'fr' });

    fetchCalls = [];
    global.fetch = async (url, options = {}) => {
      fetchCalls.push({ url, options });
      return makeJsonResponse(200, { detail: 'Password has been reset successfully.' });
    };
    const resetRes = await customerAuthApi.resetPassword({
      token: 'valid_reset_tok',
      new_password: 'NewPassword123!',
      confirm_password: 'NewPassword123!',
    });
    assert.equal(resetRes.ok, true);
    assert.equal(fetchCalls[0].url, '/api/auth/reset-password');
    assert.deepEqual(JSON.parse(fetchCalls[0].options.body), {
      token: 'valid_reset_tok',
      new_password: 'NewPassword123!',
      confirm_password: 'NewPassword123!',
    });

    global.fetch = async () => makeJsonResponse(400, { detail: 'Invalid or expired password reset token' });
    await assert.rejects(
      () => customerAuthApi.resetPassword({ token: 'secret_reset_tok_999', new_password: 'NewPassword123!' }),
      (err) => err.status === 400 && err.message === 'Ссылка для сброса пароля недействительна или истекла.',
    );

    // 6e. Ensure secrets never leaked to logger output
    const combinedLogs = capturedLogs.join('\n');
    assert.equal(combinedLogs.includes('SuperSecretPass999!'), false, 'Password must never appear in logs');
    assert.equal(combinedLogs.includes('secret_reset_tok_999'), false, 'Reset token must never appear in logs');
    assert.equal(combinedLogs.includes('secret.user@example.de'), false, 'Email must never appear in logs');
  } finally {
    console.warn = origWarn;
    console.error = origError;
  }

  // 6f. CustomerAuthController strips reset token from URL immediately while keeping it in memory
  env.store.delete('rpl_customer_session_v1');
  env.store.delete('rpl_customer_access_token_v1');
  env.store.delete('rpl_customer_refresh_token_v1');
  env.historyCalls.length = 0;
  env.setHref('http://localhost/auth/?mode=reset&token=secret_reset_123&lang=en');
  const resetController = new CustomerAuthController();
  await resetController.init();
  assert.equal(resetController.state.mode, 'reset');
  assert.equal(resetController.state.resetToken, 'secret_reset_123');
  assert.equal(env.historyCalls[0], '/auth/?mode=reset&lang=en');
  assert.equal(env.locationState.search.includes('secret_reset_123'), false);

  // 6g. Form submission errors update feedback in place without overwriting root.innerHTML (form fields preserved)
  const alertBox = { innerHTML: '' };
  const submitBtn = { disabled: false };
  const googleBtn = { disabled: false };
  let rootOverwrites = 0;
  const preserveRoot = {
    _html: '<form><input value="keep@example.de"></form>',
    get innerHTML() { return this._html; },
    set innerHTML(val) { rootOverwrites += 1; this._html = val; },
    querySelector: (sel) => (sel === '[data-auth-alert]' ? alertBox : null),
    querySelectorAll: (sel) => (sel === '.auth-submit, [data-google-auth]' ? [submitBtn, googleBtn] : []),
  };
  const preserveController = new CustomerAuthController();
  preserveController.view = new AuthView(preserveRoot);
  await preserveController.handleSubmit('register', {
    email: 'keep@example.de',
    password: 'short',
    confirm_password: 'short',
  });
  assert.equal(rootOverwrites, 0, 'Form error must not re-render root.innerHTML and wipe inputs');
  assert.equal(submitBtn.disabled, false);
  assert.equal(googleBtn.disabled, false);
  assert.equal(alertBox.innerHTML.includes('auth-alert--error'), true);

  // XSS escaping still holds on in-place feedback update
  preserveController.view.updateFeedback({
    busy: false,
    alert: { tone: 'error', message: '<img src=x onerror=alert(1)>' },
  });
  assert.equal(alertBox.innerHTML.includes('<img'), false);
  assert.equal(alertBox.innerHTML.includes('&lt;img src=x onerror=alert(1)&gt;'), true);

  // 6h. Cloudflare Turnstile widget integration (disabled by default, required & reset when enabled)
  const { isTurnstileEnabled } = await loadModule('ui/turnstileWidget.js');
  delete global.window.__TURNSTILE_SITE_KEY__;
  assert.equal(isTurnstileEnabled(), false);

  let turnstileResetCount = 0;
  let turnstileCallback = null;
  global.window.__TURNSTILE_SITE_KEY__ = '1x00000000000000000000AA';
  global.window.turnstile = {
    render(_container, opts) {
      turnstileCallback = opts.callback;
      return 'mock-widget-1';
    },
    reset() {
      turnstileResetCount += 1;
    },
    remove() {},
  };
  assert.equal(isTurnstileEnabled(), true);

  const tsController = new CustomerAuthController();
  tsController.view = new AuthView(preserveRoot);
  await tsController.turnstile.mount({ isConnected: true }, { language: 'de' });

  // register without token fails client-side before fetch
  let tsFetchCalls = [];
  global.fetch = async (url, options = {}) => {
    tsFetchCalls.push({ url, options });
    throw new Error('Must not fetch without Turnstile token');
  };
  await tsController.handleSubmit('register', {
    email: 'ts@example.de',
    password: 'Password123!',
    confirm_password: 'Password123!',
  });
  assert.equal(tsFetchCalls.length, 0);
  assert.equal(tsController.state.alert?.tone, 'error');
  assert.equal(turnstileResetCount, 0, 'Client-side validation error must not reset Turnstile');

  // register with token sends captcha_token; 409 resets widget
  turnstileCallback('cf_tok_register_1');
  tsFetchCalls = [];
  global.fetch = async (url, options = {}) => {
    tsFetchCalls.push({ url, options });
    return makeJsonResponse(409, { detail: 'conflict user already exists' });
  };
  await tsController.handleSubmit('register', {
    email: 'ts@example.de',
    password: 'Password123!',
    confirm_password: 'Password123!',
  });
  assert.equal(tsFetchCalls.length, 1);
  assert.equal(JSON.parse(tsFetchCalls[0].options.body).captcha_token, 'cf_tok_register_1');
  assert.equal(turnstileResetCount, 1);

  // forgot sends captcha_token and resets widget on success
  turnstileCallback('cf_tok_forgot_1');
  tsFetchCalls = [];
  global.fetch = async (url, options = {}) => {
    tsFetchCalls.push({ url, options });
    return makeJsonResponse(200, { detail: 'ok' });
  };
  await tsController.handleSubmit('forgot', { email: 'ts@example.de' });
  assert.equal(tsFetchCalls.length, 1);
  assert.equal(JSON.parse(tsFetchCalls[0].options.body).captcha_token, 'cf_tok_forgot_1');
  assert.equal(turnstileResetCount, 2);

  delete global.window.__TURNSTILE_SITE_KEY__;
  delete global.window.turnstile;

  // 6i. has_password & google_linked preservation and Account Security rendering (3 states)
  global.fetch = async (url) => {
    if (url === '/api/auth/google/exchange') {
      return makeJsonResponse(200, {
        access_token: validAccess,
        refresh_token: 'cust_ref_flags',
        token_type: 'bearer',
        is_new_user: false,
        next_url: '/account/',
        user: { ...SAMPLE_BACKEND_USER, has_password: false, google_linked: true },
      });
    }
    throw new Error(`Unexpected fetch: ${url}`);
  };
  const flagsRes = await customerAuthApi.exchangeGoogleCode('flags_code');
  assert.equal(flagsRes.user.has_password, false);
  assert.equal(flagsRes.user.google_linked, true);

  global.fetch = async () => makeJsonResponse(200, { ...SAMPLE_BACKEND_USER, has_password: true, google_linked: true });
  const bothFlags = await customerAuthApi.syncSession();
  assert.equal(bothFlags.has_password, true);
  assert.equal(bothFlags.google_linked, true);

  const { renderAccountSecurity } = await loadModule('views/account/AccountProfileView.js');
  // State 1: local account only
  const localHtml = renderAccountSecurity({ user: { has_password: true, google_linked: false }, securityAlert: null });
  assert.equal(localHtml.includes('data-security-form'), true);
  assert.equal(localHtml.includes('/auth/?mode=forgot'), false);
  assert.equal(localHtml.includes('order-status--success'), false);

  // State 2: Google-only account (no local password)
  const googleOnlyHtml = renderAccountSecurity({ user: { has_password: false, google_linked: true }, securityAlert: null });
  assert.equal(googleOnlyHtml.includes('data-security-form'), false);
  assert.equal(googleOnlyHtml.includes('/auth/?mode=forgot&switch=1'), true);
  assert.equal(googleOnlyHtml.includes('order-status--success'), true);

  // State 3: Google + local password
  const hybridHtml = renderAccountSecurity({ user: { has_password: true, google_linked: true }, securityAlert: null });
  assert.equal(hybridHtml.includes('data-security-form'), true);
  assert.equal(hybridHtml.includes('/auth/?mode=forgot'), false);
  assert.equal(hybridHtml.includes('order-status--success'), true);

  // 7. i18n completeness for Google OAuth and email auth strings (5 non-empty languages: ru, en, de, cs, fr)
  const dictMap = new Map(dictionary.map((row) => [row[0], row]));
  for (const key of EXPECTED_GOOGLE_I18N_KEYS) {
    const row = dictMap.get(key);
    assert.ok(row, `Missing i18n entry for: ${key}`);
    assert.equal(row.length, 5, `Expected 5 translations for: ${key}`);
    for (let i = 0; i < 5; i += 1) {
      assert.equal(typeof row[i], 'string');
      assert.ok(row[i].trim().length > 0, `Empty translation[${i}] for: ${key}`);
    }
  }

  console.log('PASS: Google OAuth open-redirect protection, token isolation, exchange/normalization, JWT refresh, callback cleanup, XSS escaping, and i18n checks');
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
