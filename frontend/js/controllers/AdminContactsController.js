import {contactsApi as api} from '../api/contactsApi.js';
import {contactPayload,SOCIALS,SOCIAL_LABELS} from '../models/ContactsModel.js';
const SOCIAL_HINTS={telegram:'@имя или https://t.me/имя',whatsapp:'Номер с кодом страны, например +49 171 1234567, или ссылка wa.me',instagram:'@имя или ссылка на профиль',facebook:'Имя страницы или ссылка на неё',youtube:'@канал или ссылка на канал',tik_tok:'@имя или ссылка на профиль TikTok'};
import {AdminContentView} from '../views/admin/AdminContentView.js';
import {escapeHtml as esc} from '../utils/text.js';
class ContactsView extends AdminContentView {
  constructor(root){
    super(root,{all:'Контакты'},false);
    root.querySelector('h1').textContent='Контакты';
    root.querySelector('header + p').textContent='Данные компании для писем и для сайта: телефон, почта и соцсети в подвале. Пустая соцсеть на сайте не показывается. Входящие обращения — отдельно.';
    root.querySelectorAll('.config-admin-toolbar label').forEach(el=>el.hidden=true);
    this.recordList.root.hidden=true;
  }
  render(item){
    this.root.querySelector('[data-content-editor]').innerHTML=`<form class="contacts-card" data-contacts-form>
      <div class="contacts-card__grid">
        <label class="field">
          <span class="field__label">Название / контактное лицо</span>
          <input class="field__input" name="name" maxlength="255" required value="${esc(item.name||'')}">
        </label>
        <label class="field">
          <span class="field__label">Телефон</span>
          <input class="field__input" name="phone" type="tel" maxlength="100" value="${esc(item.phone||'')}">
          <span class="field__hint">Например, +49 30 123456. Оставьте пустым, чтобы скрыть.</span>
        </label>
        <label class="field">
          <span class="field__label">Почта</span>
          <input class="field__input" name="email" type="email" maxlength="255" required value="${esc(item.email||'')}">
        </label>
      </div>
      <h3 class="contacts-card__subtitle">Соцсети и мессенджеры</h3>
      <div class="contacts-card__grid">
        ${SOCIALS.map(kind=>`<label class="field">
          <span class="field__label">${SOCIAL_LABELS[kind]}</span>
          <input class="field__input" name="${kind}" maxlength="100" autocomplete="off" value="${esc(item[kind]||'')}">
          <span class="field__hint">${SOCIAL_HINTS[kind]}</span>
        </label>`).join('')}
      </div>
      <div class="contacts-card__actions">
        <button class="btn btn--primary" type="submit">Сохранить</button>
      </div></form>`;this.remember();
  }
}
const INQUIRY_PAGE=10;
const inquiryDate=value=>{const d=new Date(value);return Number.isNaN(d.getTime())?'':d.toLocaleString('ru-RU',{day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit'});};
// Сайт пишет в начало сообщения «B2B» или «B2C» (и компанию) — выносим это в метку.
function inquiryRow(item){
  const lines=String(item.message||'').split(/\n\s*\n/);
  const kind=/^B2[BC]$/.test(lines[0]?.trim())?lines.shift().trim():'';
  const text=lines.join('\n\n').trim();
  const preview=text.replace(/\s+/g,' ').slice(0,140);
  return `<article class="inquiry">
    <div class="inquiry__head">
      ${kind?`<span class="inquiry__tag inquiry__tag--${kind.toLowerCase()}">${kind}</span>`:''}
      <strong class="inquiry__name">${esc(item.name||'—')}</strong>
      <time class="inquiry__date" datetime="${esc(item.created_at||'')}">${esc(inquiryDate(item.created_at))}</time>
    </div>
    <p class="inquiry__contacts"><a href="mailto:${esc(item.email||'')}">${esc(item.email||'')}</a>${item.phone?` · <a href="tel:${esc(String(item.phone).replace(/[^\d+]/g,''))}">${esc(item.phone)}</a>`:''}</p>
    ${text?(text.length>140?`<details class="inquiry__message"><summary>${esc(preview)}…</summary><p>${esc(text)}</p></details>`:`<p class="inquiry__message">${esc(text)}</p>`):''}
  </article>`;
}
// 1 … 4 5 [6] 7 8 … 20 — номера вокруг текущей, первая и последняя всегда видны.
function pagerMarkup(current,pages){
  const nums=[...new Set([1,pages,current-2,current-1,current,current+1,current+2])].filter(n=>n>=1&&n<=pages).sort((a,b)=>a-b);
  const parts=[];nums.forEach((n,i)=>{if(i&&n-nums[i-1]>1)parts.push('<span class="admin-pager__gap" aria-hidden="true">…</span>');
    parts.push(`<button type="button" class="admin-pager__page" data-inquiries-page="${n}"${n===current?' aria-current="page"':''} aria-label="Страница ${n}">${n}</button>`);});
  return `<button type="button" class="admin-pager__step" data-inquiries-page="${current-1}"${current===1?' disabled':''} aria-label="Предыдущая страница">←</button>${parts.join('')}<button type="button" class="admin-pager__step" data-inquiries-page="${current+1}"${current===pages?' disabled':''} aria-label="Следующая страница">→</button>`;
}
export class AdminContactsController {
  constructor(root){
    this.view=new ContactsView(root);this.ready=false;this.busy=false;this.section='all';this.view.bind({load:()=>this.load(),select:()=>{},save:()=>this.save()});
    window.addEventListener('company-settings-changed',event=>{if(event.detail!=='contacts')this.ready=false;},{signal:this.view.events.signal});
    // Входящие обращения: компактный список по INQUIRY_PAGE штук и постраничная навигация с номерами.
    // Бэкенд отдаёт только массив без общего числа, поэтому забираем все обращения пачками по 100
    // и делим на страницы уже здесь (обращений немного, это один-два запроса).
    this.inquiries=[];this.inquiryPage=1;
    root.insertAdjacentHTML('beforeend','<details class="admin-disclosure" data-inquiries><summary>Входящие обращения B2B / B2C</summary><div class="inquiries__toolbar"><p class="inquiries__count" data-inquiries-count></p><button type="button" class="btn btn--small" data-inquiries-refresh>Обновить</button></div><div class="inquiries" data-inquiries-list></div><nav class="admin-pager" aria-label="Страницы обращений" data-inquiries-pager hidden></nav><p role="status" data-inquiries-status></p></details>');
    const inbox=root.querySelector('[data-inquiries]');
    inbox.addEventListener('toggle',()=>{if(inbox.open&&!this.inquiriesLoaded)this.loadInquiries();},{signal:this.view.events.signal});
    inbox.addEventListener('click',event=>{
      if(event.target.closest('[data-inquiries-refresh]'))this.loadInquiries();
      const page=event.target.closest('[data-inquiries-page]');
      if(page&&!page.disabled)this.showInquiryPage(Number(page.dataset.inquiriesPage),true);
    },{signal:this.view.events.signal});
  }
  async loadInquiries(){
    if(this.inquiriesBusy)return;
    this.inquiriesBusy=true;
    const root=this.view.root.querySelector('[data-inquiries]'),status=root.querySelector('[data-inquiries-status]');
    root.querySelectorAll('button').forEach(button=>button.disabled=true);status.textContent='Загружаем обращения…';
    try{
      const all=[];
      for(let offset=0;offset<5000;offset+=100){
        const chunk=await api.listRequests(offset,100);
        if(!Array.isArray(chunk))throw Error('Некорректный список обращений');
        all.push(...chunk);if(chunk.length<100)break;
      }
      this.inquiries=all;this.inquiriesLoaded=true;status.textContent='';
      this.showInquiryPage(Math.min(this.inquiryPage,this.inquiryPages()));
    }catch {status.textContent='Не удалось загрузить обращения. Нажмите «Обновить».';}
    finally{this.inquiriesBusy=false;root.querySelectorAll('[data-inquiries-refresh]').forEach(button=>button.disabled=false);}
  }
  inquiryPages(){return Math.max(1,Math.ceil(this.inquiries.length/INQUIRY_PAGE));}
  showInquiryPage(page,focus=false){
    const root=this.view.root.querySelector('[data-inquiries]');const pages=this.inquiryPages();
    this.inquiryPage=Math.min(Math.max(1,page),pages);
    const start=(this.inquiryPage-1)*INQUIRY_PAGE,items=this.inquiries.slice(start,start+INQUIRY_PAGE);
    const total=this.inquiries.length;
    root.querySelector('[data-inquiries-count]').textContent=total?`Всего обращений: ${total} · показаны ${start+1}–${start+items.length}`:'';
    root.querySelector('[data-inquiries-list]').innerHTML=items.length?items.map(inquiryRow).join(''):'<p>Обращений пока нет.</p>';
    const pager=root.querySelector('[data-inquiries-pager]');pager.hidden=pages<2;
    pager.innerHTML=pages<2?'':pagerMarkup(this.inquiryPage,pages);
    if(focus)pager.querySelector('[aria-current="page"]')?.focus();
  }
  lock(value){this.busy=value;this.view.busy(value);}
  async load(){
    if(this.busy||!this.view.allowDiscard())return;this.lock(true);this.view.message('Загружаем…');
    try{this.contact=await api.getAdmin();this.view.render(this.contact);this.ready=true;this.view.message('Измените данные и сохраните.');}
    catch {this.view.message('Не удалось загрузить контакты. Нажмите «Обновить».', 'error');}finally{this.lock(false);}
  }
  async save(){
    if(this.busy||!this.ready)return;let data;
    try{data=contactPayload(this.view.values());}catch(e){this.view.message(e.message, 'error');return;}
    this.lock(true);this.view.message('Сохраняем…');
    try{this.contact=await api.save(data);window.dispatchEvent(new CustomEvent('company-settings-changed',{detail:'contacts'}));this.view.render(this.contact);this.view.message('Данные компании сохранены. На сайте они обновятся при следующей загрузке страницы.', 'success');}
    catch {this.view.message('Не сохранилось. Проверьте поля и нажмите «Сохранить» ещё раз.', 'error');}finally{this.lock(false);}
  }
  async select(){} // Singleton: no record selector or deletion.
  async remove(){}
  destroy(){this.view.destroy();}
}
