// Under a speed answer in the list "Works by itself": the data that is left, how smooth the app runs on this phone, and what the phone learned about pages (to forget it).
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Field } from '../../components/UI';
import { t as $t } from '../../lib/config';
import { flash } from '../../lib/flash';
import { date } from '../../lib/locale';
import { S, T } from '../../theme/tokens';
import { daysLeft, dietFor } from '../lib/core';
import { keepSoon, useHandyStore } from '../store';
import { forgetPages } from './speed';

const K = 'app.handy.live.', fill = (s: string, v: Record<string, string | number>) => s.replace(/\{(\w+)\}/g, (_, k: string) => String(v[k] ?? ''));
export function SpeedOwn({ id }: { id: string }) { return id === 'fast-data-diet' ? <Diet /> : id === 'fast-smoothness-meter' ? <Smooth /> : id === 'fast-page-guesser' ? <Pages /> : null; }

function Diet() {
  const d = useHandyStore(s => s.diet), days = d ? daysLeft(d.until, Date.now()) : 0; const [v, setV] = useState({ mb: d && days ? String(Math.round((d.mb * days) / Math.max(days, d.days ?? days))) : '', days: d && days ? String(days) : '', min: String(d?.min ?? 40) });
  const n = { mb: Number(v.mb), days: Number(v.days), min: Number(v.min) }, ok = n.mb > 0 && n.mb <= 1_000_000 && n.days >= 1 && n.days <= 365 && n.min >= 1 && n.min <= 1440;
  const words: Record<string, string> = { Full: $t(K + 'q_full', 'Full quality fits.'), Good: $t(K + 'q_good', 'Films come in good quality.'), Small: $t(K + 'q_small', 'Films come smaller.'), 'Sound only': $t(K + 'q_least', 'Films come in the smallest size.'), 'No video': $t(K + 'q_least', 'Films come in the smallest size.') };
  const save = (x: typeof d) => { useHandyStore.setState({ diet: x }); keepSoon(); flash($t(K + 'quiet_done', 'Saved')); };
  return <View style={{ gap: S.sm }}><Text style={T.small}>{d && days ? `${fill($t(K + 'diet_now', 'Until {day}, on mobile data:'), { day: date(d.until) })} ${words[dietFor(d.mb, d.days ?? days, d.min)]}` : $t(K + 'diet_ask', 'Say how much data is left, and films fit it on mobile data until the last day.')}</Text>
    <View style={{ flexDirection: 'row', gap: S.sm }}>{([['mb', $t(K + 'diet_mb', 'MB left')], ['days', $t(K + 'diet_days', 'Days left')], ['min', $t(K + 'diet_min', 'Film minutes a day')]] as const).map(([k, l]) => <View key={k} style={{ flex: 1, minWidth: 0 }}><Field label={l} value={v[k]} onChangeText={(x: string) => setV({ ...v, [k]: x.replace(/[^\d]/g, '') })} keyboardType="number-pad" maxLength={7} /></View>)}</View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small title={$t(K + 'diet_save', 'Save')} disabled={!ok} onPress={() => save({ mb: n.mb, days: n.days, min: n.min, until: Date.now() + n.days * 86_400_000 })} />{d ? <Btn small kind="ghost" title={$t(K + 'diet_off', 'No limit')} onPress={() => { save(null); setV({ mb: '', days: '', min: '40' }); }} /> : null}</View></View>;
}
function Smooth() {
  const q = useHandyStore(s => s.smooth); if (q.length < 3) return <Text style={T.small}>{$t(K + 'smooth_wait', 'The phone is still counting. Look again after a few more pages.')}</Text>;
  const all = Math.round(q.reduce((s, x) => s + x.s, 0) / q.length), low = [...q].sort((a, b) => a.s - b.s)[0];
  return <Text style={T.small}>{fill($t(K + 'smooth_now', 'LoopVib ran {n}% smooth on this phone in the last {c} pages it looked at.'), { n: all, c: q.length })}{low.s < 90 ? ` ${fill($t(K + 'smooth_low', 'The least smooth one: {n}%.'), { n: low.s })}` : ''}{all < 80 ? ` ${$t(K + 'smooth_help', '“Kind to old phones” takes away what costs most.')}` : ''}</Text>;
}
function Pages() {
  const n = useHandyStore(s => s.trail.length); if (!n) return null;
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: S.sm }}><Text style={[T.small, { flexShrink: 1 }]}>{$t(K + 'pages_known', 'It learns from the order in which you open pages. This stays on your phone.')}</Text><Btn small kind="ghost" title={$t(K + 'pages_forget', 'Forget it')} onPress={() => { forgetPages(); flash($t(K + 'pages_gone', 'Forgotten')); }} /></View>;
}
