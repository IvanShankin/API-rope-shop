import {contactsApi as api} from '../../api/contactsApi.js';
import {contactLinks,SOCIALS,SOCIAL_LABELS} from '../../models/ContactsModel.js';
import {translate as t} from '../../i18n/translate.js';
import { createLogger } from '../../utils/logger.js';

const log = createLogger('ContactsView');
const CONTACTS_CACHE_KEY = 'rpl_public_contacts_v1';

function readCachedContacts() {
  try {
    const raw = window.localStorage.getItem(CONTACTS_CACHE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

function writeCachedContacts(data) {
  try {
    window.localStorage.setItem(CONTACTS_CACHE_KEY, JSON.stringify(data));
  } catch {
    // Ignore storage errors (private mode / quota).
  }
}

export function renderContacts(data,root=document){
  const links=contactLinks(data);
  for(const kind of ['phone','email'])for(const el of root.querySelectorAll(`[data-site-contact="${kind}"]`)){
    el.textContent=data[kind]||'';el.setAttribute('data-no-translate','');
    el.hidden=!links[kind];
    if(links[kind]){el.setAttribute('href',links[kind]);el.removeAttribute('aria-disabled');el.removeAttribute('title');}
    else el.removeAttribute('href');
  }
  // Соцсети: пустые в настройках — прячем пункт целиком, колонку «Социальные сети» — если пусто всё.
  for(const el of root.querySelectorAll('[data-site-social]')){
    const href=links[el.dataset.siteSocial];const item=el.closest('li')||el;item.hidden=!href;
    if(href){el.setAttribute('href',href);el.target='_blank';el.rel='noopener noreferrer';el.removeAttribute('aria-disabled');el.removeAttribute('title');el.removeAttribute('role');}
    else el.removeAttribute('href');
  }
  for(const list of root.querySelectorAll('.footer__socials')){const column=list.closest('.footer__column')||list;column.hidden=![...list.querySelectorAll('[data-site-social]')].some(el=>el.hasAttribute('href'));}
  for(const el of root.querySelectorAll('[data-site-contact="message"]')){el.textContent=data.message||'';el.hidden=!data.message;el.setAttribute('data-no-translate','');}
  for(const el of root.querySelectorAll('[data-site-contact="name"]')){el.textContent=data.name||'';el.hidden=!data.name;el.setAttribute('data-no-translate','');}
}
export function initContacts(){
  if(document.querySelector('.admin')){
    document.documentElement.classList.remove('rpl-contacts-pending');
    return;
  }
  if(document.querySelector('[data-contacts-status]'))return;
  document.querySelectorAll('a[href^="tel:"],a[href^="mailto:"]').forEach(el=>{
    el.dataset.siteContact=el.getAttribute('href').startsWith('tel:')?'phone':'email';el.hidden=true;el.removeAttribute('href');
  });
  // Ссылки на соцсети в подвале узнаём по подписи (Telegram, WhatsApp) или aria-label иконки.
  const byLabel=Object.fromEntries(SOCIALS.map(kind=>[SOCIAL_LABELS[kind].toLowerCase(),kind]));
  document.querySelectorAll('footer a, .footer a').forEach(el=>{
    const kind=byLabel[(el.getAttribute('aria-label')||el.textContent||'').trim().toLowerCase()];
    if(!kind||el.dataset.siteSocial)return;el.dataset.siteSocial=kind;(el.closest('li')||el).hidden=true;el.removeAttribute('href');
  });
  document.querySelectorAll('.footer__socials').forEach(list=>{(list.closest('.footer__column')||list).hidden=true;});
  const footer=document.querySelector('.footer__title')?.closest('.footer')||document.querySelector('footer');
  const mail=document.querySelector('.footer [data-site-contact="email"]');
  const target=mail?.closest('.footer__col')||mail?.closest('ul')?.parentElement||footer;
  if(target){
    for(const kind of ['name','message']){const p=document.createElement('p');p.className='site-contact-text';p.dataset.siteContact=kind;p.hidden=true;target.append(p);}
  }
  const channels=document.querySelector('.audience-contact__channels');
  if(channels){
    channels.replaceChildren();
    for(const kind of ['phone','email']){const a=document.createElement('a');a.dataset.siteContact=kind;a.hidden=true;channels.append(a);}
    const text=document.createElement('p');text.dataset.siteContact='message';text.className='site-contact-text';text.hidden=true;channels.before(text);
  }
  const status=document.createElement('p');status.dataset.contactsStatus='';status.className='site-contact-status';status.setAttribute('role','status');(target||document.body).append(status);
  const cached=readCachedContacts();
  if(cached){
    renderContacts(cached);
    document.documentElement.classList.remove('rpl-contacts-pending');
  }
  let busy=false;
  const load=async()=>{
    if(busy)return;busy=true;if(!cached)status.textContent=t('Загружаем контакты…');
    try{const contacts=await api.get();if(contacts){writeCachedContacts(contacts);renderContacts(contacts);}status.textContent='';}
    catch (err) {
      log.error('Failed to load public contacts', err);
      status.textContent=t('Не удалось загрузить контакты.');const retry=document.createElement('button');retry.type='button';retry.className='button button--ghost button--small';retry.textContent=t('Повторить');retry.addEventListener('click',load);status.append(' ',retry);}
    finally{busy=false;document.documentElement.classList.remove('rpl-contacts-pending');}
  };
  return load();
}
