const byId = id => document.getElementById(id);
const enable = (element, on) => {
  if (!element) return;
  element.hidden = !on;
  element.disabled = !on;
};
function clearPasswords(form) {
  form.querySelectorAll('input[type=password]').forEach(input => input.value = '');
}
document.querySelectorAll('[data-close]').forEach(button => {
  button.onclick = () => button.closest('dialog').close();
});
window.addEventListener('pageshow', event => {
  if (event.persisted) location.reload();
});
const creator = byId('create');
if (creator) {
  const dialog = creator.querySelector('dialog');
  function configure() {
    const mode = creator.elements.mode.value;
    enable(byId('enroll'), mode !== 'Open');
    enable(byId('categories'), mode === 'Category');
    byId('standard').hidden = creator.elements.fee.disabled = mode !== 'Standard';
    const paid = mode === 'Standard' ? Number(creator.elements.fee.value)>0 :
      [...creator.querySelectorAll('[name=price]')].some(input => Number(input.value)>0);
    byId('transfer').hidden = creator.elements.transfer.disabled = !paid;
  }
  byId('add').onclick = () => {
    const row = byId('cat').content.firstElementChild.cloneNode(true);
    row.querySelector('button').onclick = () => {
      row.remove();
      configure();
    };
    byId('add').before(row);
    configure();
  };
  byId('add').click();
  creator.oninput = configure;
  byId('preview').onclick = () => {
    configure();
    if (!creator.reportValidity()) return;
    const labels = {capacity:'Overall capacity',limit:'Category places',price:'Category fee (PKR)',
      transfer:'Transfer instructions',starts:'Starts (PKT)',multi:'Multiple categories',fee:'Fee (PKR)'};
    dialog.querySelector('p').textContent = [...new FormData(creator)].map(([key,value]) =>
      (labels[key] || key[0].toUpperCase()+key.slice(1))+' · '+(value || (key==='link'?'None':'Unlimited'))).join('\n');
    dialog.showModal();
  };
  configure();
}
const reg = byId('register');
if (reg) {
  const dialog = reg.querySelector('dialog');
  const total = byId('total');
  function estimate() {
    const cents = [...reg.querySelectorAll('[name=choice]:checked')].reduce((sum,c) =>
      sum+Number(c.dataset.price), Number(total.dataset.base));
    total.textContent = 'Selected total · PKR '+(cents/100).toFixed(2);
  }
  reg.onchange = estimate;
  estimate();
  const toggleCash = on => {
    if (!dialog) return;
    dialog.querySelectorAll('input,select,button').forEach(input => input.disabled = !on);
    if (!on) {
      clearPasswords(reg);
      reg.elements.received.checked = false;
    }
  };
  if (dialog) {
    toggleCash(false);
    byId('authorize').onclick = () => {
      toggleCash(true);
      dialog.showModal();
    };
    dialog.onclose = () => toggleCash(false);
  }
  byId('back').onclick = () => {
    enable(byId('checkout'),false);
    byId('options').hidden = false;
    if (reg.elements.proof) reg.elements.proof.value = '';
  };
  reg.showQuote = data => {
    byId('options').hidden = true;
    enable(byId('checkout'),true);
    reg.elements.amount.value = data.total;
    byId('quote').textContent = [data.person,data.selection,data.amount].join(' · ');
    enable(byId('free'),!data.total);
    enable(byId('digital'),data.total>0);
    byId('cash').hidden = !data.total;
    if (dialog) {
      byId('receipt').textContent = byId('quote').textContent;
      reg.elements.received.value = data.total;
    }
  };
}
document.querySelectorAll('form[method=post]').forEach(form => {
  form.onsubmit = async event => {
    event.preventDefault();
    if (form.hasAttribute('aria-busy')) return;
    if (form.dataset.confirm && !confirm(form.dataset.confirm)) return;
    form.querySelectorAll('.problem').forEach(el => el.remove());
    const submitter = event.submitter;
    const dialog = form.querySelector('dialog[open]');
    const data = new FormData(form,submitter || undefined);
    if (form===reg) {
      if (dialog && data.get('method')!=='Cash') return;
      if (data.get('method')!=='Digital') data.delete('proof');
    }
    clearPasswords(form);
    form.setAttribute('aria-busy','true');
    const previous = submitter?.textContent;
    if (submitter) submitter.textContent = 'Please wait…';
    try {
      const response = await fetch(form.getAttribute('action') || location.pathname,{method:'POST',body:data,
        headers:{'X-CSRF':document.querySelector('meta[name=csrf]').content}});
      if (response.status===401) return location.replace('/login');
      const result = await response.json();
      if (!response.ok) throw new Error(result.error);
      if (result.candidate) {
        if (confirm('Grant organizer access to '+result.candidate+' for '+result.society+'?')) {
          const grant = await fetch(form.getAttribute('action'),{method:'POST',body:new URLSearchParams({
            action:'Grant',identity:data.get('identity'),confirm:String(result.uid)
          }),headers:{'X-CSRF':document.querySelector('meta[name=csrf]').content}});
          const saved = await grant.json();
          if (!grant.ok) throw new Error(saved.error);
          location.assign(saved.next);
        }
        return;
      }
      if (result.next) return location.assign(result.next);
      form.showQuote(result);
    } catch (error) {
      const alert = document.createElement('div');
      alert.className = 'problem';
      alert.setAttribute('role','alert');
      alert.textContent = error.constructor===Error ? error.message :
        'Could not confirm the result. Check your records before retrying.';
      (dialog || form).prepend(alert);
      alert.scrollIntoView({block:'nearest'});
    } finally {
      form.removeAttribute('aria-busy');
      if (submitter) submitter.textContent = previous;
    }
  };
});
