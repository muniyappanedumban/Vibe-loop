// Videos on a computer: one turn of the wheel or one key is one video, Space pauses, M is the sound (rules in webInput.ts). On a phone this does nothing.
import { useEffect, useRef } from 'react';
import { Platform } from 'react-native';
import { setFlickMuted, startsMuted } from './sound';
import { push, REST, typing, videoKey } from './webInput';

/** something inside the page that can itself be moved that way (a long text): the wheel is for that */
function inner(el: any, box: any, dy: number): boolean {
  for (let e = el; e && e !== box; e = e.parentElement) if (e.scrollHeight > e.clientHeight + 1 && /auto|scroll/.test((globalThis as any).getComputedStyle(e).overflowY) && (dy > 0 ? e.scrollTop + e.clientHeight < e.scrollHeight - 1 : e.scrollTop > 0)) return true;
  return false;
}
/** `at`: the page in view, kept by the list. `flip` pauses or plays it. */
export function useVideoKeys(o: { on: boolean; list: { current: any }; n: number; at: { current: number }; still: boolean; flip: () => void }) {
  const now = useRef(o); now.current = o; const want = useRef({ i: 0, t: 0 });
  useEffect(() => {
    if (Platform.OS !== 'web' || !o.on) return; const w: any = globalThis; let s = REST;
    const step = (d: 1 | -1) => { const x = now.current, t = Date.now(); if (!x.n) return; const from = t - want.current.t < 600 ? want.current.i : x.at.current;      // two quick keys are two videos, also while the page still moves
      const i = Math.max(0, Math.min(x.n - 1, from + d)); want.current = { i, t }; x.list.current?.scrollToIndex({ index: i, animated: !x.still }); };
    const wheel = (e: any) => { const box = now.current.list.current?.getScrollableNode?.(); if (!box?.contains?.(e.target) || e.ctrlKey || Math.abs(e.deltaX) > Math.abs(e.deltaY) || inner(e.target, box, e.deltaY)) return;
      e.preventDefault(); const [next, d] = push(s, e.deltaY * (e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 400 : 1), e.timeStamp || Date.now()); s = next; if (d) step(d); };
    const key = (e: any) => { const act = videoKey(e.key); if (!act || e.ctrlKey || e.metaKey || e.altKey || typing(e.target) || w.document.querySelector('[aria-modal="true"]')) return;      // a sheet over the video has its own keys
      const btn = act === 'flip' ? e.target?.closest?.('button,a,[role="button"],[role="link"],[role="tab"],[role="switch"],[role="slider"]') : null; if (btn && !btn.querySelector('video')) return;      // Space on a button presses that button
      e.preventDefault(); if (act === 'flip') { e.stopPropagation(); now.current.flip(); } else if (act === 'sound') setFlickMuted(!startsMuted()); else step(act === 'next' ? 1 : -1); };
    w.addEventListener('wheel', wheel, { passive: false }); w.addEventListener('keydown', key, true);
    return () => { w.removeEventListener('wheel', wheel); w.removeEventListener('keydown', key, true); };
  }, [o.on]);
}
