/** UX 43: watches the fields of every card and window of the admin and says what is changed and not saved yet. It only reads: it never changes a field and never stops a save.
 *  Left alone: a card with its own review (ReviewSave), a card without a button that saves, search and filter fields, a form for something new. */
import { cut, goesBack, hidden, isNew, look, memory, notASetting, rows, saves, type Cause, type Memory, type Row } from './formMemory';

const ROOT = 'section.card, [role=dialog]', FIELD = 'input, select, textarea, [role=switch]', OWN = '.savebar, .reviewbox, details.changes:not(.live), [data-changes=own]';
const NO_TYPE = /^(search|file|password|hidden|submit|button|reset|image)$/;
type F = HTMLElement;
const rootOf = (e: EventTarget | null): F | null => (e instanceof Element ? e.closest<F>(ROOT) : null);
const isField = (e: F): boolean => e.matches('[role=switch]') || (e.matches(FIELD) && !NO_TYPE.test((e as HTMLInputElement).type));
/** Radio buttons of one question are one field: its first button. */
const keyOf = (e: F, root: F): F => (e as HTMLInputElement).type === 'radio' ? [...root.querySelectorAll<HTMLInputElement>('input[type=radio]')].find(x => x.name === (e as HTMLInputElement).name) ?? e : e;
const own = (l: Element | null | undefined): string => { if (!l) return ''; const c = l.cloneNode(true) as Element; c.querySelectorAll('select, input, textarea, button, details').forEach(x => x.remove()); return c.textContent ?? ''; };

function valueOf(e: F, root: F): string {
  if (e.matches('[role=switch]')) return e.getAttribute('aria-checked') === 'true' ? 'ON' : 'OFF';
  if (e instanceof HTMLSelectElement) return [...e.selectedOptions].map(o => o.text.trim()).join(', ');
  const i = e as HTMLInputElement;
  if (i.type === 'checkbox') return i.checked ? 'ON' : 'OFF';
  if (i.type === 'radio') { const on = [...root.querySelectorAll<HTMLInputElement>('input[type=radio]')].find(x => x.name === i.name && x.checked); return on ? own(on.labels?.[0]).trim() || on.getAttribute('aria-label') || on.value : ''; }
  return i.value;
}
export function labelOf(e: F): string {
  const by = e.getAttribute('aria-labelledby'); const i = e as HTMLInputElement;
  let t = i.type === 'radio' ? own(e.closest('fieldset')?.querySelector('legend')) || e.closest('[role=radiogroup]')?.getAttribute('aria-label') || '' : e.getAttribute('aria-label') ?? '';
  if (!t && by) t = by.split(/\s+/).map(id => document.getElementById(id)?.textContent ?? '').join(' ');
  if (!t) t = own(i.labels?.[0]);
  const cell = e.closest('td'), line = cell?.parentElement as HTMLTableRowElement | null;
  if (!t && cell && line) t = [line.cells[0] === cell ? '' : own(line.cells[0]), cell.closest('table')?.tHead?.rows[0]?.cells[cell.cellIndex]?.textContent].filter(Boolean).join(', ');
  t = (t || e.getAttribute('placeholder') || e.title || '').replace(/\s+/g, ' ').trim().replace(/[:.]$/, '');
  return (t.charAt(0).toUpperCase() + t.slice(1)).slice(0, 90);
}
const fieldsOf = (root: F): Map<F, string> => new Map([...root.querySelectorAll<F>(FIELD)].filter(e => isField(e) && rootOf(e) === root && keyOf(e, root) === e).map(e => [e, valueOf(e, root)]));
const words = (b: Element): string => (b.getAttribute('aria-label') ?? b.textContent ?? '').trim();
const shows = (root: F): boolean => !root.querySelector(OWN) && [...root.querySelectorAll('button')].some(b => rootOf(b) === root && saves((b.textContent ?? '').trim()));

/** Starts watching. `say` gets the open changes of a card each time they change; an empty list takes them away. Returns the way to stop. */
export function watchForms(say: (root: F, rows: Row[]) => void): () => void {
  const open = new Map<F, Memory<F>>(), fresh = new Set<F>(), told = new Map<F, string>(), did = new Map<F, Cause<F>>();      // did: what a person just did there, until it was looked at
  let press: { root: F; at: F | null; saves: boolean } | null = null, writing = 0, chosen: { root: F; at: F; t: number } | null = null;
  const tell = (root: F, r: Row[]) => { const k = JSON.stringify(r); if ((told.get(root) ?? '[]') === k) return; told.set(root, k); say(root, r); if (!r.length) told.delete(root); };
  const drop = (root: F) => { open.delete(root); fresh.delete(root); did.delete(root); tell(root, []); };
  const begin = (root: F) => { if (open.has(root)) return; const now = fieldsOf(root); open.set(root, memory(now)); const texts = [...now].filter(([e]) => !e.matches('select, [role=switch], [type=checkbox], [type=radio], [type=color], [type=range]')).map(([, v]) => v); if (isNew(texts)) fresh.add(root); };
  const see = (root: F) => {
    const m = open.get(root); if (!m) return; if (!root.isConnected) return drop(root);
    const now = fieldsOf(root), next = look(m, now, did.get(root) ?? { kind: 'none' }); did.delete(root); open.set(root, next); if (writing) return;      // a switch that saves by itself is no open change
    tell(root, fresh.has(root) || !shows(root) ? [] : rows(next, now, labelOf).filter(r => !notASetting(r.label)).map(r => hidden(r.label) ? { label: r.label, was: 'Not shown', now: 'A new value' } : { label: r.label, was: cut(r.was), now: cut(r.now) }));
  };
  const forget = (m: Memory<F>, k: F) => { m.mine.delete(k); m.was.delete(k); m.last.delete(k); };
  const timers = new Set<ReturnType<typeof setTimeout>>(); const later = (f: () => void, ms: number) => { const t = setTimeout(() => { timers.delete(t); f(); }, ms); timers.add(t); };
  const soon = (root: F, c?: Cause<F>) => { if (c) did.set(root, c); later(() => see(root), 60); later(() => see(root), 500); };      // once after the page drew itself, once more after what follows from it
  const focus = (e: Event) => { const r = rootOf(e.target); if (r && isField(e.target as F)) begin(r); };
  const down = (e: Event) => { const r = rootOf(e.target); if (!r) return; begin(r); const b = (e.target as Element).closest<F>('button, [role=switch], input'); press = { root: r, at: b, saves: !!b && saves(words(b)) }; };
  const change = (e: Event) => { const el = e.target as F, r = rootOf(el); if (!r || !isField(el)) return; begin(r); const k = keyOf(el, r), choice = el.matches('select, [type=radio]'); if (choice) chosen = { root: r, at: k, t: Date.now() }; soon(r, choice ? { kind: 'choice', by: k } : { kind: 'typed' }); };
  const leave = (e: Event) => { const r = rootOf(e.target); if (r && open.has(r) && !did.has(r) && isField(e.target as F)) soon(r, { kind: 'typed' }); };      // a page that tidies a number when the field is left
  const click = (e: Event) => { const r = rootOf(e.target), b = (e.target as Element).closest<F>('button, a, summary'); if (!r || !b || !open.has(r)) return; soon(r, b.matches('[role=switch]') ? { kind: 'typed' } : { kind: goesBack(words(b)) || b.matches('[role=tab], a') ? 'back' : 'press' }); };
  const submit = (e: Event) => { const r = rootOf(e.target); if (r) press = { root: r, at: null, saves: true }; };
  const net = (e: Event) => { const d = (e as CustomEvent<{ write: boolean; state: 'start' | 'done' | 'failed' }>).detail;
    if (!d.write) { if (d.state === 'start') { if (chosen && Date.now() - chosen.t < 500) { const m = open.get(chosen.root); if (m) forget(m, chosen.at); chosen = null; } } else for (const r of [...open.keys()]) later(() => see(r), 80); return; }      // a choice that loads something was no setting
    if (d.state === 'start') { writing++; return; } writing = Math.max(0, writing - 1);
    if (d.state === 'done' && press) { if (press.saves) for (const r of press.root.matches('section.card') ? [press.root] : [...open.keys()]) drop(r); else if (press.at) { const m = open.get(press.root); if (m) forget(m, press.at); } }
    for (const r of [...open.keys()]) later(() => see(r), 80); };
  const away = () => { for (const r of [...open.keys()]) drop(r); press = null; };
  const on: [EventTarget, string, (e: Event) => void][] = [[document, 'focusin', focus], [document, 'pointerdown', down], [document, 'input', change], [document, 'change', change], [document, 'focusout', leave], [document, 'click', click], [document, 'submit', submit], [window, 'vl-net', net], [window, 'hashchange', away]];
  for (const [t, n, f] of on) t.addEventListener(n, f, true);
  return () => { for (const [t, n, f] of on) t.removeEventListener(n, f, true); for (const t of timers) clearTimeout(t); away(); };
}
