import { BaseController } from './BaseController.js';
import { customerAuthApi } from '../api/customerAuthApi.js';
import { AuthView } from '../views/account/AuthView.js';
import { t, withLang } from '../utils/shopFormatters.js';
import { createLogger } from '../utils/logger.js';

const log = createLogger('CustomerAuthController');

export class CustomerAuthController extends BaseController {
  constructor() {
    super();
    this.view = null;
    this.state = {
      mode: 'login',
      accountType: 'b2c',
      resetToken: '',
      alert: null,
      demoResetToken: '',
      busy: false,
    };
    this.nextUrl = withLang('/account/');
  }

  async init() {
    await super.init();
    const root = document.querySelector('[data-customer-auth]');
    if (!root) return;

    this.view = new AuthView(root);

    const params = new URLSearchParams(window.location.search);
    const modeParam = params.get('mode');
    if (['login', 'register', 'forgot', 'reset'].includes(modeParam)) {
      this.state.mode = modeParam;
    }
    this.state.resetToken = params.get('token') || '';
    this.nextUrl = this.safeNextUrl(params.get('next'));

    if (customerAuthApi.isAuthenticated() && params.get('switch') !== '1' && this.state.mode !== 'reset') {
      window.location.replace(this.nextUrl);
      return;
    }

    this.render();
  }

  safeNextUrl(value) {
    if (!value || !value.startsWith('/') || value.startsWith('//')) {
      return withLang('/account/');
    }
    return value;
  }

  setMode(mode, { keepAlert = false, token = '' } = {}) {
    this.state.mode = mode;
    if (token) this.state.resetToken = token;
    if (!keepAlert) this.state.alert = null;
    if (mode !== 'forgot') this.state.demoResetToken = '';

    const url = new URL(window.location.href);
    url.searchParams.set('mode', mode);
    if (mode === 'reset' && this.state.resetToken) url.searchParams.set('token', this.state.resetToken);
    else url.searchParams.delete('token');
    window.history.replaceState({}, '', url.pathname + url.search);

    this.render();
  }

  render() {
    this.view?.render(this.state, {
      onSwitchMode: (mode) => this.setMode(mode),
      onOpenReset: (token) => this.setMode('reset', { token }),
      onAccountTypeChange: (type) => {
        this.state.accountType = type;
        this.state.alert = null;
        this.render();
      },
      onGoogleAuth: () => this.handleGoogleAuth(),
      onSubmit: (action, data) => this.handleSubmit(action, data),
    });
  }

  async handleGoogleAuth() {
    this.state.busy = true;
    this.state.alert = null;
    this.render();
    try {
      await customerAuthApi.loginWithGoogle({ account_type: this.state.accountType });
      window.location.href = this.nextUrl;
    } catch (err) {
      log.error('Google auth failed', err);
      this.state.alert = { tone: 'error', message: t(err.message || 'Произошла ошибка.') };
    } finally {
      this.state.busy = false;
      this.render();
    }
  }

  async handleSubmit(action, data) {
    this.state.busy = true;
    this.state.alert = null;
    this.render();

    try {
      if (action === 'login') {
        await customerAuthApi.login({ email: data.email, password: data.password });
        window.location.href = this.nextUrl;
        return;
      }

      if (action === 'register') {
        if (data.password !== data.confirm_password) {
          throw new Error(t('Пароли не совпадают.'));
        }
        await customerAuthApi.register({
          account_type: this.state.accountType,
          email: data.email,
          password: data.password,
          company_name: data.company_name,
          vat_id: data.vat_id,
          company_phone: data.company_phone,
          company_website: data.company_website,
        });
        window.location.href = this.nextUrl;
        return;
      }

      if (action === 'forgot') {
        const res = await customerAuthApi.requestPasswordReset({ email: data.email });
        this.state.demoResetToken = res.demo_token;
        this.state.alert = {
          tone: 'success',
          message: t('Временная ссылка для сброса пароля отправлена на указанный e-mail (в демо-режиме можно открыть её кнопкой ниже).'),
        };
      }

      if (action === 'reset') {
        if (data.new_password !== data.confirm_password) {
          throw new Error(t('Пароли не совпадают.'));
        }
        await customerAuthApi.resetPassword({
          token: this.state.resetToken,
          new_password: data.new_password,
        });
        this.state.alert = {
          tone: 'success',
          message: t('Пароль обновлён. Теперь вы можете войти с новым паролем.'),
        };
        this.state.busy = false;
        this.setMode('login', { keepAlert: true });
        return;
      }
    } catch (err) {
      log.error(`Auth action "${action}" failed`, err);
      this.state.alert = { tone: 'error', message: t(err.message || 'Произошла ошибка.') };
    } finally {
      this.state.busy = false;
      this.render();
    }
  }
}
