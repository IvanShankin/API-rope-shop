import { captureDisclosures, restoreDisclosures } from './disclosureState.js';
import { AdminNotificationView } from './AdminNotificationView.js';
import { AdminRecordList } from './AdminRecordList.js';
import { revealForm } from './revealForm.js';
import { escapeHtml as esc } from '../../utils/text.js';
import {
  EU_COUNTRIES,
  countryNameByCode,
  formatEur,
  formatWeight,
} from '../../models/AdminShippingModel.js';

const RATE_ROW_HTML = (rate = {}) => {
  const weight = rate.max_weight_g ?? '';
  const price = rate.price_eur !== undefined && rate.price_eur !== null ? String(rate.price_eur) : '';
  const active = rate.is_active !== false;
  return `<tr>
    <td data-label="Макс. вес, г">
      <div class="admin-shipping-rate-weight">
        <input class="field__input admin-shipping-rate-input" type="number" min="1" step="1" data-rate-weight value="${esc(weight)}" placeholder="2000" aria-label="Максимальный вес в граммах">
        <small class="field__hint" data-rate-weight-hint>${esc(weight !== '' ? formatWeight(weight) : '')}</small>
      </div>
    </td>
    <td data-label="Цена, €">
      <input class="field__input admin-shipping-rate-input" type="text" inputmode="decimal" data-rate-price value="${esc(price)}" placeholder="6.19" aria-label="Цена в евро">
    </td>
    <td data-label="Активна" class="col-active">
      <label class="tick--compact">
        <input type="checkbox" data-rate-active ${active ? 'checked' : ''} aria-label="Ступень активна">
        <span>Вкл.</span>
      </label>
    </td>
    <td data-label="Действие" class="admin-shipping-rate-actions">
      <button type="button" class="btn btn--ghost btn--small" data-rate-remove>Удалить</button>
    </td>
  </tr>`;
};

export class AdminShippingView {
  constructor(root) {
    this.root = root;
    this.events = new AbortController();
    this.baseline = '';
    this.packagingBaseline = '';

    root.innerHTML = `
      <header class="panel__head">
        <h1 class="panel__title" id="shipping-title">Доставка и тарифы</h1>
      </header>
      <p>Управление зонами доставки DHL, странами ЕС, весовыми ступенями, порогом бесплатной доставки и весом упаковки.</p>

      <form class="admin-shipping-packaging admin-card" data-shipping-packaging-form>
        <label class="field">
          Вес упаковки, г
          <input class="field__input" name="packaging_weight_g" type="number" min="0" max="10000" step="1" required>
          <small class="field__hint">Добавляется к весу товаров при расчёте посылки DHL.</small>
        </label>
        <div class="admin-shipping-packaging__actions">
          <button class="btn btn--primary" type="submit">Сохранить вес упаковки</button>
        </div>
        <p class="admin-shipping-packaging__status" data-packaging-status role="status" aria-live="polite"></p>
      </form>

      <div class="product-toolbar">
        <button class="btn" type="button" data-shipping-new>+ Добавить зону</button>
        <button class="btn" type="button" data-shipping-refresh>Обновить</button>
      </div>

      <div data-shipping-select></div>
      <p data-shipping-status role="status" aria-live="polite"></p>
      <div data-shipping-editor></div>

      <details class="admin-disclosure admin-shipping-calc">
        <summary>Проверить расчёт доставки</summary>
        <form class="admin-shipping-calc__form" data-shipping-calc-form>
          <div class="admin-fields">
            <label class="field">
              Страна
              <select class="field__input" name="country_code" required>
                ${EU_COUNTRIES.map(c => `<option value="${c.code}">${esc(c.code)} — ${esc(c.name)}</option>`).join('')}
              </select>
            </label>
            <label class="field">
              Вес товаров, г
              <input class="field__input" name="weight_g" type="number" min="0" step="1" required value="1500">
            </label>
            <label class="field">
              Сумма заказа, €
              <input class="field__input" name="subtotal_eur" type="text" inputmode="decimal" required value="100">
            </label>
          </div>
          <div class="admin-form-actions">
            <button class="btn btn--primary" type="submit">Рассчитать</button>
          </div>
          <div class="admin-shipping-calc__result" data-shipping-calc-result role="status" aria-live="polite" hidden></div>
        </form>
      </details>`;

    this.recordList = new AdminRecordList(root.querySelector('[data-shipping-select]'), this.events.signal, {
      search: 'Найти зону',
      placeholder: 'Название, код или страна',
      empty: 'Зон доставки пока нет. Нажмите «Добавить зону».',
    });
  }

  bind(actions) {
    const options = { signal: this.events.signal };
    this.recordList.onSelect = actions.select;
    this.root.querySelector('[data-shipping-new]').addEventListener('click', actions.create, options);
    this.root.querySelector('[data-shipping-refresh]').addEventListener('click', actions.refresh, options);

    this.root.addEventListener('submit', e => {
      if (e.target.matches('[data-shipping-packaging-form]')) {
        e.preventDefault();
        if (e.target.reportValidity()) {
          actions.savePackaging(e.target.elements.namedItem('packaging_weight_g').value);
        }
        return;
      }
      if (e.target.matches('[data-shipping-form]')) {
        e.preventDefault();
        if (e.target.reportValidity()) actions.save();
        return;
      }
      if (e.target.matches('[data-shipping-calc-form]')) {
        e.preventDefault();
        if (e.target.reportValidity()) actions.calculate(Object.fromEntries(new FormData(e.target)));
      }
    }, options);

    this.root.addEventListener('click', e => {
      if (e.target.matches('[data-shipping-remove]')) {
        actions.remove();
        return;
      }
      if (e.target.matches('[data-rate-add]')) {
        const tbody = this.root.querySelector('[data-shipping-rates-body]');
        if (!tbody) return;
        const emptyRow = tbody.querySelector('[data-rates-empty]');
        if (emptyRow) emptyRow.remove();
        tbody.insertAdjacentHTML('beforeend', RATE_ROW_HTML({ max_weight_g: '', price_eur: '', is_active: true }));
        const inputs = tbody.querySelectorAll('[data-rate-weight]');
        inputs[inputs.length - 1]?.focus();
        return;
      }
      const removeBtn = e.target.closest('[data-rate-remove]');
      if (removeBtn) {
        const row = removeBtn.closest('tr');
        const tbody = row?.parentElement;
        row?.remove();
        if (tbody && !tbody.querySelector('tr')) {
          tbody.innerHTML = '<tr data-rates-empty><td colspan="4" class="admin-shipping-rates-empty">Весовые ступени не заданы.</td></tr>';
        }
      }
    }, options);

    this.root.addEventListener('input', e => {
      if (e.target.matches('[data-rate-weight]')) {
        const hint = e.target.closest('td')?.querySelector('[data-rate-weight-hint]');
        if (hint) {
          const val = e.target.value.trim();
          hint.textContent = val && /^\d+$/.test(val) ? formatWeight(val) : '';
        }
      }
    }, options);

    this.root.addEventListener('change', e => {
      const form = e.target.closest('[data-shipping-form]');
      if (!form) return;
      if (e.target.name === 'is_default') {
        const activeBox = form.elements.namedItem('is_active');
        if (activeBox) {
          if (e.target.checked) {
            activeBox.checked = true;
            activeBox.disabled = true;
          } else {
            activeBox.disabled = false;
          }
          activeBox.dispatchEvent(new Event('input', { bubbles: true }));
        }
      }
    }, options);

    window.addEventListener('beforeunload', e => {
      if (this.dirty()) {
        e.preventDefault();
        e.returnValue = '';
      }
    }, options);
  }

  destroy() {
    this.events.abort();
  }

  setPackagingWeight(grams) {
    const input = this.root.querySelector('[data-shipping-packaging-form] [name="packaging_weight_g"]');
    if (!input) return;
    const val = grams ?? 300;
    input.value = String(val);
    this.packagingBaseline = String(val);
  }

  packagingMessage(text, type = 'info') {
    AdminNotificationView.message(this.root.querySelector('[data-packaging-status]'), text, type);
  }

  formValues() {
    const form = this.root.querySelector('[data-shipping-form]');
    if (!form) return null;
    const getVal = name => {
      const el = form.elements.namedItem(name);
      if (!el) return undefined;
      return el.type === 'checkbox' ? el.checked : el.value;
    };
    const isDefaultBox = form.elements.namedItem('is_default');
    const isActiveBox = form.elements.namedItem('is_active');
    return {
      code: getVal('code'),
      name: getVal('name'),
      free_shipping_threshold_eur: getVal('free_shipping_threshold_eur'),
      index: getVal('index'),
      copy_rates_from_zone_id: getVal('copy_rates_from_zone_id'),
      is_default: isDefaultBox ? isDefaultBox.checked : false,
      is_active: isActiveBox ? isActiveBox.checked : true,
    };
  }

  selectedCountries() {
    const form = this.root.querySelector('[data-shipping-form]');
    if (!form) return [];
    return [...form.querySelectorAll('[data-zone-country]:checked')]
      .map(el => el.value.toUpperCase())
      .sort();
  }

  rateRows() {
    const tbody = this.root.querySelector('[data-shipping-rates-body]');
    if (!tbody) return [];
    return [...tbody.querySelectorAll('tr')]
      .filter(tr => !tr.hasAttribute('data-rates-empty'))
      .map(tr => ({
        max_weight_g: tr.querySelector('[data-rate-weight]')?.value ?? '',
        price_eur: tr.querySelector('[data-rate-price]')?.value ?? '',
        is_active: tr.querySelector('[data-rate-active]')?.checked ?? true,
      }));
  }

  snapshot() {
    const form = this.formValues();
    if (!form) return '';
    return JSON.stringify({
      form,
      countries: this.selectedCountries(),
      rates: this.rateRows(),
    });
  }

  dirty() {
    return Boolean(this.baseline && this.baseline !== this.snapshot());
  }

  allowDiscard() {
    return !this.dirty() || window.confirm('Выйти без сохранения?');
  }

  busy(value) {
    this.root.querySelectorAll('input,select,button').forEach(el => {
      if (value) {
        el.dataset.prevDisabled = el.disabled ? '1' : '';
        el.disabled = true;
      } else {
        el.disabled = el.dataset.prevDisabled === '1';
        delete el.dataset.prevDisabled;
      }
    });
    this.recordList.busy(value);
  }

  message(text, type = 'info') {
    AdminNotificationView.message(this.root.querySelector('[data-shipping-status]'), text, type);
  }

  selection(id) {
    this.recordList.select(id);
  }

  revealEditor() {
    revealForm(this.root.querySelector('[data-shipping-editor]'));
  }

  list(zones) {
    this.recordList.setItems((zones || []).map(z => {
      const parts = [z.code];
      if (z.is_default) parts.push('По умолчанию');
      if (z.is_active === false) parts.push('Отключена');
      if (z.free_shipping_threshold_eur !== null && z.free_shipping_threshold_eur !== undefined) {
        parts.push(`беспл. от ${formatEur(z.free_shipping_threshold_eur)}`);
      }
      const rateCount = z.rates?.length || 0;
      parts.push(`${rateCount} ступ.`);
      return {
        id: z.id,
        label: z.name || z.code,
        detail: parts.join(' · '),
        search: [z.code, z.name, ...(z.countries || []).map(c => `${c} ${countryNameByCode(c)}`)].join(' '),
      };
    }));
  }

  clear() {
    this.root.querySelector('[data-shipping-editor]').replaceChildren();
    this.baseline = '';
    this.recordList.select(null);
  }

  renderCalcResult(result) {
    const box = this.root.querySelector('[data-shipping-calc-result]');
    if (!box) return;
    box.hidden = false;
    const freeLine = result.free_shipping_applied
      ? 'Да (доставка бесплатно)'
      : result.free_shipping_threshold_eur !== null && result.free_shipping_threshold_eur !== undefined
        ? `Нет (до бесплатной не хватает ${formatEur(result.amount_to_free_shipping_eur)} из ${formatEur(result.free_shipping_threshold_eur)})`
        : 'Порог бесплатной доставки не задан';

    box.innerHTML = `
      <p><strong>Зона:</strong> ${esc(result.zone_name)} (${esc(result.zone_code)}) · ${esc(countryNameByCode(result.country_code))}</p>
      <p><strong>Вес:</strong> товары ${esc(formatWeight(result.items_weight_g))} + упаковка ${esc(formatWeight(result.packaging_weight_g))} = ${esc(formatWeight(result.total_weight_g))}</p>
      <p><strong>Посылок DHL:</strong> ${Number(result.parcels_count)}</p>
      <p><strong>Стоимость доставки:</strong> <strong>${esc(formatEur(result.shipping_eur))}</strong></p>
      <p><strong>Бесплатная доставка:</strong> ${esc(freeLine)}</p>`;
  }

  renderCalcError(text) {
    const box = this.root.querySelector('[data-shipping-calc-result]');
    if (!box) return;
    box.hidden = false;
    box.innerHTML = `<p class="admin-shipping-calc__error">${esc(text)}</p>`;
  }

  render(zone = {}, allZones = [], { preserveDisclosures = false } = {}) {
    const disclosureState = captureDisclosures(this.root, preserveDisclosures);
    this.recordList.select(zone.id);

    const isExisting = Boolean(zone.id);
    const isDefault = Boolean(zone.is_default);
    const isActive = zone.is_active !== false;
    const selectedSet = new Set((zone.countries || []).map(c => c.toUpperCase()));

    const ownerByCountry = new Map();
    for (const z of allZones || []) {
      if (Number(z.id) === Number(zone.id)) continue;
      for (const c of z.countries || []) {
        ownerByCountry.set(c.toUpperCase(), z.code);
      }
    }

    const rates = zone.rates || [];
    const copyOptions = (allZones || []).filter(z => Number(z.id) !== Number(zone.id));

    this.root.querySelector('[data-shipping-editor]').innerHTML = `
      <h2>${isExisting ? `Редактирование зоны: ${esc(zone.name)}` : 'Новая зона доставки'}</h2>
      <form data-shipping-form class="product-editor admin-card">
        <div class="admin-disclosures-group">
          <details class="admin-disclosure" data-editor-disclosure="zone-main" open>
            <summary>Основные параметры зоны</summary>
            <div class="admin-fields">
              <label class="field">
                Название зоны
                <input class="field__input" name="name" maxlength="255" required value="${esc(zone.name || '')}" placeholder="Например: Германия">
              </label>
              <label class="field">
                Код зоны
                <input class="field__input" name="code" maxlength="50" required pattern="[A-Za-z0-9][A-Za-z0-9_-]{1,49}" value="${esc(zone.code || '')}" placeholder="DE">
                <small class="field__hint">Латинские буквы, цифры, _ или -, например: DE, CZ, EU.</small>
              </label>
              <label class="field">
                Порог бесплатной доставки, €
                <input class="field__input" name="free_shipping_threshold_eur" type="text" inputmode="decimal" value="${esc(zone.free_shipping_threshold_eur ?? '')}" placeholder="Не задан">
                <small class="field__hint">Оставьте пустым, если бесплатной доставки нет.</small>
              </label>
              <label class="field">
                Порядок в списке (0 — первый)
                <input class="field__input" name="index" type="number" min="0" step="1" required value="${Number(zone.index ?? 0)}">
              </label>
              ${!isExisting && copyOptions.length ? `
                <label class="field">
                  Скопировать весовые ступени из зоны
                  <select class="field__input" name="copy_rates_from_zone_id">
                    <option value="">Не копировать</option>
                    ${copyOptions.map(z => `<option value="${Number(z.id)}">${esc(z.name)} (${esc(z.code)})</option>`).join('')}
                  </select>
                </label>` : ''}
            </div>
            <div class="admin-shipping-flags">
              <label class="admin-toggle">
                <input type="checkbox" name="is_default" ${isDefault ? 'checked' : ''} ${isDefault ? 'disabled' : ''}>
                <span>Зона по умолчанию для остальных стран ЕС</span>
              </label>
              ${isDefault ? '<small class="field__hint">Чтобы сменить зону по умолчанию, включите эту галочку у другой активной зоны.</small>' : ''}
              <label class="admin-toggle">
                <input type="checkbox" name="is_active" ${isActive ? 'checked' : ''} ${isDefault ? 'disabled' : ''}>
                <span>Активная зона (участвует в расчёте доставки)</span>
              </label>
            </div>
          </details>

          <details class="admin-disclosure" data-editor-disclosure="zone-countries" open>
            <summary>Страны ЕС в этой зоне</summary>
            <p class="admin-editor-hint">
              Если включена «Зона по умолчанию», она автоматически охватывает все страны ЕС, не закреплённые за другими зонами.
              Если страна уже относится к другой зоне, при выборе она перейдёт в эту.
            </p>
            <div class="admin-shipping-countries">
              ${EU_COUNTRIES.map(country => {
                const owner = ownerByCountry.get(country.code);
                const checked = selectedSet.has(country.code);
                return `<label class="admin-shipping-country">
                  <input type="checkbox" data-zone-country value="${country.code}" ${checked ? 'checked' : ''}>
                  <span class="admin-shipping-country__label">
                    <strong>${country.code}</strong> — ${esc(country.name)}
                    ${owner ? `<small class="admin-shipping-country__owner">(сейчас в: ${esc(owner)})</small>` : ''}
                  </span>
                </label>`;
              }).join('')}
            </div>
          </details>

          <details class="admin-disclosure" data-editor-disclosure="zone-rates" open>
            <summary>Весовые ступени (тарифы DHL)</summary>
            ${!isExisting ? '<p class="admin-editor-hint">Если выбрано копирование ступеней из другой зоны и таблица ниже пуста — ступени скопируются автоматически.</p>' : ''}
            <div class="admin-shipping-rates-wrap">
              <table class="admin-shipping-rates-table">
                <thead>
                  <tr>
                    <th scope="col">Макс. вес, г</th>
                    <th scope="col">Цена, €</th>
                    <th scope="col">Активна</th>
                    <th scope="col"></th>
                  </tr>
                </thead>
                <tbody data-shipping-rates-body>
                  ${rates.length
                    ? rates.map(RATE_ROW_HTML).join('')
                    : '<tr data-rates-empty><td colspan="4" class="admin-shipping-rates-empty">Весовые ступени не заданы.</td></tr>'}
                </tbody>
              </table>
            </div>
            <div class="admin-shipping-rates-toolbar">
              <button type="button" class="btn btn--small" data-rate-add>+ Добавить ступень</button>
            </div>
          </details>
        </div>

        <div class="admin-form-actions">
          <button type="submit" class="btn btn--primary">Сохранить зону</button>
          ${isExisting && !isDefault ? '<button type="button" class="btn btn--danger" data-shipping-remove>Удалить зону</button>' : ''}
        </div>
      </form>`;

    restoreDisclosures(this.root, disclosureState);
    this.baseline = this.snapshot();
  }
}
