import { getLanguage } from '../i18n/locale.js';
import { translate } from '../i18n/translate.js';
import { EU_COUNTRIES } from '../api/customerAuthApi.js';

const LOCALE_MAP = {
  de: 'de-DE',
  en: 'en-GB',
  ru: 'ru-RU',
  cs: 'cs-CZ',
  fr: 'fr-FR',
};

export const t = (text) => translate(text, getLanguage());

export const withLang = (path) => {
  const lang = getLanguage();
  if (!lang || lang === 'de') return path;
  const sep = path.includes('?') ? '&' : '?';
  return `${path}${sep}lang=${encodeURIComponent(lang)}`;
};

export const escapeHtml = (value) =>
  String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');

export const formatEur = (value) => {
  const lang = getLanguage();
  return new Intl.NumberFormat(LOCALE_MAP[lang] || 'de-DE', {
    style: 'currency',
    currency: 'EUR',
  }).format(Number(value || 0));
};

export const formatWeight = (grams) => {
  const g = Number(grams || 0);
  if (g >= 1000) return `${(g / 1000).toFixed(2).replace('.', ',')} kg`;
  return `${g} g`;
};

export const formatDate = (iso) => {
  if (!iso) return '—';
  const lang = getLanguage();
  return new Intl.DateTimeFormat(LOCALE_MAP[lang] || 'de-DE', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  }).format(new Date(iso));
};

export const formatDateTime = (iso) => {
  if (!iso) return '—';
  const lang = getLanguage();
  return new Intl.DateTimeFormat(LOCALE_MAP[lang] || 'de-DE', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(iso));
};

export const getCountryLabel = (code) => {
  const match = EU_COUNTRIES.find((c) => c.code === code);
  return match ? t(match.label) : code;
};
