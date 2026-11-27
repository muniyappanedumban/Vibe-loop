// Group info (HGV2-08, #266): settings, members with roles, add / remove / leave, admins, hand-over, linked Hoods community.
// GET/PATCH /conv/{cid}/group, POST/DELETE /conv/{cid}/members, POST /conv/{cid}/leave, PUT /conv/{cid}/admins/{uid},
// POST /conv/{cid}/owner, PUT /conv/{cid}/community. The server enforces every rule; buttons only show what your role allows.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, CRow, CInput, CToggle, CAvatar, useCToast, ct } from '../ui';
import { call, online } from '../../lib/api';
import { chat } from '../useChat';

type Member = { id: string; name: string; handle: string; avatar?: string | null };
type G = { id: string; title: string; members: Member[]; myRole: 'owner' | 'admin' | 'member'; roles: Record<string, string>; purpose: string; photo?: string | null;
  onlyAdminsPost: boolean; approval: boolean; community: { id: string; name: string } | null };

export function GroupInfo({ navigation, route }: any) {
  const id = route?.params?.id; const { toast, show } = useCToast();
  const [g, setG] = useState<G | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [title, setTitle] = useState(''); const [purpose, setPurpose] = useState(''); const [towns, setTowns] = useState<{ id: string; name: string; role?: string }[]>([]);
  const load = () => { if (!online()) { setErr('Group info needs a connection.'); return; } setErr(null);
    call<G>('GET', `/conv/${id}/group`).then(x => { setG(x); setTitle(x.title); setPurpose(x.purpose); }).catch(e => setErr(e.message)); };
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
        <CToggle label="Only admins can post" value={g.onlyAdminsPost} onChange={v => act(() => call('PATCH', `/conv/${id}/group`, { onlyAdminsPost: v }))} />
        <CToggle label="Only admins can add people" value={g.approval} onChange={v => act(() => call('PATCH', `/conv/${id}/group`, { approval: v }))} />
        <CBtn small title="Save" disabled={busy || !title.trim()} onPress={() => act(() => call('PATCH', `/conv/${id}/group`, { title: title.trim(), purpose }), 'Saved')} />
      </CCard> : g.purpose ? <CCard style={{ marginBottom: 10 }}><Text style={ct.small}>{g.purpose}</Text></CCard> : null}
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
      {!(g as any).parent ? <RoomsPanel cid={id} members={g.members} admin={admin} navigation={navigation} /> : null}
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

/** Rooms inside a group (HGV2-11): list, open, and (admins) make a room from group members. */
export function RoomsPanel({ cid, members, admin, navigation }: { cid: string; members: Member[]; admin: boolean; navigation: any }) {
  const { toast, show } = useCToast(); const [rooms, setRooms] = useState<any[]>([]); const [title, setTitle] = useState(''); const [pick, setPick] = useState<string[]>([]); const [making, setMaking] = useState(false);
  const load = () => call<any[]>('GET', `/conv/${cid}/rooms`).then(setRooms).catch(() => setRooms([]));
  useEffect(() => { load(); }, [cid]);
  const make = () => call<any>('POST', `/conv/${cid}/rooms`, { title: title.trim(), members: pick }).then(r => { setMaking(false); setTitle(''); setPick([]); chat.loadAll(); navigation.navigate('ChatRoom', { id: r.id }); }).catch(e => show(e.message, true));
  const enter = (r: any) => (r.joined ? Promise.resolve() : call('POST', `/conv/${cid}/rooms/${r.id}/join`)).then(() => { chat.loadAll(); navigation.navigate('ChatRoom', { id: r.id }); }).catch(e => show(e.message, true));
  if (!rooms.length && !admin) return null;
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={[ct.h3, { marginBottom: 6 }]}>Rooms</Text>
      {rooms.map(r => <CRow key={r.id} icon="chats" title={r.title} sub={`${r.members} members${r.joined ? '' : ' · not in it'}`} onPress={() => enter(r)} />)}
      {!rooms.length ? <Text style={ct.small}>Split the group into smaller rooms — only group members can be in them.</Text> : null}
      {admin && !making ? <CBtn small kind="ghost" icon="plus" title="New room" onPress={() => setMaking(true)} /> : null}
      {making ? <View style={{ marginTop: 8 }}>
        <CInput label="Room name" value={title} onChangeText={setTitle} maxLength={80} />
        {members.map(m => <CToggle key={m.id} label={m.name} value={pick.includes(m.id)} onChange={v => setPick(p => v ? [...p, m.id] : p.filter(x => x !== m.id))} />)}
        <CBtn small title="Make room" disabled={!title.trim()} onPress={make} />
      </View> : null}
      {toast}
    </CCard>
  );
}
