import { apiClient } from './apiClient.js';
import { apiLocale } from '../i18n/locale.js';
import { normalizeProduct, isCatalogProduct } from './productAdapter.js';

export const productsApi = {
  async getCatalogFilters() {
    return apiClient.get('/catalog/filters', { params: { locale: apiLocale() } });
  },
  async listDetailedProducts(params = {}) {
    const result = await apiClient.get('/products', { params: { locale: apiLocale(), is_active: true, ...params } });
    if (!Array.isArray(result?.items)) throw new Error('Некорректный ответ каталога');
    return result.items.filter(isCatalogProduct).map(p => ({ ...normalizeProduct(p), material_group_id: p.category_id }));
  },

  async getMaterialGroups() {
    const result = await apiClient.get('/categories', { params: { locale: apiLocale(), is_active: true } });
    if (!Array.isArray(result?.items)) throw new Error('Не получены разделы каталога');
    return result.items;
  },
};
