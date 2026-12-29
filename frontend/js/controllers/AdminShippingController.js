import { adminShippingApi } from '../api/adminShippingApi.js';
import { settingsApi } from '../api/settingsApi.js';
import {
  normalizeRatesForCompare,
  ratesBulkPayload,
  zoneCreatePayload,
  zoneUpdatePayload,
} from '../models/AdminShippingModel.js';
import { AdminShippingView } from '../views/admin/AdminShippingView.js';
import { AdminNotificationView } from '../views/admin/AdminNotificationView.js';

export class AdminShippingController {
  constructor(root) {
    this.view = new AdminShippingView(root);
    this.zones = [];
    this.zone = null;
    this.ready = false;
    this.busy = false;
    this.events = new AbortController();

    window.addEventListener('company-settings-changed', event => {
      if (event.detail !== 'shipping') this.ready = false;
    }, { signal: this.events.signal });

    this.view.bind({
      select: id => this.select(id),
      refresh: () => this.load(),
      create: () => {
        if (this.busy || !this.ready || !this.view.allowDiscard()) return;
        this.zone = null;
        this.view.selection(null);
        this.view.render({}, this.zones);
        this.view.message('Заполните параметры новой зоны, выберите страны ЕС и добавьте весовые ступени.');
        this.view.revealEditor();
      },
      save: () => this.save(),
      remove: () => this.remove(),
      savePackaging: raw => this.savePackagingWeight(raw),
      calculate: data => this.calculate(data),
    });
  }

  destroy() {
    this.events.abort();
    this.view.destroy();
  }

  lock(value) {
    this.busy = value;
    this.view.busy(value);
  }

  async load() {
    if (this.busy || !this.view.allowDiscard()) return;
    this.lock(true);
    try {
      const [zones, settings] = await Promise.all([
        adminShippingApi.listZones(),
        settingsApi.get(),
      ]);
      this.zones = Array.isArray(zones) ? zones : [];
      this.view.setPackagingWeight(settings?.packaging_weight_g ?? 300);
      this.view.list(this.zones);
      this.view.clear();
      this.zone = null;
      this.ready = true;
      this.view.message('Выберите зону доставки или добавьте новую.');
    } catch (err) {
      this.view.message(err?.message || 'Не удалось загрузить зоны доставки. Нажмите «Обновить».', 'error');
    } finally {
      this.lock(false);
    }
  }

  async select(id) {
    if (this.busy) return;
    if (!this.view.allowDiscard()) {
      this.view.selection(this.zone?.id);
      return;
    }
    if (!id) {
      this.zone = null;
      this.view.clear();
      return;
    }
    this.lock(true);
    try {
      this.zone = await adminShippingApi.getZone(id);
      this.view.render(this.zone, this.zones);
      this.view.message(`Зона «${this.zone.name}» (${this.zone.code}). Изменения вступают в силу после сохранения.`);
    } catch (err) {
      this.view.selection(this.zone?.id);
      this.view.message(err?.message || 'Не удалось открыть зону доставки. Выберите её ещё раз.', 'error');
    } finally {
      this.lock(false);
    }
  }

  async save() {
    if (this.busy) return;
    const values = this.view.formValues();
    if (!values) return;
    const countries = this.view.selectedCountries();
    const rawRates = this.view.rateRows();
    const creating = !this.zone;

    let createData = null;
    let patchData = null;
    let validatedRates = null;

    try {
      if (creating) {
        createData = zoneCreatePayload(values, countries);
        if (rawRates.length) {
          validatedRates = ratesBulkPayload(rawRates, createData.is_active);
        } else if (!createData.copy_rates_from_zone_id) {
          throw new Error('Добавьте хотя бы одну весовую ступень или выберите зону для копирования ступеней.');
        }
      } else {
        patchData = zoneUpdatePayload(values, this.zone);
        const nextIsActive = patchData.is_active !== undefined ? patchData.is_active : this.zone.is_active;
        validatedRates = ratesBulkPayload(rawRates, Boolean(nextIsActive));
      }
    } catch (err) {
      this.view.message(err.message, 'warning');
      return;
    }

    this.lock(true);
    this.view.message('Сохраняем…');
    try {
      let savedId;
      if (creating) {
        const created = await adminShippingApi.createZone(createData);
        savedId = created.id;
        if (validatedRates) {
          await adminShippingApi.bulkReplaceRates(savedId, validatedRates);
        }
      } else {
        savedId = this.zone.id;
        if (Object.keys(patchData).length) {
          await adminShippingApi.updateZone(savedId, patchData);
        }
        const prevCountries = [...(this.zone.countries || [])].map(c => c.toUpperCase()).sort();
        if (JSON.stringify(countries) !== JSON.stringify(prevCountries)) {
          await adminShippingApi.replaceCountries(savedId, countries);
        }
        const prevRates = normalizeRatesForCompare(this.zone.rates || []);
        const nextRates = normalizeRatesForCompare(validatedRates);
        if (JSON.stringify(nextRates) !== JSON.stringify(prevRates)) {
          await adminShippingApi.bulkReplaceRates(savedId, validatedRates);
        }
      }

      const [zones, saved] = await Promise.all([
        adminShippingApi.listZones(),
        adminShippingApi.getZone(savedId),
      ]);
      this.zones = Array.isArray(zones) ? zones : [];
      this.zone = saved;
      this.view.list(this.zones);
      this.view.selection(saved.id);
      this.view.render(saved, this.zones, { preserveDisclosures: true });
      const text = creating ? 'Зона доставки создана.' : 'Зона доставки сохранена.';
      this.view.message(text, 'success');
      AdminNotificationView.success(text, saved.name);
    } catch (err) {
      this.view.message(err?.message || 'Не удалось сохранить зону доставки.', 'error');
    } finally {
      this.lock(false);
    }
  }

  async remove() {
    if (this.busy || !this.zone || this.zone.is_default) return;
    const confirmed = window.confirm(
      `Удалить зону «${this.zone.name}» вместе со всеми её странами и тарифами? Это действие нельзя отменить.`
    );
    if (!confirmed) return;

    this.lock(true);
    let committed = false;
    try {
      const target = this.zone;
      if (target.is_active) {
        await adminShippingApi.updateZone(target.id, { is_active: false });
      }
      if (target.countries?.length) {
        await adminShippingApi.replaceCountries(target.id, []);
      }
      for (const rate of target.rates || []) {
        await adminShippingApi.deleteRate(rate.id);
      }
      await adminShippingApi.deleteZone(target.id);
      committed = true;

      this.zone = null;
      this.zones = await adminShippingApi.listZones();
      this.view.list(this.zones);
      this.view.clear();
      this.view.message('Зона доставки удалена.', 'success');
      AdminNotificationView.success('Зона доставки удалена');
    } catch (err) {
      this.view.message(
        committed
          ? 'Зона удалена, но список обновить не удалось. Нажмите «Обновить».'
          : (err?.message || 'Не удалось удалить зону доставки.'),
        'error'
      );
    } finally {
      this.lock(false);
    }
  }

  async savePackagingWeight(raw) {
    if (this.busy || !this.ready) return;
    const trimmed = String(raw ?? '').trim();
    if (!trimmed || !/^\d+$/.test(trimmed)) {
      this.view.packagingMessage('Укажите целое число граммов от 0 до 10000.', 'warning');
      return;
    }
    const grams = Number(trimmed);
    if (grams < 0 || grams > 10000) {
      this.view.packagingMessage('Вес упаковки должен быть от 0 до 10000 г.', 'warning');
      return;
    }

    this.lock(true);
    this.view.packagingMessage('Сохраняем…');
    try {
      const updated = await settingsApi.save({ packaging_weight_g: grams });
      this.view.setPackagingWeight(updated?.packaging_weight_g ?? grams);
      window.dispatchEvent(new CustomEvent('company-settings-changed', { detail: 'shipping' }));
      this.view.packagingMessage('Вес упаковки сохранён.', 'success');
      AdminNotificationView.success('Вес упаковки сохранён', `${grams} г`);
    } catch (err) {
      this.view.packagingMessage(err?.message || 'Не удалось сохранить вес упаковки.', 'error');
    } finally {
      this.lock(false);
    }
  }

  async calculate(data) {
    const country = String(data.country_code || '').trim().toUpperCase();
    const weightRaw = String(data.weight_g ?? '').trim();
    const subtotalRaw = String(data.subtotal_eur ?? '').trim().replace(',', '.');
    if (!/^\d+$/.test(weightRaw)) {
      this.view.renderCalcError('Укажите целый неотрицательный вес в граммах.');
      return;
    }
    const subtotal = Number(subtotalRaw);
    if (!subtotalRaw || !Number.isFinite(subtotal) || subtotal < 0) {
      this.view.renderCalcError('Укажите неотрицательную сумму заказа в евро.');
      return;
    }

    try {
      const result = await adminShippingApi.calculate({
        country_code: country,
        weight_g: Number(weightRaw),
        subtotal_eur: subtotal.toFixed(2),
      });
      this.view.renderCalcResult(result);
    } catch (err) {
      this.view.renderCalcError(err?.message || 'Не удалось выполнить расчёт доставки.');
    }
  }
}
