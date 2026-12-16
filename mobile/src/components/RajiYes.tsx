// One clear yes, with a receipt (RAJI page sample 3): where it goes, what it costs and when the request ends, then the receipts. Drawn inside the RAJI inbox, no page of its own.
import React, { useEffect, useState } from 'react';
import { View } from 'react-native';
import { Btn, Chip, Row } from './UI';
import { Card, Text } from '../screens/rjiKit';
import { S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { confirm } from '../lib/dialog';
import { t as $t } from '../lib/config';
import { cost, left, type Ask, type Receipt } from '../lib/rajiYes';

export function AskFacts({ it, ink, soft }: { it: Ask; ink: string; soft: string }) {
  const l = left(it.endsAt, Date.now()); if (!it.where) return null;
  const rows: [string, string][] = [[$t('app.components.RajiYes.where', 'Where'), it.where], [$t('app.components.RajiYes.cost', 'Cost'), cost(it.costPaise)],
    ...(l ? [[$t('app.components.RajiYes.ends', 'This request ends'), l.unit === 'h' ? `${$t('app.components.RajiYes.in', 'in')} ${l.n} ${$t('app.components.RajiYes.hours', 'h')}` : `${$t('app.components.RajiYes.in', 'in')} ${l.n} ${$t('app.components.RajiYes.minutes', 'min')}`] as [string, string]] : [])];
  return <View style={{ marginTop: S.sm, gap: 4 }}>{rows.map(([a, b]) => <View key={a} accessible style={{ flexDirection: 'row', gap: 8 }}><Text style={[T.small, { color: soft, width: 110 }]}>{a}</Text><Text style={[T.small, { color: ink, flex: 1 }]}>{b}</Text></View>)}</View>;
}

/** The server stopped in the middle: it is never done again by itself, so the person looks and puts it away. */
export function AskUnsure({ it, soft, done }: { it: Ask; soft: string; done: () => void }) {
  return <View style={{ marginTop: S.sm }}><Text style={[T.small, { color: soft }]}>{it.status === 'doing' ? $t('app.components.RajiYes.doing', 'RAJI is doing this now.') : $t('app.components.RajiYes.unsure', 'We are not sure this went out. RAJI will not try again. Please look there first.')}</Text>
    {it.status === 'unsure' ? <Btn small kind="ghost" title={$t('app.components.RajiYes.looked', 'I have looked')} style={{ marginTop: S.sm }} onPress={done} /> : null}</View>;
}

const words = (s: Receipt['status']) => s === 'done' ? $t('app.components.RajiYes.done', 'Done') : s === 'failed' ? $t('app.components.RajiYes.failed', 'Did not work') : s === 'ended' ? $t('app.components.RajiYes.ended', 'Ended without a yes') : $t('app.components.RajiYes.notsure', 'Not sure');

export function Receipts({ accent, soft, when, again }: { accent: string; soft: string; when: (n: number) => string; again: number }) {
  const [d, setD] = useState<{ items: Receipt[]; hours: number; longest: number } | null>(null); const [open, setOpen] = useState(false); const [err, setErr] = useState('');
  useEffect(() => { call<{ items: Receipt[]; hours: number; longest: number }>('GET', '/rji/receipts').then(r => { setD(r); setErr(''); }).catch(e => setErr(e?.message ?? $t('app.components.RajiYes.noload', 'Receipts did not load'))); }, [again]);
  if (err) return <Text style={[T.small, { color: soft }]}>{err}</Text>; if (!d) return null;
  const pick = (h: number) => call<{ hours: number }>('PUT', '/rji/yes/time', { hours: h }).then(r => setD({ ...d, hours: r.hours })).catch(e => setErr(e?.message ?? ''));
  const clear = async () => { if (await confirm({ title: $t('app.components.RajiYes.clear_q', 'Delete all receipts?'), message: $t('app.components.RajiYes.clear_sub', 'This cannot be undone.'), ok: $t('app.components.RajiYes.clear', 'Delete') })) call('DELETE', '/rji/receipts').then(() => setD({ ...d, items: [] })).catch(e => setErr(e?.message ?? '')); };
  return <Card><Text style={[T.tiny, { color: soft }]}>{$t('app.components.RajiYes.keep', 'HOW LONG A REQUEST WAITS FOR ME')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6, marginBottom: S.sm }}>{[...new Set([1, 8, 24, 72, 168, d.longest, d.hours])].filter(h => h <= d.longest).sort((a, b) => a - b).map(h => <Chip key={h} label={`${h} ${$t('app.components.RajiYes.hours', 'h')}`} active={d.hours === h} color={accent} onPress={() => pick(h)} />)}</View>
    <Row title={$t('app.components.RajiYes.receipts', 'My receipts')} sub={d.items.length ? `${d.items.length}` : $t('app.components.RajiYes.none', 'None yet')} right={d.items.length ? <Chip label={open ? $t('app.components.RajiYes.hide', 'Hide') : $t('app.components.RajiYes.show', 'Show')} color={accent} onPress={() => setOpen(!open)} /> : undefined} />
    {open ? d.items.map(r => <Row key={r.id + r.at} title={`${r.title} · ${words(r.status)}`} sub={[r.words, r.where, cost(r.costPaise), r.result, when(r.at)].filter(Boolean).join(' · ')} />) : null}
    {open && d.items.length ? <Btn small kind="ghost" title={$t('app.components.RajiYes.clear_all', 'Delete all receipts')} onPress={clear} /> : null}</Card>;
}
