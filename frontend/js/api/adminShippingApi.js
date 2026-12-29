import { apiClient } from './apiClient.js';

const auth = { requiresAuth: true };

export const adminShippingApi = {
  listZones: () => apiClient.get('/shipping/admin/zones', auth),
  getZone: id => apiClient.get(`/shipping/admin/zones/${id}`, auth),
  createZone: data => apiClient.post('/shipping/admin/zones', data, auth),
  updateZone: (id, data) => apiClient.patch(`/shipping/admin/zones/${id}`, data, auth),
  deleteZone: id => apiClient.delete(`/shipping/admin/zones/${id}`, auth),
  replaceCountries: (id, countries) => apiClient.put(`/shipping/admin/zones/${id}/countries`, { countries }, auth),
  bulkReplaceRates: (id, rates) => apiClient.put(`/shipping/admin/zones/${id}/rates`, { rates }, auth),
  deleteRate: rateId => apiClient.delete(`/shipping/admin/rates/${rateId}`, auth),
  calculate: data => apiClient.post('/shipping/calculate', data),
};
