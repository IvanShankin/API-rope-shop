import { escapeHtml } from '../../utils/text.js';
import { translate as t } from '../../i18n/translate.js';
/**
 * Компонент всплывающих уведомлений (Toast)
 */
export class NotificationView {
  static container = null;
  static barContainer = null;
  static activeBar = null;
  static barObserver = null;
  static barOffsetRaf = 0;

  static ensureContainer() {
    if (!this.container) {
      this.container = document.createElement('div');
      this.container.className = 'toast-container';
      this.container.style.cssText = `
        position: fixed;
        bottom: 24px;
        right: 24px;
        z-index: 9999;
        display: flex;
        flex-direction: column;
        gap: 12px;
        pointer-events: none;
      `;
      document.body.appendChild(this.container);
    }
  }

  static show({ title = '', message = '', type = 'info', duration = 4000 }) {
    this.ensureContainer();

    const toast = document.createElement('div');
    toast.className = `toast toast--${type}`;
    toast.style.cssText = `
      min-width: 280px;
      max-width: 400px;
      background: ${type === 'success' ? '#0F2744' : type === 'error' ? '#3B1212' : '#141E2E'};
      color: #FFFFFF;
      border: 1px solid ${type === 'success' ? '#3A86FF' : type === 'error' ? '#FF4D4D' : '#334E68'};
      border-radius: 8px;
      padding: 14px 18px;
      box-shadow: 0 8px 24px rgba(0,0,0,0.35);
      font-family: 'Manrope', sans-serif;
      font-size: 14px;
      line-height: 1.4;
      pointer-events: auto;
      opacity: 0;
      transform: translateY(12px);
      transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1);
    `;

    toast.innerHTML = `
      ${title ? `<div style="font-weight: 600; margin-bottom: 4px; color: ${type === 'success' ? '#64B5F6' : '#FF8A80'}; font-size: 15px;">${escapeHtml(title)}</div>` : ''}
      <div>${escapeHtml(message)}</div>
    `;

    this.container.appendChild(toast);

    requestAnimationFrame(() => {
      toast.style.opacity = '1';
      toast.style.transform = 'translateY(0)';
    });

    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(8px)';
      setTimeout(() => toast.remove(), 300);
    }, duration);
  }

  static success(title, message) {
    this.show({ title, message, type: 'success' });
  }

  static error(title, message) {
    this.show({ title, message, type: 'error', duration: 6000 });
  }

  /**
   * Информативная плашка снизу по центру (результат отправки заявки).
   * link: { href, label }. duration = 0 — без автоскрытия; иначе мс с паузой при hover/focus.
   */
  static bar({ type = 'success', title = '', message = '', link = null, duration = 0 }) {
    if (typeof document === 'undefined' || !document.body) return;
    this.dismissBar();
    if (!this.barContainer?.isConnected) {
      this.barContainer = document.createElement('div');
      this.barContainer.className = 'notice-bar-container';
      document.body.append(this.barContainer);
    }

    const origin = document.activeElement;
    const bar = document.createElement('div');
    bar.className = `notice-bar notice-bar--${type}`;
    const content = document.createElement('div');
    content.className = 'notice-bar__content';
    content.setAttribute('role', type === 'error' ? 'alert' : 'status');
    content.setAttribute('aria-atomic', 'true');
    if (title) {
      const heading = document.createElement('strong');
      heading.className = 'notice-bar__title';
      heading.textContent = title;
      content.append(heading);
    }
    if (message) {
      const text = document.createElement('p');
      text.className = 'notice-bar__message';
      text.textContent = message;
      content.append(text);
    }
    if (link?.href) {
      const anchor = document.createElement('a');
      anchor.className = 'button button--ghost notice-bar__link';
      anchor.href = link.href;
      anchor.textContent = link.label || link.href;
      content.append(anchor);
    }
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'notice-bar__close';
    close.setAttribute('aria-label', t('Закрыть уведомление'));
    close.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg>';
    bar.append(content, close);
    this.barContainer.append(bar);

    let timer;
    const pause = () => clearTimeout(timer);
    const onKeydown = (event) => {
      if (event.key === 'Escape') dismiss();
    };
    const onViewport = () => this.requestBarOffset();
    const dismiss = () => {
      pause();
      document.removeEventListener('keydown', onKeydown);
      window.removeEventListener('resize', onViewport);
      window.removeEventListener('scroll', onViewport);
      if (this.barOffsetRaf) {
        cancelAnimationFrame(this.barOffsetRaf);
        this.barOffsetRaf = 0;
      }
      this.barObserver?.disconnect();
      this.barObserver = null;
      const wasFocused = bar.contains(document.activeElement);
      bar.remove();
      if (this.activeBar?.element === bar) this.activeBar = null;
      if (wasFocused && origin?.isConnected && !origin.disabled) origin.focus({ preventScroll: true });
      if (this.barContainer?.isConnected && !this.barContainer.childElementCount) this.barContainer.remove();
    };
    const resume = () => {
      pause();
      if (duration > 0 && bar.isConnected && !bar.matches(':hover, :focus-within')) {
        timer = setTimeout(() => {
          if (!bar.matches(':hover, :focus-within')) dismiss();
        }, duration);
      }
    };
    close.addEventListener('click', dismiss);
    bar.addEventListener('mouseenter', pause);
    bar.addEventListener('mouseleave', resume);
    bar.addEventListener('focusin', pause);
    bar.addEventListener('focusout', () => queueMicrotask(resume));
    document.addEventListener('keydown', onKeydown);
    window.addEventListener('resize', onViewport);
    window.addEventListener('scroll', onViewport, { passive: true });
    this.barObserver = new MutationObserver(() => this.requestBarOffset());
    this.barObserver.observe(document.body, { childList: true, subtree: true });
    this.activeBar = { element: bar, dismiss };
    this.syncBarOffset();
    resume();
  }

  static dismissBar() {
    this.activeBar?.dismiss?.();
    this.activeBar = null;
  }

  static requestBarOffset() {
    if (this.barOffsetRaf) return;
    this.barOffsetRaf = requestAnimationFrame(() => {
      this.barOffsetRaf = 0;
      this.syncBarOffset();
    });
  }

  // Нижний край занят баннером согласия, sticky-итогом конфигуратора и кнопкой «наверх».
  // Берём фактическую геометрию: sticky-элемент считается только пока реально прилип у низа.
  static syncBarOffset() {
    const container = this.barContainer;
    if (!container?.isConnected) return;
    const bar = container.querySelector('.notice-bar');
    if (!bar) return;
    const vh = window.innerHeight || document.documentElement.clientHeight;
    const barRect = bar.getBoundingClientRect();
    if (!barRect.height) return;
    const base = 16;
    const gap = 8;
    const zoneTop = vh - barRect.height - base;
    let need = 0;
    for (const el of document.querySelectorAll('.consent, .configurator__bar, .to-top')) {
      const style = getComputedStyle(el);
      if (style.display === 'none' || style.visibility === 'hidden' || style.position === 'static') continue;
      const rect = el.getBoundingClientRect();
      if (!rect.width || !rect.height) continue;
      if (rect.top >= vh || rect.bottom <= zoneTop) continue;
      if (rect.right <= barRect.left || rect.left >= barRect.right) continue;
      need = Math.max(need, vh - rect.top + gap);
    }
    container.style.setProperty('--notice-bar-offset', `${Math.max(0, Math.ceil(need - base))}px`);
  }
}
