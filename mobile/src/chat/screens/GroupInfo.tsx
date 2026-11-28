// Group info (HGV2-08, #266): settings, members with roles, add / remove / leave, admins, hand-over, linked Hoods community.
// GET/PATCH /conv/{cid}/group, POST/DELETE /conv/{cid}/members, POST /conv/{cid}/leave, PUT /conv/{cid}/admins/{uid},
// POST /conv/{cid}/owner, PUT /conv/{cid}/community. The server enforces every rule; buttons only show what your role allows.
import React, { useEffect, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { View, Text } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, CRow, CInput, CToggle, CAvatar, CChip, useCToast, ct } from '../ui';
import { call, online } from '../../lib/api';
import { chat } from '../useChat';
import { GroupQrPanel } from './QrJoin';

type Member = { id: string; name: string; handle: string; avatar?: string | null };
type G = { id: string; title: string; members: Member[]; myRole: 'owner' | 'admin' | 'member'; roles: Record<string, string>; purpose: string; photo?: string | null;
  onlyAdminsPost: boolean; approval: boolean; slowModeSec?: number; openReports?: number; rules?: string; community: { id: string; name: string } | null };

export function GroupInfo({ navigation, route }: any) {
  const id = route?.params?.id; const { toast, show } = useCToast();
  const [g, setG] = useState<G | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [title, setTitle] = useState(''); const [purpose, setPurpose] = useState(''); const [rules, setRules] = useState(''); const [towns, setTowns] = useState<{ id: string; name: string; role?: string }[]>([]);
  const load = () => { if (!online()) { setErr('Group info needs a connection.'); return; } setErr(null);
    call<G>('GET', `/conv/${id}/group`).then(x => { setG(x); setTitle(x.title); setPurpose(x.purpose); setRules(x.rules ?? ''); }).catch(e => setErr(e.message)); };
  useEffect(load, [id]);
  useEffect(() => { if (g && g.myRole !== 'member') call<any[]>('GET', '/towns').then(xs => setTowns(xs.filter(t => ['owner', 'admin'].includes(t.myRole ?? t.role)))).catch(() => {}); }, [g?.myRole]);
  const act = async (fn: () => Promise<any>, ok?: string) => { setBusy(true); try { const r = await fn(); if (r && r.id) setG(r); if (ok) show(ok); chat.loadAll?.(); } catch (e: any) { show(e.message, true); } finally { setBusy(false); } };
  if (err) return <CScreen><CHeader title="Group info" /><Text style={ct.small}>{err}</Text><CBtn small kind="ghost" title="Try again" onPress={load} /></CScreen>;
  if (!g) return <CScreen><CHeader title="Group info" /><Text style={ct.small}>Loading…</Text></CScreen>;
  const admin = g.myRole !== 'member'; const owner = g.myRole === 'owner';
  const label = (uid: string) => ({ owner: 'Owner', admin: 'Admin' } as any)[g.roles[uid]] ?? '';
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={g.title} sub={`${g.members.length + 1} members · you're ${g.myRole}`} />
      {admin ? <CCard style={{ marginBottom: 10 }}>
        <CInput label="Group name" value={title} onChangeText={setTitle} maxLength={80} />
        <CInput label="What's this group for?" value={purpose} onChangeText={setPurpose} maxLength={300} multiline />
        <CInput label="House rules (shown to new members)" value={rules} onChangeText={setRules} maxLength={1000} multiline />
        <CToggle label="Only admins can post" value={g.onlyAdminsPost} onChange={v => act(() => call('PATCH', `/conv/${id}/group`, { onlyAdminsPost: v }))} />
        <CToggle label="Only admins can add people" value={g.approval} onChange={v => act(() => call('PATCH', `/conv/${id}/group`, { approval: v }))} />
        {g.slowModeSec !== undefined ? <><Text style={[ct.small, { marginTop: 8 }]}>Slow mode — members wait between messages (admins never wait)</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 6 }}>{([[0, 'Off'], [10, '10 s'], [30, '30 s'], [60, '1 min'], [300, '5 min'], [900, '15 min']] as const).map(([sec, l]) =>
            <CChip key={sec} label={l} active={g.slowModeSec === sec} onPress={() => act(() => call('PATCH', `/conv/${id}/group`, { slowModeSec: sec }), sec ? `Slow mode ${l}` : 'Slow mode off')} />)}</View></> : null}
        <CBtn small title="Save" disabled={busy || !title.trim()} onPress={() => act(() => call('PATCH', `/conv/${id}/group`, { title: title.trim(), purpose, rules }), 'Saved')} />
      </CCard> : g.purpose || g.rules ? <CCard style={{ marginBottom: 10 }}>{g.purpose ? <Text style={ct.small}>{g.purpose}</Text> : null}{g.rules ? <><Text style={[ct.h3, { marginTop: 6 }]}>House rules</Text><Text style={ct.small}>{g.rules}</Text></> : null}</CCard> : null}
      {admin ? <GroupReports id={id} count={g.openReports ?? 0} /> : null}
      <CCard style={{ marginBottom: 10 }}>
        <Text style={[ct.h3, { marginBottom: 6 }]}>Members</Text>
        {(admin || !g.approval) ? <CBtn small kind="ghost" icon="plus" title="Add people" onPress={() => navigation.navigate('NewChat', { addTo: id })} /> : null}
        {g.members.map(m => { const r = g.roles[m.id]; return (
          <CRow key={m.id} title={m.name} sub={[`@${m.handle.replace(/^@/, '')}`, label(m.id)].filter(Boolean).join(' · ')} right={
            <View style={{ flexDirection: 'row', gap: 6 }}>
              {owner ? <CBtn small kind="ghost" title={r === 'admin' ? 'Remove admin' : 'Make admin'} onPress={() => act(() => call('PUT', `/conv/${id}/admins/${m.id}`, { admin: r !== 'admin' }))} /> : null}
              {admin && r !== 'owner' && (owner || r !== 'admin') ? <CBtn small kind="coral" title="Remove" onPress={() => act(() => call('DELETE', `/conv/${id}/members/${m.id}`), 'Removed')} /> : null}
            </View>} />); })}
      </CCard>
      {admin ? <GroupQrPanel cid={id} /> : null}
      {admin ? <CCard style={{ marginBottom: 10 }}>
        <Text style={[ct.h3, { marginBottom: 6 }]}>Linked community</Text>
        <Text style={[ct.small, { marginBottom: 6 }]}>Linking shows the community from this group. Joining the community never adds anyone to this chat.</Text>
        {g.community ? <CRow icon="towns" title={g.community.name} right={<CBtn small kind="ghost" title="Unlink" onPress={() => act(() => call('PUT', `/conv/${id}/community`, { townId: null }))} />} />
          : towns.length ? towns.map(t => <CRow key={t.id} icon="towns" title={t.name} right={<CBtn small kind="ghost" title="Link" onPress={() => act(() => call('PUT', `/conv/${id}/community`, { townId: t.id }), 'Linked')} />} />)
          : <Text style={ct.small}>You don't run a Hood yet.</Text>}
      </CCard> : g.community ? <CCard style={{ marginBottom: 10 }}><CRow icon="towns" title={g.community.name} sub="Linked community" /></CCard> : null}
      {owner && g.members.length ? <CCard style={{ marginBottom: 10 }}>
        <Text style={[ct.h3, { marginBottom: 6 }]}>Hand over the group</Text>
        {g.members.map(m => <CRow key={m.id} title={m.name} right={<CBtn small kind="ghost" title="Make owner" onPress={() => act(() => call('POST', `/conv/${id}/owner`, { uid: m.id }), `${m.name.split(' ')[0]} owns the group now`)} />} />)}
      </CCard> : null}
      <CBtn kind="coral" title="Leave group" disabled={busy} onPress={() => act(async () => { await call('POST', `/conv/${id}/leave`); navigation.navigate('ChatMain'); }, 'You left the group')} />
    </CScreen>{toast}</View>
  );
}

/** Curated #062: messages members reported to this group's admins. The reporter is never shown. */
function GroupReports({ id, count }: { id: string; count: number }) {
  const [rows, setRows] = useState<{ id: string; reason: string; count: number; at: number; message: { text: string; deleted: boolean } | null }[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = () => call<{ reports: any[] }>('GET', `/conv/${id}/group/reports`).then(r => { setRows(r.reports); setErr(null); }).catch(e => setErr(e.message));
  useEffect(() => { if (count) load(); }, [id, count]);
  if (!count && !rows?.length) return null;
  const resolve = (rid: string, action: 'dismiss' | 'remove') => call('POST', `/conv/${id}/group/reports/${rid}/resolve`, { action }).then(load).catch(e => setErr(e.message));
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={[ct.h3, { marginBottom: 6 }]} accessibilityRole="header">Reported messages</Text>
      {err ? <Text style={ct.small} accessibilityRole="alert">{err}</Text> : null}
      {!rows ? <Text style={ct.small}>Loading…</Text> : !rows.length ? <Text style={ct.small}>Nothing to review.</Text> : rows.map(r => (
        <View key={r.id} style={{ paddingVertical: 6 }}>
          <Text style={ct.small}>{r.reason.replace('_', ' ')}{r.count > 1 ? ` · ${r.count} reports` : ''}</Text>
          <Text numberOfLines={3}>{r.message?.deleted ? 'Already removed' : r.message?.text ?? 'Message no longer available'}</Text>
          <View style={{ flexDirection: 'row', gap: 6, marginTop: 4 }}><CChip label="Remove message" onPress={() => resolve(r.id, 'remove')} /><CChip label="Keep" onPress={() => resolve(r.id, 'dismiss')} /></View>
        </View>))}
    </CCard>
  );
}

/** Curated P14 newcomer guide: once per group on this device — what it's for, house rules, and how many pinned messages. */
export function GroupWelcome({ id, pinned, onOpenInfo }: { id: string; pinned: number; onOpenInfo: () => void }) {
  const [g, setG] = useState<{ purpose: string; rules?: string; title: string } | null>(null); const key = `vl.groupWelcome.${id}`;
  useEffect(() => { AsyncStorage.getItem(key).then(seen => { if (!seen && online()) call<any>('GET', `/conv/${id}/group`).then(x => { if (x.purpose || x.rules) setG(x); }).catch(() => {}); }).catch(() => {}); }, [id]);
  if (!g) return null;
  const done = () => { setG(null); AsyncStorage.setItem(key, '1').catch(() => {}); };
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={ct.h3} accessibilityRole="header">Welcome to {g.title}</Text>
      {g.purpose ? <Text style={[ct.small, { marginTop: 4 }]}>{g.purpose}</Text> : null}
      {g.rules ? <><Text style={[ct.small, { fontWeight: '700', marginTop: 8 }]}>House rules</Text><Text style={ct.small}>{g.rules}</Text></> : null}
      {pinned ? <Text style={[ct.small, { marginTop: 8 }]}>{pinned} pinned message{pinned === 1 ? '' : 's'} — tap the pin in the chat to read them.</Text> : null}
      <View style={{ flexDirection: 'row', gap: 8, marginTop: 10 }}><CBtn small title="Got it" onPress={done} /><CBtn small kind="ghost" title="Group info" onPress={onOpenInfo} /></View>
    </CCard>
  );
}
