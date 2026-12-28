import { AlsoHere } from '../../components/AlsoHere';
import { RingSetup } from '../../shop/Ring';
import { TourSpot } from '../../components/Tour';
import { vfs, vsp } from '../../theme/tokens';
import { BringChatRow } from './OldChats';
import { AllFilesRow, MessageKeyCard } from '../MoreChat';
import { LineCard, Pick, useParts, whoWords } from '../../screens/ProfileParts';
import { saveText } from '../../lib/savePng';
import { allowedMarks, markStyle } from '../../lib/statusMarks';
import { EmptyArt } from '../../components/EmptyArt';
import { useSimple } from '../../lib/simple';
import { SettingsSimple } from '../../screens/SettingsSimple';
import { MoreTools } from '../../components/MoreTools';
import { shortWords } from '../shortWords';
import { maySignOut } from '../../lib/maySignOut';
import { usePulled } from '../../lib/usePulled';
import { fileKind, saysNothing } from '../../lib/fileName';
import { date, dateTime } from '../../lib/locale';
import { sizeText } from '../../lib/moreParts';
import { t as $t } from '../../lib/config';
import { block } from '../../lib/blocked';   // R114 port: unblock sends 'off', never a toggle that could block again
import { Mo, Rise } from '../../lib/motionKit';
import { Fx, ListSkeleton, useMotion } from '../../lib/motion';
import { MySnapScore } from '../SnapScore';
import { offeredTones, toneName, type Tone } from '../../lib/tonePreview';
import { Ev, Leaving, useLeave } from '../../lib/motionEvent';
import { CollapsibleSection, SectionsToolbar } from '../../components/Collapsible';
// Hush Control Room — every Hush (chat) setting in one place, all persisted on the server.
// Profile-level privacy → PATCH /me/profile · Hush prefs + quiet hours → GET/PATCH /me/hush-settings (backend/app/routes_hush_settings.py)
import { FeedbackPrompt, TellUsRows } from '../../components/FeedbackPrompt';
import { SkySide } from '../../theme/skylineHooks';
import { catalogOn, itemId } from '../../lib/catalog10k';
import { StorageToolsCard, NotifRulesCard, PrivacyExceptionsCard } from '../cat10kCards';
import { inTurn, saver } from '../../lib/saver';
import React, { useCallback, useEffect, useState, useRef } from 'react';
import { useTaglines } from '../../components/Tagline';
const AboutLines = () => { const l = useTaglines('about'); return l ? <>{l.map(x => <Text key={x} style={[ct.small, { marginTop: 6 }]}>{x}</Text>)}</> : null; };   // 19 Dec taglines (OFF)
import { PushPrefsCard } from '../../screens/System';
import { MadeBy, MADE_BY } from '../../components/MadeBy';
import { View, Text, Platform } from 'react-native';
import { deviceWords } from '../../lib/encryptionWords';
import { useMyKey } from '../useMyKey';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useFocusEffect } from '@react-navigation/native';
import { CC, BUBBLE_THEMES } from '../theme';
import { ChatIcon } from '../ChatIcon';
import { CScreen, CHeader, CAvatar, CCard, CBtn, CChip, CRow, CToggle, useCToast, ct, CNotReady, CInput } from '../ui';
import { useChat, chat, type Profile } from '../useChat';
import { PartEnd } from '../PartEnd';
import { scope, same } from '../../lib/accountScope';
import { sharedGet } from '../../lib/sharedGet';
import { call, useSession, online } from '../../lib/api';
import { signOutEverywhere } from '../../lib/sync';
import { feature, useFeature, useConfig, useSwitch } from '../../lib/config';
import { CALL_PARTS, wants, type CallPart } from '../../lib/callParts';
import { useChatPrefs } from '../smart';
import { useMoodMine, useSendFxOn } from '../../lib/moodGates';
import { SCRIPTS, SCRIPT_NAMES } from '../../lib/indicTyping';
import { visibleSections } from '../../lib/creatorGrowth';
import { fingerprint, myPublicKey, ensureKeys } from '../e2ee';
import { SignInNeeded } from './Chats';
import { GhostHours } from '../GhostHours';
import { QuietNights } from '../QuietNights'; import type { Nights } from '../quietRules';

import { useHushPrefs, HushPrefs, hushSettings, patchHush, dropHush } from '../hushPrefs';
import { useShown } from '../vault';
import { HushChoices } from '../ChatExtras';
export type { HushPrefs };
type Who = HushPrefs['whoCanCall'];
type Quiet = { on: boolean; from: number; to: number; tzOffsetMin: number; weekend?: { on: boolean; from: number; to: number }; days?: Nights };
type HushState = { settings: HushPrefs; quietHours: Quiet; storage: { uploads: number; bytes: number }; archived: number; blocked: number };

/** Loads /me/hush-settings on focus; `patch` moves when the server has said yes (lib/saver). */
function useHush() {
  const [saved, setSaved] = useState(0);   // successful changes: the tick (R72)
  const [st, setSt] = useState<HushState | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useCToast();
  const load = useCallback(() => { if (online()) hushSettings<HushState>().then(r => { setSt(r); setErr(null); useHushPrefs.getState().set(r.settings); }).catch(e => setErr(e.message)); }, []);
  usePulled(useCallback(() => { dropHush(); load(); }, [load]));   // a pull is always fresh
  useFocusEffect(load);
  const latest = useRef<HushState | null>(null); latest.current = st;
  const keep = (r: HushState) => { latest.current = r; setSt(r); useHushPrefs.getState().set(r.settings); };
  const save = useRef(inTurn(saver<HushState>({ set: keep, load: () => hushSettings<HushState>(), fail: () => {} }))).current;
  /** A body made by a function is made when its turn comes, from what is saved by then: the server replaces a part like the weekend times as a whole. */
  const patch = async (body: any, ok = 'Saved') => { let no: any = null; if (await save(() => patchHush<HushState>(typeof body === 'function' ? body(latest.current) : body).catch(e => { no = e; throw e; }))) { show(ok); setSaved(n => n + 1); } else if (no) show(no.message, true); };
  return { st, err, patch, toast, show, reload: load, saved };
}
/** GET /me/profile alone into the chat store (shared: two screens at once make one call). */
const loadProfile = async () => { if (!online()) return; const mine = scope(), say = (v: true | string, r?: Profile) => { if (same(mine)) useChat.setState(s => ({ parts: { ...s.parts, profile: v }, ...(r ? { profile: r } : {}) })); };
  try { say(true, await sharedGet<Profile>('profile:' + (mine.account ?? ''), () => call<Profile>('GET', '/me/profile'), 2000)); } catch (e: any) { say(e?.message || 'Could not load'); throw e; } };
function useProfileSave() {
  const p = useChat(s => s.profile); const { toast, show } = useCToast(); const [saved, setSaved] = useState(0);
  useEffect(() => { if (!p) loadProfile().catch(() => {}); }, [p]);   // only the profile: loadAll was 6 calls (the whole inbox) behind one screen
  const run = useRef(inTurn(saver<void>({ set: () => {}, load: loadProfile, fail: () => {} }))).current;
  const save = async (b: any, ok = 'Saved') => { let no: any = null; if (await run(() => chat.saveProfile(b).then(() => {}, e => { no = e; throw e; }))) { show(ok); setSaved(n => n + 1); } else if (no) show(no.message, true); };
  return { p, save, toast, show, saved };
}
const Sec = ({ t }: { t: string }) => <Text style={[ct.tiny, { marginTop: 16, marginBottom: 8 }]}>{t}</Text>;
const Chips = <T extends string | number | null>({ opts, value, onPick }: { opts: [T, string][]; value: T; onPick: (v: T) => void }) => (
  <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}>{opts.map(([v, l]) => <CChip key={String(v)} label={l} active={value === v} onPress={() => onPick(v)} />)}</View>
);
const WHO: [Who, string][] = [['everyone', 'Everyone'], ['friends', 'Friends only'], ['nobody', 'Nobody']];
/** A failed load (network/server) with a retry — not CNotReady, which means "this feature hasn't shipped". */
const LoadFail = ({ what, err, onRetry }: { what: string; err: string; onRetry: () => void }) => <CCard><Text style={ct.small}>{$t("app.chat.screens.HushSettings.couldn_t_load", "Couldn't load")} {what}. {err}</Text><CBtn small kind="ghost" title={$t("app.chat.screens.HushSettings.try_again", "Try again")} onPress={onRetry} style={{ marginTop: 8, alignSelf: 'flex-start' }} /></CCard>;
const Loading = ({ err, title, onRetry }: { err: string | null; title: string; onRetry: () => void }) => <CScreen><CHeader title={title} />{err ? <LoadFail what="your settings" err={err} onRetry={onRetry} /> : <Text style={ct.small}>{$t("app.chat.screens.HushSettings.loading", "Loading…")}</Text>}</CScreen>;
function Off({ title }: { title: string }) { return <CScreen><CHeader title={title} /><CNotReady what="Hush Control Room is switched off" why="LoopVib turned this area off for now. Your existing settings still apply." /></CScreen>; }
const mb = (b: number) => sizeText(b) || '0 KB';

// ---------------- hub ----------------
import { SettingsFinder, SettingsSearchToggle } from '../../screens/SettingsFinder';
import { count } from '../../lib/plural';
const MARK_NAME: Record<string, string> = { ticks: 'Ticks', rings: 'Rings', face: 'Their face', words: 'Words', loop: 'Loop' };
export function HushSettings({ navigation, route }: any) {
  const simple = useSimple() && route?.params?.full !== true;   // Simple LoopVib: the same 8 groups as Glow; "All settings" opens this page in full
  const on = useFeature('hushSettings'); const sess = useSession(); const p = useChat(s => s.profile); const { st } = useHush();
  if (!on) return <Off title={$t("app.chat.screens.HushSettings.hush_control_room", "Hush Control Room")} />;
  if (!online()) return <SignInNeeded navigation={navigation} />;
  if (simple) return <SettingsSimple navigation={navigation} side="hush" />;
  const me = sess.accounts.find(a => a.id === sess.activeId); const go = (r: string, params?: any) => () => navigation.navigate(r, params);
  return (
    <CScreen>
      <CHeader title={$t("app.chat.screens.HushSettings.hush_control_room", "Hush Control Room")} sub={$t("app.chat.screens.HushSettings.your_quiet_side_your_rules", "Your quiet side, your rules")} />
      <SkySide.Provider value="hush"><SettingsFinder navigation={navigation} side="hush" /><MoreTools /></SkySide.Provider>
      <CCard onPress={go('HushProfile')} style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
        <CAvatar name={p?.name ?? me?.name ?? ''} h={me?.hue ?? 180} size={52} uri={p?.avatar_chat ?? p?.avatar_social} />
        <View style={{ flex: 1 }}><Text style={ct.h3}>{p?.name ?? me?.name}</Text><Text style={ct.small}>{[p?.handle ?? me?.handle, p ? p.chat_bio || 'No Hush bio yet' : ''].filter(Boolean).join(' · ')}</Text></View>
        <ChatIcon name="edit" size={18} color={CC.inkSoft} />
      </CCard>
      <SectionsToolbar hush screen="HushSettings" />
      <CollapsibleSection hush screen="HushSettings" id="account" index={0} title={$t("app.chat.screens.HushSettings.account", "Account")} summary={3}>
      <Rise motionKey="hush.r72_hush_settings_section_rows_stagger" index={0}><CCard>
        <CRow icon="user" title={$t("app.chat.screens.HushSettings.hush_profile", "Hush profile")} sub={$t("app.chat.screens.HushSettings.name_hush_bio_hush_photo", "Name, Hush bio, Hush photo")} onPress={go('HushProfile')} />
        <CRow icon="key" title={$t("app.chat.screens.HushSettings.change_id", "Change @ID")} sub={$t("app.chat.screens.HushSettings.id_any_time", "Any time, if the new one is free")} onPress={go('ChangeHandle')} />
        <CRow icon="switch" title={$t("app.chat.screens.HushSettings.accounts", "Accounts")} sub={`Switch between up to 5 · ${sess.accounts.length} on this device`} onPress={go('Accounts')} />
      </CCard></Rise>
      </CollapsibleSection>
      <CollapsibleSection hush screen="HushSettings" id="vibe-check" index={1} title={$t("app.chat.screens.HushSettings.vibe_check", "Vibe check")} summary={9}>
      <Rise motionKey="hush.r72_hush_settings_section_rows_stagger" index={1}><CCard>
        <CRow icon="ghost" title={$t("app.chat.screens.HushSettings.privacy", "Privacy")} sub={$t("app.chat.screens.HushSettings.who_can_whisper_you_last_seen_ghost_hour", "Who can message you, last seen, ghost hours, receipts")} onPress={go('HushPrivacy')} />
        <CRow icon="lock" title={$t("app.chat.screens.HushSettings.screenshot_protection", "Screenshot protection")} sub={$t("app.chat.screens.HushSettings.block_screenshots_in_chats_where_your_ph", "Block screenshots in chats, where your phone allows it")} onPress={go('ScreenProtection')} />
        <CRow icon="shield" title={$t("app.chat.screens.HushSettings.privacy_checkup", "Privacy checkup")} sub={$t("app.chat.screens.HushSettings.six_quick_checks_with_one_tap_fixes", "Six quick checks with one-tap fixes")} onPress={go('PrivacyCheckup')} />
        <CRow icon="shield" title={$t("app.chat.screens.HushSettings.blocked", "Blocked")} sub={st ? `${st.blocked} blocked` : 'People you blocked'} onPress={() => navigation.navigate('MutedAndBlocked', { module: 'hush' })} />
        <CRow icon="bell" title={$t("app.chat.screens.HushSettings.notifications", "Notifications")} sub={st?.quietHours.on ? `Quiet hours ${st.quietHours.from}:00–${st.quietHours.to}:00` : 'Notifications, groups, calls, moods'} onPress={go('HushNotifications')} />
        <CRow icon="chats" title={$t("app.chat.screens.HushSettings.chats", "Chats")} sub={$t("app.chat.screens.HushSettings.fade_timer_bubbles_font_size_downloads", "Fade timer, bubbles, font size, downloads")} onPress={go('HushChats')} />
        <CRow icon="folder" title={$t("app.chat.screens.HushSettings.archive", "Archive")} sub={st ? `${st.archived} archived` : 'Archived chats'} onPress={go('HushArchive')} />
        <CRow icon="phone" title={$t("app.chat.screens.HushSettings.calls", "Calls")} sub={$t("app.chat.screens.HushSettings.who_can_ring_you_data_saver", "Who can ring you, data saver")} onPress={go('HushCalls')} />
        <TourSpot id="hush.lock"><CRow icon="lock" title={$t("app.chat.screens.HushSettings.security", "Security")} sub={$t("app.chat.screens.HushSettings.encryption_key_chat_lock_sessions", "Encryption key, chat lock, sessions")} onPress={go('HushSecurity')} /></TourSpot>
        <CRow icon="clip" title={$t("app.chat.screens.HushSettings.storage_data", "Storage & data")} sub={st ? `${st.storage.uploads} uploads · ${mb(st.storage.bytes)}` : 'Outbox, uploads, cache'} onPress={go('HushStorage')} />
      </CCard></Rise>
      </CollapsibleSection>
      <CollapsibleSection hush screen="HushSettings" id="more" index={2} title={$t("app.chat.screens.HushSettings.more", "More")} summary={3}>
      <Rise motionKey="hush.r72_hush_settings_section_rows_stagger" index={2}><CCard>
        <CRow icon="globe" title={$t("app.chat.screens.HushSettings.language_region", "Language & region")} onPress={go('LanguageRegion')} />
        <CRow icon="board" title={$t("app.chat.screens.HushSettings.help", "Help")} sub={$t("app.chat.screens.HushSettings.hush_guide_house_rules_sos_lane", "Hush Guide, House Rules, SOS Lane")} onPress={go('ContentHub', { module: 'hush' })} />
        <CRow icon="spark" title={$t("app.chat.screens.HushSettings.about_hush", "About Hush")} onPress={go('HushAbout')} />
        <SettingsSearchToggle hush />
      </CCard></Rise>
      </CollapsibleSection>
      <MadeBy style={{ marginTop: 8 }} />
    </CScreen>
  );
}

// ---------------- profile ----------------
/** What a friend sees on my page in Hush (features.profileLine, hushPerson, hushGlowLink, all OFF). */
function HushProfileMore({ navigation }: any) {
  const { toast, show } = useCToast(); const say = (m: string, k?: any) => show(m, k === 'err'); const page = useSwitch('hushPerson'), glow = useSwitch('hushGlowLink'); const { v, put } = useParts(page, say); const { st, patch } = useHush(); const me = useSession(s => s.activeId);
  return <SkySide.Provider value="hush"><View style={{ marginTop: 12 }}><LineCard show={say} />
    {page ? <CCard>
      {st ? <Pick title={$t('app.chat.screens.HushSettings.who_photo', 'Who sees my Hush photo')} opts={whoWords()} value={st.settings.photoVisibility as any} onPick={x => patch({ photoVisibility: x })} /> : null}
      {glow && v ? <CRow icon="spark" title={$t('app.chat.screens.HushSettings.show_glow', 'Show my Glow profile here')} right={<CToggle label={$t('app.chat.screens.HushSettings.show_glow', 'Show my Glow profile here')} value={v.glowInHush} onChange={x => put({ glowInHush: x })} />} /> : null}
      <CRow icon="qr" title={$t('app.chat.screens.HushSettings.my_code', 'My code')} onPress={() => navigation.navigate('MyCode')} />
      <CRow icon="user" title={$t('app.chat.screens.HushSettings.see_mine', 'What friends see')} onPress={() => navigation.navigate('HushPerson', { id: me })} />
    </CCard> : null}{toast}</View></SkySide.Provider>;
}
export function HushProfile({ navigation }: any) {
  const { p, save, toast, saved } = useProfileSave(); const [name, setName] = useState(p?.name ?? ''); const [bio, setBio] = useState(p?.chat_bio ?? '');
  useEffect(() => { setName(p?.name ?? ''); setBio(p?.chat_bio ?? ''); }, [p?.name, p?.chat_bio]);
  if (!online()) return <SignInNeeded navigation={navigation} />;
  if (!p) return <CScreen><CHeader title={$t("app.chat.screens.HushSettings.hush_profile", "Hush profile")} /><PartEnd part="profile" own={loadProfile} /></CScreen>;      // an empty form here was saved over the real bio
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.HushSettings.hush_profile", "Hush profile")} sub={$t("app.chat.screens.HushSettings.what_your_squad_sees", "What your friends see")} />
      <CCard style={{ alignItems: 'center', gap: 8 }}>
        <CAvatar name={p?.name ?? ''} h={(p as any)?.hue ?? 180} size={84} uri={p?.avatar_chat ?? p?.avatar_social} />
        <CBtn small kind="ghost" icon="camera" title={p?.avatar_chat ? 'Change Hush photo' : 'Add a Hush-only photo'} onPress={() => navigation.navigate('EditProfile', { module: 'chat' })} />
        {p?.avatar_chat ? <CBtn small kind="ghost" icon="close" title={$t("app.chat.screens.HushSettings.use_my_glow_photo_instead", "Use my Glow photo instead")} onPress={() => save({ avatar_chat: '' }, 'Hush photo removed')} /> : null}
      </CCard>
      <CCard style={{ marginTop: 12 }}>
        <CInput label={$t("app.chat.screens.HushSettings.name", "Name")} value={name} onChangeText={setName} maxLength={60} />
        <Ev motionKey="hush.r72_hush_settings_about_text_saved" kind="rise" trigger={saved}><CInput label={$t("app.chat.screens.HushSettings.hush_bio_140", "Hush bio (140)")} value={bio} onChangeText={setBio} maxLength={140} placeholder={$t("app.chat.screens.HushSettings.lowkey_online", "lowkey online")} /></Ev>
        <CBtn small title={$t("app.chat.screens.HushSettings.save", "Save")} icon="check" disabled={!name.trim()} onPress={() => save({ name: name.trim(), chat_bio: bio }, 'Profile updated')} />
      </CCard>
      <HushProfileMore navigation={navigation} />
    </CScreen>{toast}</View>
  );
}

// ---------------- privacy ----------------
const FindMeRow = ({ navigation }: any) => (useSwitch('findRequest') ? <CCard style={{ marginBottom: 12 }}><CRow icon="search" title={$t('app.screens.ProfileParts.find_me', 'Who can find me')} onPress={() => navigation.navigate('WhoFindsMe')} /></CCard> : null);
export function HushPrivacy({ navigation }: any) {
  const growthOn = useConfig(x => visibleSections({ features: x.cfg.features as any, defaults: (x.cfg as any).defaults }, 'hush').length > 0);   // R53/R54 picture P: Hush's own switches (OFF)
  const { p, save, toast: t1, saved: s1 } = useProfileSave(); const { st, err, patch, toast, show, reload, saved: s2 } = useHush();
  const addOn = useConfig(x => (x.cfg.features as any).groupAddChoice === true);
  const fRR = useFeature('readReceipts'); const fTyping = useFeature('typing');
  const moodCircleOn = useFeature('moodCircle'); const [muted, setMuted] = useState<any[]>([]);
  useEffect(() => { if (moodCircleOn && online()) call<any[]>('GET', '/me/mood-mutes').then(setMuted).catch(() => {}); }, [moodCircleOn]); const vaultOn = useFeature('hiddenVault');
  const perr = useChat(c => c.error);
  if (!st) return <Loading err={err ?? (p ? null : perr)} title={$t("app.chat.screens.HushSettings.privacy", "Privacy")} onRetry={() => { reload(); loadProfile().catch(() => {}); }} />;   // renders on the Hush settings alone; the profile rows fill in when it comes   // never a default in the place of what is set
  const s = st.settings;
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.HushSettings.privacy", "Privacy")} sub={$t("app.chat.screens.HushSettings.vibe_check_who_gets_in", "Who can reach you and what they see")} />
      <HushChoices /><FindMeRow navigation={navigation} /><MessageKeyCard show={show} />
      {s1 + s2 ? <Ev motionKey="hush.r72_hush_safety_privacy_setting_row_confirm_tick" kind="pop" trigger={s1 + s2} style={{ alignSelf: 'flex-end', marginTop: -36, marginBottom: 12 }}><View accessible accessibilityLabel={$t("app.chat.screens.HushSettings.saved", "Saved")}><ChatIcon name="check" size={18} color={CC.teal} /></View></Ev> : null}
      <MySnapScore uid={useSession.getState().activeId} />
      {s1 + s2 ? <Ev motionKey="hush.r72_hush_safety_privacy_setting_row_confirm_tick" kind="pop" trigger={s1 + s2} style={{ alignSelf: 'flex-end', marginTop: -36, marginBottom: 12 }}><View accessible accessibilityLabel={$t("app.chat.screens.HushSettings.saved", "Saved")}><ChatIcon name="check" size={18} color={CC.teal} /></View></Ev> : null}
      <PrivacyExceptionsCard />
      {moodCircleOn && muted.length ? <CCard style={{ marginBottom: 12 }}>
        <Text style={[ct.h3, { marginBottom: 6 }]}>{$t("app.chat.screens.HushSettings.muted_moods", "Muted Moods ·")} {muted.length}</Text>
        {muted.map((m: any) => <View key={m.user.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: vsp(6) }}>
          <Text style={[ct.h3, { flex: 1, fontSize: vfs(15) }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{m.user.name} <Text style={ct.small}>{m.user.handle}</Text></Text>
          <CBtn small kind="ghost" title={$t("app.chat.screens.HushSettings.unmute", "Unmute")} onPress={() => call('DELETE', `/me/mood-mutes/${m.user.id}`).then(() => setMuted(muted.filter((x: any) => x.user.id !== m.user.id))).catch(e => show(e?.message ?? $t('app.chat.screens.HushSettings.not_changed_please_try_again', 'Not changed. Please try again.'), true))} /></View>)}
      </CCard> : null}
      {vaultOn ? <CCard onPress={() => navigation.navigate('HushVault')} style={{ marginBottom: 12, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
        <ChatIcon name="ghost" size={22} color={CC.teal} /><View style={{ flex: 1 }}><Text style={ct.h3}>{$t("app.chat.screens.HushSettings.hidden_vault", "Hidden Vault")}</Text><Text style={ct.small}>{$t("app.chat.screens.HushSettings.pin_locked_chats_decoy_pin_tip_long_pres", "PIN-locked chats, decoy PIN. Tip: long-press the Hush title to open it.")}</Text></View></CCard> : null}
      <CCard>
        {p ? <Text style={[ct.small, { fontWeight: '700', color: CC.ink }]}>{$t("app.chat.screens.HushSettings.who_can_whisper_me", "Who can message me")}</Text> : null}
        {p ? <Chips opts={WHO} value={(p?.who_can_message ?? 'everyone') as Who} onPick={v => save({ who_can_message: v })} /> : null}
        {addOn || (s.whoCanAdd && s.whoCanAdd !== 'everyone') ? <><Text style={[ct.small, { fontWeight: '700', color: CC.ink }]}>{$t('app.chat.screens.HushSettings.who_can_add', 'Who can add me to groups')}</Text>
          <Chips opts={[['everyone', $t('app.chat.screens.HushSettings.add_everyone', 'Everyone')], ['friends', $t('app.chat.screens.HushSettings.add_friends', 'Friends only')], ['ask', $t('app.chat.screens.HushSettings.add_ask', 'Ask me first')], ['nobody', $t('app.chat.screens.HushSettings.add_nobody', 'Nobody')]].filter(([v]) => addOn || v === 'everyone' || v === s.whoCanAdd) as [NonNullable<HushPrefs['whoCanAdd']>, string][]} value={s.whoCanAdd ?? 'everyone'} onPick={v => patch({ whoCanAdd: v })} />
          <Text style={[ct.small, { marginBottom: 8 }]}>{$t('app.chat.screens.HushSettings.add_note', 'You can always join a group yourself with its link or code.')}</Text></> : null}
        <Text style={[ct.small, { fontWeight: '700', color: CC.ink }]}>{$t("app.chat.screens.HushSettings.who_sees_my_hush_photo", "Who sees my Hush photo")}</Text>
        <Chips opts={WHO} value={s.photoVisibility} onPick={v => patch({ photoVisibility: v })} />
        <PhotoExcept hidden={(s as any).photoHideFrom ?? []} onChange={ids => patch({ photoHideFrom: ids })} />
      </CCard>
      <CCard style={{ marginTop: 12 }}>
        {p ? <CRow icon="clock" title={$t("app.chat.screens.HushSettings.last_seen", "Last seen")} sub={$t("app.chat.screens.HushSettings.off_you_won_t_see_others_last_seen_eithe", "Off = you won't see others' last seen either")} right={<CToggle value={p?.last_seen_visible !== false} onChange={v => save({ last_seen_visible: v })} label={$t("app.chat.screens.HushSettings.last_seen", "Last seen")} />} /> : null}
        {p ? <CRow icon="moon" title={$t("app.chat.screens.HushSettings.ghost_hours", "Ghost hours")} sub={$t("app.chat.screens.HushSettings.hide_online_status_typing", "Hide online status & typing")} right={<CToggle value={!!p?.ghost_hours} onChange={v => save({ ghost_hours: v })} label={$t("app.chat.screens.HushSettings.ghost_hours", "Ghost hours")} />} /> : null}
        {p ? <GhostHours at={p.ghost_at} save={b => save(b)} /> : null}
        {fRR && p ? <CRow icon="check" title={$t("app.chat.screens.HushSettings.read_receipts", "Read receipts")} sub={$t("app.chat.screens.HushSettings.off_no_seen_ticks_both_ways", "Off = no seen ticks both ways")} right={<CToggle value={p?.chat_read_receipts !== false} onChange={v => save({ chat_read_receipts: v })} label={$t("app.chat.screens.HushSettings.read_receipts", "Read receipts")} />} /> : null}
        <CRow icon="bell" title={$t("app.chat.screens.HushSettings.let_friends_mark_urgent", "Let friends mark urgent")} sub={$t("app.chat.screens.HushSettings.a_friend_can_mark_up_to_3_messages_a_day", "A friend can mark up to 3 messages a day as urgent; those still reach you in quiet hours or a pause. Mutes still apply.")} right={<CToggle value={s.allowUrgent === 'friends'} onChange={v => patch({ allowUrgent: v ? 'friends' : 'nobody' })} label={$t("app.chat.screens.HushSettings.let_friends_mark_urgent", "Let friends mark urgent")} />} />
        <CRow icon="heart" title={$t("app.chat.screens.HushSettings.private_reactions", "Private reactions")} sub={$t("app.chat.screens.HushSettings.others_see_the_reaction_not_that_it_was_", "Others see the reaction, not that it was you (applies to new reactions)")} right={<CToggle value={!!s.privateReactions} onChange={v => patch({ privateReactions: v })} label={$t("app.chat.screens.HushSettings.private_reactions", "Private reactions")} />} />
        {fTyping ? <CRow icon="edit" title={$t("app.chat.screens.HushSettings.show_when_i_m_typing", "Show when I'm typing")} sub={$t("app.chat.screens.HushSettings.let_people_see_the_typing_dots", "Let people see the typing dots")} right={<CToggle value={s.typingVisible} onChange={v => patch({ typingVisible: v })} label={$t("app.chat.screens.HushSettings.typing_indicator", "Typing indicator")} />} /> : null}
        {p ? <CRow icon="ghost" title={$t("app.chat.screens.HushSettings.hidden_identity", "Hidden identity")} sub={$t("app.chat.screens.HushSettings.only_friends_with_your_exact_id_find_you", "Only friends with your exact @ID find you")} right={<CToggle value={!!p?.hidden} onChange={v => save({ hidden: v })} label={$t("app.chat.screens.HushSettings.hidden_identity", "Hidden identity")} />} /> : null}
      </CCard>
      {growthOn ? <CCard style={{ marginTop: 12 }}><CRow icon="star" title={$t("app.chat.screens.HushSettings.creator_tools", "Creator tools")} sub={$t("app.chat.screens.HushSettings.guides_and_channel_analytics_the_admin_t", "Guides and channel analytics the admin turned on for Hush")} onPress={() => navigation.navigate('CreatorGrowth', { mode: 'hush' })} /></CCard> : null}
      <CCard style={{ marginTop: 12 }}><Ev motionKey="both.r132_safety_block_done" kind="pop" when={st.blocked > 0} trigger={st.blocked}><CRow icon="shield" title={$t("app.chat.screens.HushSettings.blocked", "Blocked")} sub={`${st.blocked} blocked`} onPress={() => navigation.navigate('MutedAndBlocked', { module: 'hush' })} /></Ev></CCard>
    </CScreen>{toast}{t1}</View>
  );
}

export function HushBlocked() {
  const { going, leave } = useLeave('hush.r72_hush_safety_privacy_unblock_row_fade');   // R72 (OFF)
  const [list, setList] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useCToast();
  const load = useCallback(() => { setErr(null); call<any[]>('GET', '/me/blocked').then(setList).catch(e => setErr(e.message)); }, []);
  usePulled(load);
  useFocusEffect(load);
  const unblock = (x: any) => block(x.id, false).then(() => { setList(l => (l ?? []).filter(y => y.id !== x.id)); show(`Unblocked ${x.handle}`); }).catch(e => show(e.message, true));
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.HushSettings.blocked", "Blocked")} sub={$t("app.chat.screens.HushSettings.they_can_t_message_call_or_find_you", "They can't message, call or find you")} />
      {err ? <LoadFail what="your blocked list" err={err} onRetry={load} /> : !list ? <ListSkeleton hush rows={3} label={$t("app.chat.screens.HushSettings.loading", "Loading…")} /> : list.length === 0 ? <CCard><EmptyArt k="both.r132_screen_blocked_seen_empty_art" icon="shield" /><Text style={ct.small}>{$t("app.chat.screens.HushSettings.nobody_blocked_peaceful", "Nobody blocked. Peaceful.")}</Text></CCard> : (
        <CCard>{list.map(x => <Leaving key={x.id} going={going.has(x.id)}><CRow title={x.name} sub={x.handle} right={<CBtn small kind="ghost" title={$t("app.chat.screens.HushSettings.unblock", "Unblock")} onPress={() => { if (!going.has(x.id)) leave(x.id, () => unblock(x)); }} />} /></Leaving>)}</CCard>
      )}
    </CScreen>{toast}</View>
  );
}

// ---------------- notifications ----------------
const HOURS = Array.from({ length: 24 }, (_, i) => i);
export function HushNotifications({ navigation }: any) {
  const { st, err, patch, toast, show, reload } = useHush(); const fPush = useFeature('push'); const fCalls = useFeature('calls');
  if (!st) return <Loading err={err} title={$t("app.chat.screens.HushSettings.notifications", "Notifications")} onRetry={reload} />;
  const n = st.settings.notif; const q = st.quietHours;
  const tz = -new Date().getTimezoneOffset();
  const N = (k: keyof typeof n, icon: any, title: string, sub: string) => <CRow icon={icon} title={title} sub={sub} right={<CToggle value={n[k]} onChange={v => patch({ notif: { [k]: v } })} label={title} />} />;
  const test = async () => {
    try {
      const reg = await import('../../lib/push').then(m => m.registerPush());
      const r = await call<any>('POST', '/me/push-test');
      show(r.sent ? `Test notification sent to ${count(r.devices, $t("app.chat.screens.HushSettings.device_one", "device"), $t("app.chat.screens.HushSettings.device_other", "devices"))}` : reg.message || 'Notifications are not set up on this phone yet', !r.sent);
    } catch (e: any) { show(e.message, true); }
  };
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.HushSettings.notifications", "Notifications")} sub={$t("app.chat.screens.HushSettings.pings_on_your_terms", "Pings, on your terms")} />
      <SectionsToolbar hush screen="HushNotifications" />
      <CollapsibleSection hush screen="HushNotifications" id="pings" index={0} title={$t("app.chat.screens.HushSettings.pings", "Pings")} summary={`${(Object.keys(n) as (keyof typeof n)[]).filter(k => n[k]).length} on`}>
      <CCard>
        {N('messages', 'chats', 'Messages', '1:1 chats')}
        {N('groups', 'friends', 'Groups and local groups', 'Group chats and local group channels')}
        {fCalls ? N('calls', 'phone', 'Calls', 'Voice & face calls') : null}
        {N('moods', 'vibes', 'Moods', 'When a friend shares a Mood')}
        <PausePings />
        {N('previews', 'eye', 'Message previews', 'Show text in the banner')}
        <TonePreview />
        {N('senders', 'user', 'Show who wrote', 'Off: banners say only “LoopVib · New message”')}
      </CCard>
      </CollapsibleSection>
      <CollapsibleSection hush screen="HushNotifications" id="push" index={1} title={$t("app.chat.screens.HushSettings.push_on_this_account_glow_hush", "Push on this account · Glow + Hush")}>
      {fPush ? <PushPrefsCard /> : null}
      {fPush ? <NotifRulesCard /> : null}
      </CollapsibleSection>
      <CollapsibleSection hush screen="HushNotifications" id="quiet-hours" index={2} title={$t("app.chat.screens.HushSettings.quiet_hours", "Quiet hours")} summary={q.on ? `${q.from}:00–${q.to}:00` : 'Off'}>
      <CCard>
        <CRow icon="moon" title={$t("app.chat.screens.HushSettings.quiet_hours", "Quiet hours")} sub={$t("app.chat.screens.HushSettings.no_push_pings_in_this_window_calls_too", "No notifications in this time (calls too)")} right={<CToggle value={q.on} onChange={v => patch({ quietHours: { on: v, tzOffsetMin: tz } }, v ? 'Quiet hours on' : 'Quiet hours off')} label={$t("app.chat.screens.HushSettings.quiet_hours", "Quiet hours")} />} />
        {q.on ? <>
          <Text style={[ct.small, { marginTop: 6 }]}>{$t("app.chat.screens.HushSettings.from", "From")}</Text>
          <Chips opts={HOURS.filter(h => h >= 18 || h <= 2).map(h => [h, `${h}:00`] as [number, string])} value={q.from} onPick={v => patch({ quietHours: { from: v, tzOffsetMin: tz } })} />
          <Text style={ct.small}>{$t("app.chat.screens.HushSettings.until", "Until")}</Text>
          <Chips opts={HOURS.filter(h => h >= 5 && h <= 11).map(h => [h, `${h}:00`] as [number, string])} value={q.to} onPick={v => patch({ quietHours: { to: v, tzOffsetMin: tz } })} />
          {(() => { const w = q.weekend ?? { on: false, from: 23, to: 9 }; const setW = (x: Partial<typeof w>, ok?: string) => patch((now: HushState | null) => ({ quietHours: { weekend: { ...w, ...now?.quietHours?.weekend, ...x }, tzOffsetMin: tz } }), ok);
            return <>
              <CRow icon="moon" title={$t("app.chat.screens.HushSettings.different_on_weekends", "Different on weekends")} sub={$t("app.chat.screens.HushSettings.friday_and_saturday_nights_use_their_own", "Friday and Saturday nights use their own times")} right={<CToggle value={w.on} onChange={v => setW({ on: v }, v ? 'Weekend times on' : 'Same every night')} label={$t("app.chat.screens.HushSettings.different_on_weekends", "Different on weekends")} />} />
              {w.on ? <>
                <Text style={ct.small}>{$t("app.chat.screens.HushSettings.weekend_from", "Weekend from")}</Text>
                <Chips opts={HOURS.filter(h => h >= 18 || h <= 2).map(h => [h, `${h}:00`] as [number, string])} value={w.from} onPick={v => setW({ from: v })} />
                <Text style={ct.small}>{$t("app.chat.screens.HushSettings.weekend_until", "Weekend until")}</Text>
                <Chips opts={HOURS.filter(h => h >= 5 && h <= 12).map(h => [h, `${h}:00`] as [number, string])} value={w.to} onPick={v => setW({ to: v })} />
              </> : null}
            </>; })()}
          <QuietNights days={q.days} usual={q} save={days => patch({ quietHours: { days, tzOffsetMin: tz } })} />
        </> : null}
      </CCard>
      </CollapsibleSection>
      <AlsoHere hush routes={['HushNightOwl', 'FocusModes', 'Wellbeing']} navigation={navigation} />
      {fPush ? <CBtn kind="ghost" icon="bell" title={$t("app.chat.screens.HushSettings.register_this_device_send_a_test_ping", "Send me a test notification")} style={{ marginTop: 16 }} onPress={test} /> : null}
    </CScreen>{toast}</View>
  );
}

// ---------------- chats ----------------
export function HushChats({ navigation }: any) {
  const [cleared, setCleared] = useState(0), photoCol = useSwitch('photoColours');
  const { st, err, patch, toast, show, reload } = useHush(); const fFade = useFeature('fadeChat'), quiet = useFeature('hideOffButtons'); const fExport = useFeature('chatExport');
  const smartAdmin = useConfig(x => (x.cfg.features as any).smartFolders === true); const smartUser = useChatPrefs(x => x.smartFolders);   // audit-A H11
  const scriptAdmin = useConfig(x => (x.cfg.features as any).indicTyping === true); const script = useChatPrefs(x => x.typingScript);   // R162 (OFF): typing help for more scripts
  const featsHere = useConfig(x => x.cfg.features as any); const marksOk = allowedMarks(featsHere);   // owner 15 Dec: round status marks (msgMarks, OFF)
  const tapAdmin = useConfig(x => (x.cfg.features as any).chatDoubleTap === true); const pullAdmin = useConfig(x => (x.cfg.features as any).chatPullReply === true);   // owner, 15 Dec
  const suggestAdmin = useConfig(x => (x.cfg.features as any).smartReplyChoice === true); const suggestUser = useChatPrefs(x => x.suggest); const fxAdmin = useSendFxOn('hush'); const fxUser = useChatPrefs(x => x.fxPlay); const moodAdmin = useConfig(x => (x.cfg.features as any).chatMoodSet === true); const moodMine = useMoodMine(x => x.show);   // curated 089
  // how much this phone keeps for offline reading, before you clear it
  const [cacheKB, setCacheKB] = useState<number | null>(null);
  useEffect(() => { AsyncStorage.getItem(`vibeloop-chat-cache-${useSession.getState().activeId}`).then(v => setCacheKB(v ? Math.max(1, Math.round(v.length / 1024)) : 0)).catch(() => setCacheKB(null)); }, []);
  if (!st) return <Loading err={err} title={$t("app.chat.screens.HushSettings.chats", "Chats")} onRetry={reload} />;
  const s = st.settings;
  const exportAll = async () => {
    try {
      const data = await call<any>('GET', '/me/hush-export', undefined, 60000); const json = JSON.stringify(data, null, 2);
      if (await saveText(json, `hush-export-${new Date().toISOString().slice(0, 10)}`, 'json')) show(`Exported ${data.conversations.length} chats`);
    } catch (e: any) { show(e.message, true); }
  };
  const clearCache = async () => { setCacheKB(0); const id = useSession.getState().activeId; await AsyncStorage.removeItem(`vibeloop-chat-cache-${id}`).catch(() => {}); setCleared(n => n + 1); show($t('app.chat.screens.HushSettings.offline_cache_cleared_chats_re', 'Offline cache cleared — chats reload from the server')); chat.loadAll().catch(() => {}); };
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.HushSettings.chats", "Chats")} sub={$t("app.chat.screens.HushSettings.how_hush_looks_behaves", "How Hush looks & behaves")} />
      <SkySide.Provider value="hush"><FeedbackPrompt app="hush" /><TellUsRows navigation={navigation} app="hush" /></SkySide.Provider>
      <BringChatRow navigation={navigation} />
      {fFade ? <CCard>
        <Text style={[ct.small, { fontWeight: '700', color: CC.ink }]}>{$t("app.chat.screens.HushSettings.default_fade_timer_for_new_chats", "Default fade timer for new chats")}</Text>
        <Chips opts={[[null, 'Off'], [3600, '1 hour'], [86400, '24 hours'], [604800, '7 days']]} value={s.defaultFadeSec} onPick={v => patch({ defaultFadeSec: v })} />
      </CCard> : quiet ? null : <CCard><Text style={ct.small}>{$t("app.chat.screens.HushSettings.disappearing_messages_are_turned_off_by_", "Disappearing messages are turned off by LoopVib.")}</Text></CCard>}
      <CCard style={{ marginTop: 12 }}>
        <Text style={[ct.small, { fontWeight: '700', color: CC.ink }]}>{$t("app.chat.screens.HushSettings.bubble_drip_default_theme", "Bubble drip (default theme)")}</Text>
        <Chips opts={Object.keys(BUBBLE_THEMES).map(k => [k, k[0].toUpperCase() + k.slice(1)] as [string, string])} value={s.bubbleTheme} onPick={v => patch({ bubbleTheme: v })} />
        <View style={{ flexDirection: 'row', gap: 6 }}>{Object.entries(BUBBLE_THEMES).map(([k, [a]]) => <View key={k} style={{ flex: 1, height: 8, borderRadius: 4, backgroundColor: a, opacity: k === s.bubbleTheme ? 1 : 0.3 }} />)}</View>
        {photoCol ? <CRow icon="camera" title={$t('app.engines.Colours.title', 'Colours from a photo')} sub={s.bubbleTheme.startsWith('photo:') ? $t('app.engines.Colours.worn', 'Your bubbles wear the colours of your photo') : $t('app.engines.Colours.sub', 'Your own photo gives the colours')} onPress={() => navigation.navigate('PhotoColours')} /> : null}
        <Text style={[ct.small, { fontWeight: '700', color: CC.ink, marginTop: 12 }]}>{$t("app.chat.screens.HushSettings.text_size", "Text size")}</Text>
        <Chips opts={[['s', 'Small'], ['m', 'Normal'], ['l', 'Large'], ['xl', 'Huge']]} value={s.fontSize} onPick={v => patch({ fontSize: v })} />
        {smartAdmin ? <CRow icon="folder" title={$t("app.chat.screens.HushSettings.smart_folders", "Smart folders")} sub={$t("app.chat.screens.HushSettings.smart_folders_sub", "Unread, Muted, Family and Work folders fill themselves, on this phone")} right={<CToggle value={smartUser !== false} onChange={v => useChatPrefs.getState().setSmartFolders(v)} label={$t("app.chat.screens.HushSettings.smart_folders", "Smart folders")} />} /> : null}
        {scriptAdmin ? <View style={{ paddingVertical: vsp(10) }}><Text style={{ fontWeight: '700', fontSize: vfs(15), color: CC.ink }}>{$t("app.chat.screens.HushSettings.typing_help", "Typing help")}</Text>
          <Text style={[ct.small, { marginTop: 2, marginBottom: 8 }]}>{$t("app.chat.screens.HushSettings.typing_help_sub", "Type in English letters and tap the word in your script. Made on this phone; nothing is sent.")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}><CChip label={$t("app.chat.screens.HushSettings.typing_help_off", "Off")} active={!script} onPress={() => useChatPrefs.getState().setTypingScript(null)} />
            {SCRIPTS.map(k => <CChip key={k} label={SCRIPT_NAMES[k]} active={script === k} onPress={() => useChatPrefs.getState().setTypingScript(k)} />)}</View></View> : null}
        {suggestAdmin ? <CRow icon="spark" title={$t("app.chat.screens.HushSettings.suggested_replies", "Suggested replies")} sub={$t("app.chat.screens.HushSettings.suggested_replies_sub", "Made on this phone. A tap fills the message box; you send it.")} right={<CToggle value={suggestUser !== false} onChange={v => useChatPrefs.getState().setSuggest(v)} label={$t("app.chat.screens.HushSettings.suggested_replies", "Suggested replies")} />} /> : null}
        {fxAdmin ? <CRow icon="spark" title={$t("app.chat.screens.HushSettings.fx_play", "Play effects sent to me")} sub={$t("app.chat.screens.HushSettings.fx_play_sub", "Off: a message with an effect arrives as plain text on this phone. You can still send effects.")} right={<CToggle value={fxUser !== false} onChange={v => useChatPrefs.getState().setFxPlay(v)} label={$t("app.chat.screens.HushSettings.fx_play", "Play effects sent to me")} />} /> : null}
        {moodAdmin ? <CRow icon="spark" title={$t("app.chat.screens.HushSettings.mood_set", "Mood emoji")} sub={$t("app.chat.screens.HushSettings.mood_set_sub", "The mood tabs in the emoji picker, big mood emoji and mood reactions. Off: what people send still shows as plain emoji.")} right={<CToggle value={moodMine} onChange={v => useMoodMine.getState().setShow(v)} label={$t("app.chat.screens.HushSettings.mood_set", "Mood emoji")} />} /> : null}
        {marksOk.length ? <View style={{ paddingVertical: vsp(10) }}><Text style={{ fontWeight: '700', fontSize: vfs(15), color: CC.ink }}>{$t("app.chat.screens.HushSettings.marks", "Message status marks")}</Text>
          <Text style={[ct.small, { marginTop: 2, marginBottom: 8 }]}>{$t("app.chat.screens.HushSettings.marks_sub", "How you see sent, delivered and seen on your messages.")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{(['ticks', ...marksOk] as const).map(k => <CChip key={k} label={MARK_NAME[k]} active={markStyle(featsHere, s.marks) === k} onPress={() => patch({ marks: k } as any)} />)}</View></View> : null}
        <CRow icon="send" title={$t("app.chat.screens.HushSettings.enter_to_send", "Enter to send")} sub={$t("app.chat.screens.HushSettings.return_key_sends_instead_of_new_line", "Return key sends instead of new line")} right={<CToggle value={s.enterToSend} onChange={v => patch({ enterToSend: v })} label={$t("app.chat.screens.HushSettings.enter_to_send", "Enter to send")} />} />
        {tapAdmin ? <CRow icon="heart" title={$t("app.chat.screens.HushSettings.double_tap", "Double tap to react")} sub={$t("app.chat.screens.HushSettings.double_tap_sub", "Two taps on a message send a heart")} right={<CToggle value={s.doubleTap !== false} onChange={v => patch({ doubleTap: v })} label={$t("app.chat.screens.HushSettings.double_tap", "Double tap to react")} />} /> : null}
        {pullAdmin ? <CRow icon="reply" title={$t("app.chat.screens.HushSettings.pull_reply", "Pull to reply")} sub={$t("app.chat.screens.HushSettings.pull_reply_sub", "Pull a message or a Glow comment to the right")} right={<CToggle value={s.pullReply !== false} onChange={v => patch({ pullReply: v })} label={$t("app.chat.screens.HushSettings.pull_reply", "Pull to reply")} />} /> : null}
      </CCard>
      <Sec t="MEDIA AUTO-DOWNLOAD" />
      <CCard>
        <CRow icon="globe" title={$t("app.chat.screens.HushSettings.on_wi_fi", "On Wi-Fi")} right={<CToggle value={s.autoDownload.wifi} onChange={v => patch({ autoDownload: { wifi: v } })} label={$t("app.chat.screens.HushSettings.auto_download_on_wi_fi", "Auto-download on Wi-Fi")} />} />
        <CRow icon="phone" title={$t("app.chat.screens.HushSettings.on_mobile_data", "On mobile data")} right={<CToggle value={s.autoDownload.cellular} onChange={v => patch({ autoDownload: { cellular: v } })} label={$t("app.chat.screens.HushSettings.auto_download_on_mobile_data", "Auto-download on mobile data")} />} />
      </CCard>
      <Sec t="HISTORY" />
      <CCard>
        <CRow icon="folder" title={$t("app.chat.screens.HushSettings.archived_chats", "Archived chats")} sub={`${st.archived} archived`} onPress={() => navigation.navigate('HushArchive')} />
        {fExport ? <CRow icon="share" title={$t("app.chat.screens.HushSettings.export_all_chats", "Export all chats")} sub={$t("app.chat.screens.HushSettings.json_file_encrypted_messages_stay_sealed", "A file for your own records. Encrypted messages stay sealed")} onPress={exportAll} /> : null}
        <Ev motionKey="both.storage_cleanup" kind="pop" trigger={cleared}><Ev motionKey="hush.r72_hush_media_private_free_up_done" kind="drop" trigger={cleared}><CRow icon="undo" title={$t("app.chat.screens.HushSettings.clear_saved_copies", "Clear saved copies")} sub={`${$t("app.chat.screens.HushSettings.removes_chats_saved_on_this_device_only", "Removes chats saved on this device only")}${cacheKB != null && catalogOn(itemId(46, 7, 1), 'hush') ? ` · using ${cacheKB >= 1024 ? (cacheKB / 1024).toFixed(1) + ' MB' : cacheKB + ' KB'}` : ''}`} onPress={clearCache} /></Ev></Ev>
      </CCard>
    </CScreen>{toast}</View>
  );
}

export function HushArchive({ navigation }: any) {
  const { going, leave } = useLeave('hush.r72_hush_chats_unarchive_slide_back');   // R72 (OFF)
  const shown = useShown();
  const [list, setList] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useCToast();
  const load = useCallback(() => { setErr(null); call<any[]>('GET', '/me/hush-archive').then(setList).catch(e => setErr(e.message)); }, []);
  usePulled(load);
  useFocusEffect(load);
  const unarchive = (c: any) => chat.archive(c.id, false).then(() => { setList(l => (l ?? []).filter(x => x.id !== c.id)); show($t('app.chat.screens.HushSettings.moved_back_to_chats', 'Moved back to Chats')); }).catch(e => show(e.message, true));
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.HushSettings.archive", "Archive")} sub={$t("app.chat.screens.HushSettings.out_of_sight_not_deleted", "Out of sight, not deleted")} />
      {err ? <LoadFail what="your archive" err={err} onRetry={load} /> : !list ? <ListSkeleton hush rows={3} label={$t("app.chat.screens.HushSettings.loading", "Loading…")} /> : list.length === 0 ? <CCard><Text style={ct.small}>{$t("app.chat.screens.HushSettings.nothing_archived_yet", "Nothing archived yet.")}</Text></CCard> : (
        <CCard>{list.filter(c => shown(c.id)).map(c => <Leaving key={c.id} going={going.has(c.id)}><CRow icon="chats" title={c.title} sub={shortWords(c.last?.text) || (c.group ? 'Group' : 'Chat')} onPress={() => navigation.navigate('ChatRoom', { id: c.id })} right={<CBtn small kind="ghost" title={$t("app.chat.screens.HushSettings.unarchive", "Unarchive")} onPress={() => { if (!going.has(c.id)) leave(c.id, () => unarchive(c)); }} />} /></Leaving>)}</CCard>
      )}
    </CScreen>{toast}</View>
  );
}

// ---------------- calls ----------------
const partWords = (): Partial<Record<CallPart, [string, string, 'bell' | 'reply' | 'phone' | 'chats' | 'friends' | 'mic']>> => ({
  callRinging: [$t('app.chat.CallParts.s_ring', 'Ring when the phone is locked'), $t('app.chat.CallParts.s_ring_sub', 'A call fills the screen, also when LoopVib is closed'), 'bell'],
  callQuickReply: [$t('app.chat.CallParts.s_quick', 'Answer a call with a message'), $t('app.chat.CallParts.s_quick_sub', 'Message and Remind me are shown when someone calls'), 'reply'],
  callWaiting: [$t('app.chat.CallParts.s_second', 'A second person calling'), $t('app.chat.CallParts.s_second_sub', 'You can answer them during a call. They are told you are speaking to someone else, never who.'), 'phone'],
  callMini: [$t('app.chat.CallParts.s_mini', 'Small call window'), $t('app.chat.CallParts.s_mini_sub', 'Keep talking while you chat or look around'), 'chats'],
  callAddPeople: [$t('app.chat.CallParts.s_add', 'Add people to a call'), $t('app.chat.CallParts.s_add_sub', 'You can bring another person into a call'), 'friends'],
  callNoAnswer: [$t('app.chat.CallParts.s_none', 'After a call with no answer'), $t('app.chat.CallParts.s_none_sub', 'Leave a message or be told when the person is free. Off: nobody is told when you are free.'), 'mic'],
});
export function HushCalls({ navigation }: any) {
  const { st, err, patch, toast, reload } = useHush(); const fCalls = useFeature('calls'); const ex = useConfig(x => (x.cfg as any).callExtras ?? null); const sumOn = useConfig(x => (x.cfg.features as any).callSummaryShare === true); const relayOn = useConfig(x => (x.cfg.features as any).callRelay === true);
  if (!fCalls) return <CScreen><CHeader title={$t("app.chat.screens.HushSettings.calls", "Calls")} /><CNotReady what="Calls are switched off" why="LoopVib hasn't turned on voice & face calls yet." /></CScreen>;
  if (!st) return <Loading err={err} title={$t("app.chat.screens.HushSettings.calls", "Calls")} onRetry={reload} />;
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.HushSettings.calls", "Calls")} sub={$t("app.chat.screens.HushSettings.who_gets_to_ring_you", "Who gets to ring you")} />
      <CollapsibleSection hush screen="HushCalls" id="who-can-call" index={0} title={$t("app.chat.screens.HushSettings.who_can_call_me", "Who can call me")}>
      <CCard>
        <Chips opts={WHO} value={st.settings.whoCanCall} onPick={v => patch({ whoCanCall: v })} />
        <CRow icon="bell" title={$t("app.chat.screens.HushSettings.silence_unknown_callers", "Silence unknown callers")} sub={$t("app.chat.screens.HushSettings.people_not_in_your_squad_can_still_call_", "People who aren't your friends can still call, but it won't ring or buzz; you'll see it as a missed call")} right={<CToggle value={st.settings.silenceUnknown === true} onChange={v => patch({ silenceUnknown: v })} label={$t("app.chat.screens.HushSettings.silence_unknown_callers", "Silence unknown callers")} />} />
      </CCard>
      </CollapsibleSection>
      <CollapsibleSection hush screen="HushCalls" id="data-history" index={1} title={$t("app.chat.screens.HushSettings.data_history", "Data & history")}>
      <CCard>
        <CRow icon="spark" title={$t("app.chat.screens.HushSettings.data_saver", "Data saver")} sub={$t("app.chat.screens.HushSettings.lower_call_quality_to_use_less_data", "Lower call quality to use less data")} right={<CToggle value={st.settings.callDataSaver} onChange={v => patch({ callDataSaver: v })} label={$t("app.chat.screens.HushSettings.call_data_saver", "Call data saver")} />} />
        {relayOn ? <CRow icon="shield" title={$t("app.chat.screens.HushSettings.hide_address", "Hide my network address in calls")} sub={$t("app.chat.screens.HushSettings.hide_address_sub", "Calls go through LoopVib’s relay, so the other person can’t see your address. Quality may be lower.")} right={<CToggle value={st.settings.hideCallAddress === true} onChange={v => patch({ hideCallAddress: v })} label={$t("app.chat.screens.HushSettings.hide_address", "Hide my network address in calls")} />} /> : null}
        {CALL_PARTS.filter(k => feature(k) && k in partWords()).map(k => { const [n, l, icon] = partWords()[k]!; return <CRow key={k} icon={icon} title={n} sub={l} right={<CToggle value={wants(st.settings.callParts, k)} onChange={v => patch({ callParts: { [k]: v } })} label={n} />} />; })}
        {wants(st.settings.callParts, 'callRinging') ? <RingSetup call /> : null}
        <CRow icon="clock" title={$t("app.chat.screens.HushSettings.ring_log", "Ring Log")} sub={$t("app.chat.screens.HushSettings.call_history", "Call history")} onPress={() => navigation.navigate('CallLog')} />
      </CCard>
      </CollapsibleSection>
      {ex || sumOn ? <CollapsibleSection hush screen="HushCalls" id="in-call" index={2} title={$t("app.chat.screens.HushSettings.in_call", "During a call")}>
      <CCard>
        {ex?.sayName ? <CRow icon="speaker" title={$t("app.chat.screens.HushSettings.say_name", "Say who is calling")} sub={$t("app.chat.screens.HushSettings.say_name_sub", "Your phone says the name when a voice, video or group call comes in")} right={<CToggle value={(st.settings as any).callSayName === true} onChange={v => patch({ callSayName: v } as any)} label={$t("app.chat.screens.HushSettings.say_name", "Say who is calling")} />} /> : null}
        {ex?.chat ? <CRow icon="chats" title={$t("app.chat.screens.HushSettings.call_chat", "Messages in calls")} sub={$t("app.chat.screens.HushSettings.call_chat_sub", "From everyone or one person. They are not kept")} right={<CToggle value={(st.settings as any).callChat === true} onChange={v => patch({ callChat: v } as any)} label={$t("app.chat.screens.HushSettings.call_chat", "Messages in calls")} />} /> : null}
        {ex?.emoji ? <CRow icon="spark" title={$t("app.chat.screens.HushSettings.call_emoji", "Emoji in calls")} sub={$t("app.chat.screens.HushSettings.call_emoji_sub", "Emoji float up during a call")} right={<CToggle value={(st.settings as any).callEmoji === true} onChange={v => patch({ callEmoji: v } as any)} label={$t("app.chat.screens.HushSettings.call_emoji", "Emoji in calls")} />} /> : null}
        {ex?.effects ? <CRow icon="spark" title={$t("app.chat.screens.HushSettings.call_effects", "Call effects")} sub={$t("app.chat.screens.HushSettings.call_effects_sub", "Moving rings and buttons")} right={<CToggle value={(st.settings as any).callEffects === true} onChange={v => patch({ callEffects: v } as any)} label={$t("app.chat.screens.HushSettings.call_effects", "Call effects")} />} /> : null}
        {sumOn ? <CRow icon="board" title={$t("app.chat.screens.HushSettings.call_summary", "Share call summaries")} sub={$t("app.chat.screens.HushSettings.call_summary_sub", "Off: nobody makes files or links from summaries of your calls")} right={<CToggle value={(st.settings as any).callSummaryShare !== false} onChange={v => patch({ callSummaryShare: v } as any)} label={$t("app.chat.screens.HushSettings.call_summary", "Share call summaries")} />} /> : null}
      </CCard>
      </CollapsibleSection> : null}
    </CScreen>{toast}</View>
  );
}

// ---------------- security ----------------
export function HushSecurity({ navigation }: any) {
  const { st, err, patch, toast, show, reload } = useHush(); const fE2ee = useFeature('e2ee'); const fLock = useFeature('chatLock');
  const oneDoor = useConfig(c => { const x = (c.cfg as any).security; return x?.twoFactor !== false && x?.sessionList !== false; });   // S20.7: the Security page has these three; while one is hidden there, the rows stay here
  const pk = useMyKey(fE2ee); const said = deviceWords(fE2ee, pk); const moLock = useMotion('hush.encrypted_lock');
  useEffect(() => { if (fE2ee && !myPublicKey()) ensureKeys().catch(() => {}); }, [fE2ee]);
  if (!st) return <Loading err={err} title={$t("app.chat.screens.HushSettings.security", "Security")} onRetry={reload} />;
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.HushSettings.security", "Security")} sub={$t("app.chat.screens.HushSettings.locks_keys_sessions", "Locks, keys & sessions")} />
      <CCard style={pk ? { borderColor: CC.teal } : { borderColor: CC.sun, backgroundColor: CC.sunSoft }}>
        <View style={{ flexDirection: 'row', gap: 10 }}><Fx on={moLock && !!pk} kind="shimmer" loop={false}><ChatIcon name="lock" size={22} color={pk ? CC.teal : '#C98A00'} /></Fx><View style={{ flex: 1 }}>
          <Text style={ct.h3}>{said.title}</Text>
          <Text style={[ct.small, { marginTop: 4 }]}>{said.body}</Text>
          {pk ? <Text style={[ct.small, { marginTop: 8, fontWeight: '700', color: CC.ink, fontFamily: Platform.OS === 'ios' ? 'Menlo' : 'monospace' }]}>{$t("app.chat.screens.HushSettings.my_key", "My key:")} {fingerprint(pk)}</Text> : null}
        </View></View>
      </CCard>
      <CCard style={{ marginTop: 12 }}>
        {fLock ? <CRow icon="lock" title={$t("app.chat.screens.HushSettings.lock_hush", "Lock Hush")} sub={$t("app.chat.screens.HushSettings.ask_for_device_unlock_when_opening_locke", "Ask for device unlock when opening locked chats")} right={<CToggle value={st.settings.chatLock} onChange={v => patch({ chatLock: v })} label={$t("app.chat.screens.HushSettings.chat_lock", "Chat lock")} />} /> : null}
        {oneDoor ? <CRow icon="lock" title={$t("app.chat.screens.HushSettings.sign_in_safety", "Sign-in safety")} sub={$t("app.chat.screens.HushSettings.sign_in_safety_sub", "Two-step sign-in, your devices, account activity")} onPress={() => navigation.navigate('SecurityCenter')} /> : <>
        <CRow icon="lock" title={$t("app.chat.screens.HushSettings.two_factor_sign_in", "Two-factor sign-in")} sub={$t("app.chat.screens.HushSettings.authenticator_app_recovery_codes", "Authenticator app + recovery codes")} onPress={() => navigation.navigate('TwoFactor')} />
        <CRow icon="phone" title={$t("app.chat.screens.HushSettings.your_devices", "Your devices")} sub={$t("app.chat.screens.HushSettings.see_and_sign_out_devices", "See and sign out devices")} onPress={() => navigation.navigate('Devices')} />
        <CRow icon="clock" title={$t("app.chat.screens.HushSettings.account_activity", "Account activity")} sub={$t("app.chat.screens.HushSettings.sign_ins_and_security_changes", "Sign-ins and security changes")} onPress={() => navigation.navigate('AccountActivity')} /></>}
        <CRow icon="shield" title={$t("app.chat.screens.HushSettings.account_standing", "Account standing")} sub={$t("app.chat.screens.HushSettings.removed_content_limits_appeals", "Removed content, limits, appeals")} onPress={() => navigation.navigate('AccountStanding')} />
        <CRow icon="share" title={$t("app.chat.screens.HushSettings.download_my_data", "Download my data")} sub={$t("app.chat.screens.HushSettings.everything_we_keep_about_you", "Everything we keep about you")} onPress={() => navigation.navigate('MyData')} />
        <CRow icon="close" title={$t("app.chat.screens.HushSettings.delete_account", "Delete account")} sub={$t("app.chat.screens.HushSettings.signed_out_and_hidden_now_erased_later_y", "Signed out and hidden now, erased later; you can cancel")} onPress={() => navigation.navigate('DeleteAccount')} />
        <CRow icon="shield" title={$t("app.chat.screens.HushSettings.lockdown_details", "Lockdown details")} sub={$t("app.chat.screens.HushSettings.login_method_codes_this_device", "Login method, codes, this device")} onPress={() => navigation.navigate('ChatSecurity')} />
      </CCard>
      <CBtn kind="coral" icon="close" title={$t("app.chat.screens.HushSettings.sign_out_on_all_devices", "Sign out on all devices")} style={{ marginTop: 16 }} onPress={() => maySignOut().then(ok => ok && signOutEverywhere().then(() => navigation.reset({ index: 0, routes: [{ name: useSession.getState().activeId ? 'ChatMain' : 'SignIn' }] }))).catch(e => show(e.message, true))} />
      <Text style={[ct.small, { marginTop: 8 }]}>{$t("app.chat.screens.HushSettings.signs_you_out_everywhere_including_here", "Signs you out everywhere, including here.")}</Text>
    </CScreen>{toast}</View>
  );
}

// ---------------- storage ----------------
export function HushStorage({ navigation }: any) {
  const { st, err, reload } = useHush(); const fOutbox = useFeature('outbox');
  if (!st) return <Loading err={err} title={$t("app.chat.screens.HushSettings.storage_data", "Storage & data")} onRetry={reload} />;
  return (
    <CScreen>
      <CHeader title={$t("app.chat.screens.HushSettings.storage_data", "Storage & data")} />
      <CCard>
        <CRow icon="clip" title={$t("app.chat.screens.HushSettings.your_uploads", "Your uploads")} sub={`${count(st.storage.uploads, $t("app.chat.screens.HushSettings.file_one", "file"), $t("app.chat.screens.HushSettings.file_other", "files"))} · ${mb(st.storage.bytes)} on LoopVib`} />
        {fOutbox ? <CRow icon="clock" title={$t("app.chat.screens.HushSettings.outbox", "Outbox")} sub={$t("app.chat.screens.HushSettings.messages_files_waiting_to_send", "Messages & files waiting to send")} onPress={() => navigation.navigate('Outbox')} /> : null}
        <CRow icon="chats" title={$t("app.chat.screens.HushSettings.chat_settings", "Chat settings")} sub={$t("app.chat.screens.HushSettings.auto_download_storage_export", "Auto-download, storage, export")} onPress={() => navigation.navigate('HushChats')} />
      </CCard>
      <AllFilesRow navigation={navigation} />
      <StorageBreakdown navigation={navigation} />
      <StorageToolsCard />
    </CScreen>
  );
}

/** Curated #078: where your sent files are, biggest first. Remove from inside the chat (delete for me / unsend). */
function StorageBreakdown({ navigation }: any) {
  const shown = useShown();   // vault: hidden chats' files are never listed here
  const [d, setD] = useState<{ byType?: { type: 'photos' | 'videos' | 'voice' | 'files' | 'other'; files: number; bytes: number }[]; byChat: { convId: string; title: string; files: number; bytes: number }[]; largest: { messageId: string; convId: string; name: string; kind?: string | null; bytes: number; at: number }[] } | null>(null);
  const [err, setErr] = useState<string | null>(null); const convs = useChat(x => x.convs);
  const load = () => call<any>('GET', '/me/storage').then(r => { setD(r); setErr(null); }).catch(e => setErr(e.message));
  useEffect(() => { if (online()) load(); }, []);
  const name = (id: string, t: string) => convs.find(c => c.id === id)?.title ?? t;
  if (err) return <CCard style={{ marginTop: 12 }}><Text style={ct.small}>{err}</Text><CBtn small kind="ghost" title={$t("app.chat.screens.HushSettings.try_again", "Try again")} onPress={load} /></CCard>;
  if (!d) return null;
  const chats = d.byChat.filter(r => shown(r.convId));   // the vault here too: this list says a chat's name
  const ONE = { photo: $t('app.components.SaveMedia.photo', 'Photo'), video: $t('app.components.SaveMedia.video', 'Video'), voice: $t('app.components.VoiceBits.voice_note', 'Voice note'), file: $t('app.chat.DocFile.file', 'File') };
  const types = (d.byType ?? []).filter(x => x.bytes > 0); const all = types.reduce((n, x) => n + x.bytes, 0);
  const TYPE_NAME = { photos: $t("app.chat.screens.HushSettings.type_photos", "Photos"), videos: $t("app.chat.screens.HushSettings.type_videos", "Videos"), voice: $t("app.chat.screens.HushSettings.type_voice", "Voice"), files: $t("app.chat.screens.HushSettings.type_files", "Files"), other: $t("app.chat.screens.HushSettings.type_other", "Other") };
  const TYPE_COLOUR = { photos: CC.teal, videos: CC.coral, voice: CC.aqua, files: CC.sun, other: CC.inkSoft };
  return (<>
    {all ? <CCard style={{ marginTop: 12 }}>
      <Text style={ct.h3} accessibilityRole="header">{$t("app.chat.screens.HushSettings.storage_by_type", "Space by type")}</Text>
      <View style={{ flexDirection: 'row', height: 12, borderRadius: 6, overflow: 'hidden', marginVertical: 8, backgroundColor: CC.line }} accessible accessibilityLabel={types.map(x => `${TYPE_NAME[x.type]} ${mb(x.bytes)}`).join(', ')}>
        {types.map((x, i) => <Rise key={x.type} motionKey="hush.r72_hush_media_private_storage_bar_segments" index={i} style={{ width: `${(100 * x.bytes) / all}%`, backgroundColor: TYPE_COLOUR[x.type] }}><View style={{ flex: 1 }} /></Rise>)}
      </View>
      {types.map(x => <Text key={x.type} style={ct.small}><Text style={{ color: TYPE_COLOUR[x.type], fontWeight: '800' }}>■</Text> {TYPE_NAME[x.type]} · {x.files} · {mb(x.bytes)}</Text>)}
    </CCard> : null}
    <CCard style={{ marginTop: 12 }}>
      <Text style={ct.h3} accessibilityRole="header">{$t("app.chat.screens.HushSettings.files_you_sent_by_chat", "Files you sent, by chat")}</Text>
      {chats.length ? chats.slice(0, 10).map(r => <CRow key={r.convId} icon="folder" title={name(r.convId, r.title)} sub={`${count(r.files, $t("app.chat.screens.HushSettings.file_one", "file"), $t("app.chat.screens.HushSettings.file_other", "files"))} · ${mb(r.bytes)}`} onPress={() => navigation.navigate('ChatMedia', { id: r.convId, title: name(r.convId, r.title) })} />)
        : <Text style={ct.small}>{$t("app.chat.screens.HushSettings.you_haven_t_sent_any_files_yet", "You haven't sent any files yet.")}</Text>}
    </CCard>
    {d.largest.length ? <CCard style={{ marginTop: 12 }}>
      <Text style={ct.h3} accessibilityRole="header">{$t("app.chat.screens.HushSettings.biggest_files", "Biggest files")}</Text>
      {d.largest.filter(f => shown(f.convId)).slice(0, 10).map(f => <CRow key={f.messageId} icon="clip" title={saysNothing(f.name) ? `${ONE[fileKind(f.kind, f.name)]}, ${date(f.at)}` : f.name} sub={`${mb(f.bytes)} · ${name(f.convId, 'Chat')}`} onPress={() => navigation.navigate('ChatRoom', { id: f.convId })} />)}
      <Text style={[ct.small, { marginTop: 6 }]}>{$t("app.chat.screens.HushSettings.open_the_chat_and_long_press_a_file_to_d", "Open the chat and long-press a file to delete it for you, or unsend it within the time limit.")}</Text>
    </CCard> : null}
  </>);
}

// ---------------- about ----------------
/** What Hush encryption does today, in plain words (v7 §13/§30.2). Opened from the chat list's "Learn more". */
export function E2eeFacts() {
  const rows: [string, string][] = [
    ['Only some 1:1 text', 'Text can be end-to-end encrypted when your device and theirs both have keys. A device without a key can’t encrypt. END-TO-END above a message shows that it was; without it, it wasn’t.'],
    ['No forward secrecy yet', "Messages use your long-term keys. If a device key leaked, older messages could be read. Rotating session keys are planned."],
    ['Groups are not end-to-end yet', 'Group chats, photos, videos, voice notes and calls are protected in transit (HTTPS) and stored on our server.'],
    ['Independent review pending', "The encryption hasn't been audited by an outside security firm yet. We'll publish the result when it is."],
    ['LoopVib can see who you message', 'Who you message and when (not what) is known to LoopVib so messages can be delivered.'],
  ];
  return (
    <CCard style={{ marginTop: 12 }}>
      <Text style={ct.h3}>{$t("app.chat.screens.HushSettings.how_hush_protects_messages", "How Hush protects messages")}</Text>
      {rows.map(([t, d]) => <View key={t} style={{ marginTop: 10 }}><Text style={[ct.h3, { fontSize: vfs(15) }]}>{t}</Text><Text style={[ct.small, { marginTop: 2 }]}>{d}</Text></View>)}
    </CCard>
  );
}
/** About screen for both modules: Hush opens it plain, Glow settings opens it with { module: 'glow' }. */
export function HushAbout({ navigation, route }: any) {
  const ver = (() => { try { return require('../../../app.json').expo.version; } catch { return '—'; } })();
  const glow = route?.params?.module === 'glow';
  return (
    <CScreen>
      <CHeader title={glow ? 'About LoopVib' : 'About Hush'} />
      <Mo motionKey="hush.r72_hush_settings_version_info_fade"><CCard>
        <Text style={ct.h3}>{glow ? 'LoopVib · Glow & Hush' : 'Hush · the quiet side of LoopVib'}</Text>
        <Text style={[ct.small, { marginTop: 6 }]}>{glow ? 'Glow for sharing your world, Hush for private chats — one @ID for both.' : 'Private chats, friends, Moods and local groups, under your @ID.'} {$t("app.chat.screens.HushSettings.version", "Version")} {ver}.</Text>
        {glow ? <AboutLines /> : null}
      </CCard></Mo>
      {route?.params?.module !== 'glow' ? <E2eeFacts /> : null}
      <CCard style={{ marginTop: 12 }}>
        <Text style={ct.h3}>{MADE_BY.product}</Text>
        <Text style={[ct.small, { marginTop: 4 }]}>{MADE_BY.crafted}</Text>
      </CCard>
      <CCard style={{ marginTop: 12 }}>
        <CRow icon="board" title={glow ? 'Glow Guide & House Rules' : 'Hush Guide & House Rules'} onPress={() => navigation.navigate('ContentHub', { module: glow ? 'glow' : 'hush' })} />
        <CRow icon="shield" title={$t("app.chat.screens.HushSettings.speak_up", "Speak Up")} sub={$t("app.chat.screens.HushSettings.report_a_problem", "Report a problem")} onPress={() => navigation.navigate('SpeakUp')} />
      </CCard>
    </CScreen>
  );
}

/** Curated #038: pause every notification until a clear end time (security alerts still come through). */
function PausePings() {
  const [until, setUntil] = useState<number | null>(null); const [err, setErr] = useState<string | null>(null); const [budget, setBudget] = useState<number | null | undefined>(undefined);   // undefined = not read yet: no choice is marked as mine
  useEffect(() => { call<{ pausedUntil: number | null; budgetPerHour?: number | null }>('GET', '/me/push-prefs').then(r => { setUntil(r.pausedUntil ?? null); setBudget(r.budgetPerHour ?? null); }).catch(e => setErr(e.message)); }, []);
  const setB = (n: number) => call<{ budgetPerHour: number | null }>('PUT', '/me/push-prefs', { budgetPerHour: n }).then(r => setBudget(r.budgetPerHour ?? null)).catch(e => setErr(e.message));
  const set = (minutes?: number) => call<{ pausedUntil: number | null }>('PUT', '/me/push-pause', minutes ? { minutes } : {}).then(r => { setUntil(r.pausedUntil); setErr(null); }).catch(e => setErr(e.message));
  const live = until && until > Date.now();
  return (
    <View style={{ marginVertical: 6 }} accessibilityLiveRegion="polite">
      <Text style={ct.small}>{live ? `Notifications paused until ${dateTime(new Date(until!), { weekday: 'short', hour: '2-digit', minute: '2-digit' })} · security alerts still arrive` : 'Pause all notifications'}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
        {live ? <CChip icon="bell" label={$t("app.chat.screens.HushSettings.resume_now", "Resume now")} onPress={() => set()} /> : ([[30, '30 min'], [60, '1 hour'], [480, '8 hours'], [1440, '1 day']] as const).map(([m, l]) => <CChip key={m} icon="mute" label={`Pause ${l}`} onPress={() => set(m)} />)}
      </View>
      <Text style={[ct.small, { marginTop: 10 }]}>{$t("app.chat.screens.HushSettings.most_notifications_per_hour_calls_and_ac", "Most notifications per hour (calls and account alerts always come through; the rest wait in the app)")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>{([[0, 'No limit'], [5, '5'], [10, '10'], [20, '20']] as const).map(([n, l]) =>
        <CChip key={n} label={l} active={budget !== undefined && (budget ?? 0) === n} onPress={() => setB(n)} />)}</View>
      {err ? <Text style={[ct.small, { color: CC.coral }]} accessibilityRole="alert">{err}</Text> : null}
    </View>
  );
}

const TONE_FILE: Record<Tone, number> = { move: require('../../../assets/sounds/move.wav'), hit: require('../../../assets/sounds/hit.wav'), dice: require('../../../assets/sounds/dice.wav'), point: require('../../../assets/sounds/point.wav'), win: require('../../../assets/sounds/win.wav'), out: require('../../../assets/sounds/out.wav') };
/** R72: hear the tones the admin offers (features.tonePreview, OFF). A preview only. */
function TonePreview() {
  const on = useConfig(x => (x.cfg.features as any).tonePreview === true); const raw = useConfig(x => (x.cfg as any).defaults?.hush?.tones); const tones = React.useMemo(() => offeredTones(raw), [raw]);   // the store gets the raw value: a new array from the selector each read loops forever (React #185)
  const [playing, setPlaying] = useState<Tone | null>(null); const [no, setNo] = useState(false); const player = useRef<any>(null);
  useEffect(() => () => { try { player.current?.remove(); } catch {} player.current = null; }, []);
  if (!on || !tones.length) return null;
  const play = (t: Tone) => { setNo(false); try { const { createAudioPlayer } = require('expo-audio'); try { player.current?.remove(); } catch {} const p = createAudioPlayer(TONE_FILE[t]); player.current = p; p.volume = 0.7; p.play(); setPlaying(t); setTimeout(() => setPlaying(x => (x === t ? null : x)), 1200); } catch { setNo(true); } };
  return <View style={{ marginTop: 8 }}>
    <Text style={ct.small}>{$t("app.chat.screens.HushSettings.hear_a_tone", "Hear a tone")}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>{tones.map(t => <View key={t} style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>
      <CChip icon="bell" label={toneName(t)} active={playing === t} onPress={() => play(t)} />
      {playing === t ? <Ev motionKey="hush.r72_hush_settings_tone_preview_wave" kind="pop" trigger={playing}><ChatIcon name="speaker" size={16} color={CC.teal} /></Ev> : null}</View>)}</View>
    {no ? <Text style={[ct.small, { color: CC.coral }]}>{$t("app.chat.screens.HushSettings.tone_failed", "This phone couldn't play the tone.")}</Text> : null}
  </View>;
}


/** R163 (features.photoExcept, OFF): friends who never see the Hush photo, whatever the choice above says. A list already set can always be emptied. */
function PhotoExcept({ hidden, onChange }: { hidden: string[]; onChange: (ids: string[]) => void }) {
  const on = useConfig(x => (x.cfg.features as any).photoExcept === true); const all = useChat(x => x.friends); const [q, setQ] = useState('');
  const friends = q.trim() ? all.filter(f => `${f.name} ${f.handle}`.toLowerCase().includes(q.trim().toLowerCase())) : all;
  if (!hidden.length && (!on || !all.length)) return null;
  const flip = (id: string) => onChange(hidden.includes(id) ? hidden.filter(x => x !== id) : [...hidden, id]);
  return (<>
    <Text style={[ct.small, { fontWeight: '700', color: CC.ink, marginTop: 8 }]}>{$t("app.chat.screens.HushSettings.hide_photo_from", "Hide my photo from")}</Text>
    {on && all.length > 12 ? <CInput placeholder={$t("app.chat.screens.HushSettings.find_a_friend", "Find a friend")} value={q} onChangeText={setQ} /> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
      {(on ? friends : friends.filter(f => hidden.includes(f.id))).slice(0, 60).map(f => <CChip key={f.id} icon={hidden.includes(f.id) ? 'check' : 'user'} label={f.name} active={hidden.includes(f.id)} onPress={() => flip(f.id)} />)}
      {!on ? <CChip icon="close" label={$t("app.chat.screens.HushSettings.clear_list", "Clear the list")} onPress={() => onChange([])} /> : null}
    </View>
  </>);
}
