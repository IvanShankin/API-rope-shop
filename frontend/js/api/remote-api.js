// Локальный запуск и туннель используют единый относительный /api (проксируется через nginx rope-site).
// При необходимости переопределить адрес API укажите его здесь:
// window.__API_BASE_URL__ = '';
// Публичный Site Key для Cloudflare Turnstile (оставьте пустым, чтобы отключить капчу локально):
window.__TURNSTILE_SITE_KEY__ = '0x4AAAAAAHHLpLHvAdDz29AI';

(function () {
  if (/^\/(?:admin|login)(?:\.html|\/|$)/.test(window.location.pathname)) return;
  const root = document.documentElement;
  let lang = 'de';
  try {
    const query = new URLSearchParams(window.location.search).get('lang');
    if (['ru', 'en', 'de', 'cs', 'fr'].indexOf(query) !== -1) lang = query;
  } catch (e) {
    lang = 'de';
  }
  root.classList.add('rpl-i18n-pending', 'rpl-contacts-pending');
  if (lang !== 'ru') root.classList.add('rpl-i18n-page-pending');
  window.setTimeout(function () {
    root.classList.remove('rpl-i18n-pending', 'rpl-i18n-page-pending', 'rpl-contacts-pending');
  }, 1200);
})();
