import { BaseView } from '../BaseView.js';
import { escapeHtml, t } from '../../utils/shopFormatters.js';
import { bindPhoneMasks } from '../../utils/phoneMask.js';

const EYE_SHOW_SVG = `
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/>
    <circle cx="12" cy="12" r="3"/>
  </svg>`;

const EYE_HIDE_SVG = `
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="M17.94 17.94A10.4 10.4 0 0 1 12 19c-6.4 0-10-7-10-7a18.5 18.5 0 0 1 5.06-5.94"/>
    <path d="M9.9 4.24A9.1 9.1 0 0 1 12 4c6.4 0 10 7 10 7a18.6 18.6 0 0 1-2.16 3.19"/>
    <path d="M14.12 14.12a3 3 0 1 1-4.24-4.24"/>
    <path d="M2 2l20 20"/>
  </svg>`;

const GOOGLE_G_SVG = `
  <svg class="auth-google-btn__icon" viewBox="0 0 24 24" aria-hidden="true">
    <path fill="#4285F4" d="M23.52 12.27c0-.85-.08-1.68-.22-2.48H12v4.69h6.46a5.52 5.52 0 0 1-2.4 3.62v3h3.88c2.27-2.09 3.58-5.17 3.58-8.83z"/>
    <path fill="#34A853" d="M12 24c3.24 0 5.95-1.07 7.94-2.9l-3.88-3c-1.07.72-2.45 1.15-4.06 1.15-3.12 0-5.77-2.11-6.72-4.95H1.28v3.1A12 12 0 0 0 12 24z"/>
    <path fill="#FBBC05" d="M5.28 14.3a7.2 7.2 0 0 1 0-4.6V6.6H1.28a12 12 0 0 0 0 10.8l4-3.1z"/>
    <path fill="#EA4335" d="M12 4.75c1.76 0 3.34.61 4.58 1.8l3.44-3.44C17.95 1.19 15.24 0 12 0A12 12 0 0 0 1.28 6.6l4 3.1c.95-2.84 3.6-4.95 6.72-4.95z"/>
  </svg>`;

function passwordFieldHtml({ id, name, label, placeholder, autocomplete, minlength = '' }) {
  return `
    <div class="auth-field">
      <label class="auth-label" for="${id}">${label}</label>
      <div class="auth-input-wrap">
        <input
          type="password"
          id="${id}"
          name="${name}"
          class="auth-input auth-input--password"
          placeholder="${placeholder}"
          autocomplete="${autocomplete}"
          ${minlength ? `minlength="${minlength}"` : ''}
          required
        >
        <button type="button" class="auth-eye" data-eye-target="${id}" aria-label="${t('Показать пароль')}" aria-pressed="false">
          ${EYE_SHOW_SVG}
        </button>
      </div>
    </div>
  `;
}

function alertHtml(alert) {
  if (!alert) return '';
  const tone = alert.tone || 'error';
  return `<div class="auth-alert auth-alert--${tone}" role="alert">${escapeHtml(alert.message)}</div>`;
}

export class AuthView extends BaseView {
  constructor(root) {
    super(root);
  }

  updateFeedback({ busy, alert }) {
    const alertBox = this.$('[data-auth-alert]');
    if (!alertBox) return false;
    alertBox.innerHTML = alertHtml(alert);
    this.$$('.auth-submit, [data-google-auth]').forEach((btn) => {
      btn.disabled = Boolean(busy);
    });
    return true;
  }

  readPreservedValues() {
    const form = this.$('[data-auth-form]');
    if (!form) return {};
    const names = ['email', 'company_name', 'vat_id', 'company_phone', 'company_website'];
    const result = {};
    names.forEach((name) => {
      const field = form.elements?.[name];
      if (field && typeof field.value === 'string') {
        result[name] = field.value;
      }
    });
    return result;
  }

  renderForm(state) {
    const { mode, accountType, alert, busy } = state;
    const values = state.values || {};

    if (mode === 'forgot') {
      return `
        <h2 class="auth-card__title">${t('Восстановление пароля')}</h2>
        <p class="auth-card__subtitle">${t('Укажите e-mail, привязанный к аккаунту — мы отправим временную ссылку для сброса пароля.')}</p>
        <form class="auth-form" data-auth-form="forgot" novalidate>
          <div class="auth-field">
            <label class="auth-label" for="forgot-email">E-mail</label>
            <input type="email" id="forgot-email" name="email" class="auth-input" value="${escapeHtml(values.email || '')}" placeholder="name@example.de" autocomplete="email" required>
          </div>
          ${state.turnstileEnabled ? '<div class="auth-captcha" data-turnstile-slot></div>' : ''}
          <div data-auth-alert>${alertHtml(alert)}</div>
          <button type="submit" class="auth-submit" ${busy ? 'disabled' : ''}>${t('Отправить ссылку')}</button>
          <div style="text-align:center;">
            <button type="button" class="auth-link" data-switch-mode="login">${t('← Вернуться ко входу')}</button>
          </div>
        </form>
      `;
    }

    if (mode === 'reset') {
      return `
        <h2 class="auth-card__title">${t('Новый пароль')}</h2>
        <p class="auth-card__subtitle">${t('Придумайте новый пароль длиной не менее 8 символов.')}</p>
        <form class="auth-form" data-auth-form="reset" novalidate>
          ${passwordFieldHtml({
            id: 'reset-password',
            name: 'new_password',
            label: t('Новый пароль (от 8 символов)'),
            placeholder: '••••••••',
            autocomplete: 'new-password',
            minlength: '8',
          })}
          ${passwordFieldHtml({
            id: 'reset-password-confirm',
            name: 'confirm_password',
            label: t('Повторите новый пароль'),
            placeholder: '••••••••',
            autocomplete: 'new-password',
            minlength: '8',
          })}
          <div data-auth-alert>${alertHtml(alert)}</div>
          <button type="submit" class="auth-submit" ${busy ? 'disabled' : ''}>${t('Сохранить пароль')}</button>
          <div style="text-align:center;">
            <button type="button" class="auth-link" data-switch-mode="login">${t('← Вернуться ко входу')}</button>
          </div>
        </form>
      `;
    }

    if (mode === 'register') {
      const isB2B = accountType === 'b2b';
      return `
        <h2 class="auth-card__title">${t('Создание аккаунта')}</h2>
        <form class="auth-form" data-auth-form="register" novalidate>
          <div class="auth-account-types" role="radiogroup" aria-label="${t('Тип аккаунта')}">
            <label class="auth-type-card ${!isB2B ? 'auth-type-card--active' : ''}">
              <input type="radio" name="account_type" value="b2c" ${!isB2B ? 'checked' : ''}>
              <span class="auth-type-card__title">
                <span>${t('Частный клиент')}</span>
              </span>
              <span class="auth-type-card__desc">${t('Только e-mail и пароль — быстрая регистрация')}</span>
            </label>
            <label class="auth-type-card ${isB2B ? 'auth-type-card--active' : ''}">
              <input type="radio" name="account_type" value="b2b" ${isB2B ? 'checked' : ''}>
              <span class="auth-type-card__title">
                <span>${t('Бизнес-клиент')}</span>
              </span>
              <span class="auth-type-card__desc">${t('С необязательными реквизитами компании')}</span>
            </label>
          </div>

          <div class="auth-field">
            <label class="auth-label" for="reg-email">E-mail</label>
            <input type="email" id="reg-email" name="email" class="auth-input" value="${escapeHtml(values.email || '')}" placeholder="name@example.de" autocomplete="email" required>
          </div>

          ${passwordFieldHtml({
            id: 'reg-password',
            name: 'password',
            label: t('Пароль (от 8 символов)'),
            placeholder: '••••••••',
            autocomplete: 'new-password',
            minlength: '8',
          })}

          ${passwordFieldHtml({
            id: 'reg-password-confirm',
            name: 'confirm_password',
            label: t('Повторите пароль'),
            placeholder: '••••••••',
            autocomplete: 'new-password',
            minlength: '8',
          })}

          ${isB2B ? `
            <div class="auth-b2b-fields">
              <p class="auth-b2b-fields__title">${t('Реквизиты компании (необязательно)')}</p>
              <div class="auth-field">
                <label class="auth-label" for="reg-company-name">${t('Наименование компании / регистрация')} <span class="auth-label__optional">(${t('необязательно')})</span></label>
                <input type="text" id="reg-company-name" name="company_name" class="auth-input" value="${escapeHtml(values.company_name || '')}" placeholder="Nordsee Yachting GmbH">
              </div>
              <div class="auth-field">
                <label class="auth-label" for="reg-vat-id">${t('USt-IdNr. (VAT-номер)')} <span class="auth-label__optional">(${t('при наличии')})</span></label>
                <input type="text" id="reg-vat-id" name="vat_id" class="auth-input" value="${escapeHtml(values.vat_id || '')}" placeholder="DE123456789">
              </div>
              <div class="auth-field">
                <label class="auth-label" for="reg-company-phone">${t('Телефон компании')} <span class="auth-label__optional">(${t('необязательно')})</span></label>
                <input type="tel" id="reg-company-phone" name="company_phone" class="auth-input" value="${escapeHtml(values.company_phone || '')}" placeholder="+49 40 000000">
              </div>
              <div class="auth-field">
                <label class="auth-label" for="reg-company-website">${t('Сайт или информация о деятельности')} <span class="auth-label__optional">(${t('необязательно')})</span></label>
                <input type="text" id="reg-company-website" name="company_website" class="auth-input" value="${escapeHtml(values.company_website || '')}" placeholder="https://example.de">
              </div>
            </div>
          ` : ''}

          ${state.turnstileEnabled ? '<div class="auth-captcha" data-turnstile-slot></div>' : ''}
          <div data-auth-alert>${alertHtml(alert)}</div>
          <button type="submit" class="auth-submit" ${busy ? 'disabled' : ''}>${t('Зарегистрироваться')}</button>
        </form>
      `;
    }

    return `
      <h2 class="auth-card__title">${t('Вход в кабинет')}</h2>
      <form class="auth-form" data-auth-form="login" novalidate>
        <div class="auth-field">
          <label class="auth-label" for="login-email">E-mail</label>
          <input type="email" id="login-email" name="email" class="auth-input" value="${escapeHtml(values.email || '')}" placeholder="name@example.de" autocomplete="email" required>
        </div>

        <div class="auth-field">
          <div class="auth-field__row">
            <label class="auth-label" for="login-password">${t('Пароль')}</label>
            <button type="button" class="auth-link" data-switch-mode="forgot">${t('Забыли пароль?')}</button>
          </div>
          <div class="auth-input-wrap">
            <input type="password" id="login-password" name="password" class="auth-input auth-input--password" placeholder="••••••••" autocomplete="current-password" required>
            <button type="button" class="auth-eye" data-eye-target="login-password" aria-label="${t('Показать пароль')}" aria-pressed="false">
              ${EYE_SHOW_SVG}
            </button>
          </div>
        </div>

        <div data-auth-alert>${alertHtml(alert)}</div>
        <button type="submit" class="auth-submit" ${busy ? 'disabled' : ''}>${t('Войти')}</button>
      </form>
    `;
  }

  render(state, handlers) {
    if (!this.root) return;
    const showTabs = state.mode === 'login' || state.mode === 'register';

    this.root.innerHTML = `
      <div class="shop-page shop-page--auth">
        <div class="shop-page__inner">
          <div class="auth-shell" data-no-translate>
            <section class="auth-intro">
              <h1 class="auth-intro__title">${t('Заказы, доставка DHL и реквизиты в одном месте')}</h1>
              <p class="auth-intro__text">
                ${t('Отслеживайте статус изготовления канатов и услуг сращивания, просматривайте трек-номер DHL, оплачивайте заказы онлайн и сохраняйте адрес доставки.')}
              </p>
            </section>

            <section class="auth-card">
              ${showTabs ? `
                <div class="auth-tabs" role="tablist">
                  <button type="button" class="auth-tabs__btn ${state.mode === 'login' ? 'auth-tabs__btn--active' : ''}" data-switch-mode="login" role="tab" aria-selected="${state.mode === 'login'}">${t('Вход')}</button>
                  <button type="button" class="auth-tabs__btn ${state.mode === 'register' ? 'auth-tabs__btn--active' : ''}" data-switch-mode="register" role="tab" aria-selected="${state.mode === 'register'}">${t('Регистрация')}</button>
                </div>
              ` : ''}

              ${this.renderForm(state)}

              ${showTabs ? `
                <button type="button" class="auth-google-btn" data-google-auth ${state.busy ? 'disabled' : ''}>
                  ${GOOGLE_G_SVG}
                  <span>${t('Войти с помощью Google')}</span>
                </button>
              ` : ''}
            </section>
          </div>
        </div>
      </div>
    `;

    this.bindEvents(handlers);
  }

  bindEvents(handlers) {
    bindPhoneMasks(this.root);
    this.$$('[data-switch-mode]').forEach((btn) => {
      this.on(btn, 'click', () => handlers.onSwitchMode(btn.dataset.switchMode));
    });

    this.$$('[data-eye-target]').forEach((btn) => {
      this.on(btn, 'click', () => {
        const input = this.$(`#${btn.dataset.eyeTarget}`);
        if (!input) return;
        const show = input.type === 'password';
        input.type = show ? 'text' : 'password';
        btn.setAttribute('aria-pressed', String(show));
        btn.innerHTML = show ? EYE_HIDE_SVG : EYE_SHOW_SVG;
      });
    });

    this.$$('input[name="account_type"]').forEach((radio) => {
      this.on(radio, 'change', () => handlers.onAccountTypeChange(radio.value));
    });

    this.$$('[data-google-auth]').forEach((btn) => {
      this.on(btn, 'click', () => handlers.onGoogleAuth());
    });

    const form = this.$('[data-auth-form]');
    if (form) {
      this.on(form, 'submit', (event) => {
        event.preventDefault();
        const data = Object.fromEntries(new FormData(form).entries());
        handlers.onSubmit(form.dataset.authForm, data, form);
      });
    }
  }
}
