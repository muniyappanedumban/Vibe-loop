// R164 community tools in Group info (tab vibeloop9): topics, roles, automatic moderation with its review queue, bots, voice room.
// Each card shows only when its server switch is on (groupTopics, groupRoles, groupAutomod, groupBots, voiceRooms; all OFF by default).
// The server enforces every rule; a card only offers what your role may do.
import { RoomFaces, type Face } from './RoomFaces';
import React, { useState } from 'react';
import { Text } from 'react-native';
import { CCard, CRow, CChip, CInput, CToggleRow, ct } from './ui';
import { call } from '../lib/api';
import { useGet } from '../lib/useGet';
import { useConfig, t as $t } from '../lib/config';

type Show = (m: string, err?: boolean) => void;
type Member = { id: string; name: string };
const PERMS = ['post', 'media', 'links', 'pin', 'delete', 'mute', 'review', 'invite'] as const;
const on = (k: string) => (f: any) => f?.[k] === true;

function useOn(k: string) { return useConfig(x => on(k)(x.cfg.features)); }
const run = (p: Promise<any>, ok: string, show: Show, after?: () => void) => p.then(() => { after?.(); show(ok); }).catch(e => show(e.message, true));

export function TopicsCard({ cid, admin, show, open }: { cid: string; admin: boolean; show: Show; open: (topic: { id: string; name: string }) => void }) {
  const enabled = useOn('groupTopics'); const { d, load } = useGet<{ topics: { id: string; name: string }[] }>(enabled ? `/conv/${cid}/topics` : null);
  const [name, setName] = useState('');
  if (!enabled || !d) return null;
  const add = () => { const n = name.trim(); if (!n) return; const id = n.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 24) || `t${d.topics.length + 1}`;
    run(call('PUT', `/conv/${cid}/topics`, { topics: [...d.topics, { id, name: n }] }), $t('app.chat.community.topic_added', 'Topic added'), show, () => { setName(''); load(); }); };
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={[ct.h3, { marginBottom: 6 }]}>{$t('app.chat.community.topics', 'Topics')}</Text>
      {d.topics.length ? d.topics.map(tp => <CRow key={tp.id} title={`# ${tp.name}`} onPress={() => open(tp)}
        right={admin ? <CChip label={$t('app.chat.community.remove', 'Remove')} onPress={() => run(call('PUT', `/conv/${cid}/topics`, { topics: d.topics.filter(x => x.id !== tp.id) }), $t('app.chat.community.topic_removed', 'Topic removed'), show, load)} /> : undefined} />)
        : <Text style={ct.small}>{$t('app.chat.community.no_topics', 'No topics yet.')}</Text>}
      {admin ? <><CInput label={$t('app.chat.community.new_topic', 'New topic')} value={name} onChangeText={setName} maxLength={40} />
        <CChip label={$t('app.chat.community.add_topic', 'Add topic')} onPress={add} /></> : null}
    </CCard>
  );
}

export function RolesCard({ cid, admin, members, show }: { cid: string; admin: boolean; members: Member[]; show: Show }) {
  const enabled = useOn('groupRoles');
  const { d, load } = useGet<{ roles: Record<string, string[]>; roleOf: Record<string, string>; mine: string[] }>(enabled ? `/conv/${cid}/group/roles` : null);
  const [name, setName] = useState(''); const [perms, setPerms] = useState<string[]>(['post']);
  if (!enabled || !d) return null;
  if (!admin) return d.mine.length ? <CCard style={{ marginBottom: 10 }}><Text style={ct.small}>{$t('app.chat.community.you_may', 'In this group you may')}: {d.mine.join(', ')}</Text></CCard> : null;
  const save = (body: any, ok: string) => run(call('PUT', `/conv/${cid}/group/roles`, body), ok, show, load);
  const names = Object.keys(d.roles);
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={[ct.h3, { marginBottom: 6 }]}>{$t('app.chat.community.roles', 'Roles')}</Text>
      {names.map(n => <CRow key={n} title={n} sub={d.roles[n].join(', ')} right={<CChip label={$t('app.chat.community.remove', 'Remove')} onPress={() => { const r = { ...d.roles }; delete r[n]; save({ roles: r }, $t('app.chat.community.role_removed', 'Role removed')); }} />} />)}
      <CInput label={$t('app.chat.community.role_name', 'Role name')} value={name} onChangeText={setName} maxLength={24} />
      <CRow title={$t('app.chat.community.can', 'Can')} right={<>{PERMS.map(p => <CChip key={p} label={p} active={perms.includes(p)} onPress={() => setPerms(x => x.includes(p) ? x.filter(y => y !== p) : [...x, p])} />)}</>} />
      <CChip label={$t('app.chat.community.add_role', 'Add role')} onPress={() => name.trim() && save({ roles: { ...d.roles, [name.trim()]: perms } }, $t('app.chat.community.role_added', 'Role added'))} />
      {names.length ? members.map(m => <CRow key={m.id} title={m.name} sub={d.roleOf[m.id] || $t('app.chat.community.member', 'member')}
        right={<>{[...names, null].map(n => <CChip key={n ?? '-'} label={n ?? $t('app.chat.community.none', 'none')} active={(d.roleOf[m.id] ?? null) === n}
          onPress={() => save({ roleOf: { [m.id]: n } }, $t('app.chat.community.saved', 'Saved'))} />)}</>} />) : null}
    </CCard>
  );
}

export function AutomodCard({ cid, admin, show }: { cid: string; admin: boolean; show: Show }) {
  const enabled = useOn('groupAutomod');
  const held = useGet<{ items: { id: string; by: string; text: string; at: number }[] }>(enabled && admin ? `/conv/${cid}/group/held` : null);
  const [am, setAm] = useState({ links: false, hold: false, floodPerMin: 0 });
  if (!enabled || !admin) return null;
  const put = (x: typeof am) => { setAm(x); run(call('PUT', `/conv/${cid}/group/automod`, x), $t('app.chat.community.saved', 'Saved'), show); };
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={[ct.h3, { marginBottom: 6 }]}>{$t('app.chat.community.automod', 'Automatic moderation')}</Text>
      <CToggleRow label={$t('app.chat.community.no_links', 'Stop links from members')} value={am.links} onChange={v => put({ ...am, links: v })} />
      {am.links ? <CToggleRow label={$t('app.chat.community.hold_links', 'Hold them for review instead')} value={am.hold} onChange={v => put({ ...am, hold: v })} /> : null}
      <CRow title={$t('app.chat.community.flood', 'Messages a minute per member')} right={<>{[0, 5, 10, 30].map(n => <CChip key={n} label={n ? String(n) : $t('app.chat.community.any', 'any')} active={am.floodPerMin === n} onPress={() => put({ ...am, floodPerMin: n })} />)}</>} />
      {(held.d?.items || []).map(h => <CRow key={h.id} title={h.text} sub={$t('app.chat.community.held', 'Waiting for review')} right={<>
        <CChip label={$t('app.chat.community.post', 'Post')} onPress={() => run(call('POST', `/conv/${cid}/group/held/${h.id}`, { post: true }), $t('app.chat.community.posted', 'Posted'), show, held.load)} />
        <CChip label={$t('app.chat.community.drop', 'Discard')} onPress={() => run(call('POST', `/conv/${cid}/group/held/${h.id}`, { post: false }), $t('app.chat.community.dropped', 'Discarded'), show, held.load)} /></>} />)}
    </CCard>
  );
}

export function BotsCard({ cid, admin, show }: { cid: string; admin: boolean; show: Show }) {
  const enabled = useOn('groupBots'); const mine = useGet<{ items: { id: string; name: string }[] }>(enabled && admin ? '/bots' : null);
  const [name, setName] = useState(''); const [token, setToken] = useState<string | null>(null);
  if (!enabled || !admin) return null;
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={[ct.h3, { marginBottom: 6 }]}>{$t('app.chat.community.bots', 'Bots')}</Text>
      <Text style={ct.small}>{$t('app.chat.community.bots_note', 'A bot can only post in groups that add it, through the LoopVib API. Its key is shown once.')}</Text>
      {(mine.d?.items || []).map(b => <CRow key={b.id} title={b.name} right={<>
        <CChip label={$t('app.chat.community.add_here', 'Add here')} onPress={() => run(call('PUT', `/conv/${cid}/bots/${b.id}`, { on: true }), $t('app.chat.community.bot_added', 'Bot added'), show)} />
        <CChip label={$t('app.chat.community.remove', 'Remove')} onPress={() => run(call('PUT', `/conv/${cid}/bots/${b.id}`, { on: false }), $t('app.chat.community.bot_removed', 'Bot removed'), show)} /></>} />)}
      <CInput label={$t('app.chat.community.bot_name', 'New bot name')} value={name} onChangeText={setName} maxLength={32} />
      <CChip label={$t('app.chat.community.make_bot', 'Make bot')} onPress={() => call<{ token: string }>('POST', '/bots', { name: name.trim() }).then(r => { setToken(r.token); setName(''); mine.load(); }).catch(e => show(e.message, true))} />
      {token ? <Text selectable style={[ct.small, { marginTop: 6 }]}>{$t('app.chat.community.bot_key', 'Key (copy it now)')}: {token}</Text> : null}
    </CCard>
  );
}

export function VoiceRoomCard({ cid, admin, show, join }: { cid: string; admin: boolean; show: Show; join: (callId: string | null) => void }) {
  const enabled = useOn('voiceRooms'); const { d, load } = useGet<{ voiceRoom: boolean; callId: string | null; inRoom: string[]; people?: Face[] }>(enabled ? `/conv/${cid}/voice-room` : null);
  if (!enabled || !d || (!d.voiceRoom && !admin)) return null;
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={[ct.h3, { marginBottom: 6 }]}>{$t('app.chat.community.voice_room', 'Voice room')}</Text>
      {admin ? <CToggleRow label={$t('app.chat.community.voice_room_on', 'Keep a voice room open')} value={d.voiceRoom}
        onChange={v => run(call('PUT', `/conv/${cid}/voice-room`, { on: v }), $t('app.chat.community.saved', 'Saved'), show, load)} /> : null}
      {d.voiceRoom ? <CRow title={d.inRoom.length ? `${d.inRoom.length} ${$t('app.chat.community.in_room', 'in the room')}` : $t('app.chat.community.room_empty', 'Nobody is in the room')}
        right={<CChip label={$t('app.chat.community.drop_in', 'Drop in')} onPress={() => join(d.callId)} />} /> : null}
      {d.voiceRoom ? <RoomFaces people={d.people} n={d.inRoom.length} /> : null}
    </CCard>
  );
}

export function BoostNicknameCard({ cid, show }: { cid: string; show: Show }) {
  const boostOn = useOn('groupBoost'), nickOn = useOn('groupNicknames');
  const b = useGet<{ boosts: number; level: number; next: number | null; mine: boolean; canBoost: boolean }>(boostOn ? `/conv/${cid}/boost` : null);
  const [nick, setNick] = useState('');
  if (!boostOn && !nickOn) return null;
  return (
    <CCard style={{ marginBottom: 10 }}>
      {boostOn && b.d ? <>
        <Text style={[ct.h3, { marginBottom: 6 }]}>{$t('app.chat.community.boost', 'Boost')}</Text>
        <Text style={ct.small}>{b.d.boosts} {$t('app.chat.community.boosts', 'boosts')} · {$t('app.chat.community.level', 'level')} {b.d.level}{b.d.next ? ` · ${b.d.next - b.d.boosts} ${$t('app.chat.community.to_next', 'more to the next level')}` : ''}</Text>
        {b.d.mine ? <CChip label={$t('app.chat.community.unboost', 'Stop boosting')} onPress={() => run(call('DELETE', `/conv/${cid}/boost`), $t('app.chat.community.unboosted', 'Boost removed'), show, b.load)} />
          : b.d.canBoost ? <CChip label={$t('app.chat.community.boost_this', 'Boost this group')} onPress={() => run(call('POST', `/conv/${cid}/boost`), $t('app.chat.community.boosted', 'Boosted'), show, b.load)} />
          : <Text style={ct.small}>{$t('app.chat.community.boost_plan', 'Boosting comes with a plan that includes community boost.')}</Text>}
      </> : null}
      {nickOn ? <>
        <Text style={[ct.h3, { marginVertical: 6 }]}>{$t('app.chat.community.nickname', 'My nickname here')}</Text>
        <CInput label={$t('app.chat.community.nickname', 'My nickname here')} value={nick} onChangeText={setNick} maxLength={32} />
        <CRow title="" right={<>
          <CChip label={$t('app.chat.community.save', 'Save')} onPress={() => nick.trim() && run(call('PUT', `/conv/${cid}/nickname`, { nickname: nick.trim() }), $t('app.chat.community.saved', 'Saved'), show)} />
          <CChip label={$t('app.chat.community.clear', 'Clear')} onPress={() => run(call('PUT', `/conv/${cid}/nickname`, { nickname: null }), $t('app.chat.community.cleared', 'Cleared'), show, () => setNick(''))} /></>} />
      </> : null}
    </CCard>
  );
}
