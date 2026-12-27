// Group info (HGV2-08, #266): settings, members with roles, add / remove / leave, admins, hand-over, linked Hoods community.
// GET/PATCH /conv/{cid}/group, POST/DELETE /conv/{cid}/members, POST /conv/{cid}/leave, PUT /conv/{cid}/admins/{uid},
// POST /conv/{cid}/owner, PUT /conv/{cid}/community. The server enforces every rule; buttons only show what your role allows.
import { sayWith } from '../../lib/sayWith';
import { many } from '../../lib/plural';
import { useUnsavedGuard } from '../../lib/unsaved';
import { vfs, vsp } from '../../theme/tokens';
import { HistoryCard } from '../PaperAndMore';
import { HandOver, OfferCard, type OwnerOffer } from '../GroupOwner';
import { t as $t } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import { keepTyped } from '../../lib/smallRules';
import React, { useEffect, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { withVault } from '../../components/VaultGate';
import { View, Text, Share } from 'react-native';
import { GroupExtrasCard } from '../cat10kCards'; import { GroupLog, GroupStoryCard } from '../ChatParts';
import { GroupPlanRow } from '../../ideas/Hooks';
import { GroupStickers } from '../GroupStickers';  // CAT10K M029/M030 extras
import { TopicsCard, RolesCard, AutomodCard, BotsCard, VoiceRoomCard, BoostNicknameCard } from '../CommunityCards';  // R164 (each OFF until its switch)
import { KINDS, kindName, type GroupKind } from '../groupKinds';
import { CScreen, CHeader, CCard, CBtn, CChip, CRow, CInput, CToggleRow, CAvatar, useCToast, ct } from '../ui';
import { LoadState } from '../../components/UI';
import { CC } from '../theme';
import { useConfig } from '../../lib/config';
import { CATEGORIES, catLabel, publicGroupsOn, LABEL_GROUP } from '../../lib/publicGroups';
import { call, online, useSession } from '../../lib/api';
import { MEMBER_PAGE, joined, memberPage, memberTotal, memberWords, partOfMembers } from '../groupMembers';
import { Ev } from '../../lib/motionEvent';
import { chat, useChat } from '../useChat';
import { GroupCare } from '../../handy/live/Group';
import { CollapsibleSection, SectionsToolbar } from '../../components/Collapsible';
import { EveryoneCard } from '../ChatExtras';
import { GroupQrPanel } from './QrJoin';
import { RoomThemePicker } from '../RoomThemePicker';
import { GroupPermsCard } from '../GroupPerms';
import { GroupDoors } from '../../components/engines/live27/crowd';      // live engines, 26 Dec (each OFF)
import { outsiderRows } from '../../lib/roomOutsiders';
import { dateTime } from '../../lib/locale';
import { HandyRow } from '../../handy/Row';

type Member = { id: string; name: string; handle: string; avatar?: string | null };
type G = { id: string; title: string; members: Member[]; memberCount?: number; myRole: 'owner' | 'admin' | 'member'; roles: Record<string, string>; purpose: string; photo?: string | null;
  onlyAdminsPost: boolean; onlyAdminsMedia?: boolean; approval: boolean; slowModeSec?: number; openReports?: number; rules?: string; community: { id: string; name: string } | null; endsAt?: number | null; closed?: boolean; historyDays?: number; visibility?: 'private' | 'public'; category?: string | null; ownerOffer?: OwnerOffer;
  kind?: GroupKind; canPost?: boolean; canAdd?: boolean; viewOnce?: boolean; posters?: string[]; adders?: string[] };

function GroupInfoScreen({ navigation, route }: any) {
  const id = route?.params?.id; const { toast, show } = useCToast();
  const pubOn = useConfig(x => publicGroupsOn(x.cfg.features));   // R44 #2 (OFF)
  const nearOn = useConfig(x => (x.cfg.features as any)?.groupsNearMe === true); const [pst, setPst] = useState(''); const [pcity, setPcity] = useState('');   // groups near me (21 Dec, OFF)
  const teamOn = useConfig(x => (x.cfg.features as any).teamSpaces === true);
  const kindsOn = useConfig(x => (x.cfg.features as any).groupKinds === true);
  const hypeOn = useConfig(x => (x.cfg.features as any).hypeCircle === true && (x.cfg.features as any).post2chat === true);   // L731 Hype Circle (OFF)
  const [hype, setHype] = useState<string | null>(null);
  useEffect(() => { if (hypeOn && online()) call<{ convId: string | null }>('GET', '/me/hype-circle').then(r => setHype(r.convId)).catch(() => {}); }, [hypeOn]);   // R132 screen 55 (OFF); the server refuses the photo
  const [g, setG] = useState<G | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const given = React.useRef<G | null>(null);   // what the boxes were last filled with
  const [title, setTitle] = useState(''); const [purpose, setPurpose] = useState(''); const [rules, setRules] = useState(''); const [towns, setTowns] = useState<{ id: string; name: string; role?: string }[] | null>(null), [noTowns, setNoTowns] = useState<string | null>(null);
  const load = () => { if (!online()) { setErr('Group info needs a connection.'); return; } setErr(null);
    call<G>('GET', `/conv/${id}/group?memberLimit=${MEMBER_PAGE}`).then(x => { setG(x); const was = given.current; given.current = x;
      setTitle(t => keepTyped(t, was?.title, x.title)); setPurpose(t => keepTyped(t, was?.purpose, x.purpose)); setRules(t => keepTyped(t, was ? was.rules ?? '' : undefined, x.rules ?? '')); }).catch(e => setErr(e.message)); };
  // R164: the other members of a big group, a page at a time or by name. They stay in `extra`, so the parts below (rooms, roles, hand over) can pick them too.
  const [extra, setExtra] = useState<Member[]>([]); const [find, setFind] = useState(''); const [seeking, setSeeking] = useState(false); const after = React.useRef(''); const me = useSession(s => s.activeId);
  useEffect(() => { setExtra([]); after.current = ''; }, [id]);
  const nextPeople = async () => { if (!g || seeking) return; setSeeking(true); const known = [...g.members, ...extra]; let all = known;
    try { while (all.length === known.length) { const p = await memberPage(id, after.current); all = joined(all, (p.users ?? []) as Member[], me); if (!p.next) { after.current = ''; break; } after.current = p.next; } setExtra(all.slice(g.members.length)); }
    catch (e: any) { show(e.message, true); } finally { setSeeking(false); } };
  useEffect(() => { const q = find.trim(); if (!q || !g || !partOfMembers(g)) return; let live = true; setSeeking(true);
    const t = setTimeout(() => memberPage(id, '', q).then(p => { if (live) setExtra(x => joined(x, (p.users ?? []) as Member[], me)); }).catch(e => live && show(e.message, true)).finally(() => live && setSeeking(false)), 300);
    return () => { live = false; clearTimeout(t); setSeeking(false); }; }, [find]);
  usePulled(() => load());
  useEffect(load, [id]);
  const readTowns = () => { if (!g || g.myRole === 'member') return; setNoTowns(null); call<any[]>('GET', '/towns').then(xs => setTowns(xs.filter(t => ['owner', 'admin'].includes(t.myRole ?? t.role)))).catch((e: any) => setNoTowns(e?.message || $t('app.ux6.load_failed', "Couldn't load this. Try again."))); };
  useEffect(readTowns, [g?.myRole]);
  useUnsavedGuard(navigation, !!g && (title.trim() !== (g.title ?? '').trim() || purpose !== (g.purpose ?? '') || rules !== (g.rules ?? '')));   // typed name, purpose or rules not saved yet: leaving asks first
  const act = async (fn: () => Promise<any>, ok?: string) => { setBusy(true); try { const r = await fn(); if (r && r.id) setG(r); if (ok) show(ok); chat.loadAll?.(); } catch (e: any) { show(e.message, true); } finally { setBusy(false); } };
  const actOwner = (path: string, body: object, ok?: (r: any) => string) => { act(async () => { const r = await call<any>('POST', `/conv/${id}/${path}`, body); if (ok) show(ok(r)); return r; }); };
  if (err) return <CScreen><CHeader title={$t("app.chat.screens.GroupInfo.group_info", "Group info")} /><Text style={ct.small}>{err}</Text><CBtn small kind="ghost" title={$t("app.chat.screens.GroupInfo.try_again", "Try again")} onPress={load} /></CScreen>;
  if (!g) return <CScreen><CHeader title={$t("app.chat.screens.GroupInfo.group_info", "Group info")} /><Text style={ct.small}>{$t("app.chat.screens.GroupInfo.loading", "Loading…")}</Text></CScreen>;
  const admin = g.myRole !== 'member'; const owner = g.myRole === 'owner';
  const label = (uid: string) => ({ owner: 'Owner', admin: 'Admin' } as any)[g.roles[uid]] ?? '';
  const total = memberTotal(g), part = partOfMembers(g), people = part ? joined(g.members, extra, me) : g.members;   // a big group (R164): its first members, then those asked for below
  const plain = people.filter(m => (g.roles[m.id] ?? 'member') === 'member'), hits = find.trim().toLowerCase().replace(/^@/, '');
  const listed = part && hits ? people.filter(m => `${m.name} ${m.handle}`.toLowerCase().includes(hits)) : people;
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={g.title} sub={`${memberWords(total)} · you're ${g.myRole}`} />
      <OfferCard offer={g.ownerOffer} owner={owner} members={people} act={actOwner} busy={busy} />
      <GroupCare msgs={(useChat.getState().msgs[id] ?? []) as any} about={`${g.title} ${g.purpose ?? ''}`} admin={admin} navigation={navigation} />{/* Handy answers (OFF) */}
      <SectionsToolbar hush screen="GroupInfo" />
      <CollapsibleSection hush screen="GroupInfo" id="about" index={1} title={$t("app.chat.screens.GroupInfo.about_the_group", "About the group")}>
      {admin ? <CCard style={{ marginBottom: 10 }}>
        <CInput label={$t("app.chat.screens.GroupInfo.group_name", "Group name")} value={title} onChangeText={setTitle} maxLength={80} />
        <CInput label={$t("app.chat.screens.GroupInfo.what_s_this_group_for", "What's this group for?")} value={purpose} onChangeText={setPurpose} maxLength={300} multiline />
        <CInput label={$t("app.chat.screens.GroupInfo.house_rules_shown_to_new_members", "House rules (shown to new members)")} value={rules} onChangeText={setRules} maxLength={1000} multiline />
        <CToggleRow label={$t("app.chat.screens.GroupInfo.only_admins_can_post", "Only admins can post")} value={g.onlyAdminsPost} onChange={v => act(() => call('PATCH', `/conv/${id}/group`, { onlyAdminsPost: v }))} />
        {teamOn && g.onlyAdminsMedia !== undefined ? <CToggleRow label={$t("app.chat.screens.GroupInfo.only_captains_share_media", "Only admins can share photos and videos")} value={g.onlyAdminsMedia} onChange={v => act(() => call('PATCH', `/conv/${id}/group`, { onlyAdminsMedia: v }))} /> : null}
        <CToggleRow label={$t("app.chat.screens.GroupInfo.only_admins_can_add_people", "Only admins can add people")} value={g.approval} onChange={v => act(() => call('PATCH', `/conv/${id}/group`, { approval: v }))} />
        {kindsOn ? <><Text style={[ct.small, { marginTop: 8 }]}>{$t("app.chat.groupKinds.what", "What is this group?")}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 6 }}>{KINDS.map(k => <CChip key={k} label={kindName(k, $t)} active={g.kind === k} onPress={() => act(() => call('PATCH', `/conv/${id}/group`, { kind: g.kind === k ? '' : k }))} />)}</View></> : null}
        <GroupPermsCard g={{ ...g, members: people }} busy={busy} patch={b => { act(() => call('PATCH', `/conv/${id}/group`, b)); }} />
        {g.slowModeSec !== undefined ? <><Text style={[ct.small, { marginTop: 8 }]}>{$t("app.chat.screens.GroupInfo.slow_mode_members_wait_between_messages_", "Slow mode — members wait between messages (admins never wait)")}</Text>
          <Ev motionKey="hush.group_slow_mode" kind="pop" trigger={g.slowModeSec}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 6 }}>{([[0, 'Off'], [10, '10 s'], [30, '30 s'], [60, '1 min'], [300, '5 min'], [900, '15 min']] as const).map(([sec, l]) =>
            <CChip key={sec} label={l} active={g.slowModeSec === sec} onPress={() => act(() => call('PATCH', `/conv/${id}/group`, { slowModeSec: sec }), sec ? `Slow mode ${l}` : 'Slow mode off')} />)}</View></Ev></> : null}
        <CBtn small title={$t("app.chat.screens.GroupInfo.save", "Save")} disabled={busy || !title.trim()} onPress={() => act(() => call('PATCH', `/conv/${id}/group`, { title: title.trim(), purpose, rules }), 'Saved')} />
        {pubOn || g.visibility === 'public' ? <View style={{ marginTop: 8 }}>
          <Text style={ct.tiny}>{$t("app.chat.screens.GroupInfo.who_can_find_this_group", "WHO CAN FIND THIS GROUP")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 6 }}>
            <CChip label={$t("app.chat.screens.GroupInfo.private_invite_only", "Private · invite only")} active={g.visibility !== 'public'} onPress={() => act(() => call('PUT', `/conv/${id}/visibility`, { visibility: 'private' }), 'Now private')} />
            {pubOn ? <CChip label={LABEL_GROUP} active={g.visibility === 'public'} onPress={() => act(() => call('PUT', `/conv/${id}/visibility`, { visibility: 'public', category: g.category ?? 'other' }), 'Anyone can find it now')} /> : null}
          </View>
          {g.visibility === 'public' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{CATEGORIES.map(c => <CChip key={c} label={catLabel(c)} active={g.category === c} onPress={() => act(() => call('PUT', `/conv/${id}/visibility`, { visibility: 'public', category: c }))} />)}</View> : null}
          {g.visibility === 'public' && nearOn ? <View><CInput label={$t('app.chat.screens.GroupInfo.state', 'State code (e.g. TN)')} value={pst} onChangeText={setPst} maxLength={2} /><CInput label={$t('app.chat.screens.GroupInfo.city', 'City')} value={pcity} onChangeText={setPcity} maxLength={40} />
            <CBtn small title={$t('app.chat.screens.GroupInfo.save_place', 'Save the place')} disabled={busy || pst.trim().length !== 2} onPress={() => act(() => call('PUT', `/conv/${id}/visibility`, { visibility: 'public', category: g.category, state: pst.trim(), ...(pcity.trim() ? { city: pcity.trim() } : {}) }))} /></View> : null}
        </View> : null}
      </CCard> : g.purpose || g.rules ? <CCard style={{ marginBottom: 10 }}>{g.purpose ? <Text style={ct.small}>{g.purpose}</Text> : null}{g.rules ? <><Text style={[ct.h3, { marginTop: 6 }]}>{$t("app.chat.screens.GroupInfo.house_rules", "House rules")}</Text><Text style={ct.small}>{g.rules}</Text></> : null}</CCard> : null}
      {!admin && teamOn && g.onlyAdminsMedia ? <Text style={[ct.small, { marginBottom: 10 }]}>{$t("app.chat.screens.GroupInfo.captains_share_media", "Only captains can share photos and videos here.")}</Text> : null}
      {admin ? <RoomThemePicker cid={id} theme={(g as any).theme} onDone={load} show={show} /> : null}
      {admin && g.visibility === 'public' ? <GroupBans cid={id} /> : null}
      {admin ? <GroupReports id={id} count={g.openReports ?? 0} /> : null}
      </CollapsibleSection>
      <GroupDoors cid={id} members={people} />
      <CollapsibleSection hush screen="GroupInfo" id="members" index={0} title={$t("app.chat.screens.GroupInfo.members", "Members")} summary={total}>
      <CCard style={{ marginBottom: 10 }}>
        <Text style={[ct.h3, { marginBottom: 6 }]}>{$t("app.chat.screens.GroupInfo.members", "Members")}</Text>
        {(g.canAdd ?? (admin || !g.approval)) ? <CBtn small kind="ghost" icon="plus" title={$t("app.chat.screens.GroupInfo.add_people", "Add people")} onPress={() => navigation.navigate('NewChat', { addTo: id })} /> : null}
        {part ? <CInput label={$t('app.chat.screens.GroupInfo.find_member', 'Find somebody in this group')} value={find} onChangeText={setFind} maxLength={40} /> : null}
        {listed.map(m => { const r = g.roles[m.id] ?? 'member'; return (
          <CRow key={m.id} title={m.name} sub={[`@${m.handle.replace(/^@/, '')}`, label(m.id)].filter(Boolean).join(' · ')} right={
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'flex-end', maxWidth: '60%', gap: 6 }}>
              {owner ? <CBtn small kind="ghost" title={r === 'admin' ? 'Remove admin' : 'Make admin'} onPress={() => act(() => call('PUT', `/conv/${id}/admins/${m.id}`, { admin: r !== 'admin' }))} /> : null}
              {admin && r !== 'owner' && (owner || r !== 'admin') ? <><CBtn small kind="coral" title={$t("app.chat.screens.GroupInfo.remove", "Remove")} onPress={() => act(() => call('DELETE', `/conv/${id}/members/${m.id}`), 'Removed')} />{g.visibility === 'public' ? <CBtn small kind="coral" title={$t("app.chat.screens.GroupInfo.ban", "Ban")} onPress={() => act(() => call('PUT', `/conv/${id}/bans/${m.id}`, { reason: 'admin' }), 'Banned · they can’t come back')} /> : null}</> : null}
            </View>} />); })}
        {part && hits && !listed.length && !seeking ? <Text style={ct.small}>{$t('app.chat.screens.GroupInfo.nobody_found', 'Nobody in this group by that name')}</Text> : null}
        {part && !hits && people.length + 1 < total ? <CBtn small kind="ghost" title={seeking ? $t('app.chat.screens.GroupInfo.loading', 'Loading…') : $t('app.chat.screens.GroupInfo.show_more_people', 'Show more people')} disabled={seeking} onPress={nextPeople} /> : null}
      </CCard>
      </CollapsibleSection>
      <CollapsibleSection hush screen="GroupInfo" id="invite" index={2} title={$t("app.chat.screens.GroupInfo.invite", "Invite")}>
      {admin ? <GroupQrPanel cid={id} /> : null}
      {admin ? <AdmissionCodePanel cid={id} /> : null}
      </CollapsibleSection>
      <CollapsibleSection hush screen="GroupInfo" id="rooms" index={3} title={$t("app.chat.screens.GroupInfo.rooms_plans", "Rooms & plans")}>
      {!(g as any).parent ? <RoomsPanel cid={id} members={people} admin={admin} navigation={navigation} /> : null}
      <CCard style={{ marginBottom: 10 }}><CRow icon="clock" title={$t("app.chat.screens.GroupInfo.plans_events", "Plans & events")} sub={$t("app.chat.screens.GroupInfo.make_a_plan_everyone_answers_yes_maybe_n", "Make a plan, everyone answers Yes / Maybe / No")} onPress={() => navigation.navigate('PlanBoard', { convId: id })} /></CCard>
      <GroupPlanRow cid={id} navigation={navigation} />{/* ideas26 #4 (chatPlan, OFF) */}
      <GroupExtrasCard cid={id} members={plain} admin={admin} show={show} />
      <GroupLog cid={id} members={people} admin={admin} />
      <GroupStoryCard cid={id} show={show} open={sid => navigation.navigate('BlinkChain', { id: sid })} />
      <GroupStickers cid={id} />{/* L736 Inside Joke: built but never shown; draws nothing while groupStickers is off */}
      <TopicsCard cid={id} admin={admin} show={show} open={tp => navigation.navigate('GroupThread', { convId: id, topic: tp, title: g.title })} />
      <VoiceRoomCard cid={id} admin={admin} show={show} join={callId => navigation.navigate('GroupCall', { convId: id, callId, media: 'audio', title: g.title })} />
      <RolesCard cid={id} admin={admin} members={plain} show={show} />
      <AutomodCard cid={id} admin={admin} show={show} />
      <BotsCard cid={id} admin={admin} show={show} />
      <BoostNicknameCard cid={id} show={show} />
      </CollapsibleSection>
      <CollapsibleSection hush screen="GroupInfo" id="community" index={4} title={$t("app.chat.screens.GroupInfo.community", "Community")}>
      {admin ? <CCard style={{ marginBottom: 10 }}>
        <Text style={[ct.h3, { marginBottom: 6 }]}>{$t("app.chat.screens.GroupInfo.linked_community", "Linked community")}</Text>
        <Text style={[ct.small, { marginBottom: 6 }]}>{$t("app.chat.screens.GroupInfo.linking_shows_the_community_from_this_gr", "Linking shows the community from this group. Joining the community never adds anyone to this chat.")}</Text>
        {g.community ? <CRow icon="towns" title={g.community.name} right={<CBtn small kind="ghost" title={$t("app.chat.screens.GroupInfo.unlink", "Unlink")} onPress={() => act(() => call('PUT', `/conv/${id}/community`, { townId: null }))} />} />
          : !towns ? <LoadState loading={!noTowns} err={noTowns} onRetry={readTowns} /> : towns.length ? towns.map(t => <CRow key={t.id} icon="towns" title={t.name} right={<CBtn small kind="ghost" title={$t("app.chat.screens.GroupInfo.link", "Link")} onPress={() => act(() => call('PUT', `/conv/${id}/community`, { townId: t.id }), 'Linked')} />} />)
          : <Text style={ct.small}>{$t("app.chat.screens.GroupInfo.you_don_t_run_a_hood_yet", "You don't run a Hood yet.")}</Text>}
      </CCard> : g.community ? <CCard style={{ marginBottom: 10 }}><CRow icon="towns" title={g.community.name} sub={$t("app.chat.screens.GroupInfo.linked_community", "Linked community")} /></CCard> : null}
      </CollapsibleSection>
      <CollapsibleSection hush screen="GroupInfo" id="manage" index={5} title={$t("app.chat.screens.GroupInfo.manage_the_group", "Manage the group")}>
      <EveryoneCard id={id} admin={admin} />
      <HistoryCard id={id} admin={admin} />
      {owner && hypeOn ? <CCard style={{ marginBottom: 10 }}>
        <Text style={ct.h3}>{$t("app.chat.screens.GroupInfo.hype_title", "Hype Circle")}</Text>
        <Text style={ct.small}>{hype === id ? $t("app.chat.screens.GroupInfo.hype_on", "Your new public Drops come to this group as cards, up to 5 a day.") : $t("app.chat.screens.GroupInfo.hype_off", "Send your new public Drops to this group as cards, up to 5 a day. Only for a group with nobody under 18.")}</Text>
        <CBtn small kind={hype === id ? 'ghost' : undefined} title={hype === id ? $t("app.chat.screens.GroupInfo.hype_stop", "Stop") : $t("app.chat.screens.GroupInfo.hype_start", "Make this my Hype Circle")} disabled={busy}
          onPress={() => act(async () => { if (hype === id) { await call('DELETE', '/me/hype-circle'); setHype(null); } else { const r = await call<{ convId: string }>('PUT', '/me/hype-circle', { convId: id }); setHype(r.convId); } })} />
      </CCard> : null}
      {owner && g.members.length ? <CCard style={{ marginBottom: 10 }}>
        <Text style={[ct.h3, { marginBottom: 6 }]}>{$t("app.chat.screens.GroupInfo.hand_over_the_group", "Hand over the group")}</Text>
        <HandOver members={people} act={actOwner} busy={busy} />
      </CCard> : null}
      {g.closed ? <CCard style={{ marginBottom: 10 }}><Text style={ct.h3}>{$t("app.chat.screens.GroupInfo.wrapped_up", "Wrapped up")}</Text><Text style={ct.small}>{g.historyDays ? `${$t("app.chat.screens.GroupInfo.no_new", "No new messages or members.")} ${$t("app.chat.screens.GroupInfo.history_days", "Its messages can be deleted {n} days after the end.").replace('{n}', String(g.historyDays))}` : $t("app.chat.screens.GroupInfo.no_new_messages_or_members_the_history_s", "No new messages or members. The history stays readable.")}</Text>
        {owner ? <CBtn small kind="ghost" title={$t("app.chat.screens.GroupInfo.reopen", "Reopen")} onPress={() => act(() => call('POST', `/conv/${id}/reopen`), 'Reopened')} /> : null}</CCard>
        : admin ? <CCard style={{ marginBottom: 10 }}>
        <Text style={[ct.h3, { marginBottom: 6 }]}>{$t("app.chat.screens.GroupInfo.wrap_up", "Wrap up")}</Text>
        <Text style={[ct.small, { marginBottom: 6 }]}>{g.endsAt ? `Closes ${dateTime(new Date(g.endsAt), { dateStyle: 'medium', timeStyle: 'short' })}. ` : ''}{$t("app.chat.screens.GroupInfo.for_trips_events_and_short_projects_clos", "For trips, events and short projects: closing stops new messages and members and turns off invites.")}{g.historyDays ? ` ${$t("app.chat.screens.GroupInfo.history_days", "Its messages can be deleted {n} days after the end.").replace('{n}', String(g.historyDays))}` : ''}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
          {[['1 day', 86_400_000], ['1 week', 7 * 86_400_000], ['1 month', 30 * 86_400_000]].map(([l, ms]) => <CBtn key={l as string} small kind="ghost" title={`Close in ${l}`} onPress={() => act(() => call('PUT', `/conv/${id}/wrapup`, { endsAt: Date.now() + (ms as number) }), 'End time set')} />)}
          {g.endsAt ? <CBtn small kind="ghost" title={$t("app.chat.screens.GroupInfo.no_end_time", "No end time")} onPress={() => act(() => call('PUT', `/conv/${id}/wrapup`, { endsAt: null }))} /> : null}
          <CBtn small kind="coral" title={$t("app.chat.screens.GroupInfo.wrap_up_now", "Wrap up now")} onPress={() => act(() => call('POST', `/conv/${id}/close`), 'Group wrapped up')} />
        </View></CCard> : null}
      </CollapsibleSection>
      <CollapsibleSection hush screen="GroupInfo" id="call" index={6} title={$t("app.chat.screens.GroupInfo.call_link", "Call link")}>
      <CCard style={{ marginBottom: 10 }}><CRow icon="phone" title={$t("app.chat.screens.GroupInfo.call_link", "Call link")} sub={$t("app.chat.screens.GroupInfo.tells_members_how_to_join", "Tells members how to start or join the group's call. Only people in the group can get in")}
        onPress={() => Share.share({ message: `Join our call in ${g.title}: open the group in LoopVib Hush and tap the call button.` }).catch(() => {})} /></CCard>
      </CollapsibleSection>
      <CBtn kind="coral" title={$t("app.chat.screens.GroupInfo.leave_group", "Leave group")} disabled={busy} onPress={() => act(async () => { await call('POST', `/conv/${id}/leave`); navigation.navigate('ChatMain'); }, 'You left the group')} />
      <HandyRow sec="group" ids={['how-many-will-come', 'seating-planner', 'common-ground']} navigation={navigation} />
    </CScreen>{toast}</View>
  );
}
export const GroupInfo = withVault('GroupInfo', GroupInfoScreen);

/** Six-digit admission codes (HGV2-05 scope "group_admission"): admins make one to read out or text. */
export function AdmissionCodePanel({ cid }: { cid: string }) {
  const { toast, show } = useCToast(); const [code, setCode] = useState<{ code: string; expiresAt: number } | null>(null);
  const make = () => call<any>('POST', '/codes', { scope: 'group_admission', targetId: cid, ttlMin: 1440, uses: 1 }).then(setCode).catch(e => show(e.message, true));
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={[ct.h3, { marginBottom: 6 }]}>{$t("app.chat.screens.GroupInfo.admission_code", "Admission code")}</Text>
      <Text style={[ct.small, { marginBottom: 6 }]}>{$t("app.chat.screens.GroupInfo.a_one_time_6_digit_code_for_one_person_v", "A one-time 6-digit code for one person, valid 24 hours. They open the join link and type the code.")}</Text>
      {code ? <><Text style={{ color: CC.ink, fontSize: vfs(30), fontWeight: '800', letterSpacing: 6, textAlign: 'center', marginVertical: 6 }} selectable>{code.code}</Text>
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
      <CHeader title={$t("app.chat.screens.GroupInfo.join_with_a_code", "Join with a code")} sub={$t("app.chat.screens.GroupInfo.ask_a_group_admin_for_a_6_digit_code", "Ask a group admin for a 6-digit code")} />
      {!route?.params?.group ? <CInput label={$t("app.chat.screens.GroupInfo.group_link_or_id", "Group link or id")} value={group} onChangeText={t => setGroup(t.replace(/.*group=/, ''))} autoCapitalize="none" /> : null}
      <CInput label="6-digit code" value={code} onChangeText={t => setCode(t.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad" />
      <CBtn title={busy ? 'Checking…' : 'Join'} disabled={busy || code.length !== 6 || !group.trim()} onPress={go} />
    </CScreen>{toast}</View>
  );
}

/** Rooms inside a group (HGV2-11): list, open, and (admins) make a room from group members. */
export function RoomsPanel({ cid, members, admin, navigation }: { cid: string; members: Member[]; admin: boolean; navigation: any }) {
  const { toast, show } = useCToast(); const [rooms, setRooms] = useState<any[]>([]); const [got, setGot] = useState(false), [err, setErr] = useState<string | null>(null); const [title, setTitle] = useState(''); const [pick, setPick] = useState<string[]>([]); const [making, setMaking] = useState(false);
  const load = () => call<any[]>('GET', `/conv/${cid}/rooms`).then(r => { setRooms(r); setGot(true); setErr(null); }).catch(e => setErr(e.message));
  usePulled(() => load());
  useEffect(() => { setRooms([]); setGot(false); setErr(null); load(); }, [cid]);
  const make = () => call<any>('POST', `/conv/${cid}/rooms`, { title: title.trim(), members: pick }).then(r => { setMaking(false); setTitle(''); setPick([]); chat.loadAll(); navigation.navigate('ChatRoom', { id: r.id }); }).catch(e => show(e.message, true));
  const enter = (r: any) => (r.joined ? Promise.resolve() : call('POST', `/conv/${cid}/rooms/${r.id}/join`)).then(() => { chat.loadAll(); navigation.navigate('ChatRoom', { id: r.id }); }).catch(e => show(e.message, true));
  const tmplOn = useConfig(x => (x.cfg.features as any).roomTemplates === true); const [busy, setBusy] = useState(false);
  const fromTemplate = (template: string) => { setBusy(true); call<any>('POST', `/conv/${cid}/rooms/template`, { template }).then(r => { show(r.rooms.length ? `${$t("app.chat.screens.GroupInfo.rooms_made", "Rooms made:")} ${r.rooms.map((x: any) => x.title).join(', ')}` : $t("app.chat.screens.GroupInfo.rooms_there", "These rooms are already there.")); load(); chat.loadAll(); }).catch(e => show(e.message, true)).finally(() => setBusy(false)); };
  const [sure, setSure] = useState<string | null>(null);   // removing someone takes a second tap
  const removeOutsider = (path: string) => call('DELETE', path).then(() => { show($t('app.chat.screens.GroupInfo.removed_from_the_room', 'Removed from the room')); load(); }).catch(e => show(e.message, true)).finally(() => setSure(null));
  if (!rooms.length && !admin && !err) return null;
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={[ct.h3, { marginBottom: 6 }]}>{$t("app.chat.screens.GroupInfo.rooms", "Rooms")}</Text>
      {rooms.map(r => <CRow key={r.id} icon="chats" title={r.title} sub={`${r.members} members${r.joined ? '' : ' · not in it'}`} onPress={() => enter(r)} />)}
      {admin ? outsiderRows(rooms).map(o => <CRow key={o.key} icon="user" title={o.title} sub={o.sub} right={o.path ? <CBtn small kind="coral" title={sure === o.key ? 'Tap again to remove' : 'Remove from room'} onPress={() => { if (o.path) sure === o.key ? removeOutsider(o.path) : setSure(o.key); }} /> : undefined} />) : null}
      {err || !got ? <LoadState loading={!err} err={err} onRetry={() => { setErr(null); load(); }} /> : !rooms.length ? <Text style={ct.small}>{$t("app.chat.screens.GroupInfo.split_the_group_into_smaller_rooms_only_", "Split the group into smaller rooms — only group members can be in them.")}</Text> : null}
      {admin && !making ? <CBtn small kind="ghost" icon="plus" title={$t("app.chat.screens.GroupInfo.new_room", "New room")} onPress={() => setMaking(true)} /> : null}
      {admin && tmplOn ? <><Text style={[ct.small, { marginTop: 10 }]}>{$t("app.chat.screens.GroupInfo.rooms_from", "Or make several rooms at once:")}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>
        {([['class', $t("app.chat.screens.GroupInfo.rooms_class", "Class")], ['club', $t("app.chat.screens.GroupInfo.rooms_club", "Club")], ['event', $t("app.chat.screens.GroupInfo.rooms_event", "Event")], ['work', $t("app.chat.screens.GroupInfo.rooms_work", "Work")]] as const).map(([k, l]) => <CBtn key={k} small kind="ghost" disabled={busy} title={l} onPress={() => fromTemplate(k)} />)}</View></> : null}
      {making ? <View style={{ marginTop: 8 }}>
        <CInput label={$t("app.chat.screens.GroupInfo.room_name", "Room name")} value={title} onChangeText={setTitle} maxLength={80} />
        {members.map(m => <CToggleRow key={m.id} label={m.name} value={pick.includes(m.id)} onChange={v => setPick(p => v ? [...p, m.id] : p.filter(x => x !== m.id))} />)}
        <CBtn small title={$t("app.chat.screens.GroupInfo.make_room", "Make room")} disabled={!title.trim()} onPress={make} />
      </View> : null}
      {toast}
    </CCard>
  );
}

/** R44 #2: people banned from a public group chat (owner/admin). A ban removes them and stops re-adding, requests and codes. */
export function GroupBans({ cid }: { cid: string }) {
  const [rows, setRows] = useState<{ userId: string; name?: string; reason?: string; at?: number }[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => call<any>('GET', `/conv/${cid}/bans`).then(r => { setRows(Array.isArray(r) ? r : r?.items ?? []); setErr(null); }).catch(e => setErr(e.message));
  usePulled(() => load());
  useEffect(() => { load(); }, [cid]);
  if (!rows?.length && !err) return null;
  return <CCard style={{ marginBottom: 10 }}><Text style={[ct.h3, { marginBottom: 6 }]}>{$t("app.chat.screens.GroupInfo.banned", "Banned")}</Text>{err ? <Text style={ct.small}>{err}</Text> : null}
    {(rows ?? []).map(b => <CRow key={b.userId} icon="user" title={b.name || 'Someone'} sub={b.reason ?? ''} right={<CBtn small kind="ghost" title={$t("app.chat.screens.GroupInfo.unban", "Unban")} onPress={() => call('DELETE', `/conv/${cid}/bans/${b.userId}`).then(load).catch(e => setErr(e.message))} />} />)}</CCard>;
}

/** Curated #062: messages members reported to this group's admins. The reporter is never shown. */
function GroupReports({ id, count }: { id: string; count: number }) {
  const [rows, setRows] = useState<{ id: string; reason: string; count: number; at: number; message: { text: string; deleted: boolean } | null }[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = () => call<{ reports: any[] }>('GET', `/conv/${id}/group/reports`).then(r => { setRows(r.reports); setErr(null); }).catch(e => setErr(e.message));
  usePulled(() => { if (count) load(); });
  useEffect(() => { if (count) load(); }, [id, count]);
  if (!count && !rows?.length) return null;
  const resolve = (rid: string, action: 'dismiss' | 'remove') => call('POST', `/conv/${id}/group/reports/${rid}/resolve`, { action }).then(load).catch(e => setErr(e.message));
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={[ct.h3, { marginBottom: 6 }]} accessibilityRole="header">{$t("app.chat.screens.GroupInfo.reported_messages", "Reported messages")}</Text>
      {err ? <Text style={ct.small} accessibilityRole="alert">{err}</Text> : null}
      {!rows ? (err ? <CBtn small kind="ghost" title={$t("app.components.UI.try_again", "Try again")} onPress={load} /> : <Text style={ct.small}>{$t("app.chat.screens.GroupInfo.loading", "Loading…")}</Text>) : !rows.length ? <Text style={ct.small}>{$t("app.chat.screens.GroupInfo.nothing_to_review", "Nothing to review.")}</Text> : rows.map(r => (
        <View key={r.id} style={{ paddingVertical: vsp(6) }}>
          <Text style={ct.small}>{r.reason.replace('_', ' ')}{r.count > 1 ? ` · ${r.count} reports` : ''}</Text>
          <Text style={{ color: CC.ink }} numberOfLines={3}>{r.message?.deleted ? 'Already removed' : r.message?.text ?? $t('app.chat.screens.GroupInfo.message_no_longer_available', 'Message no longer available')}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 4 }}><CChip label={$t("app.chat.screens.GroupInfo.remove_message", "Remove message")} onPress={() => resolve(r.id, 'remove')} /><CChip label={$t("app.chat.screens.GroupInfo.keep", "Keep")} onPress={() => resolve(r.id, 'dismiss')} /></View>
        </View>))}
    </CCard>
  );
}

/** Curated P14 newcomer guide: once per group on this device — what it's for, house rules, and how many pinned messages. */
export function GroupWelcome({ id, pinned, onOpenInfo }: { id: string; pinned: number; onOpenInfo: () => void }) {
  const [g, setG] = useState<{ purpose: string; rules?: string; title: string } | null>(null); const key = `vl.groupWelcome.${id}`;
  useEffect(() => { let live = true; setG(null);   // another chat opened in the same screen: never the last group's card
    AsyncStorage.getItem(key).then(seen => { if (live && !seen && online()) call<any>('GET', `/conv/${id}/group`).then(x => { if (live && (x.purpose || x.rules)) setG(x); }).catch(() => {}); }).catch(() => {}); return () => { live = false; }; }, [id]);
  if (!g) return null;
  const done = () => { setG(null); AsyncStorage.setItem(key, '1').catch(() => {}); };
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={ct.h3} accessibilityRole="header">{sayWith($t('app.chat.screens.GroupInfo.welcome_to', "Welcome to {x}"), g.title)}</Text>
      {g.purpose ? <Text style={[ct.small, { marginTop: 4 }]}>{g.purpose}</Text> : null}
      {g.rules ? <><Text style={[ct.small, { fontWeight: '700', marginTop: 8 }]}>{$t("app.chat.screens.GroupInfo.house_rules", "House rules")}</Text><Text style={ct.small}>{g.rules}</Text></> : null}
      {pinned ? <Text style={[ct.small, { marginTop: 8 }]}>{many(pinned, $t('app.chat.screens.GroupInfo.n_pinned_1', '{n} pinned message. Tap the pin in the chat to read it.'), $t('app.chat.screens.GroupInfo.n_pinned', '{n} pinned messages. Tap the pin in the chat to read them.'))}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}><CBtn small title={$t("app.chat.screens.GroupInfo.got_it", "Got it")} onPress={done} /><CBtn small kind="ghost" title={$t("app.chat.screens.GroupInfo.group_info", "Group info")} onPress={onOpenInfo} /></View>
    </CCard>
  );
}
