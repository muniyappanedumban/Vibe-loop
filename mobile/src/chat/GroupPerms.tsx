// Who may post, add and invite (owner 14 Dec), in groups and Hoods. Each part shows only while its admin switch is on, or while a choice made earlier
// still holds (so it can be taken back). The server enforces every rule (backend/app/group_perms.py); these only show and set them.
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { usePulled } from '../lib/usePulled';
import { S } from '../theme/tokens';
import { CBtn, CChip, CToggleRow, ct } from './ui';
import { toggled, ruleWords, type Rule } from './groupPermRules';

type Person = { id: string; name: string }; type Show = (m: string, err?: boolean) => void;
const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 6 } as const;
const label = (r: Rule) => r === 'everyone' ? $t('app.chat.GroupPerms.everyone', 'Everyone') : r === 'admins' ? $t('app.chat.GroupPerms.admins', 'Only admins') : $t('app.chat.GroupPerms.chosen', 'People we pick');

/** Group admins: people who may post or add although "only admins" is on, and view once on or off. `posters` comes from the server only to admins, only while the switch is on. */
export function GroupPermsCard({ g, patch, busy }: { g: { onlyAdminsPost: boolean; approval: boolean; posters?: string[]; adders?: string[]; viewOnce?: boolean; roles: Record<string, string>; members: Person[] }; patch: (b: object) => void; busy: boolean }) {
  if (!g.posters || !g.adders) return null;
  const people = g.members.filter(m => g.roles[m.id] === 'member');
  const pick = (key: 'posters' | 'adders', title: string) => people.length ? <>
    <Text style={[ct.small, { marginTop: 8 }]}>{title}</Text>
    <View style={wrap}>{people.map(m => { const on = g[key]!.includes(m.id); return <CChip key={m.id} icon={on ? 'check' : 'user'} label={m.name} active={on} onPress={() => { if (!busy) patch({ [key]: toggled(g[key]!, m.id) }); }} />; })}</View></> : null;
  return <>
    {g.onlyAdminsPost ? pick('posters', $t('app.chat.GroupPerms.also_post', 'These people can post too')) : null}
    {g.approval ? pick('adders', $t('app.chat.GroupPerms.also_add', 'These people can add others too')) : null}
    <CToggleRow label={$t('app.chat.GroupPerms.view_once', 'Allow view-once messages')} value={g.viewOnce !== false} onChange={v => patch({ viewOnce: v })} />
  </>;
}

export type HoodPerms = { on: boolean; post: Rule; invite: Rule; canPost: boolean; canInvite: boolean; picked?: Record<string, { post: boolean; invite: boolean }> };

/** What the Hood allows me. Null until the server has said. */
export function useHoodPerms(tid: string, member: boolean): [HoodPerms | null, () => void] {
  const [p, setP] = useState<HoodPerms | null>(null);
  const load = useCallback(() => { if (member) call<HoodPerms>('GET', `/towns/${tid}/permissions`).then(setP).catch(() => {}); else setP(null); }, [tid, member]);
  useEffect(load, [load]); usePulled(load); return [p, load];
}

/** The Hood's owner and admins: who may post and who may invite. */
export function HoodPermsCard({ tid, p, reload, show }: { tid: string; p: HoodPerms | null; reload: () => void; show: Show }) {
  const [busy, setBusy] = useState(false);
  if (!p || (!p.on && p.post === 'everyone')) return null;
  const set = (b: object) => { if (busy) return; setBusy(true); call('PUT', `/towns/${tid}/permissions`, b).then(() => { show($t('app.chat.GroupPerms.saved', 'Saved')); reload(); }).catch(e => show(e.message, true)).finally(() => setBusy(false)); };
  const row = (what: 'post' | 'invite', title: string) => <>
    <Text style={[ct.small, { marginTop: S.sm }]}>{title}</Text>
    <View style={wrap}>{(['everyone', 'admins', 'chosen'] as const).map(r => <CChip key={r} label={label(r)} active={p[what] === r} onPress={() => { if (p[what] !== r) set({ [what]: r }); }} />)}</View></>;
  if (!p.on) return <View style={{ marginVertical: S.sm }}><Text style={ct.small}>{$t('app.chat.GroupPerms.closed', 'Only the owner and admins can post here.')}</Text><CBtn small kind="ghost" disabled={busy} title={$t('app.chat.GroupPerms.open', 'Let everyone post')} onPress={() => set({ post: 'everyone' })} /></View>;
  return <View style={{ marginVertical: S.sm }}>
    {row('post', $t('app.chat.GroupPerms.who_posts', 'Who can post'))}
    {row('invite', $t('app.chat.GroupPerms.who_invites', 'Who can invite others'))}
    {p.post === 'chosen' || p.invite === 'chosen' ? <Text style={ct.small}>{$t('app.chat.GroupPerms.pick_below', 'Pick the people in Members below.')}</Text> : null}
  </View>;
}

/** On a member's row: picked for posting or inviting, shown only where the Hood picks people. */
export function HoodPick({ tid, uid, role, p, reload, show }: { tid: string; uid: string; role: string; p: HoodPerms | null; reload: () => void; show: Show }) {
  const [busy, setBusy] = useState(false); const mine = ruleWords(p, role);
  if (!mine.length) return null;
  const has = p!.picked?.[uid];
  return <View style={wrap}>{mine.map(k => { const on = has?.[k] === true; return <CChip key={k} icon={on ? 'check' : 'plus'} active={on} label={k === 'post' ? $t('app.chat.GroupPerms.can_post', 'Can post') : $t('app.chat.GroupPerms.can_invite', 'Can invite')}
    onPress={() => { if (busy) return; setBusy(true); call('PUT', `/towns/${tid}/permissions/${uid}`, { [k]: !on }).then(reload).catch(e => show(e.message, true)).finally(() => setBusy(false)); }} />; })}</View>;
}
