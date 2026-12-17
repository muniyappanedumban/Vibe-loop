/** The assistant's name, version and line come from the admin (GET /app-config → "assistant"). The pages are written with
 *  today's words (RAJI, "Your personal agent, 24/7"); when the admin's words differ, every place that prints them is changed
 *  after the page is drawn. The server can't be reached, or says the same: nothing is touched. */
import { useEffect } from 'react';
import { config } from '../config';

export type Assistant = { name: string; version: string; line: string };
export const BUILT: Assistant = { name: 'RAJI', version: '1.0', line: 'Your personal agent, 24/7' };
const plain = (v: unknown, max: number): string => (typeof v === 'string' ? v.replace(/[\u0000-\u001f<>]/g, '').trim().slice(0, max) : '');
/** The server's answer, cleaned; a missing or empty part keeps today's word. Pure. */
export function readAssistant(j: unknown): Assistant {
  const a = (j as { assistant?: Record<string, unknown> } | null)?.assistant ?? {};
  return { name: plain(a.name, 20) || BUILT.name, version: plain(a.version, 12) || BUILT.version, line: plain(a.line, 80) || BUILT.line };
}
export const same = (a: Assistant): boolean => a.name === BUILT.name && a.line === BUILT.line;
const LINE = /your personal agent, 24\/7/gi;
const small = (s: string) => s[0].toLowerCase() + s.slice(1);
/** A text with the admin's name and line in place of today's. Done twice it gives the same text, also when the new words
 *  hold the old ones ("RAJI 2"): first back to today's word, then forward. Else the page would rewrite itself for ever. Pure. */
export function renamed(text: string, a: Assistant): string {
  let t = text;
  if (LINE.test(a.line)) t = t.split(a.line).join(BUILT.line).split(small(a.line)).join(small(BUILT.line));
  LINE.lastIndex = 0;      // a /g pattern remembers where test() stopped
  if (a.name !== BUILT.name && /\bRAJI\b/.test(a.name)) t = t.split(a.name).join(BUILT.name);
  if (a.line !== BUILT.line) t = t.replace(LINE, m => (m[0] === 'y' ? small(a.line) : a.line));
  if (a.name !== BUILT.name) t = t.replace(/\bRAJI\b/g, () => a.name);
  return t;
}

let pending: Promise<Assistant> | null = null;
/** Owner GO 15 Dec (features.notifyLook, OFF): the LoopVib logo on the website's alerts (components/ui Notice). Read from the same /app-config. */
let logoOn = false; let switches: Record<string, unknown> | null = null;
export const alertLogo = (): boolean => logoOn;
const load = (): Promise<Assistant> => (config.apiBaseUrl
  ? pending ??= fetch(`${config.apiBaseUrl}/app-config`, { credentials: 'omit' }).then(r => (r.ok ? r.json() : null)).then(j => { logoOn = j?.features?.notifyLook === true; switches = j?.features && typeof j.features === 'object' ? j.features : null; return readAssistant(j); }).catch(() => BUILT)
  : Promise.resolve(BUILT));

/** The app's switches for a visitor, from the same answer. null: no server or no answer. */
export const appSwitches = async (): Promise<Record<string, unknown> | null> => { await load(); return switches; };

const ATTRS = ['alt', 'aria-label', 'title', 'placeholder'];
function dress(root: ParentNode, a: Assistant) {
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = w.nextNode(); n; n = w.nextNode()) { const p = n.parentElement?.tagName; if (p === 'SCRIPT' || p === 'STYLE' || p === 'TEXTAREA') continue; const v = n.nodeValue ?? '', t = renamed(v, a); if (t !== v) n.nodeValue = t; }
  root.querySelectorAll?.(ATTRS.map(x => `[${x}]`).join(',')).forEach(el => { for (const k of ATTRS) { const v = el.getAttribute(k); if (v) { const t = renamed(v, a); if (t !== v) el.setAttribute(k, t); } } });
}
function dressHead(a: Assistant) {
  const t = renamed(document.title, a); if (t !== document.title) document.title = t;
  document.head.querySelectorAll('meta[name="description"],meta[property="og:title"],meta[property="og:description"],meta[name="twitter:title"],meta[name="twitter:description"]')
    .forEach(m => { const v = m.getAttribute('content') ?? '', n = renamed(v, a); if (n !== v) m.setAttribute('content', n); });
}
/** Call once, in the page frame. Keeps new and changed text dressed too (page changes, opened answers). */
export function useAssistantWords(): void {
  useEffect(() => {
    let live = true, mo: MutationObserver | null = null;
    load().then(a => {
      if (!live || same(a) || typeof document === 'undefined') return;
      const run = () => { dress(document.body, a); dressHead(a); }; run();
      mo = new MutationObserver(run);      // our own writes change nothing the second time, so this settles
      mo.observe(document.body, { childList: true, subtree: true, characterData: true }); mo.observe(document.head, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['content'] });
    });
    return () => { live = false; mo?.disconnect(); };
  }, []);
}
