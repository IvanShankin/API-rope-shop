import { apiClient } from './apiClient.js';
import { API_CONFIG } from './config.js';

const auth = { requiresAuth: true };

export const adminOrdersApi = {
  list: (params = {}) => apiClient.get(API_CONFIG.ENDPOINTS.ORDERS_ADMIN, { ...auth, params }),
  get: (id) => apiClient.get(API_CONFIG.ENDPOINTS.ORDER_ADMIN_DETAIL(id), auth),
  update: (id, data) => apiClient.patch(API_CONFIG.ENDPOINTS.ORDER_ADMIN_DETAIL(id), data, auth),
  updateStatus: (id, data) => apiClient.patch(API_CONFIG.ENDPOINTS.ORDER_ADMIN_STATUS(id), data, auth),
};
