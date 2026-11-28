// CAT10K M099 Creator safety: who can @mention you, slow mode, held-for-review words, last-7-days digest and tips.
// Every row comes from GET /me/creator-safety; rows staff switched off (catalogue) are hidden, not shown as dead toggles.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Field, Segmented, Toggle, Btn, LoadState, useToast } from '../components/UI';
import { call } from '../lib/api';

const SLOW = [{ key: '0', label: 'Off' }, { key: '30', label: '30 s' }, { key: '60', label: '1 min' }, { key: '300', label: '5 min' }];

export function CreatorSafety() {
  const { toast, show } = useToast();
  const [s, setS] = useState<any>(null); const [err, setErr] = useState<string | null>(null); const [words, setWords] = useState('');
  const [dg, setDg] = useState<any>(null); const [tips, setTips] = useState<any[]>([]);
  const load = () => { setErr(null); call<any>('GET', '/me/creator-safety').then(r => { setS(r); setWords(r.guardWords.join(', ')); }).catch(e => setErr(e.message));
    call<any>('GET', '/me/safety-digest').then(setDg).catch(() => setDg(null)); call<any>('GET', '/safety/tips').then(r => setTips(r.items)).catch(() => setTips([])); };
  useEffect(load, []);
  const save = (b: object) => call<any>('PUT', '/me/creator-safety', b).then(r => { setS(r); show('Saved'); }).catch(e => show(e.message, 'err'));
  if (err || !s) return <Screen><Header title="Creator safety" /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  return <Screen>
    <Header title="Creator safety" sub="Your Drops, your rules" />
    {s.available.mentions ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Who can @mention you</Text>
      <Segmented options={[{ key: 'everyone', label: 'Everyone' }, { key: 'followers', label: 'People I follow' }, { key: 'nobody', label: 'No one' }]} value={s.mentionsFrom} onChange={(v: any) => save({ mentionsFrom: v })} /></Card> : null}
    {s.available.slow ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Slow mode</Text><Text style={T.small}>How often one person can comment on your Drops.</Text>
      <Segmented options={SLOW} value={String(s.slowModeSec)} onChange={(v: any) => save({ slowModeSec: Number(v) })} /></Card> : null}
    {s.available.filter ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Hold comments for review</Text>
      <Toggle label="Hold comments with these words" value={s.commentGuard} onChange={v => save({ commentGuard: v })} />
      <Field label="Words (comma separated)" value={words} onChangeText={setWords} />
      <Btn small title="Save words" onPress={() => save({ guardWords: words.split(',').map(w => w.trim()).filter(Boolean) })} /></Card> : null}
    {dg ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Last 7 days</Text>
      <Text style={T.body}>{dg.commentsHeldForReview} comments held for review · {dg.blocked} blocked · {dg.restricted} restricted · {dg.reportsFiled} reports filed</Text></Card> : null}
    {tips.length ? <Card><Text style={T.h3}>Safety tips</Text>{tips.map((t, i) => <View key={i} style={{ marginTop: 8 }}><Text style={[T.body, { fontWeight: '700' }]}>{t.title}</Text><Text style={T.small}>{t.body}</Text></View>)}</Card> : null}
    {toast}
  </Screen>;
}
