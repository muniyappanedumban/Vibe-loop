// Followers / Following (EM-17-086/087): who follows someone and who they follow, searchable, 30 at a time.
// Private accounts show this only to the owner and their followers; blocked people never appear (server rules).
import { followTab } from '../lib/followTab';
import React, { useEffect, useState } from 'react';
import { newestOnly } from '../lib/newestOnly';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Row, Field, Segmented, Btn, LoadState } from '../components/UI';
import { call } from '../lib/api';

type P = { id: string; handle: string; name: string; hue: number; avatar?: string | null; verified?: boolean; following: boolean; me: boolean };
export function FollowList({ navigation, route }: any) {
  const uid: string = route?.params?.uid; const [tab, setTab] = useState<'followers' | 'following'>(followTab(route?.params?.tab));
  const [q, setQ] = useState(''); const [items, setItems] = useState<P[] | null>(null); const [next, setNext] = useState<number | null>(null);
  const [total, setTotal] = useState(0); const [err, setErr] = useState<string | null>(null);
  const turn = useState(newestOnly)[0];   // an answer counts only while nothing newer was asked for: another tab, another search, a pull
  const load = (cursor = 0) => { const my = turn.take(); setErr(null); call<any>('GET', `/users/${encodeURIComponent(uid)}/${tab}?cursor=${cursor}&q=${encodeURIComponent(q.trim())}`)
    .then(r => { if (!turn.latest(my)) return; setItems(x => (cursor ? [...(x ?? []), ...r.items] : r.items)); setNext(r.next); setTotal(r.total); }).catch(e => { if (!turn.latest(my)) return; setErr(e.message); setItems([]); }); };
  const pull = async () => { const my = turn.take(); const r = await call<any>('GET', `/users/${encodeURIComponent(uid)}/${tab}?cursor=0&q=${encodeURIComponent(q.trim())}`); if (!turn.latest(my)) return; setItems(r.items); setNext(r.next); setTotal(r.total); setErr(null); };
  useEffect(() => { turn.take(); setItems(null); const t = setTimeout(() => load(0), 250); return () => clearTimeout(t); }, [tab, q, uid]);
  return (
    <Screen onRefresh={pull}>
      <Header title={route?.params?.name ?? 'People'} />
      <Segmented options={[{ key: 'followers', label: 'Followers' }, { key: 'following', label: 'Following' }]} value={tab} onChange={setTab} style={{ marginBottom: 10 }} />
      <Field placeholder="Search by name or @handle" value={q} onChangeText={setQ} accessibilityLabel="Search people" />
      {items === null || err ? <LoadState loading={items === null && !err} err={err} onRetry={() => load(0)} /> : <>
        <Text style={[T.small, { marginBottom: 6 }]}>{total} {tab === 'followers' ? 'follower' : 'following'}{total === 1 || tab === 'following' ? '' : 's'}</Text>
        <Card>{items.length ? items.map(p => <Row key={p.id} icon="user" title={p.name + (p.verified ? ' ✓' : '')} sub={'@' + p.handle.replace(/^@/, '') + (p.me ? ' · you' : p.following ? ' · you follow' : '')}
          onPress={() => navigation.push('CreatorProfile', { id: p.id })} />) : <Text style={T.small}>{q ? 'Nobody matches.' : 'Nobody here yet.'}</Text>}</Card>
        {next != null ? <Btn small kind="ghost" title="Show more" onPress={() => load(next)} style={{ marginTop: 8 }} /> : null}
      </>}
    </Screen>
  );
}
