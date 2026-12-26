// Tips and answers of buttons (features.buttonTips, OFF; point U12 of the owner's list of 26 Dec 2026). A button that shows only a picture says its name: on the web when the mouse rests on it or the keyboard comes to it, on a phone when
// it is held. On the web a button also answers the mouse. One listener for the whole app, so every page has it.
import React, { useEffect, useState } from 'react';
import { Platform, Text, useWindowDimensions, View, type GestureResponderEvent } from 'react-native';
import { useSwitch } from '../lib/config';
import { needsTip, tipSpot } from '../lib/tipRules';
import { vfs } from '../theme/tokens';

type Tip = { words: string; x: number; y: number }; let tell: ((t: Tip) => void) | null = null;
/** For `onLongPress` of a button with a picture only; nothing while it is off, so holding does what it did. */
export function useHeldTip(label: string): ((e: GestureResponderEvent) => void) | undefined { const on = useSwitch('buttonTips'); return on && Platform.OS !== 'web' ? e => tell?.({ words: label, x: e.nativeEvent.pageX, y: e.nativeEvent.pageY }) : undefined; }
export function ButtonTipHost() { const on = useSwitch('buttonTips'); return !on ? null : Platform.OS === 'web' ? <Web /> : <Held />; }

const LOOK = { bg: '#111827', ink: '#ffffff' };
function Held() {
  const [tip, setTip] = useState<Tip | null>(null), [size, setSize] = useState({ w: 0, h: 0 }), { width, height } = useWindowDimensions();
  useEffect(() => { tell = t => { setSize({ w: 0, h: 0 }); setTip(t); }; return () => { tell = null; }; }, []); useEffect(() => { if (!tip) return; const t = setTimeout(() => setTip(null), 1800); return () => clearTimeout(t); }, [tip]); if (!tip) return null;
  const at = tipSpot({ left: tip.x - 22, top: tip.y - 30, width: 44, height: 52 }, size, { w: width, h: height });
  return <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" onLayout={e => setSize({ w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height })} style={{ position: 'absolute', ...at, opacity: size.w ? 1 : 0, maxWidth: Math.min(260, width - 16), zIndex: 9999, elevation: 12, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 8, backgroundColor: LOOK.bg }}>
    <Text style={{ color: LOOK.ink, fontSize: vfs(14), fontWeight: '600' }}>{tip.words}</Text></View>;
}
function Web() { useEffect(() => startWebTips(), []); return null; }
export function startWebTips(): (() => void) | undefined {
  const w: any = globalThis, d = w.document; if (!d) return; const fine = w.matchMedia?.('(hover: hover) and (pointer: fine)').matches, css = d.createElement('style'), box = d.createElement('div'); let wait: any = null, from: any = null;
  css.textContent = '@media (hover:hover) and (pointer:fine){[role="button"]:not([aria-disabled="true"]):hover,[role="tab"]:hover{filter:brightness(.94)}}@media (prefers-reduced-motion:no-preference){[role="button"],[role="tab"]{transition:filter .14s ease-out}}';
  box.setAttribute('aria-hidden', 'true'); box.setAttribute('data-button-tip', ''); box.style.cssText = `position:fixed;left:0;top:0;visibility:hidden;pointer-events:none;z-index:10001;max-width:260px;padding:6px 10px;border-radius:8px;background:${LOOK.bg};color:${LOOK.ink};font:600 13px/1.35 system-ui,sans-serif`; d.head.appendChild(css); d.body.appendChild(box);
  const hide = () => { clearTimeout(wait); from = null; box.style.visibility = 'hidden'; };
  const show = (el: any, ms: number) => { if (el === from) return; hide(); if (!el) return; const name = needsTip(el.getAttribute('aria-label'), el.innerText); if (!name || el.hasAttribute('title')) return; from = el;
    wait = setTimeout(() => { if (!el.isConnected) return hide(); box.textContent = name; const r = el.getBoundingClientRect(), at = tipSpot(r, { w: box.offsetWidth, h: box.offsetHeight }, { w: w.innerWidth, h: w.innerHeight }); box.style.left = `${at.left}px`; box.style.top = `${at.top}px`; box.style.visibility = 'visible'; }, ms); };
  const btn = (e: any) => e.target?.closest?.('[role="button"],[role="tab"],[role="switch"],button') ?? null, over = (e: any) => { if (fine) show(btn(e), 450); }, focus = (e: any) => { const b = btn(e); if (b?.matches?.(':focus-visible')) show(b, 0); }, key = (e: any) => { if (e.key === 'Escape') hide(); };
  const all: [string, any][] = [['mouseover', over], ['focusin', focus], ['focusout', hide], ['mousedown', hide], ['scroll', hide], ['keydown', key]]; all.forEach(([k, f]) => d.addEventListener(k, f, true)); return () => { hide(); all.forEach(([k, f]) => d.removeEventListener(k, f, true)); css.remove(); box.remove(); };
}
