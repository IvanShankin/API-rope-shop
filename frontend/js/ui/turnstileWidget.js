const TURNSTILE_SCRIPT_SRC = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';

let scriptPromise = null;

export function getTurnstileSiteKey() {
  if (typeof window === 'undefined') return '';
  return String(window.__TURNSTILE_SITE_KEY__ || '').trim();
}

export function isTurnstileEnabled() {
  return Boolean(getTurnstileSiteKey());
}

export function loadTurnstileScript() {
  if (typeof window === 'undefined') {
    return Promise.reject(new Error('Turnstile requires a browser environment'));
  }
  if (typeof window.turnstile?.render === 'function') {
    return Promise.resolve(window.turnstile);
  }
  if (scriptPromise) return scriptPromise;

  scriptPromise = new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[src="${TURNSTILE_SCRIPT_SRC}"]`);
    if (existing) {
      existing.addEventListener('load', () => resolve(window.turnstile), { once: true });
      existing.addEventListener('error', () => {
        scriptPromise = null;
        reject(new Error('Failed to load Turnstile script'));
      }, { once: true });
      return;
    }

    const script = document.createElement('script');
    script.src = TURNSTILE_SCRIPT_SRC;
    script.async = true;
    script.defer = true;
    script.onload = () => resolve(window.turnstile);
    script.onerror = () => {
      scriptPromise = null;
      reject(new Error('Failed to load Turnstile script'));
    };
    document.head.appendChild(script);
  });

  return scriptPromise;
}

export class TurnstileWidget {
  constructor() {
    this.widgetId = null;
    this.token = '';
    this.mountSeq = 0;
  }

  async mount(container, { language = 'de', theme = 'dark', onToken, onExpire, onError } = {}) {
    this.unmount();
    if (!container || !isTurnstileEnabled()) return;

    const seq = this.mountSeq;
    const turnstile = await loadTurnstileScript();
    if (seq !== this.mountSeq || container.isConnected === false) return;
    if (typeof turnstile?.render !== 'function') {
      throw new Error('Turnstile API is unavailable');
    }

    this.widgetId = turnstile.render(container, {
      sitekey: getTurnstileSiteKey(),
      theme,
      language,
      callback: (token) => {
        this.token = String(token || '');
        onToken?.(this.token);
      },
      'expired-callback': () => {
        this.token = '';
        onExpire?.();
      },
      'error-callback': (code) => {
        this.token = '';
        onError?.(code);
      },
    });
  }

  getToken() {
    return this.token;
  }

  reset() {
    this.token = '';
    if (this.widgetId !== null) {
      try {
        window.turnstile?.reset?.(this.widgetId);
      } catch {
        // Ignore reset failures on detached widgets
      }
    }
  }

  unmount() {
    this.mountSeq += 1;
    this.token = '';
    if (this.widgetId !== null) {
      try {
        window.turnstile?.remove?.(this.widgetId);
      } catch {
        // Ignore remove failures on detached widgets
      }
      this.widgetId = null;
    }
  }
}
