/**
 * Лёгкий DOM-free логгер с префиксом модуля и автоматической маскировкой чувствительных полей.
 * Безопасно работает и в браузере, и в Node CI-скриптах.
 */

const SENSITIVE_KEY_RE = /pass|token|secret|auth|card|cvv|iban/i;

export function sanitizeLogMeta(value, seen = new WeakSet()) {
  if (value === null || value === undefined) return value;
  if (typeof value !== 'object') return value;

  if (value instanceof Error) {
    const out = {
      name: value.name,
      message: value.message,
    };
    if (value.status !== undefined) out.status = value.status;
    if (value.network !== undefined) out.network = value.network;
    return out;
  }

  if (seen.has(value)) return '[Circular]';
  seen.add(value);

  if (Array.isArray(value)) {
    return value.map((item) => sanitizeLogMeta(item, seen));
  }

  const out = {};
  for (const [key, val] of Object.entries(value)) {
    out[key] = SENSITIVE_KEY_RE.test(key) ? '[REDACTED]' : sanitizeLogMeta(val, seen);
  }
  return out;
}

function writeLog(level, scope, message, meta) {
  const fn = typeof console[level] === 'function' ? console[level].bind(console) : console.log.bind(console);
  const prefix = `[${scope}] ${message}`;
  if (meta === undefined) {
    fn(prefix);
  } else {
    fn(prefix, sanitizeLogMeta(meta));
  }
}

export function createLogger(scope) {
  const name = String(scope || 'App');
  return {
    info: (message, meta) => writeLog('info', name, message, meta),
    warn: (message, meta) => writeLog('warn', name, message, meta),
    error: (message, meta) => writeLog('error', name, message, meta),
  };
}
