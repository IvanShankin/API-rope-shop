import { customerAuthApi } from '../../api/customerAuthApi.js';
import { getLanguage } from '../../i18n/locale.js';
import { translate } from '../../i18n/translate.js';

const withLang = (path) => {
  const lang = getLanguage();
  if (!lang || lang === 'de') return path;
  const sep = path.includes('?') ? '&' : '?';
  return `${path}${sep}lang=${encodeURIComponent(lang)}`;
};

const shortAccountLabel = (user) => {
  if (!user) return translate('Войти');
  const raw = user.account_type === 'b2b' && user.company?.company_name
    ? user.company.company_name
    : (user.full_name || user.email || translate('Кабинет'));
  return raw.split(/\s+/)[0].slice(0, 18);
};

let toastTimer = 0;

function showShopToast(message) {
  let toast = document.querySelector('.header-toast');
  if (toast) toast.remove();
  toast = document.createElement('div');
  toast.className = 'header-toast';
  toast.setAttribute('role', 'status');
  toast.textContent = message;
  document.body.append(toast);
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.remove(), 3400);
}

/**
 * Идемпотентно добавляет в шапку и мобильное меню ссылки «Войти / Кабинет» и корзину со счётчиком.
 * Работает и на страницах с app.js (HeaderView), и на главной index.html (через i18n/public.js).
 */
export function initHeaderShopTools(root = document.querySelector('.header')) {
  if (!root || document.querySelector('.admin')) return;
  if (root.dataset.shopToolsReady === 'true') return;
  root.dataset.shopToolsReady = 'true';

  const actions = root.querySelector('.header__actions');
  if (actions && !actions.querySelector('.header__shop-tools')) {
    const wrap = document.createElement('div');
    wrap.className = 'header__shop-tools';
    wrap.setAttribute('data-no-translate', '');
    wrap.innerHTML = `
      <a class="header__tool-link header__account-link" href="${withLang('/auth/')}" data-header-account>
        <svg class="header__tool-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
          <circle cx="12" cy="7" r="4"/>
        </svg>
        <span class="header__tool-label" data-header-account-label></span>
        <span class="header__account-badge" data-header-account-badge hidden>B2B</span>
      </a>
      <a class="header__tool-link header__cart-link" href="#cart" data-header-cart aria-label="${translate('Корзина')}">
        <svg class="header__tool-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="9" cy="20" r="1.5"/>
          <circle cx="18" cy="20" r="1.5"/>
          <path d="M2 3h3l2.6 11.2a2 2 0 0 0 2 1.6h8.2a2 2 0 0 0 2-1.5L21 7H6"/>
        </svg>
        <span class="header__cart-count" data-header-cart-count>0</span>
      </a>
    `;
    const cta = actions.querySelector('.header__button');
    if (cta) actions.insertBefore(wrap, cta);
    else actions.append(wrap);
  }

  const menu = document.getElementById('mobile-menu');
  const mobileFooter = menu?.querySelector('.mobile-menu__footer');
  if (mobileFooter && !mobileFooter.querySelector('.mobile-menu__shop-tools')) {
    const mobileWrap = document.createElement('div');
    mobileWrap.className = 'mobile-menu__shop-tools';
    mobileWrap.setAttribute('data-no-translate', '');
    mobileWrap.innerHTML = `
      <a class="mobile-menu__tool-link" href="${withLang('/auth/')}" data-header-account>
        <svg class="header__tool-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
          <circle cx="12" cy="7" r="4"/>
        </svg>
        <span data-header-account-label></span>
      </a>
      <a class="mobile-menu__tool-link" href="#cart" data-header-cart aria-label="${translate('Корзина')}">
        <svg class="header__tool-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="9" cy="20" r="1.5"/>
          <circle cx="18" cy="20" r="1.5"/>
          <path d="M2 3h3l2.6 11.2a2 2 0 0 0 2 1.6h8.2a2 2 0 0 0 2-1.5L21 7H6"/>
        </svg>
        <span class="header__cart-count" data-header-cart-count>0</span>
      </a>
    `;
    mobileFooter.prepend(mobileWrap);
  }

  const sync = () => {
    const user = customerAuthApi.getSession();
    const cartCount = customerAuthApi.getCartCount();
    const isAccountPage = /^\/account(?:\/|$)/.test(window.location.pathname);
    const isAuthPage = /^\/auth(?:\/|$)/.test(window.location.pathname);

    root.querySelectorAll('[data-header-account]').forEach((link) => {
      link.href = withLang(user ? '/account/' : '/auth/');
      link.classList.toggle('header__tool-link--active', isAccountPage || isAuthPage);
      link.setAttribute('aria-label', user ? translate('Личный кабинет') : translate('Войти'));
      const labelEl = link.querySelector('[data-header-account-label]');
      if (labelEl) labelEl.textContent = shortAccountLabel(user);
      const badgeEl = link.querySelector('[data-header-account-badge]');
      if (badgeEl) badgeEl.hidden = !(user && user.account_type === 'b2b');
    });

    root.querySelectorAll('[data-header-cart-count]').forEach((badge) => {
      badge.textContent = String(cartCount);
      badge.classList.toggle('header__cart-count--filled', cartCount > 0);
    });
  };

  root.querySelectorAll('[data-header-cart]').forEach((cartLink) => {
    cartLink.addEventListener('click', (event) => {
      event.preventDefault();
      showShopToast(translate('Корзина и оформление заказа — следующий этап дизайна. Сейчас доступен личный кабинет.'));
    });
  });

  window.addEventListener('rpl:auth-change', sync);
  window.addEventListener('rpl:cart-change', sync);
  sync();
}
