// Rows that run sideways, with a mouse (26 Dec 2026). A finger pushes them; a mouse could not: the second photo of a post, the rest of the stories and of a row of choices were out of reach.
// While the mouse rests on such a row, a round arrow stands on each side that has more. Drawn once over the whole web app, so every row has it; a row that shows a scroll bar
// (the timeline of the Studio) has its way already. The keyboard has its own (Tab, arrow keys).
import { Platform } from 'react-native';
import { t as $t } from './config';
import { more } from './webInput';

export function startWebRows(): (() => void) | undefined {
  const w: any = globalThis, d = w.document; if (Platform.OS !== 'web' || !d || !w.matchMedia?.('(hover: hover) and (pointer: fine)').matches) return;
  let row: any = null; const calm = w.matchMedia('(prefers-reduced-motion: reduce)');
  const make = (side: 1 | -1) => { const b = d.createElement('button'); b.type = 'button'; b.tabIndex = -1; b.setAttribute('data-row-arrow', side > 0 ? 'right' : 'left');
    b.style.cssText = 'position:fixed;display:none;align-items:center;justify-content:center;z-index:10000;border:0;padding:0;border-radius:999px;background:rgba(17,24,39,.72);color:#fff;cursor:pointer;box-shadow:0 1px 6px rgba(0,0,0,.35)';
    b.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${side > 0 ? 'M9 5l7 7-7 7' : 'M15 5l-7 7 7 7'}"/></svg>`;
    b.onclick = (e: any) => { e.preventDefault(); e.stopPropagation(); if (!row) return; const paged = /mandatory/.test(w.getComputedStyle(row).scrollSnapType); row.scrollBy({ left: side * Math.round(row.clientWidth * (paged ? 1 : 0.8)), behavior: calm.matches ? 'auto' : 'smooth' }); };
    d.body.appendChild(b); return b; };
  const back = make(-1), on = make(1);
  const hide = () => { row = null; back.style.display = on.style.display = 'none'; };
  const place = () => {
    if (!row?.isConnected) return hide(); const r = row.getBoundingClientRect(), [l, m] = more(row.scrollLeft + (w.getComputedStyle(row).direction === 'rtl' ? row.scrollWidth - row.clientWidth : 0), row.clientWidth, row.scrollWidth); const from = Math.max(0, r.left), to = Math.min(w.innerWidth, r.right);
    if (!r.width || r.bottom < 0 || r.top > w.innerHeight) return hide(); const size = Math.round(Math.min(40, Math.max(28, r.height * 0.8))), top = Math.round(r.top + r.height / 2 - size / 2);
    for (const [b, show, left] of [[back, l, from + 6], [on, m, to - size - 6]] as const) { b.setAttribute('aria-label', b === on ? $t('app.web.row_more', 'Show more') : $t('app.web.row_back', 'Go back')); b.style.display = show ? 'flex' : 'none'; b.style.top = `${top}px`; b.style.left = `${Math.round(left)}px`; b.style.width = b.style.height = `${size}px`; }
  };
  const rowOf = (el: any) => { for (let e = el; e && e !== d.body; e = e.parentElement) if (e.scrollWidth > e.clientWidth + 8 && e.clientWidth > 80 && e.clientHeight >= 24) { const c = w.getComputedStyle(e); if (/auto|scroll/.test(c.overflowX) && c.scrollbarWidth === 'none' && !(e.scrollHeight > e.clientHeight + 8 && /auto|scroll/.test(c.overflowY))) return e; } return null; };
  const over = (e: any) => { if (back.contains(e.target) || on.contains(e.target)) return; const r = rowOf(e.target); if (!r) return hide(); row = r; place(); };
  const moved = () => { if (row) place(); };
  d.addEventListener('mouseover', over); d.addEventListener('scroll', moved, true); w.addEventListener('resize', hide); d.documentElement.addEventListener('mouseleave', hide);
  return () => { d.removeEventListener('mouseover', over); d.removeEventListener('scroll', moved, true); w.removeEventListener('resize', hide); d.documentElement.removeEventListener('mouseleave', hide); back.remove(); on.remove(); };
}
