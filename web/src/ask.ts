import { getToken } from './api';

/** Questions in VibeLoop's own dialog, never the browser's pop-up (owner, 3 Dec). A real <dialog>: it keeps the focus inside and Escape means no. */
function open(text: string, yes: string, field: boolean): Promise<string | null> {
  if (document.querySelector('dialog.ask')) return Promise.resolve(null);   // one question at a time: a second one counts as "no"
  return new Promise(resolve => {
    const d = document.createElement('dialog'), form = document.createElement('form'), row = document.createElement('div');
    d.className = 'ask'; form.method = 'dialog'; row.className = 'ask__row';
    const label = document.createElement(field ? 'label' : 'p'); label.id = 'ask-text'; label.textContent = text; d.setAttribute('aria-labelledby', 'ask-text');
    const button = (name: string, value: string, cls: string) => { const b = document.createElement('button'); b.textContent = name; b.value = value; b.className = cls; return b; };
    const no = button('Cancel', '', 'btn'); no.type = 'button'; no.onclick = () => d.close('');
    form.append(label);
    const input = field ? document.createElement('input') : null;
    if (input) { input.id = 'ask-input'; input.required = true; input.pattern = '\\s*\\S.*\\S\\s*'; input.title = 'At least 2 letters'; (label as HTMLLabelElement).htmlFor = input.id; form.append(input); }
    row.append(no, button(yes, 'yes', 'btn btn--primary')); form.append(row); d.append(form); document.body.append(d);
    const leave = () => d.close(''), out = () => { if (!getToken()) leave(); };
    addEventListener('hashchange', leave); addEventListener('vl-auth', out);   // another page, or signed out (also by the server): the answer is no
    d.onclose = () => { removeEventListener('hashchange', leave); removeEventListener('vl-auth', out); d.remove(); resolve(d.returnValue === 'yes' ? input?.value.trim() ?? '' : null); };
    d.showModal(); (input ?? no).focus();
  });
}
/** True only when the person presses the button named `yes`. */
export const ask = async (text: string, yes: string) => await open(text, yes, false) !== null;
/** The text the person typed, or null. */
export const askText = (text: string, yes: string) => open(text, yes, true);
