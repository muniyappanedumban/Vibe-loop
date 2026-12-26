// Version pairs (owner 21 Dec, idea 7; features.versionPairs, OFF; server version_pairs.py): the author tries a second title on their own video for 24 hours,
// sees real counts for A and B (viewers, seconds watched, watched to the end) and keeps one. Only the author sees this card.
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Field } from './UI';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { dateTime } from '../lib/locale';

type Side = { text?: string; viewers: number; avgSec: number; toEnd: number };
type R = { running: boolean; until?: number; a?: Side; b?: Side };
const w = (k: string, d: string) => $t('app.components.PostPair.' + k, d);

export function PostPair({ id, mine, video, show }: { id: string; mine: boolean; video: boolean; show?: (m: string, k?: any) => void }) {
  const on = useSwitch('versionPairs'); const [r, setR] = useState<R | null>(null); const [text, setText] = useState(''); const [busy, setBusy] = useState(false);
  const load = useCallback(() => { if (on && mine && video) call<R>('GET', `/posts/${id}/pair`).then(setR).catch(() => setR({ running: false })); }, [on, mine, video, id]);
  useEffect(load, [load]);
  if (!on || !mine || !video || !r) return null;
  const run = (p: Promise<unknown>, ok: string) => { setBusy(true); p.then(() => { show?.(ok); load(); }).catch(e => show?.(e?.message ?? w('fail', 'That did not work'), 'err')).finally(() => setBusy(false)); };
  const row = (k: 'a' | 'b', s?: Side) => s ? <View key={k} style={{ flex: 1 }}>
    <Text style={[T.h3, { marginBottom: 4 }]}>{k.toUpperCase()}</Text><Text style={T.body} numberOfLines={3}>{s.text ?? ''}</Text>
    <Text style={[T.small, { marginTop: 4 }]}>{s.viewers} {w('viewers', 'viewers')} · {s.avgSec} {w('sec', 's watched')} · {s.toEnd} {w('to_end', 'to the end')}</Text>
    <Btn small kind="ghost" title={w('keep', 'Keep this')} disabled={busy} onPress={() => run(call('POST', `/posts/${id}/pair/keep`, { side: k }), w('kept', 'Kept'))} /></View> : null;
  return <Card style={{ marginTop: S.sm }}>
    <Text style={[T.h3, { marginBottom: 6 }]}>{w('title', 'Try a second title')}</Text>
    {r.a ? <><View style={{ flexDirection: 'row', gap: 12 }}>{row('a', r.a)}{row('b', r.b)}</View>
      <Text style={[T.small, { marginTop: 6 }]}>{r.running ? w('running', 'Half of your viewers see B until') + ' ' + dateTime(new Date(r.until ?? 0), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : w('ended', 'The 24 hours are over. Keep one.')}</Text></>
      : <><Field label={w('b_title', 'Second title')} value={text} maxLength={300} onChangeText={setText} />
        <Btn small title={w('start', 'Start for 24 hours')} disabled={busy || !text.trim()} onPress={() => run(call('PUT', `/posts/${id}/pair`, { text: text.trim() }), w('started', 'Started'))} />
        <Text style={[T.small, { marginTop: 6 }]}>{w('note', 'Half of your viewers see the second title. Counts are real views only.')}</Text></>}
  </Card>;
}
