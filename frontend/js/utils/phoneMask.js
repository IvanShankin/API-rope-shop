/**
 * Универсальная международная маска телефона (E.164, до 15 цифр) для всех стран.
 * DOM-free функция formatInternationalPhone пригодна для тестирования в Node.
 */

const THREE_DIGIT_CODES = new Set([
  '351', '352', '353', '354', '355', '356', '357', '358', '359',
  '370', '371', '372', '373', '374', '375', '376', '377', '378',
  '380', '381', '382', '385', '386', '387', '389',
  '420', '421', '423',
]);

function groupRest(rest, sizes) {
  const parts = [];
  let idx = 0;
  for (const size of sizes) {
    if (idx >= rest.length) break;
    parts.push(rest.slice(idx, idx + size));
    idx += size;
  }
  while (idx < rest.length) {
    parts.push(rest.slice(idx, idx + 3));
    idx += 3;
  }
  return parts;
}

export function formatInternationalPhone(raw) {
  const input = String(raw || '');
  let digits = input.replace(/\D/g, '');
  if (!digits) return '';

  // Международный префикс 00 → +
  if (!input.trim().startsWith('+') && digits.startsWith('00')) {
    digits = digits.slice(2);
  }
  digits = digits.slice(0, 15);
  if (!digits) return '';

  // +1 (US/CA)
  if (digits.startsWith('1')) {
    const rest = digits.slice(1);
    if (!rest) return '+1';
    const [a, b, c] = groupRest(rest, [3, 3, 4]);
    let out = `+1 (${a}`;
    if (a.length === 3 && b) out += `) ${b}`;
    if (c) out += `-${c}`;
    const tail = rest.slice(10);
    if (tail) out += `-${tail}`;
    return out;
  }

  // +7 (RU/KZ)
  if (digits.startsWith('7')) {
    const rest = digits.slice(1);
    if (!rest) return '+7';
    const [a, b, c, d] = groupRest(rest, [3, 3, 2, 2]);
    let out = `+7 (${a}`;
    if (a.length === 3 && b) out += `) ${b}`;
    if (c) out += `-${c}`;
    if (d) out += `-${d}`;
    const tail = rest.slice(10);
    if (tail) out += `-${tail}`;
    return out;
  }

  // 3-значные коды стран (CZ +420, SK +421, UA +380, PT +351, FI +358 и др.)
  const prefix3 = digits.slice(0, 3);
  if (THREE_DIGIT_CODES.has(prefix3)) {
    const rest = digits.slice(3);
    if (!rest) return `+${prefix3}`;
    return `+${prefix3} ${groupRest(rest, [3, 3, 3]).join(' ')}`;
  }

  // 2-значные коды стран (DE +49, AT +43, CH +41, FR +33, PL +48, UK +44 и др.) и fallback
  if (digits.length <= 2) return `+${digits}`;
  const code = digits.slice(0, 2);
  const rest = digits.slice(2);
  return `+${code} ${groupRest(rest, [3, 3, 4]).join(' ')}`;
}

function caretAfterDigits(formatted, digitCount) {
  if (digitCount <= 0) return formatted.startsWith('+') ? 1 : 0;
  let seen = 0;
  for (let i = 0; i < formatted.length; i += 1) {
    if (/\d/.test(formatted[i])) {
      seen += 1;
      if (seen === digitCount) return i + 1;
    }
  }
  return formatted.length;
}

export function phoneValue(input) {
  const raw = typeof input === 'string' ? input : input?.value;
  const formatted = formatInternationalPhone(raw);
  return formatted || '';
}

export function attachPhoneMask(input) {
  if (!input || !input.dataset) return;
  if (input.dataset.phoneMaskBound === 'true') return;
  input.dataset.phoneMaskBound = 'true';
  input.setAttribute('inputmode', 'tel');
  input.setAttribute('maxlength', '24');

  if (input.value) {
    input.value = formatInternationalPhone(input.value);
  }

  input.addEventListener('input', () => {
    const prev = input.value;
    const caret = input.selectionStart ?? prev.length;
    const digitsBeforeCaret = prev.slice(0, caret).replace(/\D/g, '').length;
    const formatted = formatInternationalPhone(prev);
    if (formatted === prev) return;
    input.value = formatted;
    const nextCaret = caretAfterDigits(formatted, digitsBeforeCaret);
    if (typeof input.setSelectionRange === 'function') {
      input.setSelectionRange(nextCaret, nextCaret);
    }
  });
}

export function bindPhoneMasks(root = document) {
  if (!root?.querySelectorAll) return;
  root.querySelectorAll('input[type="tel"]').forEach((input) => attachPhoneMask(input));
}
