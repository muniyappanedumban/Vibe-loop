/** A Story that can be opened 1, 3 or 5 times (features.blinkLimits, OFF): closed until you open it, then shown for its seconds. Nothing here promises that a screenshot can't be taken. */
import { vfs } from '../theme/tokens';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { Icon } from './Icon';
import { Btn, Chip } from './UI';
import { call } from '../lib/api';
import { LOOKS, SECONDS, type Lim } from '../lib/blinkLimit';
import { t as $t } from '../lib/config';
import { C, S, T } from '../theme/tokens';

/** While making a Story. */
export function LimitPick({ value, onChange }: { value: Lim | null; onChange: (v: Lim | null) => void }) {
  return <View style={{ marginTop: S.md, gap: S.xs }}>
    <Text style={[T.body, { fontWeight: '600', color: C.ink }]}>{$t('app.components.LimitedBlink.how_often', 'How often each person can open it')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>
      <Chip label={$t('app.components.LimitedBlink.no_limit', 'No limit')} active={!value} onPress={() => onChange(null)} />
      {LOOKS.map(n => <Chip key={n} icon="eye" label={n === 1 ? $t('app.components.LimitedBlink.once', 'Once') : $t('app.components.LimitedBlink.times', '{n} times').replace('{n}', String(n))} active={value?.views === n} onPress={() => onChange({ views: n, showSec: value?.showSec ?? 5 })} />)}
    </View>
    {value ? <>
      <Text style={[T.body, { fontWeight: '600', color: C.ink, marginTop: S.xs }]}>{$t('app.components.LimitedBlink.how_long', 'How long it stays open')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{SECONDS.map(n => <Chip key={n} icon="clock" label={$t('app.components.LimitedBlink.secs', '{n} seconds').replace('{n}', String(n))} active={value.showSec === n} onPress={() => onChange({ ...value, showSec: n })} />)}</View>
      <Text style={T.small}>{$t('app.components.LimitedBlink.honest', 'People can still take a screenshot.')}</Text>
    </> : null}
  </View>;
}

/** Over a closed Story: how many looks are left, and Open. */
export function ClosedBlink({ id, left, sec, onOpen }: { id: string; left: number; sec: number; onOpen: (r: { mediaUrl: string; sec: number; left: number }) => void }) {
  const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const open = () => { if (busy) return; setBusy(true); setErr(''); call<{ mediaUrl: string; sec: number; left: number }>('POST', `/sparks/${id}/open`).then(onOpen).catch(e => setErr(e?.message ?? '')).finally(() => setBusy(false)); };
  return <View pointerEvents="box-none" style={{ position: 'absolute', left: 24, right: 24, top: '42%', alignItems: 'center', gap: S.sm }}>
    <View style={{ width: 64, height: 64, borderRadius: 32, backgroundColor: 'rgba(0,0,0,.45)', alignItems: 'center', justifyContent: 'center' }}><Icon name={left ? 'eye' : 'lock'} size={30} color="#fff" /></View>
    <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(18), textAlign: 'center' }}>{left ? $t('app.components.LimitedBlink.closed', 'This story opens only a few times') : $t('app.components.LimitedBlink.done', "You've seen this as often as its author allows")}</Text>
    {left ? <Text style={{ color: '#fff', textAlign: 'center' }}>{(left === 1 ? $t('app.components.LimitedBlink.left_one', 'You can open it once more. It stays for {s} seconds.') : $t('app.components.LimitedBlink.left', 'You can open it {n} more times. It stays for {s} seconds.')).replace('{n}', String(left)).replace('{s}', String(sec))}</Text> : null}
    {left ? <Btn title={$t('app.components.LimitedBlink.open', 'Open')} disabled={busy} onPress={open} /> : null}
    {err ? <Text accessibilityRole="alert" style={{ color: "#fff", textAlign: "center" }}>{err}</Text> : null}
  </View>;
}
