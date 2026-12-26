// Followers / Following (EM-17-086/087): who follows someone and who they follow, searchable, 30 at a time.
// Private accounts show this only to the owner and their followers; blocked people never appear (server rules).
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import { followTab } from '../lib/followTab';
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Row, Field, Segmented, Btn, LoadState } from '../components/UI';
import { call } from '../lib/api';
import { useNewest } from '../lib/newest';
import { num } from '../lib/locale';
import { count } from '../lib/plural';

type P = { id: string; handle: string; name: string; hue: number; avatar?: string | null; verified?: boolean; following: boolean; me: boolean };
export function FollowList({ navigation, route }: any) {
  const uid: string = route?.params?.uid; const [tab, setTab] = useState<'followers' | 'following'>(followTab(route?.params?.tab));
  const [q, setQ] = useState(''); const [items, setItems] = useState<P[] | null>(null); const [next, setNext] = useState<number | null>(null);
  const [total, setTotal] = useState(0); const [err, setErr] = useState<string | null>(null);
  const ask = useNewest(); const load = (cursor = 0) => { setErr(null); ask(tab === 'following' ? call<any>('GET', `/users/${encodeURIComponent(uid)}/following?cursor=${cursor}&q=${encodeURIComponent(q.trim())}`) : call<any>('GET', `/users/${encodeURIComponent(uid)}/followers?cursor=${cursor}&q=${encodeURIComponent(q.trim())}`),
    r => { setItems(x => (cursor ? [...(x ?? []), ...r.items] : r.items)); setNext(r.next); setTotal(r.total); }, e => { setErr(e.message); setItems([]); }); };
  usePulled(() => load(0));
  useEffect(() => { setItems(null); const t = setTimeout(() => load(0), 250); return () => clearTimeout(t); }, [tab, q, uid]);
  return (
    <Screen>
      <Header title={route?.params?.name ?? 'People'} />
      <Segmented options={[{ key: 'followers', label: 'Followers' }, { key: 'following', label: 'Following' }]} value={tab} onChange={setTab} style={{ marginBottom: 10 }} />
      <Field placeholder={$t("app.screens.FollowList.search_by_name_or_handle", "Search by name or @handle")} value={q} onChangeText={setQ} accessibilityLabel={$t("app.screens.FollowList.search_people", "Search people")} />
      {items === null || err ? <LoadState loading={items === null && !err} err={err} onRetry={() => load(0)} /> : <>
        <Text style={[T.small, { marginBottom: 6 }]}>{tab === 'followers' ? count(total, $t("app.screens.FollowList.follower_one", "follower"), $t("app.screens.FollowList.follower_other", "followers")) : `${num(total)} ${$t("app.screens.FollowList.following_word", "following")}`}</Text>
        <Card>{items.length ? items.map(p => <Row key={p.id} icon="user" title={p.name + (p.verified ? ' ✓' : '')} sub={'@' + p.handle.replace(/^@/, '') + (p.me ? ' · you' : p.following ? ' · you follow' : '')}
          onPress={() => navigation.push('CreatorProfile', { id: p.id })} />) : <Text style={T.small}>{q ? 'Nobody matches.' : 'Nobody here yet.'}</Text>}</Card>
        {next != null ? <Btn small kind="ghost" title={$t("app.screens.FollowList.show_more", "Show more")} onPress={() => load(next)} style={{ marginTop: 8 }} /> : null}
      </>}
    </Screen>
  );
}
