import { AdminNotificationView } from './AdminNotificationView.js';
import { AdminRecordList } from './AdminRecordList.js';
import { escapeHtml as esc, displayName } from '../../utils/text.js';
import { mediaUrl } from '../../utils/media.js';
import { langTabsMarkup, bindLangTabs, refreshLangIndicators } from './langTabs.js';
import { transliterate, variantRowMarkup } from './adminProductParts.js';
import { revealForm } from './revealForm.js';

export { transliterate };

export class AdminProductsView {
  constructor(root) {
    this.root = root;
    this.baselines = new Map();
    this.events = new AbortController();
    this.recordList = new AdminRecordList(root.querySelector('[data-product-select]'), this.events.signal, { search: 'Найти товар', placeholder: 'Название или номер', empty: 'Товаров пока нет.' });
    this.slugTouched = false;
    this.currentProduct = null;
  }

  bind({ refresh, select, create, save, remove, image }) {
    const options = { signal: this.events.signal };
    this.root.querySelector('[data-products-refresh]').addEventListener('click', refresh, options);
    this.recordList.onSelect = select;
    this.root.querySelectorAll('[data-product-new]').forEach(button => button.addEventListener('click', () => create(button.dataset.productNew), options));

    this.root.addEventListener('submit', e => {
      if (!e.target.matches('[data-product-form], [data-variant-form], [data-product-colors-form], [data-color-order-form]')) return;
      e.preventDefault();
      save();
    }, options);

    this.root.addEventListener('click', e => {
      if (e.target.closest('[data-products-save]')) save();
    }, options);

    this.root.addEventListener('click', e => {
      const button = e.target.closest('[data-product-remove], [data-variant-remove]');
      if (button) remove(button.dataset.variantRemove ? Number(button.dataset.variantRemove) : null);
    }, options);

    this.root.addEventListener('click', e => {
      const button = e.target.closest('[data-product-image]');
      if (button) image(button.dataset.productImage, Number(button.dataset.imageId), this.root.querySelector('[data-product-file]')?.files[0]);
    }, options);

    // Вкладки языков (общие для всей админки)
    bindLangTabs(this.root, this.events.signal);

    // Копирование русского описания в EN и DE
    this.root.addEventListener('click', e => {
      if (!e.target.closest('[data-copy-translations]')) return;
      const form = this.root.querySelector('[data-product-form]');
      if (!form) return;
      const nameRu = form.querySelector('[name=name_rus]')?.value || '';
      const subRu = form.querySelector('[name=subtitle_rus]')?.value || '';
      const descRu = form.querySelector('[name=description_rus]')?.value || '';
      if (!nameRu.trim()) {
        this.message('Сначала введите русское название товара.', 'warning');
        return;
      }
      ['eng', 'ger', 'ces', 'fra'].forEach(locale => {
        const nameEl = form.querySelector(`[name=name_${locale}]`);
        const subEl = form.querySelector(`[name=subtitle_${locale}]`);
        const descEl = form.querySelector(`[name=description_${locale}]`);
        if (nameEl && !nameEl.value.trim()) nameEl.value = nameRu;
        if (subEl && !subEl.value.trim()) subEl.value = subRu;
        if (descEl && !descEl.value.trim()) descEl.value = descRu;
      });
      refreshLangIndicators(form);
      this.message('Текст скопирован на все языки.', 'success');
    }, options);

    // Добавление строки диаметра
    this.root.addEventListener('click', e => {
      if (!e.target.closest('[data-action="add-variant"]')) return;
      const container = this.root.querySelector('[data-variants-container]');
      if (!container) return;
      const index = container.querySelectorAll('[data-variant-form]').length;
      container.insertAdjacentHTML('beforeend', this.variantRow(null, index));
      const newRow = container.lastElementChild;
      revealForm(newRow, this.finished ? '[name=variant_name]' : '[name=diameter_mm]', 'center');
    }, options);

    // Удаление ещё не сохранённой новой строки диаметра
    this.root.addEventListener('click', e => {
      const btn = e.target.closest('[data-remove-new-row]');
      if (!btn) return;
      const row = btn.closest('[data-variant-form]');
      if (row) {
        this.baselines.delete(this.formKey(row));
        row.remove();
      }
    }, options);

    // Авто-название варианта при вводе диаметра
    this.root.addEventListener('input', e => {
      if (e.target.matches('[name=diameter_mm]')) {
        const row = e.target.closest('[data-variant-form]');
        const nameInput = row?.querySelector('[name=variant_name]');
        if (nameInput) {
          const val = e.target.value.trim();
          nameInput.value = val ? `${val} мм` : '';
        }
      }
    }, options);

    // Автогенерация ссылки (slug) и индикаторы языков
    this.root.addEventListener('input', e => {
      if (e.target.matches('[name=slug]')) {
        this.slugTouched = true;
      } else if (e.target.matches('[name=name_rus]')) {
        if (!this.slugTouched && !this.currentProduct?.product_id) {
          const slugInput = this.root.querySelector('[name=slug]');
          if (slugInput) slugInput.value = transliterate(e.target.value);
        }
      }
    }, options);

    // Drag-and-drop для фото
    this.root.addEventListener('dragover', e => {
      const dropzone = e.target.closest('[data-photo-dropzone]');
      if (dropzone) {
        e.preventDefault();
        dropzone.classList.add('admin-photo-dropzone--active');
      }
    }, options);

    this.root.addEventListener('dragleave', e => {
      const dropzone = e.target.closest('[data-photo-dropzone]');
      if (dropzone) {
        dropzone.classList.remove('admin-photo-dropzone--active');
      }
    }, options);

    this.root.addEventListener('drop', e => {
      const dropzone = e.target.closest('[data-photo-dropzone]');
      if (dropzone) {
        e.preventDefault();
        dropzone.classList.remove('admin-photo-dropzone--active');
        const files = e.dataTransfer?.files;
        if (files?.length) {
          const fileInput = this.root.querySelector('[data-product-file]');
          if (fileInput) {
            fileInput.files = files;
            const uploadBtn = this.root.querySelector('[data-product-image="upload"]');
            uploadBtn?.click();
          }
        }
      }
    }, options);

    // Быстрый выбор фото по клику на область
    this.root.addEventListener('change', e => {
      if (e.target.matches('[data-product-file]')) {
        if (e.target.files?.length && this.currentProduct) {
          const uploadBtn = this.root.querySelector('[data-product-image="upload"]');
          uploadBtn?.click();
        }
      }
    }, options);

    window.addEventListener('beforeunload', e => {
      if (this.hasChanges()) { e.preventDefault(); e.returnValue = ''; }
    }, options);
  }

  destroy() { this.events.abort(); }
  setBusy(value) {
    this.root.querySelectorAll('button, input, select, textarea').forEach(el => { el.disabled = value; });
    this.recordList.busy(value);
  }
  setSelection(id) { this.recordList.select(id); }
  revealEditor() { revealForm(this.root.querySelector('[data-product-editor]')); }
  clear() {
    this.root.querySelector('[data-product-editor]').replaceChildren();
    this.baselines.clear();
    this.recordList.select(null);
    this.currentProduct = null;
    this.slugTouched = false;
  }

  formKey(form) {
    if (form.matches('[data-color-order-form]')) return `color-order:${form.dataset.linkId}`;
    if (form.matches('[data-product-colors-form]')) return 'colors';
    if (form.matches('[data-product-splices-form]')) return 'splices';
    if (form.matches('[data-product-form]')) return 'product';
    return `variant:${form.dataset.id || form.dataset.tempId || 'new'}`;
  }

  readForm(form) {
    return Object.fromEntries(Array.from(form.elements).filter(el => el.name).map(el =>
      [el.name, el.type === 'checkbox' ? el.checked : el.value]));
  }

  remember() {
    this.baselines = new Map(Array.from(this.root.querySelectorAll('form')).map(form =>
      [this.formKey(form), JSON.stringify(this.readForm(form))]));
  }

  drafts(except) {
    return Array.from(this.root.querySelectorAll('form')).filter(form => form !== except)
      .filter(form => JSON.stringify(this.readForm(form)) !== this.baselines.get(this.formKey(form)))
      .map(form => ({ key: this.formKey(form), values: this.readForm(form) }));
  }

  hasChanges() { return this.drafts().length > 0; }
  allowDiscard() { return !this.hasChanges() || window.confirm('Есть несохранённые изменения. Отбросить их?'); }

  markSaved(form, id) {
    const oldKey = this.formKey(form);
    if (form.matches('[data-variant-form]')) form.dataset.id = id;
    this.baselines.delete(oldKey);
    this.baselines.set(this.formKey(form), JSON.stringify(this.readForm(form)));
  }

  message(text, type = 'info') { AdminNotificationView.message(this.root.querySelector('[data-product-status]'), text, type); }

  renderList(products) {
    this.recordList.setItems(products.map(p => ({
      id: p.product_id,
      label: p.name || p.translations?.[0]?.name || p.construction || 'Без названия',
      detail: [p.product_type === 'finished_product' ? 'Готовое изделие' : 'Канат', p.is_active === false ? 'Скрыт с сайта' : ''].filter(Boolean).join(' · '),
      search: (p.translations || []).map(t => t.name).join(' ')
    })));
  }

  renderProduct(product, groups, materials, type = 'rope') {
    this.finished = (product?.product_type || type) === 'finished_product';
    const finished = this.finished;
    this.currentProduct = product;
    this.slugTouched = Boolean(product?.slug);
    this.recordList.select(product?.product_id);

    const options = (items, selected) => items.map(item =>
      `<option value="${Number(item.id)}" ${Number(item.id) === Number(selected) ? 'selected' : ''}>${esc(displayName(item))}</option>`).join('');
    const input = (name, label, value, attrs = '', hint = '') => `
      <label class="field">
        <span class="field__label">${label}</span>
        <input class="field__input" name="${name}" value="${esc(value ?? '')}" ${attrs}>
        ${hint ? `<span class="field__hint">${hint}</span>` : ''}
      </label>`;

    const p = product || {};

    const translations = ['rus', 'eng', 'ger', 'ces', 'fra'].map(locale => {
      const t = p.translations?.find(item => item.locale === locale) || {};
      return { locale, name: t.name || '', subtitle: t.subtitle || '', description: t.description || '' };
    });

    const constructionOptions = [
      { code: 'hm_core', label: 'Сердечник в оплётке (Dyneema)' },
      { code: 'hollow', label: 'Полое 12-прядное плетение' },
      { code: 'polyester_core', label: 'Полиэстеровый сердечник в оплётке' },
    ];

    const currentConst = p.construction_type || '';
    const spliceTypes = this.spliceTypes || [];
    const selectedSplices = new Set((this.spliceLinks || []).map(link => Number(link.splice_type_id)));
    const knownIds = new Set(spliceTypes.map(type => Number(type.id)));
    const spliceChoices = [...spliceTypes, ...(this.spliceLinks || []).filter(link => !knownIds.has(Number(link.splice_type_id))).map(link => ({id: link.splice_type_id, name: `Заделка #${link.splice_type_id}`, is_active:false}))];

    this.root.querySelector('[data-product-editor]').innerHTML = `
      <div class="product-header">
        <h2 class="product-header__title">${product ? `${finished ? 'Готовое изделие' : 'Канат'}: ${esc(p.name || p.translations?.[0]?.name || `#${Number(p.product_id)}`)}` : finished ? 'Новое готовое изделие' : 'Новый канат'}</h2>
        ${product ? `
          <div class="product-header__actions">
            ${finished ? '' : `<a class="btn btn--ghost btn--small" href="/configurator/?product=${Number(p.product_id)}" target="_blank" rel="noopener">
              Посмотреть в конфигураторе
            </a>`}
            <button class="btn btn--danger btn--small" type="button" data-product-remove>
              Удалить товар
            </button>
          </div>
        ` : ''}
      </div>

      <!-- Основная форма каната -->
      <form data-product-form class="product-editor">
        <input type="hidden" name="product_type" value="${finished ? 'finished_product' : 'rope'}">
        <!-- Языковые вкладки: Название, подзаголовок и описание -->
        <div class="card card--static card--padded product-text-card">
          <h3 class="product-text-card__title">Название и описание</h3>
          <p class="product-text-card__hint">Текст на четырёх языках.</p>
          ${langTabsMarkup({
            label: 'Язык текста товара',
            filled: Object.fromEntries(translations.map(t => [t.locale, Boolean(t.name || t.subtitle || t.description)])),
            extra: `<button class="btn btn--ghost btn--small" type="button" data-copy-translations title="Скопировать русский текст на все языки">Скопировать текст на все языки</button>`,
            panels: {
              rus: `
            ${input('name_rus', 'Название (рус.) *', translations.find(t => t.locale === 'rus')?.name, 'required maxlength="255"', 'Например: LIROS Control-XTR')}
            ${input('subtitle_rus', 'Подзаголовок (рус.)', translations.find(t => t.locale === 'rus')?.subtitle, 'maxlength="255"', 'Например: Для яхт и лебёдок')}
            <label class="field">
              <span class="field__label">Описание (рус.)</span>
              <textarea class="field__input field__textarea" name="description_rus" rows="3">${esc(translations.find(t => t.locale === 'rus')?.description || '')}</textarea>
              <span class="field__hint">Свойства и назначение</span>
            </label>`,
              eng: `
            ${input('name_eng', 'Название (англ.)', translations.find(t => t.locale === 'eng')?.name, 'maxlength="255"')}
            ${input('subtitle_eng', 'Подзаголовок (англ.)', translations.find(t => t.locale === 'eng')?.subtitle, 'maxlength="255"')}
            <label class="field">
              <span class="field__label">Описание (англ.)</span>
              <textarea class="field__input field__textarea" name="description_eng" rows="3">${esc(translations.find(t => t.locale === 'eng')?.description || '')}</textarea>
            </label>`,
              ger: `
            ${input('name_ger', 'Название (нем.)', translations.find(t => t.locale === 'ger')?.name, 'maxlength="255"')}
            ${input('subtitle_ger', 'Подзаголовок (нем.)', translations.find(t => t.locale === 'ger')?.subtitle, 'maxlength="255"')}
            <label class="field">
              <span class="field__label">Описание (нем.)</span>
              <textarea class="field__input field__textarea" name="description_ger" rows="3">${esc(translations.find(t => t.locale === 'ger')?.description || '')}</textarea>
            </label>`,
              ces: `
            ${input('name_ces', 'Название (чеш.)', translations.find(t => t.locale === 'ces')?.name, 'maxlength="255"')}
            ${input('subtitle_ces', 'Подзаголовок (чеш.)', translations.find(t => t.locale === 'ces')?.subtitle, 'maxlength="255"')}
            <label class="field">
              <span class="field__label">Описание (чеш.)</span>
              <textarea class="field__input field__textarea" name="description_ces" rows="3">${esc(translations.find(t => t.locale === 'ces')?.description || '')}</textarea>
            </label>`,
              fra: `
            ${input('name_fra', 'Название (фр.)', translations.find(t => t.locale === 'fra')?.name, 'maxlength="255"')}
            ${input('subtitle_fra', 'Подзаголовок (фр.)', translations.find(t => t.locale === 'fra')?.subtitle, 'maxlength="255"')}
            <label class="field">
              <span class="field__label">Описание (фр.)</span>
              <textarea class="field__input field__textarea" name="description_fra" rows="3">${esc(translations.find(t => t.locale === 'fra')?.description || '')}</textarea>
            </label>`,
            },
          })}
        </div>

        <!-- Параметры и разделы каталога -->
        <details class="admin-disclosure" open>
          <summary class="admin-disclosure__summary">
            <span>Категория и характеристики</span>
          </summary>
          <div class="admin-disclosure__body">
            <div class="fields fields--two">
              
                <label class="field">
                  <span class="field__label">Категория в каталоге *</span>
                  <select class="field__input" name="category_id" required>
                    <option value="">Выберите категорию</option>
                    ${options(this.categories || [], p.category_id)}
                  </select>
                  <span class="field__hint">Раздел каталога</span>
                </label>
              

              <label class="field">
                 ${finished ? `<span class="field__label">Единица цены</span>
                <select class="field__input" name="price_unit">
                  <option value="piece">Штука</option>
                  <option value="set" ${p.price_unit === 'set' ? 'selected' : ''}>Комплект</option>
                  ${p.price_unit === 'meter' ? '<option value="meter" selected>Метр</option>' : ''}
                </select></label>` : `<span class="field__label">Группа материала *</span>
                <select class="field__input" name="material_group_id" required>
                  <option value="">Выберите группу</option>
                  ${options(groups, p.material_group_id)}
                </select>
                <span class="field__hint">Например: Dyneema или Polyester</span>
              </label>
            </div>

            <div class="fields fields--two">
              <label class="field">
                <span class="field__label">Материал заделки *</span>
                <select class="field__input" name="splice_material_id" required>
                  <option value="">Выберите материал</option>
                  ${options(materials, p.splice_material_id)}
                </select>
                <span class="field__hint">От этого зависит цена заделки</span>
              </label>

              <label class="field">
                <span class="field__label">Тип конструкции</span>
                <select class="field__input" name="construction_type">
                  <option value="">Не указан (любой)</option>
                  ${constructionOptions.map(opt => `
                    <option value="${opt.code}" ${currentConst === opt.code ? 'selected' : ''}>${opt.label}</option>
                  `).join('')}
                  ${currentConst && !constructionOptions.some(o => o.code === currentConst) ? `
                    <option value="${esc(currentConst)}" selected>${esc(currentConst)}</option>
                  ` : ''}
                </select>
              </label>`}
            </div>

            <div class="fields fields--two">
              ${input('slug', 'Адрес страницы *', p.slug, 'required maxlength="150" pattern="[a-zA-Z0-9_-]+"', 'Заполнится сам из названия — можно не трогать.')}
              ${input('index', 'Место в каталоге (меньше — выше)', p.index ?? 0, 'type="number" min="0" step="1" required')}
            </div>

            <!-- Дополнительные свойства -->
            <div class="admin-checkboxes-row">
              <label class="tick">
                <input class="tick__input" name="is_active" type="checkbox" ${p.is_active !== false ? 'checked' : ''}>
                <span class="tick__box" aria-hidden="true"></span>
                <span class="tick__text">Показывать в каталоге</span>
              </label>
              ${finished ? '' : `<label class="tick">
                <input class="tick__input" name="has_configurator" type="checkbox" ${p.has_configurator !== false ? 'checked' : ''}>
                <span class="tick__box" aria-hidden="true"></span>
                <span class="tick__text">Можно собрать заказ в конфигураторе</span>
              </label>
              <label class="tick">
                <input class="tick__input" name="can_be_spliced" type="checkbox" ${p.can_be_spliced !== false ? 'checked' : ''}>
                <span class="tick__box" aria-hidden="true"></span>
                <span class="tick__text">Сращивание</span>
              </label>`}
            </div>

            ${finished ? '' : `<!-- Тексты конструкции -->
            <div class="fields fields--two" style="margin-top: 16px;">
              <label class="field">
                <span class="field__label">Сердечник</span>
                <textarea class="field__input field__textarea" name="core_description" rows="2">${esc(p.core_description || '')}</textarea>
              </label>
              <label class="field">
                <span class="field__label">Оплётка</span>
                <textarea class="field__input field__textarea" name="cover_description" rows="2">${esc(p.cover_description || '')}</textarea>
              </label>
            </div>
            <input type="hidden" name="construction" value="${esc(p.construction || '')}">`}
          </div>
        </details>
      </form>

      ${finished ? '' : `<!-- Доступные заделки сохраняются вместе с товаром отдельным запросом API. -->
      <details class="admin-disclosure" open>
        <summary class="admin-disclosure__summary"><span>Заделки каната</span><span class="admin-disclosure__hint">Отметьте, какие концы можно заказать</span></summary>
        <div class="admin-disclosure__body">
          <p class="field__hint">Ничего не отмечено — доступны все варианты.</p>
          <form data-product-splices-form class="product-editor admin-card">
            ${spliceChoices.length ? `<div class="admin-checkbox-grid">${spliceChoices.map(type => `<label class="admin-toggle"><input type="checkbox" name="splice_${Number(type.id)}" ${selectedSplices.has(Number(type.id))?'checked':''}><span>${esc(displayName(type)||`Заделка #${type.id}`)}${type.is_active===false?' (отключена)':''}</span></label>`).join('')}</div>` : '<p>Заделки ещё не настроены. Добавьте их в разделе «Конфигуратор и цены».</p>'}
          </form>
        </div>
      </details>

      `}
      <!-- Диаметры и цены каната -->
      <details class="admin-disclosure" open>
        <summary class="admin-disclosure__summary">
          <span>${finished ? 'Варианты и цены изделия' : 'Диаметры и цены каната'}</span>
          <span class="admin-disclosure__hint">${finished ? '' : 'Диаметры, цена и нагрузка'}</span>
        </summary>
        <div class="admin-disclosure__body">
          <div class="variants-table-wrap">
            ${finished ? '' : `<div class="variants-table-header">
              <div class="col-diam">Диаметр, мм *</div>
              <div class="col-price">Цена/метр, € *</div>
              <div class="col-load">Разрывная нагрузка, кг</div>
              <div class="col-weight">Вес, г/м</div>
              <div class="col-sku">Артикул</div>
              <div class="col-active">На сайте</div>
              <div class="col-action"></div>
            </div>
            `}
            <div class="variants-table-body" data-variants-container>
              ${((p.variants || []).length > 0)
        ? [...p.variants].sort((a, b) => (Number(a.index) || 0) - (Number(b.index) || 0)).map((v, i) => this.variantRow(v, i)).join('')
        : this.variantRow(null, 0)
      }
            </div>
            <div class="variants-table-footer">
              <button class="btn btn--ghost btn--small" type="button" data-action="add-variant">
                + Добавить ${finished ? 'вариант' : 'диаметр'}
              </button>
            </div>
          </div>
        </div>
      </details>

      ${finished ? '' : `<!-- Доступные цвета -->
      <details class="admin-disclosure" open>
        <summary class="admin-disclosure__summary">
          <span>Доступные цвета каната</span>
          <span class="admin-disclosure__hint">Отметьте цвета этого каната</span>
        </summary>
        <div class="admin-disclosure__body">
          <form data-product-colors-form class="product-editor">
            <div class="color-swatches-grid">
              ${(this.colors || []).map(c => `
                <label class="color-swatch-badge ${c.is_active === false ? 'color-swatch-badge--inactive' : ''}">
                  <input type="checkbox" name="color_${Number(c.id)}" ${(p.colors || []).some(link => Number(link.color_id) === Number(c.id)) ? 'checked' : ''}>
                  <span class="color-swatch-circle" style="background-color: ${esc(c.hex || '#666')}"></span>
                  <span class="color-swatch-name">${esc(displayName(c))}</span>
                </label>
              `).join('')}
            </div>
          </form>
          ${(p.colors || []).length ? `
            <details class="admin-disclosure" style="margin-top: 14px;">
              <summary class="admin-disclosure__summary"><span>Место цветов в списке</span></summary>
              <div class="admin-disclosure__body">
                ${[...(p.colors || [])].sort((a, b) => (Number(a.index) || 0) - (Number(b.index) || 0)).map(link => `
                  <form data-color-order-form data-link-id="${Number(link.id)}" class="product-editor" style="margin-bottom: 8px;">
                    ${input('index', esc(displayName(link.color) || `Цвет #${link.color_id}`), link.index, 'type="number" min="0" step="1" required')}
                  </form>
                `).join('')}
              </div>
            </details>
          ` : ''}
        </div>
      </details>

      `}
      <!-- Фотографии товара -->
      
        <details class="admin-disclosure" data-product-photos open>
          <summary class="admin-disclosure__summary">
            <span>Фотографии товара</span>
            <span class="admin-disclosure__hint">Главное фото — обложка в каталоге</span>
          </summary>
          <div class="admin-disclosure__body">
            ${product ? `
              <div class="admin-photo-dropzone" data-photo-dropzone>
                <div class="admin-photo-dropzone__icon">📷</div>
                <div class="admin-photo-dropzone__text">
                  <strong>Перетащите фото сюда</strong> или нажмите для выбора
                </div>
                <input type="file" accept="image/png,image/jpeg,image/webp,image/heic" data-product-file class="admin-photo-dropzone__input">
                <button class="btn btn--ghost btn--small" type="button" data-product-image="upload" hidden>Загрузить</button>
              </div>

              ${(p.images || []).length ? `
                <div class="admin-photos-grid">
                  ${(p.images || []).map(img => `
                    <div class="admin-photo-card ${img.is_main ? 'admin-photo-card--main' : ''}">
                      <img class="admin-photo-card__img" src="${esc(mediaUrl(img.image_url))}" alt="Фото товара #${Number(img.id)}">
                      <div class="admin-photo-card__meta">
                        ${img.is_main ? `
                          <span class="admin-photo-card__badge">★ Главное фото</span>
                        ` : `
                          <button class="btn btn--ghost btn--small" type="button" data-product-image="main" data-image-id="${Number(img.id)}">
                            Сделать главным
                          </button>
                        `}
                        <button class="btn-icon btn-icon--danger" type="button" data-product-image="remove" data-image-id="${Number(img.id)}" title="Удалить фото">
                          ✕
                        </button>
                      </div>
                    </div>
                  `).join('')}
                </div>
              ` : '<p class="field__hint" style="margin-top: 12px;">У этого товара пока нет фотографий.</p>'}
            ` : `
              <p class="field__hint">Фото можно добавить после сохранения товара.</p>
            `}
          </div>
        </details>
      

      <!-- Кнопка скрыта: сохраняет нижняя панель «Сохранить изменения»,
           она нажимает эту кнопку (AdminNavigation.saveCurrent). -->
      <div class="admin-product-save" hidden>
        <button class="btn btn--primary btn--large" type="button" data-products-save>
          ${product ? 'Сохранить все изменения' : finished ? 'Создать изделие' : 'Создать канат'}
        </button>
      </div>
    `;

    this.remember();
  }

  variantRow(variant, index = 0) {
    return variantRowMarkup(variant, index, this.finished);
  }
}
