import { adminOrdersApi } from '../api/adminOrdersApi.js';
import { AdminOrderModel } from '../models/AdminOrderModel.js';
import { AdminOrdersView } from '../views/admin/AdminOrdersView.js';
import { AdminNotificationView } from '../views/admin/AdminNotificationView.js';

const PAGE_LIMIT = 50;

export class AdminOrdersController {
  constructor(root) {
    this.view = new AdminOrdersView(root);
    this.orders = [];
    this.order = null;
    this.total = 0;
    this.skip = 0;
    this.ready = false;
    this.busy = false;

    this.view.bind({
      refresh: () => this.load(),
      search: () => this.load(0),
      prevPage: () => this.load(Math.max(0, this.skip - PAGE_LIMIT)),
      nextPage: () => this.load(this.skip + PAGE_LIMIT),
      select: (id) => this.select(id),
      save: () => this.save(),
    });
  }

  destroy() {
    this.view.destroy();
  }

  lock(value) {
    this.busy = Boolean(value);
    this.view.busy(this.busy);
  }

  async load(skip = this.skip) {
    if (this.busy || !this.view.allowDiscard()) return;
    this.skip = Math.max(0, Number(skip) || 0);
    this.lock(true);
    this.view.message('Загружаем заказы…');
    try {
      const params = AdminOrderModel.listParams(this.view.filters(), {
        skip: this.skip,
        limit: PAGE_LIMIT,
      });
      const res = await adminOrdersApi.list(params);
      this.orders = Array.isArray(res?.items) ? res.items : [];
      this.total = Number(res?.total) || 0;
      this.view.renderList(this.orders, this.order?.id ?? null);
      this.view.setPagination({
        skip: this.skip,
        limit: PAGE_LIMIT,
        total: this.total,
        count: this.orders.length,
      });
      this.ready = true;
      this.view.message(this.orders.length ? '' : 'Заказы по текущему фильтру не найдены.');
    } catch (err) {
      this.view.message(err?.message || 'Не удалось загрузить заказы. Нажмите «Обновить».', 'error');
    } finally {
      this.lock(false);
    }
  }

  async select(id) {
    if (this.busy) return;
    if (!this.view.allowDiscard()) return;
    if (!id) {
      this.order = null;
      this.view.clearEditor();
      this.view.renderList(this.orders, null);
      return;
    }
    this.lock(true);
    this.view.message('Загружаем карточку заказа…');
    try {
      const order = await adminOrdersApi.get(id);
      this.order = order;
      this.view.renderList(this.orders, order.id);
      this.view.renderEditor(order);
      this.view.message('');
    } catch (err) {
      this.view.message(err?.message || 'Не удалось открыть заказ.', 'error');
    } finally {
      this.lock(false);
    }
  }

  async save() {
    if (this.busy || !this.order) return;
    let payload;
    try {
      payload = AdminOrderModel.updatePayload(this.view.formValues(), this.order);
    } catch (err) {
      this.view.editorMessage(err.message, 'warning');
      return;
    }
    if (!Object.keys(payload).length) {
      this.view.editorMessage('Нет изменений для сохранения.', 'notice');
      return;
    }
    this.lock(true);
    this.view.editorMessage('Сохраняем…');
    try {
      const saved = await adminOrdersApi.update(this.order.id, payload);
      this.order = saved;
      this.orders = this.orders.map((item) => (item.id === saved.id ? { ...item, ...saved } : item));
      this.view.renderList(this.orders, saved.id);
      this.view.renderEditor(saved);
      this.view.editorMessage('Заказ сохранён.', 'success');
      AdminNotificationView.success('Заказ сохранён', saved.order_number);
    } catch (err) {
      this.view.editorMessage(err?.message || 'Не удалось сохранить заказ.', 'error');
    } finally {
      this.lock(false);
    }
  }

  async remove() {
    // Заказы не удаляются через админ-панель (история сохраняется).
  }
}
