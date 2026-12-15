/** What a button press answered, always in sight. Many pages print their answer ("Saved", "Not changed: …") at the top of a long page, so a press
 *  further down looked dead (owner, 16 Dec 2026). When such a line appears outside the screen soon after a press, a copy is shown at the bottom.
 *  A greyed-out button says why it waits. Nothing is sent or changed here; the copy is hidden from screen readers, which read the original. */
const NOTE = '[role=status],[role=alert],.errbox';
const AFTER_MS = 20_000, SHOW_MS = 6_000;

/** Is this line an answer worth repeating? Loading lines and empty ones are not. */
export const worthShowing = (text: string): boolean => { const t = text.trim(); return t.length > 1 && !/^(loading|saving|working|searching|checking)\b.*(…|\.\.\.)?$/i.test(t); };
export const outOfSight = (r: { top: number; bottom: number }, height: number, header = 0): boolean => r.bottom <= header + 4 || r.top >= height - 4;
/** Why a greyed-out button does nothing. Its own words come first. */
export function whyWaiting(label: string, title: string): string {
  if (title.trim()) return title.trim();
  if (/^(save|review and save|save changes|discard|undo)/i.test(label.trim())) return 'Nothing to save yet, or something is still missing. Make a change or fill in the fields first.';
  return 'This button is waiting. Fill in the fields beside it first, or it can’t be used right now.';
}

let wired = false;
export function wirePressFeedback(): void {
  if (wired || typeof document === 'undefined') return; wired = true;
  let pressed = 0, timer = 0, box: HTMLElement | null = null, queued = false; let seen = new WeakMap<Element, string>();
  const say = (text: string, bad: boolean) => {
    const t = text.charAt(0).toUpperCase() + text.slice(1);
    box?.remove(); box = document.createElement('div'); box.className = 'toast press' + (bad ? ' bad' : ''); box.setAttribute('aria-hidden', 'true');
    box.textContent = t.length > 260 ? t.slice(0, 257) + '…' : t; document.body.appendChild(box);
    clearTimeout(timer); timer = window.setTimeout(() => { box?.remove(); box = null; }, SHOW_MS); };
  const look = () => { queued = false; const fresh = Date.now() - pressed < AFTER_MS; const head = document.querySelector('header.top')?.getBoundingClientRect().bottom ?? 0;
    for (const e of document.querySelectorAll<HTMLElement>('.content :is(' + NOTE + ')')) {
      const text = (e.innerText ?? '').trim(); if (seen.get(e) === text) continue; seen.set(e, text);
      if (fresh && worthShowing(text) && e.getClientRects().length && outOfSight(e.getBoundingClientRect(), innerHeight, Math.max(0, head))) say(text, e.matches('[role=alert],.errbox'));
    } };
  new MutationObserver(() => { if (!queued) { queued = true; requestAnimationFrame(look); } }).observe(document.body, { childList: true, subtree: true, characterData: true });
  document.addEventListener('pointerdown', ev => { pressed = Date.now(); seen = new WeakMap(); look0();
    const b = document.elementsFromPoint(ev.clientX, ev.clientY).find(x => x.matches('button')) as HTMLButtonElement | undefined;
    if (b?.disabled && b.closest('.content') && !b.textContent?.trim().endsWith('…')) say(whyWaiting(b.textContent ?? '', b.title), false); }, true);
  addEventListener('hashchange', () => { box?.remove(); box = null; pressed = 0; });
  document.addEventListener('keydown', ev => { if (ev.key === 'Enter' || ev.key === ' ') { pressed = Date.now(); seen = new WeakMap(); look0(); } }, true);
  /** What already stands on the page when the button is pressed is not an answer to it. */
  function look0() { document.querySelectorAll<HTMLElement>('.content :is(' + NOTE + ')').forEach(e => seen.set(e, (e.innerText ?? '').trim())); }
}
