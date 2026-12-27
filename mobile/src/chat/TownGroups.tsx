// The groups of one community on its page (features.communityGroups, OFF). The server names only groups this person is in, and public ones;
// a group's standing talk room (voiceRooms) can be entered from here by its members; joining keeps each group's own rules. Whoever runs the community adds groups they also run. Server: public_groups.py, routes_groups.py.
import React, { useEffect, useRef, useState } from 'react';
import { Text } from 'react-native';
import { CBtn, CCard, CChip, CRow, ct } from './ui';
import { chat } from './useChat';
import { RoomFaces, type Face } from './RoomFaces';
import { useShown } from './vault';
import { call } from '../lib/api';
import { confirm } from '../lib/dialog';
import { t as $t, useConfig } from '../lib/config';
import { useScreenFocused } from '../lib/oneSound';
import { S } from '../theme/tokens';

type G = { id: string; title: string; size: number; member: boolean; approval?: boolean; purpose?: string; canRemove?: boolean; talk?: { callId: string | null; n: number; people?: Face[] } };
type Page = { items: G[]; canAdd: { id: string; title: string }[] };
export function TownGroups({ tid, show, navigation }: { tid: string; show: (m: string, err?: boolean) => void; navigation: any }) {
  const on = useConfig(x => (x.cfg.features as any).communityGroups === true);
  const calls = useConfig(x => (x.cfg.features as any).calls === true && (x.cfg.features as any).groupCalls === true);
  const shown = useShown();   // a chat in the locked vault is not named here either
  const [d, setD] = useState<Page | null>(null); const [no, setNo] = useState<string | null>(null); const [pick, setPick] = useState(false); const [busy, setBusy] = useState(false);
  const now = useRef(tid); now.current = tid;
  const load = () => { setNo(null); return call<Page>('GET', `/towns/${tid}/groups`).then(r => { if (now.current === tid) setD(r); }).catch(e => { if (now.current === tid) setNo(e.message); }); };
  useEffect(() => { setD(null); setPick(false); if (on) load(); }, [on, tid]);
  const here = useScreenFocused(), seen = useRef(here); useEffect(() => { if (here && !seen.current && on) load(); seen.current = here; }, [here]);      // back from a room: who is in it now
  if (!on) return null;
  if (!d) return no ? <CCard style={{ marginBottom: S.md, gap: S.sm }}><Text style={ct.small} accessibilityRole="alert">{no}</Text><CBtn small kind="ghost" title={$t('app.components.UI.try_again', 'Try again')} onPress={load} /></CCard> : null;
  const some = d.items.some(g => shown(g.id)), canAdd = d.canAdd.filter(g => shown(g.id));
  if (!some && !canAdd.length) return null;
  const run = async (f: () => Promise<string>) => { if (busy) return; setBusy(true); try { show(await f()); await load(); } catch (e: any) { show(e.message, true); } finally { setBusy(false); } };
  const join = (g: G) => run(async () => { const r = await call<{ requested?: boolean }>('POST', `/groups/${g.id}/join`); if (r.requested) return $t('app.chat.TownGroups.asked', 'Sent. An admin of the group will answer.'); await chat.ensure(); return $t('app.chat.TownGroups.joined', 'You are in'); });
  const add = (id: string) => run(async () => { await call('PUT', `/conv/${id}/community`, { townId: tid }); setPick(false); return $t('app.chat.TownGroups.added', 'Added'); });
  const out = async (g: G) => { if (await confirm({ title: $t('app.chat.TownGroups.remove_ask', 'Take this group out of the community?'), message: $t('app.chat.TownGroups.remove_why', 'The group and its messages stay as they are.'), ok: $t('app.chat.TownGroups.remove', 'Take out'), destructive: true })) await run(async () => { await call('PUT', `/conv/${g.id}/community`, { townId: null }); return $t('app.chat.TownGroups.taken_out', 'Taken out'); }); };
  return <CCard style={{ marginBottom: S.md, gap: S.sm }}>
    <Text style={ct.h3}>{$t('app.chat.TownGroups.title', 'Groups here')}</Text>
    {some ? null : <Text style={ct.small}>{$t('app.chat.TownGroups.none', 'No groups yet. Add one you run.')}</Text>}
    {d.items.filter(g => shown(g.id)).map(g => <React.Fragment key={g.id}><CRow icon="user" title={g.title} sub={[$t('app.chat.TownGroups.people', '{n} people').replace('{n}', String(g.size)), g.purpose].filter(Boolean).join(' · ')} onPress={g.member ? () => navigation.navigate('ChatRoom', { id: g.id }) : undefined}
      right={g.member ? (g.canRemove ? <CChip label={$t('app.chat.TownGroups.remove', 'Take out')} onPress={() => out(g)} /> : undefined) : <CChip label={g.approval ? $t('app.chat.TownGroups.ask', 'Ask to join') : $t('app.chat.TownGroups.join', 'Join')} onPress={() => join(g)} />} />
      {g.member && g.talk && calls ? <CRow icon="mic" title={$t('app.chat.TownGroups.talk', 'Talk room')} sub={g.talk.n ? $t('app.chat.TownGroups.talk_n', '{n} in the room').replace('{n}', String(g.talk.n)) : $t('app.chat.TownGroups.talk_none', 'Nobody is in the room')}
        right={<CChip label={$t('app.chat.TownGroups.drop_in', 'Drop in')} onPress={() => navigation.navigate('GroupCall', { convId: g.id, callId: g.talk!.callId, media: 'audio', title: g.title })} />} /> : null}{g.member && g.talk && calls ? <RoomFaces people={g.talk.people} n={g.talk.n} /> : null}</React.Fragment>)}
    {canAdd.length ? <CBtn small kind="ghost" title={$t('app.chat.TownGroups.add', 'Add a group')} onPress={() => setPick(!pick)} /> : null}
    {pick ? <><Text style={ct.small}>{$t('app.chat.TownGroups.add_why', 'Pick a group you run. Its messages stay private to its members.')}</Text>{canAdd.map(g => <CRow key={g.id} icon="plus" title={g.title} onPress={() => add(g.id)} />)}</> : null}
  </CCard>;
}
