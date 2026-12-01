// Выпадающий выбор языка. Превращает каждый список .lang (ссылки RU/EN/DE/CS…) в кнопку
// с текущим языком и раскрывающимся меню. Ссылки остаются обычными ссылками: без JS
// и для поисковиков список работает как раньше.

const NAMES = { de: 'Deutsch', en: 'English', cs: 'Čeština', fr: 'Français', ru: 'Русский' };
const ORDER = ['de', 'en', 'fr', 'cs', 'ru'];
let uid = 0;

function chevron() {
  return '<svg class="lang-menu__chevron" viewBox="0 0 12 12" aria-hidden="true" focusable="false"><path d="M2.5 4.5 6 8l3.5-3.5"/></svg>';
}

function close(menu, focusToggle = false) {
  const toggle = menu.querySelector('.lang-menu__toggle');
  if (toggle.getAttribute('aria-expanded') !== 'true') return;
  toggle.setAttribute('aria-expanded', 'false');
  menu.classList.remove('lang-menu--open');
  if (focusToggle) toggle.focus();
}

function open(menu) {
  document.querySelectorAll('.lang-menu--open').forEach(other => { if (other !== menu) close(other); });
  menu.querySelector('.lang-menu__toggle').setAttribute('aria-expanded', 'true');
  menu.classList.add('lang-menu--open');
  // Меню у нижнего края экрана (подвал) раскрываем вверх.
  const rect = menu.getBoundingClientRect();
  menu.classList.toggle('lang-menu--up', window.innerHeight - rect.bottom < 240 && rect.top > 240);
}

export function enhanceLangMenus(language) {
  document.querySelectorAll('ul.lang:not([data-lang-menu])').forEach(list => {
    list.setAttribute('data-lang-menu', '');
    const items = [...list.querySelectorAll('.lang__item')];
    items.sort((a, b) => ORDER.indexOf(a.querySelector('[data-lang]')?.dataset.lang) - ORDER.indexOf(b.querySelector('[data-lang]')?.dataset.lang));
    items.forEach(item => list.append(item));

    const menu = document.createElement('div');
    // Классы расположения (header__lang, footer__lang…) переезжают на обёртку, чтобы прежние
    // правила показа/скрытия по-прежнему работали.
    const placement = [...list.classList].filter(name => name !== 'lang' && name !== 'lang--large');
    menu.className = ['lang-menu', ...placement, list.classList.contains('lang--large') ? 'lang-menu--large' : ''].filter(Boolean).join(' ');
    list.classList.remove(...placement);
    list.classList.add('lang-menu__list');
    list.id ||= `lang-menu-${++uid}`;

    const toggle = document.createElement('button');
    toggle.type = 'button';
    toggle.className = 'lang-menu__toggle';
    toggle.setAttribute('aria-expanded', 'false');
    toggle.setAttribute('aria-controls', list.id);
    toggle.setAttribute('aria-label', list.getAttribute('aria-label') || 'Язык сайта');
    toggle.innerHTML = `<span class="lang-menu__code" data-no-translate>${language.toUpperCase()}</span>${chevron()}`;

    list.querySelectorAll('[data-lang]').forEach(link => {
      const code = link.dataset.lang;
      link.innerHTML = `<span class="lang-menu__name" data-no-translate>${NAMES[code] || code.toUpperCase()}</span><span class="lang-menu__short" data-no-translate>${code.toUpperCase()}</span>`;
    });

    list.before(menu);
    menu.append(toggle, list);

    toggle.addEventListener('click', () => {
      if (toggle.getAttribute('aria-expanded') === 'true') close(menu); else open(menu);
    });
    menu.addEventListener('keydown', event => {
      const links = [...list.querySelectorAll('a[data-lang]')];
      const index = links.indexOf(document.activeElement);
      if (event.key === 'Escape') { close(menu, true); return; }
      if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();
        if (!menu.classList.contains('lang-menu--open')) open(menu);
        const step = event.key === 'ArrowDown' ? 1 : -1;
        links[(index + step + links.length) % links.length]?.focus();
      }
    });
    menu.addEventListener('focusout', event => { if (!menu.contains(event.relatedTarget)) close(menu); });
  });

  if (!document.documentElement.dataset.langMenuReady) {
    document.documentElement.dataset.langMenuReady = '1';
    document.addEventListener('click', event => {
      document.querySelectorAll('.lang-menu--open').forEach(menu => { if (!menu.contains(event.target)) close(menu); });
    });
  }
}
