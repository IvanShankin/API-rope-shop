import {apiClient as client} from './apiClient.js';
import {API_CONFIG} from './config.js';
import {SOCIALS} from '../models/ContactsModel.js';
// Соцсети приходят из настроек как contact_telegram … contact_youtube; на сайте и в админке — telegram … youtube.
const socials = data => Object.fromEntries(SOCIALS.map(kind => [kind, data[`contact_${kind}`] || '']));
const company = data => ({name:data.company_name,email:data.contact_email,phone:data.contact_phone,...socials(data)});
export const contactsApi={
  submit:data=>client.post('/contact_requests',data),
  listRequests:(offset=0,limit=25)=>client.get('/contact_requests',{requiresAuth:true,params:{offset,limit}}),
  async get(){
    if (!API_CONFIG.PUBLIC_CONTACTS_URL) return null;
    const data=await client.get(API_CONFIG.PUBLIC_CONTACTS_URL);
    if (!data || Array.isArray(data) || typeof data!=='object') throw new Error('Некорректные публичные реквизиты.');
    // /settings/public uses settings field names; the site shows phone, email and social links (the brand is already in the logo).
    return {email:data.contact_email||data.email||'',phone:data.contact_phone||data.phone||'',...socials(data)};
  },
  getAdmin:async()=>company(await client.get('/settings',{requiresAuth:true})),
  save:async data=>company(await client.patch('/settings',{
    company_name:data.name,contact_email:data.email,contact_phone:data.phone,
    ...Object.fromEntries(SOCIALS.map(kind=>[`contact_${kind}`,data[kind]||null])),
  },{requiresAuth:true})),
};
