import { Mo } from '../../lib/motionKit';
import { CollapsibleSection, SectionsToolbar } from '../../components/Collapsible';
// Hush Control Room — every Hush (chat) setting in one place, all persisted on the server.
// Profile-level privacy → PATCH /me/profile · Hush prefs + quiet hours → GET/PATCH /me/hush-settings (backend/app/routes_hush_settings.py)
import React, { useCallback, useEffect, useState } from 'react';
import { PushPrefsCard } from '../../screens/System';
import { MadeBy, MADE_BY } from '../../components/MadeBy';
import { View, Text, Platform, Share } from 'react-native';
import { deviceWords } from '../../lib/encryptionWords';
import { useMyKey } from '../useMyKey';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useFocusEffect } from '@react-navigation/native';
import { CC, BUBBLE_THEMES } from '../theme';
import { ChatIcon } from '../ChatIcon';
import { CScreen, CHeader, CAvatar, CCard, CBtn, CChip, CRow, CToggle, useCToast, ct, CNotReady, CInput } from '../ui';
import { useChat, chat } from '../useChat';
import { call, useSession, online } from '../../lib/api';
import { signOutEverywhere } from '../../lib/sync';
import { useFeature, useConfig } from '../../lib/config';
import { visibleSections } from '../../lib/creatorGrowth';
import { fingerprint, myPublicKey, ensureKeys } from '../e2ee';
import { SignInNeeded } from './Chats';

import { useHushPrefs, HushPrefs } from '../hushPrefs';
export type { HushPrefs };
type Who = HushPrefs['whoCanCall'];
type Quiet = { on: boolean; from: number; to: number; tzOffsetMin: number; weekend?: { on: boolean; from: number; to: number } };
type HushState = { settings: HushPrefs; quietHours: Quiet; storage: { uploads: number; bytes: number }; archived: number; blocked: number };

/** Loads /me/hush-settings on focus; `patch` is optimistic and rolls back on error. */
function useHush() {
  const [st, setSt] = useState<HushState | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useCToast();
  const load = useCallback(() => { if (online()) call<HushState>('GET', '/me/hush-settings').then(r => { setSt(r); setErr(null); useHushPrefs.getState().set(r.settings); }).catch(e => setErr(e.message)); }, []);
  useFocusEffect(load);
  const patch = async (body: any, ok = 'Saved') => {
    const prev = st;
    if (st) setSt({ ...st, settings: { ...st.settings, ...Object.fromEntries(Object.entries(body).filter(([k]) => k !== 'quietHours').map(([k, v]) => [k, typeof v === 'object' && v && !Array.isArray(v) ? { ...(st.settings as any)[k], ...v } : v])) } as HushPrefs, quietHours: body.quietHours ? { ...st.quietHours, ...body.quietHours } : st.quietHours });
    try { const r = await call<HushState>('PATCH', '/me/hush-settings', body); setSt(r); useHushPrefs.getState().set(r.settings); show(ok); } catch (e: any) { setSt(prev); show(e.message, true); }
  };
  return { st, err, patch, toast, show, reload: load };
}
function useProfileSave() {
  const p = useChat(s => s.profile); const { toast, show } = useCToast();
  useEffect(() => { if (!p && online()) chat.loadAll().catch(() => {}); }, [p]);
  const save = (b: any, ok = 'Saved') => chat.saveProfile(b).then(() => show(ok)).catch(e => show(e.message, true));
  return { p, save, toast, show };
}
const Sec = ({ t }: { t: string }) => <Text style={[ct.tiny, { marginTop: 16, marginBottom: 8 }]}>{t}</Text>;
const Chips = <T extends string | number | null>({ opts, value, onPick }: { opts: [T, string][]; value: T; onPick: (v: T) => void }) => (
  <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}>{opts.map(([v, l]) => <CChip key={String(v)} label={l} active={value === v} onPress={() => onPick(v)} />)}</View>
);
const WHO: [Who, string][] = [['everyone', 'Everyone'], ['friends', 'Squad only'], ['nobody', 'Nobody']];
/** A failed load (network/server) with a retry — not CNotReady, which means "this feature hasn't shipped". */
const LoadFail = ({ what, err, onRetry }: { what: string; err: string; onRetry: () => void }) => <CCard><Text style={ct.small}>Couldn't load {what}. {err}</Text><CBtn small kind="ghost" title="Try again" onPress={onRetry} style={{ marginTop: 8, alignSelf: 'flex-start' }} /></CCard>;
const Loading = ({ err, title, onRetry }: { err: string | null; title: string; onRetry: () => void }) => <CScreen><CHeader title={title} />{err ? <LoadFail what="your settings" err={err} onRetry={onRetry} /> : <Text style={ct.small}>Loading…</Text>}</CScreen>;
function Off({ title }: { title: string }) { return <CScreen><CHeader title={title} /><CNotReady what="Hush Control Room is switched off" why="VibeLoop turned this area off for now. Your existing settings still apply." /></CScreen>; }
const mb = (b: number) => (b > 1e9 ? `${(b / 1e9).toFixed(2)} GB` : `${(b / 1e6).toFixed(1)} MB`);

// ---------------- hub ----------------
import { SettingsFinder, SettingsSearchToggle } from '../../screens/SettingsFinder';
export function HushSettings({ navigation }: any) {
  const on = useFeature('hushSettings'); const sess = useSession(); const p = useChat(s => s.profile); const { st } = useHush();
  if (!on) return <Off title="Hush Control Room" />;
  if (!online()) return <SignInNeeded navigation={navigation} />;
  const me = sess.accounts.find(a => a.id === sess.activeId); const go = (r: string, params?: any) => () => navigation.navigate(r, params);
  return (
    <CScreen>
      <CHeader title="Hush Control Room" sub="Your quiet side, your rules" />
      <SettingsFinder navigation={navigation} side="hush" />
      <CCard onPress={go('HushProfile')} style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
        <CAvatar name={p?.name ?? me?.name ?? ''} h={me?.hue ?? 180} size={52} uri={p?.avatar_chat ?? p?.avatar_social} />
        <View style={{ flex: 1 }}><Text style={ct.h3}>{p?.name ?? me?.name}</Text><Text style={ct.small}>{p?.handle ?? me?.handle} · {p?.chat_bio || 'No Hush bio yet'}</Text></View>
        <ChatIcon name="edit" size={18} color={CC.inkSoft} />
      </CCard>
      <SectionsToolbar hush screen="HushSettings" />
      <CollapsibleSection hush screen="HushSettings" id="account" index={0} title="Account" summary={3}>
      <CCard>
        <CRow icon="user" title="Hush profile" sub="Name, Hush bio, Hush photo" onPress={go('HushProfile')} />
        <CRow icon="key" title="Change @ID" sub="Once every 30 days" onPress={go('ChangeHandle')} />
        <CRow icon="switch" title="Accounts" sub={`Switch between up to 5 · ${sess.accounts.length} on this device`} onPress={go('Accounts')} />
      </CCard>
      </CollapsibleSection>
      <CollapsibleSection hush screen="HushSettings" id="vibe-check" index={1} title="Vibe check" summary={9}>
      <CCard>
        <CRow icon="ghost" title="Privacy" sub="Who can Whisper you, last seen, ghost hours, receipts" onPress={go('HushPrivacy')} />
        <CRow icon="lock" title="Screenshot protection" sub="Block screenshots in chats, where your phone allows it" onPress={go('ScreenProtection')} />
        <CRow icon="shield" title="Privacy checkup" sub="Six quick checks with one-tap fixes" onPress={go('PrivacyCheckup')} />
        <CRow icon="shield" title="Blocked" sub={st ? `${st.blocked} blocked` : 'People you blocked'} onPress={go('HushBlocked')} />
        <CRow icon="bell" title="Notifications" sub={st?.quietHours.on ? `Quiet hours ${st.quietHours.from}:00–${st.quietHours.to}:00` : 'Pings, groups, calls, moods'} onPress={go('HushNotifications')} />
        <CRow icon="chats" title="Chats" sub="Fade timer, bubbles, font size, downloads" onPress={go('HushChats')} />
        <CRow icon="folder" title="Archive" sub={st ? `${st.archived} archived` : 'Archived chats'} onPress={go('HushArchive')} />
        <CRow icon="phone" title="Calls" sub="Who can ring you, data saver" onPress={go('HushCalls')} />
        <CRow icon="lock" title="Security" sub="Encryption key, chat lock, sessions" onPress={go('HushSecurity')} />
        <CRow icon="clip" title="Storage & data" sub={st ? `${st.storage.uploads} uploads · ${mb(st.storage.bytes)}` : 'Outbox, uploads, cache'} onPress={go('HushStorage')} />
      </CCard>
      </CollapsibleSection>
      <CollapsibleSection hush screen="HushSettings" id="more" index={2} title="More" summary={3}>
      <CCard>
        <CRow icon="globe" title="Language & region" onPress={go('LanguageRegion')} />
        <CRow icon="board" title="Help" sub="Hush Guide, House Rules, SOS Lane" onPress={go('ContentHub', { module: 'hush' })} />
        <CRow icon="spark" title="About Hush" onPress={go('HushAbout')} />
        <SettingsSearchToggle hush />
      </CCard>
      </CollapsibleSection>
      <MadeBy style={{ marginTop: 8 }} />
    </CScreen>
  );
}

// ---------------- profile ----------------
export function HushProfile({ navigation }: any) {
  const { p, save, toast } = useProfileSave(); const [name, setName] = useState(p?.name ?? ''); const [bio, setBio] = useState(p?.chat_bio ?? '');
  useEffect(() => { setName(p?.name ?? ''); setBio(p?.chat_bio ?? ''); }, [p?.name, p?.chat_bio]);
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title="Hush profile" sub="What your Squad sees" />
      <CCard style={{ alignItems: 'center', gap: 8 }}>
        <CAvatar name={p?.name ?? ''} h={(p as any)?.hue ?? 180} size={84} uri={p?.avatar_chat ?? p?.avatar_social} />
        <CBtn small kind="ghost" icon="camera" title={p?.avatar_chat ? 'Change Hush photo' : 'Add a Hush-only photo'} onPress={() => navigation.navigate('EditProfile', { module: 'chat' })} />
        {p?.avatar_chat ? <CBtn small kind="ghost" icon="close" title="Use my Glow photo instead" onPress={() => save({ avatar_chat: '' }, 'Hush photo removed')} /> : null}
      </CCard>
      <CCard style={{ marginTop: 12 }}>
        <CInput label="Name" value={name} onChangeText={setName} maxLength={60} />
        <CInput label="Hush bio (140)" value={bio} onChangeText={setBio} maxLength={140} placeholder="lowkey online" />
        <CBtn small title="Save" icon="check" disabled={!name.trim()} onPress={() => save({ name: name.trim(), chat_bio: bio }, 'Profile updated')} />
      </CCard>
    </CScreen>{toast}</View>
  );
}

// ---------------- privacy ----------------
export function HushPrivacy({ navigation }: any) {
  const growthOn = useConfig(x => visibleSections({ features: x.cfg.features as any, defaults: (x.cfg as any).defaults }, 'hush').length > 0);   // R53/R54 picture P: Hush's own switches (OFF)
  const { p, save, toast: t1 } = useProfileSave(); const { st, err, patch, toast, reload } = useHush();
  const fRR = useFeature('readReceipts'); const fTyping = useFeature('typing');
  const moodCircleOn = useFeature('moodCircle'); const [muted, setMuted] = useState<any[]>([]);
  useEffect(() => { if (moodCircleOn && online()) call<any[]>('GET', '/me/mood-mutes').then(setMuted).catch(() => {}); }, [moodCircleOn]); const vaultOn = useFeature('hiddenVault');
  if (!st) return <Loading err={err} title="Privacy" onRetry={reload} />;
  const s = st.settings;
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title="Privacy" sub="Vibe check who gets in" />
      {moodCircleOn && muted.length ? <CCard style={{ marginBottom: 12 }}>
        <Text style={[ct.h3, { marginBottom: 6 }]}>Muted Moods · {muted.length}</Text>
        {muted.map((m: any) => <View key={m.user.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 6 }}>
          <Text style={[ct.h3, { flex: 1, fontSize: 15 }]} numberOfLines={1}>{m.user.name} <Text style={ct.small}>{m.user.handle}</Text></Text>
          <CBtn small kind="ghost" title="Unmute" onPress={() => call('DELETE', `/me/mood-mutes/${m.user.id}`).then(() => setMuted(muted.filter((x: any) => x.user.id !== m.user.id))).catch(() => {})} /></View>)}
      </CCard> : null}
      {vaultOn ? <CCard onPress={() => navigation.navigate('HushVault')} style={{ marginBottom: 12, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
        <ChatIcon name="ghost" size={22} color={CC.teal} /><View style={{ flex: 1 }}><Text style={ct.h3}>Hidden Vault</Text><Text style={ct.small}>PIN-locked chats, decoy PIN. Tip: long-press the Hush title to open it.</Text></View></CCard> : null}
      <CCard>
        <Text style={[ct.small, { fontWeight: '700', color: CC.ink }]}>Who can Whisper me</Text>
        <Chips opts={WHO} value={(p?.who_can_message ?? 'everyone') as Who} onPick={v => save({ who_can_message: v })} />
        <Text style={[ct.small, { fontWeight: '700', color: CC.ink }]}>Who sees my Hush photo</Text>
        <Chips opts={WHO} value={s.photoVisibility} onPick={v => patch({ photoVisibility: v })} />
      </CCard>
      <CCard style={{ marginTop: 12 }}>
        <CRow icon="clock" title="Last seen" sub="Off = you won't see others' last seen either" right={<CToggle value={p?.last_seen_visible !== false} onChange={v => save({ last_seen_visible: v })} label="Last seen" />} />
        <CRow icon="moon" title="Ghost hours" sub="Hide online status & typing" right={<CToggle value={!!p?.ghost_hours} onChange={v => save({ ghost_hours: v })} label="Ghost hours" />} />
        {fRR ? <CRow icon="check" title="Read receipts" sub="Off = no seen ticks both ways" right={<CToggle value={p?.chat_read_receipts !== false} onChange={v => save({ chat_read_receipts: v })} label="Read receipts" />} /> : null}
        <CRow icon="bell" title="Let friends mark urgent" sub="A friend can mark up to 3 messages a day as urgent; those still reach you in quiet hours or a pause. Mutes still apply." right={<CToggle value={s.allowUrgent === 'friends'} onChange={v => patch({ allowUrgent: v ? 'friends' : 'nobody' })} label="Let friends mark urgent" />} />
        <CRow icon="heart" title="Private reactions" sub="Others see the reaction, not that it was you (applies to new reactions)" right={<CToggle value={!!s.privateReactions} onChange={v => patch({ privateReactions: v })} label="Private reactions" />} />
        {fTyping ? <CRow icon="edit" title="Show when I'm typing" sub="Let people see the typing dots" right={<CToggle value={s.typingVisible} onChange={v => patch({ typingVisible: v })} label="Typing indicator" />} /> : null}
        <CRow icon="ghost" title="Hidden identity" sub="Only friends with your exact @ID find you" right={<CToggle value={!!p?.hidden} onChange={v => save({ hidden: v })} label="Hidden identity" />} />
      </CCard>
      {growthOn ? <CCard style={{ marginTop: 12 }}><CRow icon="star" title="Creator tools" sub="Guides and channel analytics the admin turned on for Hush" onPress={() => navigation.navigate('CreatorGrowth', { mode: 'hush' })} /></CCard> : null}
      <CCard style={{ marginTop: 12 }}><CRow icon="shield" title="Blocked" sub={`${st.blocked} blocked`} onPress={() => navigation.navigate('HushBlocked')} /></CCard>
    </CScreen>{toast}{t1}</View>
  );
}

export function HushBlocked() {
  const [list, setList] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useCToast();
  const load = useCallback(() => { setErr(null); call<any[]>('GET', '/me/blocked').then(setList).catch(e => setErr(e.message)); }, []);
  useFocusEffect(load);
  const unblock = (x: any) => call<any>('POST', `/edges/block/${x.id}`).then(r => { if (r.on) return call('POST', `/edges/block/${x.id}`); }).then(() => { setList(l => (l ?? []).filter(y => y.id !== x.id)); show(`Unblocked ${x.handle}`); }).catch(e => show(e.message, true));
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title="Blocked" sub="They can't message, call or find you" />
      {err ? <LoadFail what="your blocked list" err={err} onRetry={load} /> : !list ? <Text style={ct.small}>Loading…</Text> : list.length === 0 ? <CCard><Text style={ct.small}>Nobody blocked. Peaceful.</Text></CCard> : (
        <CCard>{list.map(x => <CRow key={x.id} title={x.name} sub={x.handle} right={<CBtn small kind="ghost" title="Unblock" onPress={() => unblock(x)} />} />)}</CCard>
      )}
    </CScreen>{toast}</View>
  );
}

// ---------------- notifications ----------------
const HOURS = Array.from({ length: 24 }, (_, i) => i);
export function HushNotifications() {
  const { st, err, patch, toast, show, reload } = useHush(); const fPush = useFeature('push'); const fCalls = useFeature('calls');
  if (!st) return <Loading err={err} title="Notifications" onRetry={reload} />;
  const n = st.settings.notif; const q = st.quietHours;
  const tz = -new Date().getTimezoneOffset();
  const N = (k: keyof typeof n, icon: any, title: string, sub: string) => <CRow icon={icon} title={title} sub={sub} right={<CToggle value={n[k]} onChange={v => patch({ notif: { [k]: v } })} label={title} />} />;
  const test = async () => {
    try {
      const reg = await import('../../lib/push').then(m => m.registerPush());
      const r = await call<any>('POST', '/me/push-test');
      show(r.sent ? `Test ping sent to ${r.devices} device${r.devices > 1 ? 's' : ''}` : reg.message || 'No device registered yet', !r.sent);
    } catch (e: any) { show(e.message, true); }
  };
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title="Notifications" sub="Pings, on your terms" />
      <SectionsToolbar hush screen="HushNotifications" />
      <CollapsibleSection hush screen="HushNotifications" id="pings" index={0} title="Pings" summary={`${(Object.keys(n) as (keyof typeof n)[]).filter(k => n[k]).length} on`}>
      <CCard>
        {N('messages', 'chats', 'Messages', '1:1 chats')}
        {N('groups', 'friends', 'Groups & Hoods', 'Group chats and Town channels')}
        {fCalls ? N('calls', 'phone', 'Calls', 'Voice & face calls') : null}
        {N('moods', 'vibes', 'Moods', 'When your Squad drops a Mood')}
        <PausePings />
        {N('previews', 'eye', 'Message previews', 'Show text in the banner')}
        {N('senders', 'user', 'Show who wrote', 'Off: banners say only “VibeLoop · New message”')}
      </CCard>
      </CollapsibleSection>
      <CollapsibleSection hush screen="HushNotifications" id="push" index={1} title="Push on this account · Glow + Hush">
      {fPush ? <PushPrefsCard /> : null}
      </CollapsibleSection>
      <CollapsibleSection hush screen="HushNotifications" id="quiet-hours" index={2} title="Quiet hours" summary={q.on ? `${q.from}:00–${q.to}:00` : 'Off'}>
      <CCard>
        <CRow icon="moon" title="Quiet hours" sub="No push pings in this window (calls too)" right={<CToggle value={q.on} onChange={v => patch({ quietHours: { on: v, tzOffsetMin: tz } }, v ? 'Quiet hours on' : 'Quiet hours off')} label="Quiet hours" />} />
        {q.on ? <>
          <Text style={[ct.small, { marginTop: 6 }]}>From</Text>
          <Chips opts={HOURS.filter(h => h >= 18 || h <= 2).map(h => [h, `${h}:00`] as [number, string])} value={q.from} onPick={v => patch({ quietHours: { from: v, tzOffsetMin: tz } })} />
          <Text style={ct.small}>Until</Text>
          <Chips opts={HOURS.filter(h => h >= 5 && h <= 11).map(h => [h, `${h}:00`] as [number, string])} value={q.to} onPick={v => patch({ quietHours: { to: v, tzOffsetMin: tz } })} />
          {(() => { const w = q.weekend ?? { on: false, from: 23, to: 9 }; const setW = (x: Partial<typeof w>, ok?: string) => patch({ quietHours: { weekend: { ...w, ...x }, tzOffsetMin: tz } }, ok);
            return <>
              <CRow icon="moon" title="Different on weekends" sub="Friday and Saturday nights use their own times" right={<CToggle value={w.on} onChange={v => setW({ on: v }, v ? 'Weekend times on' : 'Same every night')} label="Different on weekends" />} />
              {w.on ? <>
                <Text style={ct.small}>Weekend from</Text>
                <Chips opts={HOURS.filter(h => h >= 18 || h <= 2).map(h => [h, `${h}:00`] as [number, string])} value={w.from} onPick={v => setW({ from: v })} />
                <Text style={ct.small}>Weekend until</Text>
                <Chips opts={HOURS.filter(h => h >= 5 && h <= 12).map(h => [h, `${h}:00`] as [number, string])} value={w.to} onPick={v => setW({ to: v })} />
              </> : null}
            </>; })()}
        </> : null}
      </CCard>
      </CollapsibleSection>
      {fPush ? <CBtn kind="ghost" icon="bell" title="Register this device & send a test ping" style={{ marginTop: 16 }} onPress={test} /> : null}
    </CScreen>{toast}</View>
  );
}

// ---------------- chats ----------------
export function HushChats({ navigation }: any) {
  const { st, err, patch, toast, show, reload } = useHush(); const fFade = useFeature('fadeChat'); const fExport = useFeature('chatExport');
  if (!st) return <Loading err={err} title="Chats" onRetry={reload} />;
  const s = st.settings;
  const exportAll = async () => {
    try {
      const data = await call<any>('GET', '/me/hush-export', undefined, 60000); const json = JSON.stringify(data, null, 2);
      if (Platform.OS === 'web') { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([json], { type: 'application/json' })); a.download = `hush-export-${Date.now()}.json`; a.click(); }
      else await Share.share({ title: 'Hush export', message: json });
      show(`Exported ${data.conversations.length} chats`);
    } catch (e: any) { show(e.message, true); }
  };
  const clearCache = async () => { const id = useSession.getState().activeId; await AsyncStorage.removeItem(`vibeloop-chat-cache-${id}`).catch(() => {}); show('Offline cache cleared — chats reload from the server'); chat.loadAll().catch(() => {}); };
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title="Chats" sub="How Hush looks & behaves" />
      {fFade ? <CCard>
        <Text style={[ct.small, { fontWeight: '700', color: CC.ink }]}>Default fade timer for new chats</Text>
        <Chips opts={[[null, 'Off'], [3600, '1 hour'], [86400, '24 hours'], [604800, '7 days']]} value={s.defaultFadeSec} onPick={v => patch({ defaultFadeSec: v })} />
      </CCard> : <CCard><Text style={ct.small}>Disappearing messages are turned off by VibeLoop.</Text></CCard>}
      <CCard style={{ marginTop: 12 }}>
        <Text style={[ct.small, { fontWeight: '700', color: CC.ink }]}>Bubble drip (default theme)</Text>
        <Chips opts={Object.keys(BUBBLE_THEMES).map(k => [k, k[0].toUpperCase() + k.slice(1)] as [string, string])} value={s.bubbleTheme} onPick={v => patch({ bubbleTheme: v })} />
        <View style={{ flexDirection: 'row', gap: 6 }}>{Object.entries(BUBBLE_THEMES).map(([k, [a]]) => <View key={k} style={{ flex: 1, height: 8, borderRadius: 4, backgroundColor: a, opacity: k === s.bubbleTheme ? 1 : 0.3 }} />)}</View>
        <Text style={[ct.small, { fontWeight: '700', color: CC.ink, marginTop: 12 }]}>Text size</Text>
        <Chips opts={[['s', 'Small'], ['m', 'Normal'], ['l', 'Large'], ['xl', 'Huge']]} value={s.fontSize} onPick={v => patch({ fontSize: v })} />
        <CRow icon="send" title="Enter to send" sub="Return key sends instead of new line" right={<CToggle value={s.enterToSend} onChange={v => patch({ enterToSend: v })} label="Enter to send" />} />
      </CCard>
      <Sec t="MEDIA AUTO-DOWNLOAD" />
      <CCard>
        <CRow icon="globe" title="On Wi-Fi" right={<CToggle value={s.autoDownload.wifi} onChange={v => patch({ autoDownload: { wifi: v } })} label="Auto-download on Wi-Fi" />} />
        <CRow icon="phone" title="On mobile data" right={<CToggle value={s.autoDownload.cellular} onChange={v => patch({ autoDownload: { cellular: v } })} label="Auto-download on mobile data" />} />
      </CCard>
      <Sec t="HISTORY" />
      <CCard>
        <CRow icon="folder" title="Archived chats" sub={`${st.archived} archived`} onPress={() => navigation.navigate('HushArchive')} />
        {fExport ? <CRow icon="share" title="Export all chats" sub="JSON file · encrypted messages stay sealed" onPress={exportAll} /> : null}
        <CRow icon="undo" title="Clear offline cache" sub="Removes chats saved on this device only" onPress={clearCache} />
      </CCard>
    </CScreen>{toast}</View>
  );
}

export function HushArchive({ navigation }: any) {
  const [list, setList] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useCToast();
  const load = useCallback(() => { setErr(null); call<any[]>('GET', '/me/hush-archive').then(setList).catch(e => setErr(e.message)); }, []);
  useFocusEffect(load);
  const unarchive = (c: any) => chat.archive(c.id, false).then(() => { setList(l => (l ?? []).filter(x => x.id !== c.id)); show('Moved back to Chats'); }).catch(e => show(e.message, true));
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title="Archive" sub="Out of sight, not deleted" />
      {err ? <LoadFail what="your archive" err={err} onRetry={load} /> : !list ? <Text style={ct.small}>Loading…</Text> : list.length === 0 ? <CCard><Text style={ct.small}>Nothing archived yet.</Text></CCard> : (
        <CCard>{list.map(c => <CRow key={c.id} icon="chats" title={c.title} sub={c.last?.text || (c.group ? 'Group' : 'Chat')} onPress={() => navigation.navigate('ChatRoom', { id: c.id })} right={<CBtn small kind="ghost" title="Unarchive" onPress={() => unarchive(c)} />} />)}</CCard>
      )}
    </CScreen>{toast}</View>
  );
}

// ---------------- calls ----------------
export function HushCalls({ navigation }: any) {
  const { st, err, patch, toast, reload } = useHush(); const fCalls = useFeature('calls');
  if (!fCalls) return <CScreen><CHeader title="Calls" /><CNotReady what="Calls are switched off" why="VibeLoop hasn't turned on voice & face calls yet." /></CScreen>;
  if (!st) return <Loading err={err} title="Calls" onRetry={reload} />;
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title="Calls" sub="Who gets to ring you" />
      <CollapsibleSection hush screen="HushCalls" id="who-can-call" index={0} title="Who can call me">
      <CCard>
        <Chips opts={WHO} value={st.settings.whoCanCall} onPick={v => patch({ whoCanCall: v })} />
        <CRow icon="bell" title="Silence unknown callers" sub="People not in your Squad can still call, but it won't ring or buzz; you'll see it as a missed call" right={<CToggle value={st.settings.silenceUnknown === true} onChange={v => patch({ silenceUnknown: v })} label="Silence unknown callers" />} />
      </CCard>
      </CollapsibleSection>
      <CollapsibleSection hush screen="HushCalls" id="data-history" index={1} title="Data & history">
      <CCard>
        <CRow icon="spark" title="Data saver" sub="Lower call quality to use less data" right={<CToggle value={st.settings.callDataSaver} onChange={v => patch({ callDataSaver: v })} label="Call data saver" />} />
        <CRow icon="clock" title="Ring Log" sub="Call history" onPress={() => navigation.navigate('CallLog')} />
      </CCard>
      </CollapsibleSection>
    </CScreen>{toast}</View>
  );
}

// ---------------- security ----------------
export function HushSecurity({ navigation }: any) {
  const { st, err, patch, toast, show, reload } = useHush(); const fE2ee = useFeature('e2ee'); const fLock = useFeature('chatLock');
  const pk = useMyKey(fE2ee); const said = deviceWords(fE2ee, pk);
  useEffect(() => { if (fE2ee && !myPublicKey()) ensureKeys().catch(() => {}); }, [fE2ee]);
  if (!st) return <Loading err={err} title="Security" onRetry={reload} />;
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title="Security" sub="Locks, keys & sessions" />
      <CCard style={pk ? { borderColor: CC.teal } : { borderColor: CC.sun, backgroundColor: CC.sunSoft }}>
        <View style={{ flexDirection: 'row', gap: 10 }}><ChatIcon name="lock" size={22} color={pk ? CC.teal : '#C98A00'} /><View style={{ flex: 1 }}>
          <Text style={ct.h3}>{said.title}</Text>
          <Text style={[ct.small, { marginTop: 4 }]}>{said.body}</Text>
          {pk ? <Text style={[ct.small, { marginTop: 8, fontWeight: '700', color: CC.ink, fontFamily: Platform.OS === 'ios' ? 'Menlo' : 'monospace' }]}>My key: {fingerprint(pk)}</Text> : null}
        </View></View>
      </CCard>
      <CCard style={{ marginTop: 12 }}>
        {fLock ? <CRow icon="lock" title="Lock Hush" sub="Ask for device unlock when opening locked chats" right={<CToggle value={st.settings.chatLock} onChange={v => patch({ chatLock: v })} label="Chat lock" />} /> : null}
        <CRow icon="lock" title="Two-factor sign-in" sub="Authenticator app + recovery codes" onPress={() => navigation.navigate('TwoFactor')} />
        <CRow icon="phone" title="Your devices" sub="See and sign out devices" onPress={() => navigation.navigate('Devices')} />
        <CRow icon="clock" title="Account activity" sub="Sign-ins and security changes" onPress={() => navigation.navigate('AccountActivity')} />
        <CRow icon="shield" title="Account standing" sub="Removed content, limits, appeals" onPress={() => navigation.navigate('AccountStanding')} />
        <CRow icon="share" title="Download my data" sub="Everything we keep about you" onPress={() => navigation.navigate('MyData')} />
        <CRow icon="close" title="Delete account" sub="Signed out and hidden now, erased later; you can cancel" onPress={() => navigation.navigate('DeleteAccount')} />
        <CRow icon="shield" title="Lockdown details" sub="Login method, codes, this device" onPress={() => navigation.navigate('ChatSecurity')} />
      </CCard>
      <CBtn kind="coral" icon="close" title="Sign out on all devices" style={{ marginTop: 16 }} onPress={() => signOutEverywhere().then(() => navigation.reset({ index: 0, routes: [{ name: useSession.getState().activeId ? 'ChatMain' : 'SignIn' }] })).catch(e => show(e.message, true))} />
      <Text style={[ct.small, { marginTop: 8 }]}>Kicks every session, including this one, by rotating your token version.</Text>
    </CScreen>{toast}</View>
  );
}

// ---------------- storage ----------------
export function HushStorage({ navigation }: any) {
  const { st, err, reload } = useHush(); const fOutbox = useFeature('outbox');
  if (!st) return <Loading err={err} title="Storage & data" onRetry={reload} />;
  return (
    <CScreen>
      <CHeader title="Storage & data" />
      <CCard>
        <CRow icon="clip" title="Your uploads" sub={`${st.storage.uploads} files · ${mb(st.storage.bytes)} on VibeLoop`} />
        {fOutbox ? <CRow icon="clock" title="Outbox" sub="Messages & files waiting to send" onPress={() => navigation.navigate('Outbox')} /> : null}
        <CRow icon="chats" title="Chat settings" sub="Auto-download, cache, export" onPress={() => navigation.navigate('HushChats')} />
      </CCard>
      <StorageBreakdown navigation={navigation} />
    </CScreen>
  );
}

/** Curated #078: where your sent files are, biggest first. Remove from inside the chat (delete for me / unsend). */
function StorageBreakdown({ navigation }: any) {
  const [d, setD] = useState<{ byChat: { convId: string; title: string; files: number; bytes: number }[]; largest: { messageId: string; convId: string; name: string; bytes: number; at: number }[] } | null>(null);
  const [err, setErr] = useState<string | null>(null); const convs = useChat(x => x.convs);
  const load = () => call<any>('GET', '/me/storage').then(r => { setD(r); setErr(null); }).catch(e => setErr(e.message));
  useEffect(() => { if (online()) load(); }, []);
  const name = (id: string, t: string) => convs.find(c => c.id === id)?.title ?? t;
  if (err) return <CCard style={{ marginTop: 12 }}><Text style={ct.small}>{err}</Text><CBtn small kind="ghost" title="Try again" onPress={load} /></CCard>;
  if (!d) return null;
  return (<>
    <CCard style={{ marginTop: 12 }}>
      <Text style={ct.h3} accessibilityRole="header">Files you sent, by chat</Text>
      {d.byChat.length ? d.byChat.slice(0, 10).map(r => <CRow key={r.convId} icon="folder" title={name(r.convId, r.title)} sub={`${r.files} file${r.files === 1 ? '' : 's'} · ${mb(r.bytes)}`} onPress={() => navigation.navigate('ChatMedia', { id: r.convId, title: name(r.convId, r.title) })} />)
        : <Text style={ct.small}>You haven't sent any files yet.</Text>}
    </CCard>
    {d.largest.length ? <CCard style={{ marginTop: 12 }}>
      <Text style={ct.h3} accessibilityRole="header">Biggest files</Text>
      {d.largest.slice(0, 10).map(f => <CRow key={f.messageId} icon="clip" title={f.name} sub={`${mb(f.bytes)} · ${name(f.convId, 'Chat')}`} onPress={() => navigation.navigate('ChatRoom', { id: f.convId })} />)}
      <Text style={[ct.small, { marginTop: 6 }]}>Open the chat and long-press a file to delete it for you, or unsend it within the time limit.</Text>
    </CCard> : null}
  </>);
}

// ---------------- about ----------------
/** What Hush encryption does today, in plain words (v7 §13/§30.2). Opened from the chat list's "Learn more". */
export function E2eeFacts() {
  const rows: [string, string][] = [
    ['Only some 1:1 text', 'Text can be end-to-end encrypted when your device and theirs both have keys. A device without a key can’t encrypt. A lock on a message shows that it was; without the lock, it wasn’t.'],
    ['No forward secrecy yet', "Messages use your long-term keys. If a device key leaked, older messages could be read. Rotating session keys are planned."],
    ['Groups are not end-to-end yet', 'Group chats, photos, videos, voice notes and calls are protected in transit (HTTPS) and stored on our server.'],
    ['Independent review pending', "The encryption hasn't been audited by an outside security firm yet. We'll publish the result when it is."],
    ['Metadata is visible to the server', 'Who you message and when (not what) is known to VibeLoop so messages can be delivered.'],
  ];
  return (
    <CCard style={{ marginTop: 12 }}>
      <Text style={ct.h3}>How Hush protects messages</Text>
      {rows.map(([t, d]) => <View key={t} style={{ marginTop: 10 }}><Text style={[ct.h3, { fontSize: 15 }]}>{t}</Text><Text style={[ct.small, { marginTop: 2 }]}>{d}</Text></View>)}
    </CCard>
  );
}
/** About screen for both modules: Hush opens it plain, Glow settings opens it with { module: 'glow' }. */
export function HushAbout({ navigation, route }: any) {
  const ver = (() => { try { return require('../../../app.json').expo.version; } catch { return '—'; } })();
  const glow = route?.params?.module === 'glow';
  return (
    <CScreen>
      <CHeader title={glow ? 'About VibeLoop' : 'About Hush'} />
      <Mo motionKey="hush.r72_hush_settings_version_info_fade"><CCard>
        <Text style={ct.h3}>{glow ? 'VibeLoop · Glow & Hush' : 'Hush · the quiet side of VibeLoop'}</Text>
        <Text style={[ct.small, { marginTop: 6 }]}>{glow ? 'Glow for sharing your world, Hush for private chats — one @ID, no phone number.' : 'Private chats, your Squad, Moods and Hoods. No phone number, ever.'} Version {ver}.</Text>
      </CCard></Mo>
      {route?.params?.module !== 'glow' ? <E2eeFacts /> : null}
      <CCard style={{ marginTop: 12 }}>
        <Text style={ct.h3}>{MADE_BY.product}</Text>
        <Text style={[ct.small, { marginTop: 4 }]}>{MADE_BY.crafted}</Text>
      </CCard>
      <CCard style={{ marginTop: 12 }}>
        <CRow icon="board" title={glow ? 'Glow Guide & House Rules' : 'Hush Guide & House Rules'} onPress={() => navigation.navigate('ContentHub', { module: glow ? 'glow' : 'hush' })} />
        <CRow icon="shield" title="Speak Up" sub="Report a problem" onPress={() => navigation.navigate('SpeakUp')} />
      </CCard>
    </CScreen>
  );
}

/** Curated #038: pause every notification until a clear end time (security alerts still come through). */
function PausePings() {
  const [until, setUntil] = useState<number | null>(null); const [err, setErr] = useState<string | null>(null); const [budget, setBudget] = useState<number | null>(null);
  useEffect(() => { call<{ pausedUntil: number | null; budgetPerHour?: number | null }>('GET', '/me/push-prefs').then(r => { setUntil(r.pausedUntil ?? null); setBudget(r.budgetPerHour ?? null); }).catch(() => {}); }, []);
  const setB = (n: number) => call<{ budgetPerHour: number | null }>('PUT', '/me/push-prefs', { budgetPerHour: n }).then(r => setBudget(r.budgetPerHour ?? null)).catch(e => setErr(e.message));
  const set = (minutes?: number) => call<{ pausedUntil: number | null }>('PUT', '/me/push-pause', minutes ? { minutes } : {}).then(r => { setUntil(r.pausedUntil); setErr(null); }).catch(e => setErr(e.message));
  const live = until && until > Date.now();
  return (
    <View style={{ marginVertical: 6 }} accessibilityLiveRegion="polite">
      <Text style={ct.small}>{live ? `Notifications paused until ${new Date(until!).toLocaleString('en-IN', { weekday: 'short', hour: '2-digit', minute: '2-digit' })} · security alerts still arrive` : 'Pause all notifications'}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
        {live ? <CChip icon="bell" label="Resume now" onPress={() => set()} /> : ([[30, '30 min'], [60, '1 hour'], [480, '8 hours'], [1440, '1 day']] as const).map(([m, l]) => <CChip key={m} icon="mute" label={`Pause ${l}`} onPress={() => set(m)} />)}
      </View>
      <Text style={[ct.small, { marginTop: 10 }]}>Most notifications per hour (calls and account alerts always come through; the rest wait in the app)</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>{([[0, 'No limit'], [5, '5'], [10, '10'], [20, '20']] as const).map(([n, l]) =>
        <CChip key={n} label={l} active={(budget ?? 0) === n} onPress={() => setB(n)} />)}</View>
      {err ? <Text style={[ct.small, { color: CC.coral }]} accessibilityRole="alert">{err}</Text> : null}
    </View>
  );
}
