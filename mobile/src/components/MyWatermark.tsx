// A creator's own watermark, in the post's "others may save this" part: on or off, its parts and its design, only what the admin opened
// (backend/app/watermark.py; Admin > Studio tools > Watermark). Nothing shows while the admin gives no choice.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { call, online, useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { C, S, T } from '../theme/tokens';
import { Chip, ToggleRow } from './UI';

type Part = 'person' | 'date' | 'place';
type Mine = { open: boolean; choice: boolean; parts: Part[]; designs: string[]; on: boolean; person: boolean; date: boolean; place: boolean; design: string; text: string | null };
const PART = (): Record<Part, string> => ({ person: $t('app.components.MyWatermark.person', 'My @ID'), date: $t('app.components.MyWatermark.date', 'The posting date'), place: $t('app.components.MyWatermark.place', 'The place I put on the post') });
const DESIGN = (): Record<string, string> => ({ pill: $t('app.components.MyWatermark.pill', 'Dark'), light: $t('app.components.MyWatermark.light', 'White'), brand: $t('app.components.MyWatermark.brand', 'Blue and violet'),
  outline: $t('app.components.MyWatermark.outline', 'Outlined'), plain: $t('app.components.MyWatermark.plain', 'Words only'), stamp: $t('app.components.MyWatermark.stamp', 'Stamp') });
export function MyWatermark() {
  const me = useSession(s => s.activeId); const [m, setM] = useState<Mine | null>(null); const [err, setErr] = useState('');
  useEffect(() => { setM(null); if (!online()) return; let live = true; const who = scope(); call<Mine>('GET', '/me/watermark/choices').then(r => { if (live && same(who)) setM(r); }).catch(() => {}); return () => { live = false; }; }, [me]);
  if (!m?.open) return null;
  const set = (c: Partial<Mine>) => { const before = m, who = scope(); setErr(''); setM({ ...m, ...c }); call<Mine>('PUT', '/me/watermark/choices', c).then(r => { if (same(who)) setM(r); }).catch(e => { if (same(who)) { setM(before); setErr(e?.message ?? $t('app.components.MyWatermark.failed', "That didn't work. Try again.")); } }); };
  const names = PART(), looks = DESIGN();
  return <View style={{ paddingHorizontal: S.md, paddingVertical: S.sm, gap: S.sm }}>
    <Text style={{ fontWeight: '700', color: C.ink }}>{$t('app.components.MyWatermark.title', 'Watermark when others save my posts')}</Text>
    {m.choice ? <ToggleRow label={$t('app.components.MyWatermark.on', 'Show a watermark')} value={m.on} onChange={on => set({ on })} /> : null}
    {m.on ? m.parts.map(p => <ToggleRow key={p} label={names[p]} value={m[p]} onChange={v => set({ [p]: v })} />) : null}
    {m.on && m.designs.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{m.designs.map(d => <Chip key={d} label={looks[d] ?? d} active={m.design === d} onPress={() => set({ design: d })} />)}</View> : null}
    {m.on && m.text ? <Text style={T.small}>{$t('app.components.MyWatermark.says', 'It says:')} {m.text}</Text> : null}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text> : null}
  </View>;
}
