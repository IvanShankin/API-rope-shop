(function () {
  'use strict';

  const MODE = 'ga4';
  const GA4_ID = 'G-2PRTLM1QKB';
  const GTM_ID = 'GTM-PGVTV9SP';
  const CONSENT_KEY = 'rope_analytics_consent';
  const LANGUAGES = ['ru', 'en', 'de', 'cs', 'fr'];

  const texts = {
    de: {
      message: 'Wir verwenden Google Analytics, um die Nutzung dieser Website auszuwerten. Dabei werden Daten an Google übertragen, auch in die USA.',
      link: 'Datenschutzerklärung',
      accept: 'Akzeptieren',
      decline: 'Nur notwendige'
    },
    en: {
      message: 'We use Google Analytics to understand how this website is used. Data is transferred to Google, including to the USA.',
      link: 'Privacy policy',
      accept: 'Accept',
      decline: 'Essential only'
    },
    ru: {
      message: 'Мы используем Google Analytics, чтобы понимать, как используется сайт. Данные передаются в Google, в том числе в США.',
      link: 'Политика конфиденциальности',
      accept: 'Принять',
      decline: 'Только необходимые'
    },
    cs: {
      message: 'Používáme Google Analytics k vyhodnocení návštěvnosti webu. Údaje se předávají Googlu, a to i do USA.',
      link: 'Zásady ochrany osobních údajů',
      accept: 'Přijmout',
      decline: 'Pouze nezbytné'
    },
    fr: {
      message: 'Nous utilisons Google Analytics pour analyser la fréquentation du site. Des données sont transmises à Google, y compris aux États-Unis.',
      link: 'Politique de confidentialité',
      accept: 'Accepter',
      decline: 'Essentiels uniquement'
    }
  };

  const styles = [
    '.consent{position:fixed;inset:auto 0 0;z-index:9000;padding:16px var(--gutter,16px);background:rgba(10,25,49,.96);border-top:1px solid var(--color-line,rgba(179,207,229,.18));box-shadow:0 -12px 30px rgba(0,0,0,.28);color:var(--color-text,#F6FAFD);font:400 14px/1.5 var(--font-text,system-ui,sans-serif);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px)}',
    '.consent__inner{max-width:1440px;margin:0 auto;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 24px}',
    '.consent__text{margin:0;max-width:820px;color:var(--color-text-muted,#B3CFE5)}',
    '.consent__text a{color:var(--color-mist,#B3CFE5)}',
    '.consent__actions{display:flex;flex-wrap:wrap;gap:10px}',
    '.consent__button{font:600 14px/1 var(--font-text,system-ui,sans-serif);padding:12px 20px;border-radius:999px;border:1px solid var(--color-line,rgba(179,207,229,.18));background:transparent;color:inherit;cursor:pointer;transition:background .2s ease,color .2s ease,border-color .2s ease}',
    '.consent__button:hover{background:rgba(179,207,229,.14)}',
    '.consent__button:focus-visible{outline:2px solid var(--color-mist,#B3CFE5);outline-offset:2px}',
    '.consent__button--accept{background:var(--color-mist,#B3CFE5);border-color:var(--color-mist,#B3CFE5);color:var(--color-night,#0A1931)}',
    '.consent__button--accept:hover{background:var(--color-snow,#F6FAFD)}',
    '@media(max-width:640px){.consent__actions{width:100%}.consent__button{flex:1 1 140px}}'
  ].join('');

  window.dataLayer = window.dataLayer || [];

  function gtag() {
    window.dataLayer.push(arguments);
  }

  window.gtag = gtag;

  function readChoice() {
    try {
      const value = window.localStorage.getItem(CONSENT_KEY);
      return value === 'granted' || value === 'denied' ? value : null;
    } catch (error) {
      return null;
    }
  }

  function writeChoice(value) {
    try {
      window.localStorage.setItem(CONSENT_KEY, value);
    } catch (error) {
      return;
    }
  }

  function currentLanguage() {
    const requested = new URLSearchParams(window.location.search).get('lang');
    return LANGUAGES.includes(requested) ? requested : 'de';
  }

  function grant() {
    gtag('consent', 'update', { analytics_storage: 'granted' });
  }

  function loadTag() {
    const loader = document.createElement('script');
    loader.async = true;
    if (MODE === 'gtm') {
      loader.src = 'https://www.googletagmanager.com/gtm.js?id=' + GTM_ID;
      document.head.append(loader);
      return;
    }
    loader.src = 'https://www.googletagmanager.com/gtag/js?id=' + GA4_ID;
    document.head.append(loader);
    gtag('config', GA4_ID);
  }

  function renderBanner() {
    const text = texts[currentLanguage()];
    const style = document.createElement('style');
    style.textContent = styles;
    document.head.append(style);

    const banner = document.createElement('div');
    banner.className = 'consent';
    banner.setAttribute('role', 'dialog');
    banner.setAttribute('aria-labelledby', 'rope-consent-text');
    banner.innerHTML = '<div class="consent__inner"><p class="consent__text" id="rope-consent-text">' + text.message +
      ' <a href="/legal/?document=privacy">' + text.link + '</a></p>' +
      '<div class="consent__actions"><button class="consent__button consent__button--accept" type="button" data-consent="granted">' +
      text.accept + '</button><button class="consent__button" type="button" data-consent="denied">' +
      text.decline + '</button></div></div>';

    banner.addEventListener('click', (event) => {
      const button = event.target.closest('[data-consent]');
      if (!button) return;
      const value = button.dataset.consent;
      writeChoice(value);
      if (value === 'granted') grant();
      banner.remove();
    });

    document.body.append(banner);
  }

  gtag('consent', 'default', {
    ad_storage: 'denied',
    ad_user_data: 'denied',
    ad_personalization: 'denied',
    analytics_storage: 'denied',
    wait_for_update: 500
  });

  const choice = readChoice();
  if (choice === 'granted') grant();

  gtag('js', new Date());

  loadTag();

  if (!choice) renderBanner();
})();
