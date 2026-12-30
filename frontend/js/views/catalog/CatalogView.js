import { catalogLink, updateLoadState } from '../../ui/load-state.js';
import { BaseView } from '../BaseView.js';
import { escapeHtml as esc } from '../../utils/text.js';
import { translate } from '../../i18n/translate.js';
import { getLanguage } from '../../i18n/locale.js';
import { mediaUrl } from '../../utils/media.js';

const filterLabels = {
  title: ['Фильтр', 'Filter', 'Filter'],
  construction: ['Конструкция', 'Construction', 'Konstruktion'],
  all: ['Все варианты', 'All options', 'Alle Varianten'],
  diameter: ['Диаметр, мм', 'Diameter, mm', 'Durchmesser, mm'],
  configurator: ['Можно собрать в конфигураторе', 'Available in the configurator', 'Im Konfigurator verfügbar'],
  reset: ['Сбросить фильтр', 'Reset filter', 'Filter zurücksetzen'],
  count: ['Найдено товаров:', 'Products found:', 'Gefundene Produkte:'],
  empty: ['По этим параметрам товаров нет. Измените или сбросьте фильтр.', 'No products match these parameters. Change or reset the filter.', 'Keine passenden Produkte. Ändern Sie den Filter oder setzen Sie ihn zurück.'],
  emptyCategory: ['В этом разделе пока нет товаров.', 'There are no products in this category yet.', 'In dieser Kategorie gibt es noch keine Produkte.'],
};
const label = key => filterLabels[key][{ ru: 0, en: 1, de: 2 }[getLanguage()] ?? 0];

function priceUnit(product) {
  return { piece: 'шт.', set: 'компл.', meter: 'м' }[product.price_unit] || 'м';
}

function categoryPrice(products) {
  const minimums = new Map();
  for (const product of products) {
    const unit = priceUnit(product);
    for (const variant of product.variants) {
      if (variant.price == null) continue;
      const price = Number(variant.price);
      if (Number.isFinite(price)) minimums.set(unit, Math.min(minimums.get(unit) ?? Infinity, price));
    }
  }
  if (!minimums.size) return products.length ? 'Цены пока не указаны' : 'Товары пока не добавлены.';
  return Array.from(minimums, ([unit, price]) => translate(`от ${price} €/${unit}`)).join(' · ');
}

function finishedPrices(product) {
  if (!product.variants.length) return '<p>Цена пока не указана.</p>';
  return `<div class="product__table-wrap"><table class="product__table">
    <thead><tr><th class="product__cell">Вариант</th><th class="product__cell product__cell--price">Цена, €/${priceUnit(product)}</th><th class="product__cell" aria-label="${esc(translate('В корзину'))}"></th></tr></thead>
    <tbody>${product.variants.map(v => `<tr><td class="product__cell">${esc(v.variant_name)}</td><td class="product__cell product__cell--price">${esc(v.price)}</td><td class="product__cell">${Number(v.id) > 0 ? `<button type="button" class="button button--primary button--small" data-add-to-cart data-product-id="${Number(product.product_id)}" data-variant-id="${Number(v.id)}" data-product-name="${esc(product.name)}">${esc(translate('В корзину'))}</button>` : ''}</td></tr>`).join('')}</tbody>
  </table></div>`;
}

export class CatalogView extends BaseView {
  constructor(root) {
    super(root);
    if (!this.root) return;
    this.groupsPage = this.root.dataset.catalog === 'groups';
    const staticSkeleton = this.root.querySelector(this.groupsPage ? '.catalog__list--skeleton' : '[data-catalog-skeleton]');
    this.initialSkeleton = staticSkeleton
      ? this.groupsPage ? [staticSkeleton] : [...staticSkeleton.children]
      : [];
    this.container = document.createElement('div');
    this.container.className = this.groupsPage ? 'catalog__inner' : 'products__items';
    this.root.replaceChildren(this.container);
    this.container.append(...this.initialSkeleton);
    this.pageSize = 10;
    this.visibleCount = 0;
    if (!this.groupsPage) {
      this.root.classList.add('products--filtered');
      this.container.id = 'catalog-products';
      this.more = document.createElement('div');
      this.more.className = 'products__more';
      this.more.hidden = true;
      const moreButton = document.createElement('button');
      moreButton.type = 'button';
      moreButton.className = 'button button--ghost';
      moreButton.dataset.productsMore = '';
      moreButton.setAttribute('aria-controls', 'catalog-products');
      moreButton.innerHTML = 'Показать ещё <span aria-hidden="true">↓</span>';
      moreButton.addEventListener('click', () => {
        this.visibleCount += this.pageSize;
        this.updateVisibleProducts();
      });
      this.more.append(moreButton);
      this.root.append(this.more);
      this.sidebar = document.createElement('section');
      this.sidebar.className = 'catalog-filter';
      this.sidebar.hidden = true;
      this.sidebar.setAttribute('aria-label', label('title'));
      this.root.prepend(this.sidebar);
      this.sidebar.addEventListener('change', () => this.onFilterChange?.({
        construction: this.sidebar.querySelector('[name="construction"]').value,
        diameter: this.sidebar.querySelector('[name="diameter"]').value,
        configurator: this.sidebar.querySelector('[name="configurator"]').checked,
      }));
      this.sidebar.addEventListener('click', event => {
        if (event.target.closest('[data-filter-reset]')) this.onFilterChange?.({});
      });
    }
  }

  renderFilters(options, constructions, filters) {
    if (!this.sidebar) return;
    const codes = [...new Set([...options.constructions, filters.construction].filter(Boolean))];
    const diameters = [...new Set([...options.diameters, filters.diameter].filter(Boolean).map(Number))].sort((a, b) => a - b);
    this.sidebar.innerHTML = `<h2 class="catalog-filter__title">${label('title')}</h2>
        <fieldset class="catalog-filter__fields">
        <label class="catalog-filter__field">${label('construction')}
          <select name="construction" class="catalog-filter__select"><option value="">${label('all')}</option>${codes.map(code => `<option value="${esc(code)}">${esc(constructions.find(c => c.code === code)?.name || code)}</option>`).join('')}</select>
        </label>
        <label class="catalog-filter__field">${label('diameter')}
          <select name="diameter" class="catalog-filter__select"><option value="">${label('all')}</option>${diameters.map(d => `<option value="${d}">${d}</option>`).join('')}</select>
        </label>
        <label class="catalog-filter__check"><input type="checkbox" name="configurator"><span>${label('configurator')}</span></label>
        <button class="catalog-filter__reset" type="button" data-filter-reset>${label('reset')}</button>
      </fieldset>`;
    this.sidebar.hidden = false;
  }

  syncFilters(filters) {
    if (!this.sidebar || this.sidebar.hidden) return;
    this.sidebar.querySelector('fieldset').disabled = false;
    for (const key of ['construction', 'diameter']) this.sidebar.querySelector(`[name="${key}"]`).value = filters[key];
    this.sidebar.querySelector('[name="configurator"]').checked = filters.configurator;
    this.sidebar.querySelector('[data-filter-reset]').disabled = !Object.values(filters).some(Boolean);
  }

  initControls(onRetry) {
    const controls = document.createElement('div');
    controls.className = 'catalog-controls';
    controls.hidden = true;
    this.controls = controls;
    this.retry = document.createElement('button');
    this.retry.type = 'button';
    this.retry.className = 'button button--ghost button--small';
    this.retry.textContent = 'Повторить загрузку';
    this.retry.hidden = true;
    this.retry.addEventListener('click', onRetry);
    this.catalogLink = catalogLink();
    controls.append(this.retry, this.catalogLink);
    this.root.append(controls);
  }

  setTitle(name) {
    if (this.groupsPage) return;
    const title = document.querySelector('#page-title');
    if (title) title.textContent = name || 'Все канаты';
    document.title = `${name || translate('Все канаты', getLanguage())} — Rope-Pro-Line`;
    const crumb = document.querySelector('.breadcrumbs__current');
    if (crumb) crumb.textContent = name || 'Все канаты';
  }

  showStatus(message, retry = false, state = retry ? 'error' : 'empty') {
    const status = document.createElement('p');
    status.setAttribute('role', 'status');
    status.textContent = message;
    this.container.replaceChildren(status);
    if (this.more) this.more.hidden = true;
    if (state === 'loading') {
      if (this.initialSkeleton.length) this.container.append(...this.initialSkeleton);
      else this.container.insertAdjacentHTML('beforeend', this.skeletonMarkup());
      this.container.setAttribute('aria-busy', 'true');
    } else {
      this.container.setAttribute('aria-busy', 'false');
    }
    updateLoadState(this.root, status, state);
    this.catalogLink.hidden = this.groupsPage || state === 'loading';
    if (this.retry) this.retry.hidden = !retry;
    if (this.controls) this.controls.hidden = !retry && this.catalogLink.hidden;
    if (this.sidebar?.querySelector('fieldset')) this.sidebar.querySelector('fieldset').disabled = true;
  }

  skeletonMarkup() {
    if (this.groupsPage) {
      const cards = Array.from({ length: 6 }, (_, index) => `<li class="catalog__item${index === 0 ? ' catalog__item--wide' : index === 1 ? ' catalog__item--medium' : ''}">
        <div class="catalog__card catalog__card--skeleton">
          <span class="skeleton skeleton--cover"></span>
          <span class="skeleton-lines">
            <span class="skeleton skeleton--title"></span>
            <span class="skeleton skeleton--text"></span>
            <span class="skeleton skeleton--price"></span>
          </span>
        </div>
      </li>`);
      return `<ul class="catalog__list catalog__list--skeleton" aria-hidden="true">${cards.join('')}</ul>`;
    }
    const table = `<span class="skeleton skeleton--cell skeleton--cell-head"></span>`.repeat(4) + `<span class="skeleton skeleton--cell"></span>`.repeat(12);
    return Array.from({ length: 3 }, () => `<article class="product product--skeleton" aria-hidden="true">
        <div class="product__gallery">
          <div class="product__media"><span class="skeleton skeleton--fill"></span></div>
        </div>
        <div class="product__info">
          <span class="skeleton skeleton--heading"></span>
          <span class="skeleton skeleton--text"></span>
          <span class="skeleton skeleton--text skeleton--text-short"></span>
          <div class="skeleton-table">${table}</div>
        </div>
      </article>`).join('');
  }

  groupColumnClasses(total) {
    if (total <= 0) return [];
    if (total === 1) return ['catalog__item--full'];
    const classes = ['catalog__item--wide', 'catalog__item--medium'];
    const rest = total - 2;
    if (rest <= 0) return classes;
    const rows = Math.ceil(rest / 4);
    const base = Math.floor(rest / rows);
    const extra = rest % rows;
    for (let row = 0; row < rows; row += 1) {
      const perRow = base + (row < extra ? 1 : 0);
      const modifier = perRow === 4 ? '' : perRow === 3 ? 'catalog__item--third' : perRow === 2 ? 'catalog__item--half' : 'catalog__item--full';
      for (let index = 0; index < perRow; index += 1) classes.push(modifier);
    }
    return classes;
  }

  renderProducts(products, groups) {
    this.retry.hidden = true;
    this.controls.hidden = true;
    this.root.setAttribute('aria-busy', 'false');
    this.container.setAttribute('aria-busy', 'false');
    this.root.dataset.loadState = 'ready';
    if (!products.length && !this.groupsPage) {
      const message = document.createElement('p'); message.className = 'catalog-filter__empty'; message.textContent = label(this.emptyCategory?'emptyCategory':'empty'); this.container.replaceChildren(message);
      return;
    }
    if (this.groupsPage) {
      const populated = groups.filter(group => group.is_active !== false);
      if (!populated.length) { this.showStatus('Доступных товаров пока нет.', true, 'empty'); return; }
      const columnClasses = this.groupColumnClasses(populated.length);
      this.container.innerHTML = `<ul class="catalog__list">${populated.map((group, index) => {
        const items = products.filter((p) => Number(p.material_group_id) === Number(group.id));
        const picture = mediaUrl(group.image_url);
        const modifier = columnClasses[index] ? ` ${columnClasses[index]}` : '';
        return `<li class="catalog__item${modifier}">
          <a class="catalog__card category category--text" href="/category/?group=${Number(group.id)}">
            ${picture ? `<span class="category__media"><img class="category__image" src="${esc(picture)}" alt="" width="960" height="640" loading="lazy" decoding="async"></span>` : ''}
            <span class="category__info"><span class="category__title">${esc(group.name || group.code)}</span>
            <span class="category__price">${categoryPrice(items)}</span></span>
          </a></li>`;
      }).join('')}</ul>`;
      return;
    }
    this.container.innerHTML = products.map((product, index) => `
      <article class="product product--api product--visible ${index % 2 ? 'product--reverse' : ''}" data-product-id="${Number(product.product_id)}">
        ${product.product_type === 'finished_product' && !product.main_image_url ? '' : `<div class="product__gallery">
          <div class="product__media">
            <img class="product__image" src="${esc(mediaUrl(product.main_image_url) || (index % 2 ? '/img/works/rope-red.jpg' : '/img/works/rope-blue.jpg'))}" alt="${esc(product.main_image_url ? product.name : 'Тестовое фото каната')}" loading="lazy">
          </div>
          ${product.main_image_url ? '' : '<p class="product__maker">Тестовое фото</p>'}
        </div>`}
        <div class="product__info">
          <h2 class="product__title">${esc(product.name)}</h2>
          <p class="product__text">${esc(product.description)}</p>
          ${product.product_type === 'finished_product' ? finishedPrices(product) : `<div class="product__table-wrap"><table class="product__table">
            <thead><tr class="product__row product__row--head"><th class="product__cell">Диаметр, мм</th><th class="product__cell">Нагрузка, daN</th><th class="product__cell">Вес, г/м</th><th class="product__cell product__cell--price">Цена, €/м</th><th class="product__cell" aria-label="${esc(translate('В корзину'))}"></th></tr></thead>
            <tbody>${product.variants.map((variant) => `<tr class="product__row"><td class="product__cell product__cell--key">${esc(variant.diameter_mm)}</td><td class="product__cell">${esc(variant.breaking_load_dan ?? '—')}</td><td class="product__cell">${esc(variant.weight_g_per_m ?? '—')}</td><td class="product__cell product__cell--price">${esc(variant.price_per_meter)}</td><td class="product__cell">${Number(variant.id) > 0 ? `<button type="button" class="button button--primary button--small" data-add-to-cart data-product-id="${Number(product.product_id)}" data-variant-id="${Number(variant.id)}" data-length-m="1" data-product-name="${esc(product.name)}">${esc(translate('В корзину'))}</button>` : ''}</td></tr>`).join('')}</tbody>
          </table></div>
          ${product.variants.length && product.has_configurator !== false ? `<a class="button button--primary" href="/configurator/?product=${Number(product.product_id)}">Собрать трос</a>` : product.variants.length ? '' : '<p>Нет доступных диаметров.</p>'}`}
        </div>
      </article>`).join('');
    this.visibleCount = Math.min(this.pageSize, products.length);
    this.updateVisibleProducts();
  }

  updateVisibleProducts() {
    const items = Array.from(this.container.children);
    items.forEach((item, index) => { item.hidden = index >= this.visibleCount; });
    if (this.more) this.more.hidden = this.visibleCount >= items.length;
  }
}
