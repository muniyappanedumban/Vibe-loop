// Live hearts (liveHearts, OFF; owner 26 Dec 2026): tap the picture of a live show and hearts fly from the finger, fast taps count up, and other people's hearts
// rise at the side. Taps are sent together every two seconds, so a fast finger is one small request.
import React, { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { call } from '../../lib/api';
import { t as $t } from '../../lib/config';
import { useEngineValues } from '../../lib/socialEngines';
import { Mo } from '../../lib/motionKit';
import { vfs } from '../../theme/tokens';
import { Floaters, type FloatRef } from './Floaters';
export type HeartsRef = { /** all hearts of the show so far, from the server */ total: (n: number) => void };
export const LiveHearts = forwardRef<HeartsRef, { id: string; onTotals: (t: Record<string, number>) => void; show: (m: string, k?: any) => void }>(function LiveHearts({ id, onTotals, show }, ref) {
  const { heartsMost, heartsCombo } = useEngineValues('liveHearts'); const fly = useRef<FloatRef>(null); const [box, setBox] = useState({ w: 0, h: 0 }); const [combo, setCombo] = useState(0);
  const st = useRef({ wait: 0, sent: 0, last: -1, timers: new Set<ReturnType<typeof setTimeout>>(), send: null as any, calm: null as any, gone: false, by: false }).current;
  useEffect(() => { st.gone = false; return () => { st.gone = true; st.timers.forEach(clearTimeout); clearTimeout(st.send); clearTimeout(st.calm); }; }, [st]);
  const later = (ms: number, f: () => void) => { const h = setTimeout(() => { st.timers.delete(h); f(); }, ms); st.timers.add(h); };
  const total = (n: number) => { const others = st.last < 0 ? 0 : Math.max(0, n - st.last - st.sent); st.last = n; st.sent = 0; const many = Math.min(others, Math.ceil(heartsMost / 3));
    for (let i = 0; i < many; i++) later(Math.random() * 4200, () => fly.current?.add(box.w - 34, box.h - 58, { size: 20, up: box.h * 0.75, side: 26 })); };
  useImperativeHandle(ref, () => ({ total }));
  const send = () => { st.send = null; const n = Math.min(20, st.wait); st.wait = 0; if (!n) return; st.sent += n;
    call<any>('POST', `/live/${id}/reactions`, { key: 'heart', n }).then(r => { if (!st.gone) onTotals(r?.totals ?? r); }).catch(e => { st.sent = Math.max(0, st.sent - n); if (!st.gone && e?.status === 429) show($t('app.components.engines.LiveHearts.slow', 'Slow down a little'), 'err'); }); };
  const tap = (x: number, y: number) => { fly.current?.add(x, y, { size: 30, up: Math.max(110, y * 0.8), side: 40 }); st.wait++; if (!st.send) st.send = setTimeout(send, 2000); setCombo(c => c + 1); clearTimeout(st.calm); st.calm = setTimeout(() => setCombo(0), 1200); };
  return <Pressable onLayout={e => setBox({ w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height })} onPressIn={e => { st.by = true; tap(e.nativeEvent.locationX || box.w / 2, e.nativeEvent.locationY || box.h * 0.7); }} accessibilityRole="button" accessibilityLabel={$t('app.components.engines.LiveHearts.send', 'Send a heart')}
    onPress={() => { if (!st.by) tap(box.w / 2, box.h * 0.7); st.by = false; }} style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0 }}>
    <Floaters ref={fly} engine="liveHearts" most={heartsMost} />
    {heartsCombo && combo > 2 ? <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, top: box.h * 0.22, alignItems: 'center' }}><Mo motionKey="glow.r72_glow_live_hearts_stream_right" trigger={combo}><Text style={{ color: '#ffe04a', fontWeight: '900', fontSize: vfs(30 + Math.min(24, combo)), textShadowColor: 'rgba(0,0,0,.6)', textShadowRadius: 6 }}>×{combo}</Text></Mo></View> : null}
  </Pressable>;
});
