import { EU_COUNTRIES } from '../../api/customerAuthApi.js';
import { escapeHtml, t, withLang } from '../../utils/shopFormatters.js';

export function renderAccountProfile(model) {
  const u = model.user;
  const addr = u.address || {};
  const company = u.company || {};

  return `
    <div class="account-panel__head">
      <div>
        <h2 class="account-panel__title">${t('Профиль и реквизиты')}</h2>
        <p class="account-panel__subtitle">${t('Эти данные автоматически подставляются при оформлении заказа.')}</p>
      </div>
    </div>

    <form class="account-form" data-profile-form novalidate>
      <section class="account-section-card">
        <h3 class="account-section-card__title">${t('Контактные данные')}</h3>
        <div class="account-form-grid">
          <div class="auth-field">
            <label class="auth-label" for="prof-name">${t('Имя / контактное лицо')}</label>
            <input class="auth-input" type="text" id="prof-name" name="full_name" value="${escapeHtml(u.full_name || '')}" placeholder="Анна Мюллер">
          </div>
          <div class="auth-field">
            <label class="auth-label" for="prof-email">E-mail</label>
            <input class="auth-input" type="email" id="prof-email" value="${escapeHtml(u.email)}" readonly>
          </div>
          <div class="auth-field">
            <label class="auth-label" for="prof-phone">${t('Телефон')}</label>
            <input class="auth-input" type="tel" id="prof-phone" name="phone" value="${escapeHtml(u.phone || '')}" placeholder="+49 170 0000000">
          </div>
        </div>
      </section>

      <section class="account-section-card">
        <h3 class="account-section-card__title">${t('Адрес доставки по умолчанию')}</h3>
        <div class="account-form-grid">
          <div class="auth-field">
            <label class="auth-label" for="prof-country">${t('Страна (Германия и ЕС)')}</label>
            <select class="auth-input" id="prof-country" name="country_code">
              ${EU_COUNTRIES.map((c) => `
                <option value="${c.code}" ${c.code === (addr.country_code || 'DE') ? 'selected' : ''}>
                  ${escapeHtml(t(c.label))}
                </option>
              `).join('')}
            </select>
          </div>
          <div class="auth-field">
            <label class="auth-label" for="prof-postal">${t('Почтовый индекс')}</label>
            <input class="auth-input" type="text" id="prof-postal" name="postal_code" value="${escapeHtml(addr.postal_code || '')}" placeholder="20457">
          </div>
          <div class="auth-field">
            <label class="auth-label" for="prof-city">${t('Город')}</label>
            <input class="auth-input" type="text" id="prof-city" name="city" value="${escapeHtml(addr.city || '')}" placeholder="Hamburg">
          </div>
          <div class="auth-field">
            <label class="auth-label" for="prof-street">${t('Улица и дом')}</label>
            <input class="auth-input" type="text" id="prof-street" name="street" value="${escapeHtml(addr.street || '')}" placeholder="Am Kaiserkai 18">
          </div>
        </div>
      </section>

      <section class="account-section-card">
        <div class="order-card__top" style="align-items:center;">
          <h3 class="account-section-card__title">${t('Реквизиты компании (B2B)')}</h3>
          ${u.account_type !== 'b2b' ? `
            <button type="button" class="order-text-link" data-toggle-b2b>
              ${model.showB2BInProfile ? t('Скрыть B2B-реквизиты') : t('+ Добавить реквизиты компании')}
            </button>
          ` : `<span class="order-status order-status--info">B2B</span>`}
        </div>
        ${model.showB2BInProfile ? `
          <div class="account-form-grid">
            <div class="auth-field account-form-grid__full">
              <label class="auth-label" for="prof-company-name">${t('Наименование компании / регистрация')}</label>
              <input class="auth-input" type="text" id="prof-company-name" name="company_name" value="${escapeHtml(company.company_name || '')}" placeholder="Nordsee Yachting GmbH">
            </div>
            <div class="auth-field">
              <label class="auth-label" for="prof-vat-id">${t('USt-IdNr. (VAT-номер)')}</label>
              <input class="auth-input" type="text" id="prof-vat-id" name="vat_id" value="${escapeHtml(company.vat_id || '')}" placeholder="DE123456789">
            </div>
            <div class="auth-field">
              <label class="auth-label" for="prof-company-phone">${t('Телефон компании')}</label>
              <input class="auth-input" type="tel" id="prof-company-phone" name="company_phone" value="${escapeHtml(company.company_phone || '')}" placeholder="+49 40 000000">
            </div>
            <div class="auth-field account-form-grid__full">
              <label class="auth-label" for="prof-company-website">${t('Сайт или информация о деятельности')}</label>
              <input class="auth-input" type="text" id="prof-company-website" name="company_website" value="${escapeHtml(company.company_website || '')}" placeholder="https://example.de">
            </div>
          </div>
        ` : `<p class="account-panel__subtitle" style="margin:0;">${t('Для бизнес-заказов можно указать наименование компании и USt-IdNr.')}</p>`}
      </section>

      ${model.profileAlert ? `<div class="auth-alert auth-alert--${model.profileAlert.tone}" role="alert">${escapeHtml(model.profileAlert.message)}</div>` : ''}

      <div class="account-form__footer">
        <button type="submit" class="shop-btn shop-btn--primary">${t('Сохранить изменения')}</button>
      </div>
    </form>
  `;
}

export function renderAccountSecurity(model) {
  const u = model.user || {};
  const hasPassword = u.has_password !== false;
  const googleLinked = Boolean(u.google_linked);

  const googleCardHtml = googleLinked ? `
    <section class="account-section-card" style="max-width:540px;margin-bottom:16px;">
      <div class="order-card__top" style="align-items:center;">
        <h3 class="account-section-card__title">${t('Вход через Google')}</h3>
        <span class="order-status order-status--success">${t('Подключён')}</span>
      </div>
      <p class="account-panel__subtitle" style="margin:0;">${t('Аккаунт связан с Google.')}</p>
    </section>
  ` : '';

  const passwordSectionHtml = hasPassword ? `
    <form class="account-form" data-security-form style="max-width:540px;" novalidate>
      <div class="auth-field">
        <label class="auth-label" for="sec-current">${t('Текущий пароль')}</label>
        <input class="auth-input" type="password" id="sec-current" name="current_password" autocomplete="current-password" required>
      </div>
      <div class="auth-field">
        <label class="auth-label" for="sec-new">${t('Новый пароль (от 8 символов)')}</label>
        <input class="auth-input" type="password" id="sec-new" name="new_password" minlength="8" autocomplete="new-password" required>
      </div>
      <div class="auth-field">
        <label class="auth-label" for="sec-confirm">${t('Повторите новый пароль')}</label>
        <input class="auth-input" type="password" id="sec-confirm" name="confirm_password" minlength="8" autocomplete="new-password" required>
      </div>
      ${model.securityAlert ? `<div class="auth-alert auth-alert--${model.securityAlert.tone}" role="alert">${escapeHtml(model.securityAlert.message)}</div>` : ''}
      <div class="account-form__footer">
        <button type="submit" class="shop-btn shop-btn--primary">${t('Обновить пароль')}</button>
      </div>
    </form>
  ` : `
    <section class="account-section-card" style="max-width:540px;">
      <h3 class="account-section-card__title">${t('Локальный пароль не задан')}</h3>
      <p class="account-panel__subtitle" style="margin:0 0 16px;">${t('Вы входите через Google. При желании можно задать пароль для входа по e-mail через ссылку восстановления.')}</p>
      <a class="shop-btn shop-btn--ghost" href="${withLang('/auth/?mode=forgot&switch=1')}">${t('Задать пароль по e-mail')}</a>
    </section>
  `;

  return `
    <div class="account-panel__head">
      <div>
        <h2 class="account-panel__title">${t('Безопасность')}</h2>
        <p class="account-panel__subtitle">${hasPassword ? t('Смена пароля от личного кабинета.') : t('Способы входа в личный кабинет.')}</p>
      </div>
    </div>

    ${googleCardHtml}
    ${passwordSectionHtml}
  `;
}
