// Соцсети из настроек сайта (/settings, /settings/public: contact_telegram … contact_tik_tok).
export const SOCIALS = ['telegram', 'whatsapp', 'instagram', 'facebook', 'youtube', 'tik_tok'];
export const SOCIAL_LABELS = { telegram: 'Telegram', whatsapp: 'WhatsApp', instagram: 'Instagram', facebook: 'Facebook', youtube: 'YouTube', tik_tok: 'TikTok' };
const SOCIAL_HOSTS = {
  telegram: ['t.me', 'telegram.me'],
  whatsapp: ['wa.me', 'whatsapp.com', 'api.whatsapp.com', 'chat.whatsapp.com'],
  instagram: ['instagram.com'],
  facebook: ['facebook.com', 'fb.com', 'm.facebook.com'],
  tik_tok: ['tiktok.com', 'vm.tiktok.com', 'vt.tiktok.com'],
  youtube: ['youtube.com', 'youtu.be', 'm.youtube.com'],
};

// В админке можно ввести полную ссылку, @имя или (для WhatsApp) номер телефона.
// Возвращает безопасную https-ссылку на нужный сервис или '' если значение не подходит.
export function socialLink(kind, value) {
  const raw = String(value || '').trim();
  if (!raw || raw.length > 100 || !SOCIAL_HOSTS[kind]) return '';
  const asUrl = /^https?:\/\//i.test(raw) ? raw : /^(www\.)?[a-z0-9.-]+\.[a-z]{2,}\//i.test(raw) ? `https://${raw}` : '';
  if (asUrl) {
    try {
      const url = new URL(asUrl);
      const host = url.hostname.replace(/^www\./, '').toLowerCase();
      if (!SOCIAL_HOSTS[kind].includes(host) || url.username || url.password) return '';
      url.protocol = 'https:';
      return url.href;
    } catch { return ''; }
  }
  if (kind === 'whatsapp') {
    const digits = raw.replace(/[\s()\-.+]/g, '');
    return /^\d{7,15}$/.test(digits) ? `https://wa.me/${digits}` : '';
  }
  const name = raw.replace(/^@/, '');
  if (!/^[A-Za-z0-9._-]{2,64}$/.test(name)) return '';
  if (kind === 'telegram') return `https://t.me/${name}`;
  if (kind === 'instagram') return `https://www.instagram.com/${name}/`;
  if (kind === 'facebook') return `https://www.facebook.com/${name}`;
  if (kind === 'tik_tok') return `https://www.tiktok.com/@${name}`;
  return `https://www.youtube.com/@${name}`;
}

export function contactLinks(data){
  const phone=String(data.phone||'').trim();const email=String(data.email||'').trim();
  const digits=phone.replace(/[ ()\-.]/g,'');
  const links={phone:/^\+?\d{5,20}$/.test(digits)?`tel:${digits}`:'',email:/^[^\s@?&#%]+@[^\s@?&#%]+\.[^\s@?&#%]+$/.test(email)?`mailto:${email}`:''};
  for(const kind of SOCIALS)links[kind]=socialLink(kind,data[kind]);
  return links;
}
export function contactPayload(v){
  const data={name:String(v.name||'').trim(),phone:String(v.phone||'').trim()||null,email:String(v.email||'').trim(),message:String(v.message||'').trim()||null};
  for(const kind of SOCIALS)data[kind]=String(v[kind]||'').trim()||null;
  const links=contactLinks(data);
  if(!data.name||data.name.length>255)throw new Error('Укажите название (до 255 символов).');
  if(!links.email||data.email.length>255)throw new Error('Укажите корректный email.');
  if(data.phone&&!links.phone)throw new Error('Укажите телефон цифрами; допустимы +, пробелы, скобки и дефисы.');
  for(const kind of SOCIALS)if(data[kind]&&!links[kind])throw new Error(`${SOCIAL_LABELS[kind]}: укажите ссылку на ${SOCIAL_HOSTS[kind][0]}, имя (@name)${kind==='whatsapp'?' или номер телефона':''}. До 100 символов.`);
  return data;
}
