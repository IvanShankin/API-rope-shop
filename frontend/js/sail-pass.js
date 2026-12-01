/* Парусник между первым экраном и блоком «О нас».
   - плывёт слева направо по мере прокрутки, догоняя нужную точку с инерцией;
   - кренится и качается тем сильнее, чем быстрее крутят страницу, потом выравнивается;
   - идёт по волне с килевой качкой, у носа летят брызги (сильнее на скорости);
   - буквы заголовка по одной всплывают за его кормой.
   Сам <h2> не трогаем (его меняют переводы и тексты из админки): буквы рисуются
   в отдельном слое aria-hidden поверх него и пересобираются при смене текста. */
(function () {
  'use strict';

  const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const STERN = 0.12;      // доля ширины картинки от левого края до кормы
  const EASE = 0.12;       // насколько быстро парусник догоняет точку прокрутки (0..1 за кадр)
  const TILT_PER_PX = 0.35; // градусов крена на пиксель сдвига за кадр
  const TILT_MAX = 9;

  function init(band) {
    const boat = band.querySelector('[data-sail-boat]');
    const title = band.querySelector('.sail-pass__title');
    if (!boat || !title) return;

    const letters = document.createElement('div');
    letters.className = `${title.className} sail-pass__letters`;
    letters.removeAttribute('id');
    letters.setAttribute('aria-hidden', 'true');
    title.after(letters);

    let chars = [];
    let centers = [];
    let current = null;
    let target = 0;
    let tilt = 0;
    let speed = 0;
    let frame = 0;

    function build() {
      const text = title.textContent.replace(/\s+/g, ' ').trim();
      if (letters.dataset.text === text) return;
      letters.dataset.text = text;
      letters.textContent = '';
      chars = [];
      text.split(' ').forEach((word, index, words) => {
        const wordEl = document.createElement('span');
        wordEl.className = 'sail-pass__word';
        for (const ch of word) {
          const el = document.createElement('span');
          el.className = 'sail-pass__char';
          el.textContent = ch;
          el.style.setProperty('--i', String(chars.length % 7));
          wordEl.append(el);
          chars.push(el);
        }
        letters.append(wordEl);
        if (index < words.length - 1) letters.append(' ');
      });
      measure();
    }

    function measure() {
      const bandRect = band.getBoundingClientRect();
      const base = bandRect.left;
      // линия воды = низ строки заголовка (без выносных элементов букв)
      const textRect = letters.getBoundingClientRect();
      const descent = parseFloat(getComputedStyle(letters).fontSize) * 0.16 || 0;
      band.style.setProperty('--sail-water', `${Math.round(bandRect.bottom - textRect.bottom + descent)}px`);
      centers = chars.map((el) => {
        const r = el.getBoundingClientRect();
        return r.left - base + r.width / 2;
      });
      schedule();
    }

    function targetX() {
      const rect = band.getBoundingClientRect();
      const viewport = window.innerHeight || document.documentElement.clientHeight;
      // 0 — полоса только показалась снизу, 1 — её верх поднялся до 15% высоты окна.
      const progress = Math.min(1, Math.max(0, (viewport - rect.top) / (viewport * 0.85)));
      const w = boat.offsetWidth;
      return progress * (band.clientWidth + w) - w;
    }

    function render() {
      band.style.setProperty('--sail-x', `${current.toFixed(1)}px`);
      band.style.setProperty('--sail-tilt', `${tilt.toFixed(2)}deg`);
      band.style.setProperty('--sail-speed', speed.toFixed(3));
      const edge = current + boat.offsetWidth * STERN;
      const passedAll = current >= band.clientWidth;
      for (let i = 0; i < chars.length; i += 1) {
        chars[i].classList.toggle('is-in', passedAll || centers[i] <= edge);
      }
    }

    function tick() {
      frame = 0;
      if (motion.matches) {
        band.classList.remove('sail-pass--moving');
        chars.forEach((el) => el.classList.add('is-in'));
        return;
      }
      band.classList.add('sail-pass--moving');
      target = targetX();
      if (current === null) current = target;
      const step = (target - current) * EASE;
      current += step;
      // крен по скорости, затем плавное выравнивание
      const wanted = Math.max(-TILT_MAX, Math.min(TILT_MAX, step * TILT_PER_PX));
      tilt += (wanted - tilt) * 0.15;
      // сила брызг: быстро нарастает, медленно спадает
      const rush = Math.min(1, Math.abs(step) / 6);
      speed += (rush - speed) * (rush > speed ? 0.35 : 0.06);
      render();
      if (Math.abs(target - current) > 0.5 || Math.abs(tilt) > 0.05 || speed > 0.01) schedule();
    }

    function schedule() {
      if (!frame) frame = window.requestAnimationFrame(tick);
    }

    new MutationObserver(build).observe(title, { childList: true, characterData: true, subtree: true });
    window.addEventListener('scroll', schedule, { passive: true });
    window.addEventListener('resize', measure);
    if (motion.addEventListener) motion.addEventListener('change', schedule);
    if (!boat.complete) boat.addEventListener('load', measure, { once: true });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(measure);
    band.classList.add('sail-pass--letters');
    build();
  }

  function start() {
    document.querySelectorAll('[data-sail-pass]').forEach(init);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
