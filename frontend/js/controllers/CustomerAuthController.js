import { BaseController } from './BaseController.js';
import { cartApi } from '../api/cartApi.js';
import { customerAuthApi } from '../api/customerAuthApi.js';
import { AuthView } from '../views/account/AuthView.js';
import { getLanguage } from '../i18n/locale.js';
import { TurnstileWidget, isTurnstileEnabled } from '../ui/turnstileWidget.js';
import { t, withLang } from '../utils/shopFormatters.js';
import { createLogger } from '../utils/logger.js';

const log = createLogger('CustomerAuthController');

const GOOGLE_ERROR_MESSAGES = {
  access_denied: 'Вход через Google был отменён.',
  invalid_state: 'Сессия входа через Google истекла. Попробуйте ещё раз.',
  email_not_verified: 'E-mail в аккаунте Google не подтверждён.',
  google_forbidden: 'Вход через Google недоступен для этого аккаунта.',
  account_inactive: 'Ваш аккаунт деактивирован. Обратитесь в поддержку.',
  oauth_error: 'Не удалось войти через Google. Попробуйте ещё раз.',
  google_auth_failed: 'Не удалось войти через Google. Попробуйте ещё раз.',
};

export class CustomerAuthController extends BaseController {
  constructor() {
    super();
    this.view = null;
    this.turnstile = new TurnstileWidget();
    this.state = {
      mode: 'login',
      accountType: 'b2c',
      resetToken: '',
      alert: null,
      busy: false,
      values: {},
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
    if (this.state.resetToken) {
      const cleanUrl = new URL(window.location.href);
      cleanUrl.searchParams.delete('token');
      window.history.replaceState({}, '', cleanUrl.pathname + cleanUrl.search);
    }
    this.nextUrl = this.safeNextUrl(params.get('next'));

    const googleCode = params.get('google_code');
    const googleError = params.get('google_error');
    if (googleCode || googleError) {
      const cleanUrl = new URL(window.location.href);
      cleanUrl.searchParams.delete('google_code');
      cleanUrl.searchParams.delete('google_error');
      window.history.replaceState({}, '', cleanUrl.pathname + cleanUrl.search);
    }

    if (googleError) {
      this.state.alert = {
        tone: 'error',
        message: t(GOOGLE_ERROR_MESSAGES[googleError] || GOOGLE_ERROR_MESSAGES.google_auth_failed),
      };
      this.render();
      return;
    }

    if (googleCode) {
      this.state.busy = true;
      this.state.alert = { tone: 'info', message: t('Завершаем вход через Google…') };
      this.render();
      try {
        const result = await customerAuthApi.exchangeGoogleCode(googleCode);
        await cartApi.mergeCart().catch((err) => log.warn('Cart merge failed', err));
        window.location.replace(this.safeNextUrl(result.next_url || this.nextUrl));
        return;
      } catch (err) {
        log.error('Google code exchange failed', {
          status: err?.status,
          network: Boolean(err?.network),
          message: err?.message,
        });
        this.state.busy = false;
        this.state.alert = {
          tone: 'error',
          message: t(err.message || GOOGLE_ERROR_MESSAGES.google_auth_failed),
        };
        this.render();
        return;
      }
    }

    if (customerAuthApi.isAuthenticated() && params.get('switch') !== '1' && this.state.mode !== 'reset') {
      window.location.replace(this.nextUrl);
      return;
    }

    this.render();
  }

  safeNextUrl(value) {
    if (
      typeof value !== 'string'
      || !value.startsWith('/')
      || value.startsWith('//')
      || value.includes('\\')
      || value.includes('\r')
      || value.includes('\n')
    ) {
      return withLang('/account/');
    }
    return value;
  }

  setMode(mode, { keepAlert = false, token = '' } = {}) {
    this.state.mode = mode;
    if (token) this.state.resetToken = token;
    if (!keepAlert) this.state.alert = null;

    const url = new URL(window.location.href);
    url.searchParams.set('mode', mode);
    url.searchParams.delete('token');
    window.history.replaceState({}, '', url.pathname + url.search);

    this.render();
  }

  updateFeedback() {
    const updated = this.view?.updateFeedback?.({
      busy: this.state.busy,
      alert: this.state.alert,
    });
    if (!updated) this.render();
  }

  render() {
    const turnstileEnabled = isTurnstileEnabled();
    this.view?.render({ ...this.state, turnstileEnabled }, {
      onSwitchMode: (mode) => this.setMode(mode),
      onAccountTypeChange: (type) => {
        this.state.values = {
          ...this.state.values,
          ...(this.view?.readPreservedValues?.() || {}),
        };
        this.state.accountType = type;
        this.state.alert = null;
        this.render();
      },
      onGoogleAuth: () => this.handleGoogleAuth(),
      onSubmit: (action, data) => this.handleSubmit(action, data),
    });

    if (turnstileEnabled && (this.state.mode === 'register' || this.state.mode === 'forgot')) {
      const slot = this.view?.$?.('[data-turnstile-slot]');
      this.turnstile.mount(slot, {
        language: getLanguage(),
        onError: () => log.warn('Turnstile widget error'),
      }).catch((err) => {
        log.warn('Failed to initialize Turnstile widget', { message: err?.message });
      });
    } else {
      this.turnstile.unmount();
    }
  }

  handleGoogleAuth() {
    this.state.busy = true;
    this.state.alert = null;
    this.updateFeedback();
    try {
      customerAuthApi.startGoogleLogin({
        account_type: this.state.accountType,
        next: this.nextUrl,
        lang: getLanguage(),
      });
    } catch (err) {
      log.error('Google auth failed', {
        status: err?.status,
        network: Boolean(err?.network),
        message: err?.message,
      });
      this.state.busy = false;
      this.state.alert = { tone: 'error', message: t(err.message || GOOGLE_ERROR_MESSAGES.google_auth_failed) };
      this.updateFeedback();
    }
  }

  async handleSubmit(action, data) {
    this.state.busy = true;
    this.state.alert = null;
    this.updateFeedback();
    let apiAttempted = false;

    try {
      if (action === 'login') {
        await customerAuthApi.login({ email: data.email, password: data.password });
        await cartApi.mergeCart().catch((err) => log.warn('Cart merge failed', err));
        window.location.href = this.nextUrl;
        return;
      }

      if (action === 'register') {
        if (data.password !== data.confirm_password) {
          throw new Error(t('Пароли не совпадают.'));
        }
        const captchaToken = isTurnstileEnabled() ? this.turnstile.getToken() : undefined;
        if (isTurnstileEnabled() && !captchaToken) {
          throw new Error(t('Подтвердите, что вы не робот.'));
        }
        apiAttempted = true;
        await customerAuthApi.register({
          account_type: this.state.accountType,
          email: data.email,
          password: data.password,
          preferred_language: getLanguage(),
          company_name: data.company_name,
          vat_id: data.vat_id,
          company_phone: data.company_phone,
          company_website: data.company_website,
          captcha_token: captchaToken,
        });
        await cartApi.mergeCart().catch((err) => log.warn('Cart merge failed', err));
        window.location.href = this.nextUrl;
        return;
      }

      if (action === 'forgot') {
        const captchaToken = isTurnstileEnabled() ? this.turnstile.getToken() : undefined;
        if (isTurnstileEnabled() && !captchaToken) {
          throw new Error(t('Подтвердите, что вы не робот.'));
        }
        apiAttempted = true;
        await customerAuthApi.requestPasswordReset({
          email: data.email,
          lang: getLanguage(),
          captcha_token: captchaToken,
        });
        if (isTurnstileEnabled()) this.turnstile.reset();
        this.state.alert = {
          tone: 'success',
          message: t('Если аккаунт с таким e-mail существует, мы отправили ссылку для сброса пароля.'),
        };
      }

      if (action === 'reset') {
        if (data.new_password !== data.confirm_password) {
          throw new Error(t('Пароли не совпадают.'));
        }
        await customerAuthApi.resetPassword({
          token: this.state.resetToken,
          new_password: data.new_password,
          confirm_password: data.confirm_password,
        });
        this.state.resetToken = '';
        this.state.alert = {
          tone: 'success',
          message: t('Пароль обновлён. Теперь вы можете войти с новым паролем.'),
        };
        this.state.busy = false;
        this.setMode('login', { keepAlert: true });
        return;
      }
    } catch (err) {
      if (apiAttempted && (action === 'register' || action === 'forgot') && isTurnstileEnabled()) {
        this.turnstile.reset();
      }
      log.error(`Auth action "${action}" failed`, {
        action,
        status: err?.status,
        network: Boolean(err?.network),
        message: err?.message,
      });
      this.state.alert = { tone: 'error', message: t(err.message || 'Произошла ошибка.') };
    } finally {
      this.state.busy = false;
      this.updateFeedback();
    }
  }
}
