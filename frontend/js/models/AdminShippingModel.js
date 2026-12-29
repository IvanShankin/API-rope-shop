export const EU_COUNTRIES = [
  { code: 'DE', name: 'Германия' },
  { code: 'CZ', name: 'Чехия' },
  { code: 'AT', name: 'Австрия' },
  { code: 'BE', name: 'Бельгия' },
  { code: 'BG', name: 'Болгария' },
  { code: 'HR', name: 'Хорватия' },
  { code: 'CY', name: 'Кипр' },
  { code: 'DK', name: 'Дания' },
  { code: 'EE', name: 'Эстония' },
  { code: 'FI', name: 'Финляндия' },
  { code: 'FR', name: 'Франция' },
  { code: 'GR', name: 'Греция' },
  { code: 'HU', name: 'Венгрия' },
  { code: 'IE', name: 'Ирландия' },
  { code: 'IT', name: 'Италия' },
  { code: 'LV', name: 'Латвия' },
  { code: 'LT', name: 'Литва' },
  { code: 'LU', name: 'Люксембург' },
  { code: 'MT', name: 'Мальта' },
  { code: 'NL', name: 'Нидерланды' },
  { code: 'PL', name: 'Польша' },
  { code: 'PT', name: 'Португалия' },
  { code: 'RO', name: 'Румыния' },
  { code: 'SK', name: 'Словакия' },
  { code: 'SI', name: 'Словения' },
  { code: 'ES', name: 'Испания' },
  { code: 'SE', name: 'Швеция' },
];

const EU_CODE_SET = new Set(EU_COUNTRIES.map(c => c.code));
const ZONE_CODE_RE = /^[A-Z0-9][A-Z0-9_-]{1,49}$/;

export function countryNameByCode(code) {
  const normalized = String(code || '').trim().toUpperCase();
  return EU_COUNTRIES.find(c => c.code === normalized)?.name || normalized;
}

export function formatWeight(grams) {
  const value = Number(grams);
  if (!Number.isFinite(value) || value < 0) return '';
  if (value === 0) return '0 г';
  if (value >= 1000) {
    const kg = value / 1000;
    const formatted = Number.isInteger(kg)
      ? String(kg)
      : kg.toLocaleString('ru-RU', { maximumFractionDigits: 3 });
    return `${formatted} кг`;
  }
  return `${Math.round(value)} г`;
}

export function formatEur(value) {
  if (value === null || value === undefined || value === '') return '—';
  const num = Number(String(value).replace(',', '.'));
  if (!Number.isFinite(num)) return String(value);
  const formatted = Number.isInteger(num)
    ? num.toLocaleString('ru-RU')
    : num.toLocaleString('ru-RU', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return `${formatted} €`;
}

function parseMoneyNullable(raw, fieldLabel) {
  const trimmed = String(raw ?? '').trim().replace(',', '.');
  if (!trimmed) return null;
  const num = Number(trimmed);
  if (!Number.isFinite(num) || num < 0) {
    throw new Error(`${fieldLabel}: укажите неотрицательное число.`);
  }
  return num.toFixed(2);
}

function parseNonNegativeInt(raw, fieldLabel) {
  const trimmed = String(raw ?? '').trim();
  if (!trimmed || !/^\d+$/.test(trimmed)) {
    throw new Error(`${fieldLabel}: укажите целое неотрицательное число.`);
  }
  return Number(trimmed);
}

function normalizeCountries(countries) {
  const unique = [...new Set((countries || []).map(c => String(c || '').trim().toUpperCase()).filter(Boolean))];
  const invalid = unique.filter(c => !EU_CODE_SET.has(c));
  if (invalid.length) {
    throw new Error(`Неподдерживаемые коды стран ЕС: ${invalid.join(', ')}.`);
  }
  return unique.sort();
}

function normalizeThresholdForCompare(value) {
  if (value === null || value === undefined || value === '') return null;
  const num = Number(String(value).replace(',', '.'));
  return Number.isFinite(num) ? num.toFixed(2) : null;
}

export function normalizeRatesForCompare(rates) {
  return (rates || [])
    .map(r => ({
      max_weight_g: Number(r.max_weight_g),
      price_eur: Number(String(r.price_eur).replace(',', '.')).toFixed(2),
      is_active: r.is_active !== false,
    }))
    .sort((a, b) => a.max_weight_g - b.max_weight_g);
}

export function zoneCreatePayload(values, countries) {
  const code = String(values.code || '').trim().toUpperCase();
  if (!ZONE_CODE_RE.test(code)) {
    throw new Error('Код зоны: 2–50 символов (латинские буквы, цифры, _ или -).');
  }
  const name = String(values.name || '').trim();
  if (!name) {
    throw new Error('Укажите название зоны доставки.');
  }
  const isDefault = Boolean(values.is_default);
  const isActive = isDefault ? true : Boolean(values.is_active);
  if (isDefault && !Boolean(values.is_active) && values.is_active !== undefined) {
    throw new Error('Зона по умолчанию должна оставаться активной.');
  }
  const threshold = parseMoneyNullable(values.free_shipping_threshold_eur, 'Порог бесплатной доставки');
  const index = values.index === '' || values.index === undefined
    ? 0
    : parseNonNegativeInt(values.index, 'Порядок в списке');
  const copyRaw = String(values.copy_rates_from_zone_id || '').trim();
  const copyFrom = copyRaw && /^\d+$/.test(copyRaw) && Number(copyRaw) > 0 ? Number(copyRaw) : null;

  return {
    code,
    name,
    free_shipping_threshold_eur: threshold,
    is_default: isDefault,
    is_active: isActive,
    index,
    countries: normalizeCountries(countries),
    copy_rates_from_zone_id: copyFrom,
  };
}

export function zoneUpdatePayload(values, existingZone) {
  const code = String(values.code || '').trim().toUpperCase();
  if (!ZONE_CODE_RE.test(code)) {
    throw new Error('Код зоны: 2–50 символов (латинские буквы, цифры, _ или -).');
  }
  const name = String(values.name || '').trim();
  if (!name) {
    throw new Error('Укажите название зоны доставки.');
  }
  const nextIsDefault = existingZone.is_default ? true : Boolean(values.is_default);
  const nextIsActive = nextIsDefault ? true : Boolean(values.is_active);
  if (Boolean(values.is_default) && !Boolean(values.is_active) && !existingZone.is_default) {
    throw new Error('Зона по умолчанию должна быть активной.');
  }
  const threshold = parseMoneyNullable(values.free_shipping_threshold_eur, 'Порог бесплатной доставки');
  const index = parseNonNegativeInt(values.index, 'Порядок в списке');

  const patch = {};
  if (code !== String(existingZone.code || '').toUpperCase()) patch.code = code;
  if (name !== String(existingZone.name || '').trim()) patch.name = name;
  if (threshold !== normalizeThresholdForCompare(existingZone.free_shipping_threshold_eur)) {
    patch.free_shipping_threshold_eur = threshold;
  }
  if (!existingZone.is_default && nextIsDefault === true) patch.is_default = true;
  if (nextIsActive !== Boolean(existingZone.is_active)) patch.is_active = nextIsActive;
  if (index !== Number(existingZone.index ?? 0)) patch.index = index;
  return patch;
}

export function ratesBulkPayload(rows, isZoneActive) {
  if (!Array.isArray(rows) || !rows.length) {
    throw new Error('Добавьте хотя бы одну весовую ступень.');
  }
  const seen = new Set();
  const result = [];
  for (let i = 0; i < rows.length; i += 1) {
    const row = rows[i];
    const rowNum = i + 1;
    const weightRaw = String(row.max_weight_g ?? '').trim();
    if (!weightRaw || !/^\d+$/.test(weightRaw) || Number(weightRaw) <= 0) {
      throw new Error(`Ступень #${rowNum}: укажите положительный макс. вес в граммах.`);
    }
    const maxWeight = Number(weightRaw);
    if (seen.has(maxWeight)) {
      throw new Error(`Дублируется макс. вес ${maxWeight} г (${formatWeight(maxWeight)}).`);
    }
    seen.add(maxWeight);

    const priceRaw = String(row.price_eur ?? '').trim().replace(',', '.');
    const priceNum = Number(priceRaw);
    if (!priceRaw || !Number.isFinite(priceNum) || priceNum < 0) {
      throw new Error(`Ступень #${rowNum}: укажите неотрицательную цену в евро.`);
    }

    result.push({
      max_weight_g: maxWeight,
      price_eur: priceNum.toFixed(2),
      is_active: row.is_active !== false,
    });
  }

  if (isZoneActive && !result.some(r => r.is_active)) {
    throw new Error('У активной зоны доставки должна быть хотя бы одна активная весовая ступень.');
  }

  return result.sort((a, b) => a.max_weight_g - b.max_weight_g);
}
