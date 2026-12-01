// Group info (HGV2-08, #266): settings, members with roles, add / remove / leave, admins, hand-over, linked Hoods community.
// GET/PATCH /conv/{cid}/group, POST/DELETE /conv/{cid}/members, POST /conv/{cid}/leave, PUT /conv/{cid}/admins/{uid},
// POST /conv/{cid}/owner, PUT /conv/{cid}/community. The server enforces every rule; buttons only show what your role allows.
import React, { useEffect, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { View, Text, Share } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, CChip, CRow, CInput, CToggle, CAvatar, useCToast, ct } from '../ui';
import { useConfig } from '../../lib/config';
import { CATEGORIES, catLabel, publicGroupsOn, LABEL_GROUP } from '../../lib/publicGroups';
import { call, online } from '../../lib/api';
import { chat } from '../useChat';
import { CollapsibleSection, SectionsToolbar } from '../../components/Collapsible';
import { GroupQrPanel } from './QrJoin';
import { outsiderRows } from '../../lib/roomOutsiders';

type Member = { id: string; name: string; handle: string; avatar?: string | null };
type G = { id: string; title: string; members: Member[]; myRole: 'owner' | 'admin' | 'member'; roles: Record<string, string>; purpose: string; photo?: string | null;
  onlyAdminsPost: boolean; approval: boolean; slowModeSec?: number; openReports?: number; rules?: string; community: { id: string; name: string } | null; endsAt?: number | null; closed?: boolean ; visibility?: 'private' | 'public'; category?: string | null };

export function GroupInfo({ navigation, route }: any) {
  const id = route?.params?.id; const { toast, show } = useCToast();
  const pubOn = useConfig(x => publicGroupsOn(x.cfg.features));   // R44 #2 (OFF)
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
      <SectionsToolbar hush screen="GroupInfo" />
      <CollapsibleSection hush screen="GroupInfo" id="about" index={1} title="About the group">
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
        {pubOn || g.visibility === 'public' ? <View style={{ marginTop: 8 }}>
          <Text style={ct.tiny}>WHO CAN FIND THIS GROUP</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 6 }}>
            <CChip label="Private · invite only" active={g.visibility !== 'public'} onPress={() => act(() => call('PUT', `/conv/${id}/visibility`, { visibility: 'private' }), 'Now private')} />
            {pubOn ? <CChip label={LABEL_GROUP} active={g.visibility === 'public'} onPress={() => act(() => call('PUT', `/conv/${id}/visibility`, { visibility: 'public', category: g.category ?? 'other' }), 'Anyone can find it now')} /> : null}
          </View>
          {g.visibility === 'public' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{CATEGORIES.map(c => <CChip key={c} label={catLabel(c)} active={g.category === c} onPress={() => act(() => call('PUT', `/conv/${id}/visibility`, { visibility: 'public', category: c }))} />)}</View> : null}
        </View> : null}
      </CCard> : g.purpose || g.rules ? <CCard style={{ marginBottom: 10 }}>{g.purpose ? <Text style={ct.small}>{g.purpose}</Text> : null}{g.rules ? <><Text style={[ct.h3, { marginTop: 6 }]}>House rules</Text><Text style={ct.small}>{g.rules}</Text></> : null}</CCard> : null}
      {admin && g.visibility === 'public' ? <GroupBans cid={id} /> : null}
      {admin ? <GroupReports id={id} count={g.openReports ?? 0} /> : null}
      </CollapsibleSection>
      <CollapsibleSection hush screen="GroupInfo" id="members" index={0} title="Members" summary={g.members.length + 1}>
      <CCard style={{ marginBottom: 10 }}>
        <Text style={[ct.h3, { marginBottom: 6 }]}>Members</Text>
        {(admin || !g.approval) ? <CBtn small kind="ghost" icon="plus" title="Add people" onPress={() => navigation.navigate('NewChat', { addTo: id })} /> : null}
        {g.members.map(m => { const r = g.roles[m.id]; return (
          <CRow key={m.id} title={m.name} sub={[`@${m.handle.replace(/^@/, '')}`, label(m.id)].filter(Boolean).join(' · ')} right={
            <View style={{ flexDirection: 'row', gap: 6 }}>
              {owner ? <CBtn small kind="ghost" title={r === 'admin' ? 'Remove admin' : 'Make admin'} onPress={() => act(() => call('PUT', `/conv/${id}/admins/${m.id}`, { admin: r !== 'admin' }))} /> : null}
              {admin && r !== 'owner' && (owner || r !== 'admin') ? <><CBtn small kind="coral" title="Remove" onPress={() => act(() => call('DELETE', `/conv/${id}/members/${m.id}`), 'Removed')} />{g.visibility === 'public' ? <CBtn small kind="coral" title="Ban" onPress={() => act(() => call('PUT', `/conv/${id}/bans/${m.id}`, { reason: 'admin' }), 'Banned · they can’t come back')} /> : null}</> : null}
            </View>} />); })}
      </CCard>
      </CollapsibleSection>
      <CollapsibleSection hush screen="GroupInfo" id="invite" index={2} title="Invite">
      {admin ? <GroupQrPanel cid={id} /> : null}
      {admin ? <AdmissionCodePanel cid={id} /> : null}
      </CollapsibleSection>
      <CollapsibleSection hush screen="GroupInfo" id="rooms" index={3} title="Rooms & plans">
      {!(g as any).parent ? <RoomsPanel cid={id} members={g.members} admin={admin} navigation={navigation} /> : null}
      <CCard style={{ marginBottom: 10 }}><CRow icon="clock" title="Plans & events" sub="Make a plan, everyone answers Yes / Maybe / No" onPress={() => navigation.navigate('PlanBoard', { convId: id })} /></CCard>
      </CollapsibleSection>
      <CollapsibleSection hush screen="GroupInfo" id="community" index={4} title="Community">
      {admin ? <CCard style={{ marginBottom: 10 }}>
        <Text style={[ct.h3, { marginBottom: 6 }]}>Linked community</Text>
        <Text style={[ct.small, { marginBottom: 6 }]}>Linking shows the community from this group. Joining the community never adds anyone to this chat.</Text>
        {g.community ? <CRow icon="towns" title={g.community.name} right={<CBtn small kind="ghost" title="Unlink" onPress={() => act(() => call('PUT', `/conv/${id}/community`, { townId: null }))} />} />
          : towns.length ? towns.map(t => <CRow key={t.id} icon="towns" title={t.name} right={<CBtn small kind="ghost" title="Link" onPress={() => act(() => call('PUT', `/conv/${id}/community`, { townId: t.id }), 'Linked')} />} />)
          : <Text style={ct.small}>You don't run a Hood yet.</Text>}
      </CCard> : g.community ? <CCard style={{ marginBottom: 10 }}><CRow icon="towns" title={g.community.name} sub="Linked community" /></CCard> : null}
      </CollapsibleSection>
      <CollapsibleSection hush screen="GroupInfo" id="manage" index={5} title="Manage the group">
      {owner && g.members.length ? <CCard style={{ marginBottom: 10 }}>
        <Text style={[ct.h3, { marginBottom: 6 }]}>Hand over the group</Text>
        {g.members.map(m => <CRow key={m.id} title={m.name} right={<CBtn small kind="ghost" title="Make owner" onPress={() => act(() => call('POST', `/conv/${id}/owner`, { uid: m.id }), `${m.name.split(' ')[0]} owns the group now`)} />} />)}
      </CCard> : null}
      {g.closed ? <CCard style={{ marginBottom: 10 }}><Text style={ct.h3}>Wrapped up</Text><Text style={ct.small}>No new messages or members. The history stays readable.</Text>
        {owner ? <CBtn small kind="ghost" title="Reopen" onPress={() => act(() => call('POST', `/conv/${id}/reopen`), 'Reopened')} /> : null}</CCard>
        : admin ? <CCard style={{ marginBottom: 10 }}>
        <Text style={[ct.h3, { marginBottom: 6 }]}>Wrap up</Text>
        <Text style={[ct.small, { marginBottom: 6 }]}>{g.endsAt ? `Closes ${new Date(g.endsAt).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' })}. ` : ''}For trips, events and short projects: closing stops new messages and members and turns off invites.</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
          {[['1 day', 86_400_000], ['1 week', 7 * 86_400_000], ['1 month', 30 * 86_400_000]].map(([l, ms]) => <CBtn key={l as string} small kind="ghost" title={`Close in ${l}`} onPress={() => act(() => call('PUT', `/conv/${id}/wrapup`, { endsAt: Date.now() + (ms as number) }), 'End time set')} />)}
          {g.endsAt ? <CBtn small kind="ghost" title="No end time" onPress={() => act(() => call('PUT', `/conv/${id}/wrapup`, { endsAt: null }))} /> : null}
          <CBtn small kind="coral" title="Wrap up now" onPress={() => act(() => call('POST', `/conv/${id}/close`), 'Group wrapped up')} />
        </View></CCard> : null}
      </CollapsibleSection>
      <CollapsibleSection hush screen="GroupInfo" id="call" index={6} title="Call link">
      <CCard style={{ marginBottom: 10 }}><CRow icon="phone" title="Call link" sub="Members tap it to start or join the group's call — only people in the group can get in"
        onPress={() => Share.share({ message: `Join our call in ${g.title}: vibeloop://open/GroupCall?convId=${id}&media=video` }).catch(() => {})} /></CCard>
      </CollapsibleSection>
      <CBtn kind="coral" title="Leave group" disabled={busy} onPress={() => act(async () => { await call('POST', `/conv/${id}/leave`); navigation.navigate('ChatMain'); }, 'You left the group')} />
    </CScreen>{toast}</View>
  );
}

/** Six-digit admission codes (HGV2-05 scope "group_admission"): admins make one to read out or text. */
export function AdmissionCodePanel({ cid }: { cid: string }) {
  const { toast, show } = useCToast(); const [code, setCode] = useState<{ code: string; expiresAt: number } | null>(null);
  const make = () => call<any>('POST', '/codes', { scope: 'group_admission', targetId: cid, ttlMin: 1440, uses: 1 }).then(setCode).catch(e => show(e.message, true));
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={[ct.h3, { marginBottom: 6 }]}>Admission code</Text>
      <Text style={[ct.small, { marginBottom: 6 }]}>A one-time 6-digit code for one person, valid 24 hours. They open the join link and type the code.</Text>
      {code ? <><Text style={{ fontSize: 30, fontWeight: '800', letterSpacing: 6, textAlign: 'center', marginVertical: 6 }} selectable>{code.code}</Text>
        <Text style={ct.small} selectable>{`vibeloop://open/JoinCode?group=${cid}`}</Text></> : null}
      <CBtn small title={code ? 'Make another' : 'Make a code'} onPress={make} />
      {toast}
    </CCard>
  );
}

/** Enter a group admission code (link: vibeloop://open/JoinCode?group=<id>). */
export function JoinCode({ navigation, route }: any) {
  const { toast, show } = useCToast(); const [group, setGroup] = useState<string>(route?.params?.group ?? ''); const [code, setCode] = useState(''); const [busy, setBusy] = useState(false);
  const go = async () => {
    setBusy(true);
    try { const r = await call<any>('POST', '/codes/redeem', { scope: 'group_admission', targetId: group.trim(), code: code.trim() }); await chat.loadAll(); navigation.replace('ChatRoom', { id: r.grant.convId }); }
    catch (e: any) { show(e.message, true); } finally { setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title="Join with a code" sub="Ask a group admin for a 6-digit code" />
      {!route?.params?.group ? <CInput label="Group link or id" value={group} onChangeText={t => setGroup(t.replace(/.*group=/, ''))} autoCapitalize="none" /> : null}
      <CInput label="6-digit code" value={code} onChangeText={t => setCode(t.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad" />
      <CBtn title={busy ? 'Checking…' : 'Join'} disabled={busy || code.length !== 6 || !group.trim()} onPress={go} />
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
  const [sure, setSure] = useState<string | null>(null);   // removing someone takes a second tap
  const removeOutsider = (path: string) => call('DELETE', path).then(() => { show('Removed from the room'); load(); }).catch(e => show(e.message, true)).finally(() => setSure(null));
  if (!rooms.length && !admin) return null;
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={[ct.h3, { marginBottom: 6 }]}>Rooms</Text>
      {rooms.map(r => <CRow key={r.id} icon="chats" title={r.title} sub={`${r.members} members${r.joined ? '' : ' · not in it'}`} onPress={() => enter(r)} />)}
      {admin ? outsiderRows(rooms).map(o => <CRow key={o.key} icon="user" title={o.title} sub={o.sub} right={o.path ? <CBtn small kind="coral" title={sure === o.key ? 'Tap again to remove' : 'Remove from room'} onPress={() => { if (o.path) sure === o.key ? removeOutsider(o.path) : setSure(o.key); }} /> : undefined} />) : null}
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

/** R44 #2: people banned from a public group chat (owner/admin). A ban removes them and stops re-adding, requests and codes. */
export function GroupBans({ cid }: { cid: string }) {
  const [rows, setRows] = useState<{ userId: string; name?: string; reason?: string; at?: number }[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => call<any>('GET', `/conv/${cid}/bans`).then(r => setRows(Array.isArray(r) ? r : r?.items ?? [])).catch(e => setErr(e.message));
  useEffect(() => { load(); }, [cid]);
  if (!rows?.length && !err) return null;
  return <CCard style={{ marginBottom: 10 }}><Text style={[ct.h3, { marginBottom: 6 }]}>Banned</Text>{err ? <Text style={ct.small}>{err}</Text> : null}
    {(rows ?? []).map(b => <CRow key={b.userId} icon="user" title={b.name || 'Someone'} sub={b.reason ?? ''} right={<CBtn small kind="ghost" title="Unban" onPress={() => call('DELETE', `/conv/${cid}/bans/${b.userId}`).then(load).catch(e => setErr(e.message))} />} />)}</CCard>;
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
