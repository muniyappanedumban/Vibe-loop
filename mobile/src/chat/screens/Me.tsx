import { vfs, vsp } from '../../theme/tokens';
import { MomentArt } from '../../components/MomentArt';
import { useShown } from '../vault';
import { HandlePicker, HandleState } from '../../components/HandlePicker';
import { useStore } from '../../store/useStore';
import { useMyBusiness } from '../../screens/BusinessPage';
import { useStyles } from '../../theme/useStyles';
import { SkylineProfileCard } from '../../components/SkylineProfileCard';
import { useSkyline } from '../../theme/skylineHooks';
import { Mo } from '../../lib/motionKit';
import { maySignOut } from '../../lib/maySignOut';
import { dropPhoneKey } from '../../lib/phoneKeys';
import { plain, t as $t } from '../../lib/config';
import { linkKey } from '../../lib/linkKey';
import { date } from '../../lib/locale';
import { R, S } from '../../theme/tokens';
import { Fx, useMotion } from '../../lib/motion';
import { useFeature } from '../../lib/config';
import { LangTiles } from '../../components/LangTiles';
import { stateForPin, stateName } from '../../lib/india';
import { StateDropdown } from '../../components/StateDropdown';
import { lexName, shownName } from '../../lib/lexicon';
import { useMeSections } from '../../screens/MeSections';
import React, { useEffect, useMemo, useState } from 'react';
import { Ev } from '../../lib/motionEvent';
import { switchModule } from '../../components/ModuleSwitch';
import { CollapsibleSection } from '../../components/Collapsible';
import { View, Text, Pressable, StyleSheet, FlatList, ScrollView } from 'react-native';
import { deviceWords } from '../../lib/encryptionWords';
import { useMyKey } from '../useMyKey';
import { LinearGradient } from 'expo-linear-gradient';
import { CC, AQUA } from '../theme';
import { ChatIcon } from '../ChatIcon';
import { BubbleMoji } from '../BubbleMojiView';
import { BUBBLEMOJI, BUBBLE_CATEGORIES } from '../bubblemoji';
import { FavStar } from '../FavMojis';
import { CScreen, CTop, CHeader, CAvatar, CCard, CBtn, CChip, CRow, CInput, CToggle, useCToast, ct, CIconBtn } from '../ui';
import { useChat, useChatParts, chat } from '../useChat';
import { PartEnd } from '../PartEnd';
import { forgetSealed } from '../sealGate';
import { useSession, online, MAX_ACCOUNTS, forgetAccount } from '../../lib/api';
import { useLimit } from '../../lib/config';
import { switchAccount, signOut, signOutEverywhere } from '../../lib/sync';
import { useConfig, loadConfig, LANG_NAMES, langCoverage, langNeedsReview, useT, offeredLangs, langsFirst, shownLang, langPacksOn } from '../../lib/config';
import { call } from '../../lib/api';
import { savePrivate } from '../../lib/privateAccount';
import { privateDeps } from '../../lib/privateDeps';
import { SignInNeeded } from './Chats';
import MeSimple from './MeSimple';
import { useSimple } from '../../lib/simple';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

export function ChatMe(p: any) { return useSimple() ? <MeSimple {...p} /> : <ChatMeFull {...p} />; }   // simple version: a short page, the same settings behind it
function ChatMeFull({ navigation }: any) {
  const s = useStyles(make_s, 'chat.Me.s');
  const maxAcc = useLimit('maxAccounts', MAX_ACCOUNTS);   // R96: the admin key, not a fixed 5
  const moSplit = useMotion('hush.privacy_split'); const moFan = useMotion('both.account_switcher');
  const glowOn = useConfig(s => s.cfg.modules.social !== false); const st = useChatParts('convs', 'friends', 'profile', 'towns', 'parts'); const sess = useSession(); const tr = useT(); const p = st.profile; const { toast, show } = useCToast(); const feats = useConfig(s => s.cfg.features);
  const sky = useSkyline('hush');      // R190 Skyline choice 1; null (switch OFF) = today's ID card
  const shown = useShown();
  const [chatBio, setChatBio] = useState(p?.chat_bio ?? ''); const [socialBio, setSocialBio] = useState(p?.social_bio ?? '');
  useEffect(() => { setChatBio(p?.chat_bio ?? ''); setSocialBio(p?.social_bio ?? ''); }, [p?.chat_bio, p?.social_bio]);
  if (!online()) return <SignInNeeded navigation={navigation} />;
  const me = sess.accounts.find(a => a.id === sess.activeId); const num = (k: 'convs' | 'friends' | 'towns', n: number) => (n || st.parts[k] === true ? n : '–');      // 0 only when it was read
  const save = (b: any, ok = 'Saved') => chat.saveProfile(b).then(() => show(ok)).catch(e => show(e.message, true));
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CTop title={tr('nav.ChatMe', 'Me')} right={feats.hushSettings !== false ? <CIconBtn name="gear" label={$t("app.chat.screens.Me.hush_settings", "Hush settings")} onPress={() => navigation.navigate('HushSettings')} /> : undefined} />
      <CollapsibleSection hush screen="ChatMe" id="profile" index={0} title={$t("app.chat.screens.Me.profile", "Profile")}>
      {sky ? <SkylineProfileCard sky={sky} name={p?.name ?? me?.name ?? ''} handle={p?.handle ?? me?.handle ?? ''} bio={p?.chat_bio ?? undefined} hue={me?.hue ?? 180}
        avatar={(p as any)?.avatar_chat ?? (p as any)?.avatar_social} onAvatar={() => navigation.navigate('EditProfile', { module: 'chat' })}
        stats={[{ label: plain(lexName('Squad')), value: num('friends', st.friends.length) }, { label: 'Groups', value: num('convs', st.convs.filter(c => shown(c.id) && c.group).length) },      // a hidden-vault chat isn't counted
                { label: plain(lexName('Hoods')), value: num('towns', st.towns.length) }]}
        primary={$t("app.chat.screens.Me.edit", "Edit")} onPrimary={() => navigation.navigate('EditProfile', { module: 'chat' })}
        secondary={$t("app.chat.screens.Me.share", "Share")} onSecondary={() => navigation.navigate('MyCode')} />
      : <>
      <LinearGradient colors={AQUA as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={s.idCard}>
        <Pressable accessibilityRole="button" onPress={() => navigation.navigate('EditProfile', { module: 'chat' })} accessibilityLabel={$t("app.chat.screens.Me.edit_profile", "Edit profile")}><CAvatar name={me?.name ?? ''} h={me?.hue ?? 180} size={60} uri={p?.avatar_chat ?? p?.avatar_social} /></Pressable>
        <View style={{ flex: 1 }}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(20) }}>{p?.name ?? me?.name}</Text><Text style={{ color: 'rgba(255,255,255,.9)', fontWeight: '700' }}>{p?.handle ?? me?.handle}</Text><Text style={{ color: 'rgba(255,255,255,.8)', fontSize: vfs(12), marginTop: 2 }}>{$t("app.chat.screens.Me.number_hidden", "Your number is private unless you choose to show it")}</Text></View>
        <Pressable accessibilityRole="button" onPress={() => navigation.navigate('MyCode')} style={s.qrBtn} accessibilityLabel={$t("app.chat.screens.Me.my_code", "My code")}><ChatIcon name="qr" size={22} color="#0B1F24" /></Pressable>
      </LinearGradient>
      </>}
      </CollapsibleSection>
      <CollapsibleSection hush screen="ChatMe" id="accounts" index={1} title={$t("app.chat.screens.Me.accounts", "Accounts")} summary={`${sess.accounts.length}/${maxAcc}`}>
      <CCard>
        {sess.accounts.map((a, i) => (
          <Fx key={a.id} on={moFan} kind="fan" trigger={i}><CRow title={a.name} sub={a.handle + (a.id === sess.activeId ? ' · active' : '')} right={a.id === sess.activeId ? <ChatIcon name="check" size={20} color={CC.teal} /> : (
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
              <CBtn small title={$t("app.chat.screens.Me.switch", "Switch")} onPress={() => switchAccount(a.id).then(() => { chat.reset(); chat.loadAll(); loadConfig(); show(`Now using ${a.handle}`); }).catch(e => show(e.message, true))} />
              <Pressable hitSlop={{ top: 3, bottom: 3, left: 4, right: 4 }} accessibilityRole="button" onPress={() => maySignOut(a.id).then(ok => { if (ok) return forgetAccount(a.id).then(() => dropPhoneKey(a.id)).then(() => forgetSealed(a.id)).then(() => show($t('app.chat.screens.Me.account_removed_from_this_devi', 'Account removed from this device'))); })} style={s.x} accessibilityLabel={`Remove ${a.handle}`}><ChatIcon name="close" size={16} color={CC.inkSoft} /></Pressable>
            </View>)} /></Fx>))}
        <CBtn small kind="ghost" icon="plus" title={sess.accounts.length >= maxAcc ? `Account limit reached (${maxAcc})` : 'Add another account'} disabled={sess.accounts.length >= maxAcc} onPress={() => navigation.navigate('SignIn', { add: true })} />
      </CCard>
      </CollapsibleSection>
      <CollapsibleSection hush screen="ChatMe" id="bios" index={2} title={$t("app.chat.screens.Me.two_faces_bio_per_module", "Two Faces · bio per module")}>
      {/* without the profile both boxes stood empty, and Save wrote that over both bios */}
      {!p ? <PartEnd part="profile" /> : <CCard>
        <CInput label={$t("app.chat.screens.Me.hush_bio_your_squad_sees_this", "Hush bio (your Squad sees this)")} value={chatBio} onChangeText={setChatBio} maxLength={140} />
        <CInput label={$t("app.chat.screens.Me.glow_bio_public_profile", "Glow bio (public profile)")} value={socialBio} onChangeText={setSocialBio} maxLength={160} />
        <CBtn small title={$t("app.chat.screens.Me.save_bios", "Save bios")} icon="check" onPress={() => save({ chat_bio: chatBio, social_bio: socialBio }, 'Bios updated')} />
      </CCard>}
      </CollapsibleSection>
      <CollapsibleSection hush screen="ChatMe" id="privacy" index={3} title={$t("app.chat.screens.Me.privacy_split", "Privacy split")}>
      {!p ? <PartEnd part="profile" /> : <CCard>
        <Text style={[ct.small, { fontWeight: '700', color: CC.ink }]}>{$t("app.chat.screens.Me.hush_who_can_message_me", "Hush · who can message me")}</Text>
        <Fx on={moSplit} kind="slide" trigger={p?.who_can_message} style={{ flexDirection: 'row', gap: 6, marginVertical: S.sm }}>{(['everyone', 'friends', 'nobody'] as const).map(k => <CChip key={k} label={k[0].toUpperCase() + k.slice(1)} active={p?.who_can_message === k} onPress={() => save({ who_can_message: k })} />)}</Fx>
        <CRow icon="ghost" title={$t("app.chat.screens.Me.hidden_identity", "Hidden Identity")} sub={$t("app.chat.screens.Me.only_exact_id_search_by_friends_finds_yo", "Only exact-@ID search by friends finds you")} right={<CToggle value={!!p?.hidden} onChange={v => save({ hidden: v })} label={$t("app.chat.screens.Me.hidden_identity_2", "Hidden identity")} />} />
        <CRow icon="moon" title={$t("app.chat.screens.Me.ghost_hours", "Ghost Hours")} sub={$t("app.chat.screens.Me.hide_online_typing_indicators", "Hide online & typing indicators")} right={<CToggle value={!!p?.ghost_hours} onChange={v => save({ ghost_hours: v })} label={$t("app.chat.screens.Me.ghost_hours_2", "Ghost hours")} />} />
        <CRow icon="clock" title={$t("app.chat.screens.Me.last_seen", "Last seen")} sub={$t("app.chat.screens.Me.off_you_also_won_t_see_others_last_seen", "Off = you also won't see others' last seen")} right={<CToggle value={p?.last_seen_visible !== false} onChange={v => save({ last_seen_visible: v })} label={$t("app.chat.screens.Me.last_seen", "Last seen")} />} />
        {feats.lifeReel !== false && glowOn ? <CRow icon="spark" title={$t("app.chat.screens.Me.lifereel", "Yearbook")} sub={$t("app.chat.screens.Me.your_vibeloop_story_hush_counts_only_if_", "Your LoopVib story — Hush counts only if you choose")} onPress={() => switchModule(navigation, 'social', { screen: 'LifeReel' })} /> : null}
        <E2eeRow />
        {feats.push !== false ? <CRow icon="bell" title={$t("app.chat.screens.Me.push_notifications", "Push notifications")} sub={$t("app.chat.screens.Me.tap_to_re_register_this_device", "Tap to (re)register this device")} onPress={() => import('../../lib/push').then(m => m.registerPush()).then(r => show(r.message, !r.ok))} /> : null}
        <CRow icon="check" title={$t("app.chat.screens.Me.read_receipts", "Read receipts")} right={<CToggle value={!!p?.chat_read_receipts} onChange={v => save({ chat_read_receipts: v })} label={$t("app.chat.screens.Me.read_receipts", "Read receipts")} />} />
        <CRow icon="eye" title={$t("app.chat.screens.Me.glow_private_profile", "Glow · private profile")} sub={$t("app.chat.screens.Me.only_approved_followers_see_your_posts", "Only approved followers see your posts")} right={<CToggle value={!!p?.social_private} onChange={v => savePrivate(privateDeps, v).then(() => show($t('app.chat.screens.Me.saved', 'Saved'))).catch(e => show(e.message, true))} label={$t("app.chat.screens.Me.private_social_profile", "Private social profile")} />} />
      </CCard>}
      </CollapsibleSection>
      <CollapsibleSection hush screen="ChatMe" id="focus" index={4} title={$t("app.chat.screens.Me.focus_switch", "Focus switch")}>
      {!p ? <PartEnd part="profile" /> : <CCard><CRow icon="mute" title={$t("app.chat.screens.Me.mute_glow_keep_hush", "Mute Glow, keep Hush")} sub={$t("app.chat.screens.Me.glow_badges_alerts_pause_hush_messages_s", "Glow badges & alerts pause; Hush messages still arrive")} right={<CToggle value={!!p?.focus_social_muted} onChange={v => save({ focus_social_muted: v }, v ? 'Focus on — Social is quiet' : 'Focus off')} label={$t("app.chat.screens.Me.focus_switch", "Focus switch")} />} /></CCard>}

      {/* vlq #374: Hush Me groups (config menus.meSections, module chat) instead of one long MORE list */}
      </CollapsibleSection>
      <HushSections navigation={navigation} />
      <CBtn kind="ghost" icon="close" title={$t("app.chat.screens.Me.sign_out_of_this_account", "Sign out of this account")} style={{ marginTop: S.lg }} onPress={() => maySignOut().then(ok => ok && signOut().then(() => navigation.reset({ index: 0, routes: [{ name: useSession.getState().activeId ? 'ChatMain' : 'SignIn' }] })))} />
    </CScreen>{toast}</View>
  );
}

export function ChangeHandle({ navigation }: any) {
  const s = useStyles(make_s, 'chat.Me.s');
  const p = useChat(s => s.profile); const [h, setH] = useState(''); const { toast, show } = useCToast();
  const [avail, setAvail] = useState<HandleState>(null);   // EM-12-008 live check, with free suggestions and a random ID (HandlePicker)
  const next = (p as any)?.nextHandleChangeAt ?? 0;   // the admin's wait between two changes (limits.handleChangeCooldownDays); 0 = any time
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.Me.new_id", "New @ID")} sub={`Current: ${p?.handle ?? ''}`} />
      <CCard style={{ marginBottom: S.md }}><Text style={ct.small}>{$t("app.chat.screens.Me.your_id_any_time", "Your @ID is your public username, not your password. You can change it whenever the new one is free. Your old @ID stays reserved for 30 days so nobody can pretend to be you.")}{next > Date.now() ? ` Next change: ${date(next)}.` : ''}</Text></CCard>
      <View style={{ marginBottom: S.md }}><HandlePicker value={h} onChange={setH} onState={setAvail} look={{ ink: CC.ink, inkSoft: CC.inkSoft, line: CC.line, surface2: CC.surface, accent: CC.aqua, danger: CC.coral }} /></View>
      <CBtn title={$t("app.chat.screens.Me.change_id", "Change @ID")} icon="key" disabled={!avail?.available || next > Date.now()} onPress={() => chat.changeHandle(h).then(r => { useSession.setState(s => ({ accounts: s.accounts.map(a => (a.id === s.activeId ? { ...a, handle: r.handle ?? h } : a)) })); show('@ID changed'); setTimeout(() => navigation.goBack(), 700); }).catch(e => show(e.message, true))} />
    </CScreen>{toast}</View>
  );
}

export function ChatSecurity({ navigation }: any) {
  const s = useStyles(make_s, 'chat.Me.s');
  const keysOn = useConfig(s => (s.cfg.features as any).passkeys === true);
  const { toast, show } = useCToast(); const e2eeFlag = useFeature('e2ee'); const said = deviceWords(e2eeFlag, useMyKey(e2eeFlag));
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.Me.lockdown", "Lockdown")} />
      <CCard style={{ borderColor: CC.sun, backgroundColor: CC.sunSoft }}>
        <View style={{ flexDirection: 'row', gap: 10 }}><ChatIcon name="shield" size={24} color="#C98A00" /><View style={{ flex: 1 }}>
          <Text style={ct.h3}>{said.title}</Text>
          <Text style={[ct.small, { marginTop: S.xs }]}>{said.body}{' '}
            <Text style={{ color: CC.teal, fontWeight: '700' }} {...linkKey(() => navigation.navigate('HushAbout', { section: 'e2ee' }))} onPress={() => navigation.navigate('HushAbout', { section: 'e2ee' })} accessibilityRole="link">{$t("app.chat.screens.Me.learn_more", "Learn more")}</Text></Text>
        </View></View>
      </CCard>
      <CCard style={{ marginTop: S.md }}>
        <CRow icon="key" title={$t("app.chat.screens.Me.login_method", "Login method")} sub={$t("app.chat.screens.Me.one_time_code", "One-time code")} />
        <CRow icon="lock" title={$t("app.chat.screens.Me.codes", "Codes")} sub="6 digits · work for 5 minutes · locked after 5 wrong tries" />
        {keysOn ? <CRow icon="user" title={$t("app.chat.screens.Me.passkeys", "Passkeys")} sub={$t("app.screens.Passkeys.sub", "Sign in with your device's own lock instead of a code")} onPress={() => navigation.navigate('Passkeys')} /> : null}
        <CRow icon="phone" title={$t("app.chat.screens.Me.this_device", "This device")} sub={$t("app.chat.screens.Me.your_sign_in_is_kept_in_this_phone_s_sec", "Your sign-in is kept in this phone's secure storage")} />
      </CCard>
      <CBtn kind="coral" icon="close" title={$t("app.chat.screens.Me.sign_out_on_all_devices", "Sign out on all devices")} style={{ marginTop: S.lg }} onPress={() => maySignOut().then(ok => ok && signOutEverywhere().then(() => navigation.reset({ index: 0, routes: [{ name: useSession.getState().activeId ? 'ChatMain' : 'SignIn' }] }))).catch(e => show(e.message, true))} />
    </CScreen>{toast}</View>
  );
}

export const TALK_MODES: [string, string][] = [['auto', 'Auto'], ['english', 'Simple English'], ['hinglish', 'Hinglish'], ['tanglish', 'Tanglish'], ['script', 'My language, own script']];
export function LanguageRegion() {
  const s = useStyles(make_s, 'chat.Me.s');
  const sky = useSkyline('hush');   // Skyline ON: sentence-case section labels
  const cfg = useConfig(s => s.cfg); const [busy, setBusy] = useState(false); const { toast, show } = useCToast();
  // L1621 (features.regionalTalkModes, OFF): the person's conversation style, kept in settings.talkMode (the server's list)
  const talkOn = (cfg.features as any)?.regionalTalkModes === true; const talkMode = useStore(st => (st.settings as any)?.talkMode ?? 'auto');
  const [pin, setPin] = useState(''); const [myState, setMyState] = useState<string | null>(null);
  const apply = async (body: any, ok: string) => {
    setBusy(true);
    try { if (online()) await call('PATCH', '/me/profile', body); else useConfig.setState(s => ({ cfg: { ...s.cfg, resolvedFor: { ...s.cfg.resolvedFor, ...body } } })); await loadConfig(); show(ok); }
    catch (e: any) { show(e.message, true); } finally { setBusy(false); }
  };
  // Owner #35 (features.placeLanguages, OFF): the state's languages first
  const [placeLangs, setPlaceLangs] = useState<string[]>([]); const placeOn = !!(cfg.features as any)?.placeLanguages; const placeState = (cfg.resolvedFor as any)?.state;
  useEffect(() => { if (!placeOn || !online()) { setPlaceLangs([]); return; } let live = true; call('GET', '/languages/suggested').then((r: any) => { if (live) setPlaceLangs(r?.first ?? []); }).catch(() => {}); return () => { live = false; }; }, [placeOn, placeState]);
  return (
    <View style={{ flex: 1 }}><CScreen>
      <Ev motionKey="both.r132_screen_language_enter" kind="rise"><CHeader title={$t("app.chat.screens.Me.region_lingo", "Region & Lingo")} sub={$t("app.chat.screens.Me.controls_labels_features_and_availabilit", "Controls labels, features and availability")} /></Ev>
      <MomentArt motionKey="both.moment_adsloc_67" size={28} />
      <CCard>
        <Text style={ct.tiny}>{sky ? $t("app.chat.screens.Me.app_language_sky", "App language") : $t("app.chat.screens.Me.app_language", "APP LANGUAGE")}</Text>
        <LangTiles items={langsFirst(offeredLangs(cfg), placeLangs).map(l => ({ key: l, label: `${LANG_NAMES[l] ?? l}${langCoverage(l) === 'partial' ? ' · partial' : langCoverage(l) === 'english' ? ' · English text' : ''}${langNeedsReview(l) ? ' · needs review' : ''}`, active: shownLang(cfg) === l, pick: () => { if (!busy) apply({ lang: l }, 'Language updated'); } }))}>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: 10 }}>{langsFirst(offeredLangs(cfg), placeLangs).map(l => <CChip key={l} label={`${LANG_NAMES[l] ?? l}${langCoverage(l) === 'partial' ? ' · partial' : langCoverage(l) === 'english' ? ' · English text' : ''}${langNeedsReview(l) ? ' · needs review' : ''}`} active={shownLang(cfg) === l} onPress={() => !busy && apply({ lang: l }, 'Language updated')} />)}</View></LangTiles>
        {langPacksOn(cfg.features as any) ? <Text style={[ct.tiny, { marginBottom: 6 }]}>{$t("app.chat.screens.Me.all_22_scheduled_languages_of_india_part", "All 22 scheduled languages of India. “partial” = some screens translated; “English text” = you can pick it now, the words stay in English until its pack is ready. “needs review” = drafted by machine, not yet checked by a native speaker.")}</Text> : <Text style={[ct.tiny, { marginBottom: 6 }]}>{$t("app.chat.screens.Me.english_only_for_now", "English only for now. More languages arrive once a native speaker has checked each one.")}</Text>}
        <Text style={[ct.small, { marginTop: S.xs }]}>{$t("app.chat.screens.Me.country_india_vibeloop_is_for_india_only", "Country: India. LoopVib is for India only, so there is nothing to choose here.")}</Text>
      </CCard>
      {talkOn ? <CCard style={{ marginTop: S.md }}>
        <Text style={ct.tiny}>{$t("app.chat.screens.Me.talk_mode", "CONVERSATION STYLE")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: 10 }}>{TALK_MODES.map(([k, label]) => <CChip key={k} label={label} active={talkMode === k} onPress={() => { call('PUT', '/settings', { talkMode: k }).then(() => { useStore.setState((x: any) => ({ settings: { ...x.settings, talkMode: k } })); show(`${label} saved`); }).catch((e: any) => show(e?.message || $t('app.ux6.not_saved', 'Not saved. Try again.'), true)); }} />)}</View>
        <Text style={ct.tiny}>{(cfg.features as any)?.rji === true ? $t("app.chat.screens.Me.talk_mode_help", "How RAJI and the help assistant write to you. Auto follows the language you write in. The app's own words stay in your app language.") : $t("app.chat.screens.Me.talk_mode_help_plain", "How the help assistant writes to you. Auto follows the language you write in. The app's own words stay in your app language.")}</Text>
      </CCard> : null}
      {true ? <CCard style={{ marginTop: S.md }}>
        <Text style={ct.tiny}>{sky ? $t("app.chat.screens.Me.state_union_territory_optional_sky", "State or union territory (optional)") : $t("app.chat.screens.Me.state_union_territory_optional", "STATE / UNION TERRITORY (OPTIONAL)")}</Text>
        <CInput label={$t("app.chat.screens.Me.pin_code_fills_the_state_for_you", "PIN code (fills the state for you)")} value={pin} onChangeText={v => setPin(v.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad" maxLength={6} />
        {pin.length === 6 ? <Text style={[ct.tiny, { marginTop: S.xs }]}>{stateForPin(pin) ? `Looks like ${stateName(stateForPin(pin))} — choose it below to save` : 'We couldn’t match that PIN — pick your state below'}</Text> : null}
        <Mo motionKey="both.r72_shared_region_flag_slide" trigger={myState}><StateDropdown value={myState || null} suggested={stateForPin(pin)} disabled={busy}
          colors={{ ink: CC.ink, soft: CC.inkSoft, line: CC.line, surface: CC.surface, bg: CC.bg }} onChange={code => { apply({ state: code }, `${stateName(code)} saved`).then(() => setMyState(code)); }} /></Mo>
        <Text style={ct.tiny}>{$t("app.chat.screens.Me.used_for_regional_features_and_language_", "Used for regional features and language suggestions. Your PIN code isn’t saved.")}</Text>
      </CCard> : null}
      <CCard style={{ marginTop: S.md }}>
        <CRow icon="globe" title={`Zone: ${cfg.resolvedFor.zone}`} sub={$t("app.chat.screens.Me.set_by_vibeloop_from_your_state", "Set by LoopVib from your state")} />
        <CRow icon="crown" title={`Plan slab: ${cfg.resolvedFor.slab}`} sub={$t("app.chat.screens.Me.based_on_your_audience_size_affects_limi", "Based on your audience size; affects limits and fees")} />
        <CRow icon="spark" title={'Fees and group size'} sub={`Platform fee ${(cfg.fees.platformFee * 100).toFixed(0)}% · max group ${cfg.limits.maxGroupSize ?? '—'}`} />
      </CCard>
      {cfg.banner ? <CCard style={{ marginTop: S.md, backgroundColor: CC.tealSoft }}><Text style={{ fontWeight: '700', color: CC.ink }}>{typeof cfg.banner === 'string' ? cfg.banner : cfg.banner.text}</Text></CCard> : null}
    </CScreen>{toast}</View>
  );
}

export function BubbleMojiGallery() {
  const s = useStyles(make_s, 'chat.Me.s');
  const ins = useSafeAreaInsets();
  const [cat, setCat] = useState('All'); const list = useMemo(() => BUBBLEMOJI.filter(b => cat === 'All' || b.category === cat), [cat]); const [sel, setSel] = useState<number | null>(null);
  return (
    <View style={{ flex: 1, backgroundColor: CC.bg }}>
      <FlatList data={list} numColumns={5} keyExtractor={b => String(b.id)} columnWrapperStyle={{ gap: S.sm, paddingHorizontal: vsp(18) }} contentContainerStyle={{ gap: S.sm, paddingBottom: vsp(140), width: '100%', maxWidth: 720, alignSelf: 'center' }} initialNumToRender={50}
        ListHeaderComponent={<View style={{ paddingHorizontal: vsp(18), paddingTop: ins.top + 8 }}>
          <CHeader title={$t("app.chat.screens.Me.bubblemoji", "BubbleMoji")} sub={`1000 original chat emoji · ${list.length} shown`} />
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6, paddingBottom: S.md }}>{['All', ...BUBBLE_CATEGORIES].map(c => <CChip key={c} label={c} active={cat === c} onPress={() => setCat(c)} />)}</ScrollView>
        </View>}
        renderItem={({ item }) => <Pressable accessibilityRole="button" onPress={() => setSel(item.id)} style={s.cell} accessibilityLabel={item.name}><BubbleMoji id={item.id} size={46} /></Pressable>} />
      {sel ? <View style={s.sheet}><BubbleMoji id={sel} size={80} /><View style={{ flex: 1 }}><Text style={ct.h3}>{BUBBLEMOJI[sel - 1].name}</Text><Text style={ct.small}>#{sel} · {BUBBLEMOJI[sel - 1].category}</Text></View><FavStar id={sel} /><Pressable hitSlop={{ top: 10, bottom: 10, left: 4, right: 4 }} accessibilityRole="button" onPress={() => setSel(null)} accessibilityLabel={$t("app.chat.screens.Me.close", "Close")}><ChatIcon name="close" /></Pressable></View> : null}
    </View>
  );
}
const make_s = () => StyleSheet.create({
  idCard: { flexDirection: 'row', alignItems: 'center', gap: 14, padding: vsp(18), borderRadius: 26 }, qrBtn: { width: 46, height: 46, borderRadius: 15, backgroundColor: '#fff', alignItems: 'center', justifyContent: 'center' },
  x: { width: 38, height: 38, borderRadius: 12, backgroundColor: CC.bg, alignItems: 'center', justifyContent: 'center' },
  cell: { flex: 1, maxWidth: '20%', aspectRatio: 1, borderRadius: R.md, backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line, alignItems: 'center', justifyContent: 'center' },
  sheet: { position: 'absolute', left: 12, right: 12, bottom: 24, flexDirection: 'row', alignItems: 'center', gap: 14, backgroundColor: CC.surface, borderRadius: 24, padding: S.lg, borderWidth: 1, borderColor: CC.line },
});

/** R153: the business this account works for, next to the accounts it can switch to. */
export function BusinessRow({ navigation }: any) {
  const b = useMyBusiness(); if (!b) return null;
  return <CCard style={{ marginBottom: S.sm }}><CRow icon="user" title={b.name} sub={$t("app.screens.BusinessPage.your_business", "Your business")} onPress={() => navigation.navigate('BusinessHome')} /></CCard>;
}

/** Shared account switcher (reachable from both modules). Max 5 accounts per device. */
export function Accounts({ navigation }: any) {
  const maxAcc = useLimit('maxAccounts', MAX_ACCOUNTS);   // R96
  const sess = useSession(); const { toast, show } = useCToast();
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.Me.your_accounts", "Your accounts")} sub={`${sess.accounts.length} of ${maxAcc} on this device`} />
      <Mo motionKey="both.r72_shared_add_account_slot" trigger={sess.accounts.length}>{sess.accounts.map(a => (
        <CCard key={a.id} style={{ marginBottom: S.sm }}>
          <CRow title={a.name} sub={a.handle} right={a.id === sess.activeId ? <ChatIcon name="check" size={22} color={CC.teal} /> : <CBtn small title={$t("app.chat.screens.Me.switch", "Switch")} onPress={() => switchAccount(a.id).then(() => { chat.reset(); loadConfig(); navigation.reset({ index: 0, routes: [{ name: sess.module === 'chat' ? 'ChatMain' : 'Main' }] }); }).catch(e => show(e.message, true))} />} />
          {a.id !== sess.activeId ? <CBtn small kind="ghost" title={$t("app.chat.screens.Me.remove_from_this_device", "Remove from this device")} onPress={() => maySignOut(a.id).then(ok => { if (ok) return forgetAccount(a.id).then(() => dropPhoneKey(a.id)).then(() => forgetSealed(a.id)).then(() => show($t('app.chat.screens.Me.removed', 'Removed'))); })} /> : null}
        </CCard>))}</Mo>
      {!sess.accounts.length ? <Text style={ct.small}>{$t("app.chat.screens.Me.no_signed_in_accounts", "No signed-in accounts.")}</Text> : null}
      <BusinessRow navigation={navigation} />
      <CBtn icon="plus" title={sess.accounts.length >= maxAcc ? 'Limit reached — remove one to add' : 'Add account'} disabled={sess.accounts.length >= maxAcc} onPress={() => navigation.navigate('SignIn', { add: true })} style={{ marginTop: S.sm }} />
      <Text style={[ct.small, { marginTop: 10 }]}>{$t("app.chat.screens.Me.each_account_signs_in_with_its_own_id_an", "Each account signs in with its own @ID and one-time code. Up to 5 accounts can share one email.")}</Text>
    </CScreen>{toast}</View>
  );
}

const HUSH_ICON: Record<string, any> = { chat: 'chats', shield: 'shield', camera: 'camera', bulb: 'board', gear: 'gear', star: 'star', send: 'send', clock: 'clock', lock: 'lock', user: 'user', smile: 'spark', flag: 'shield', globe: 'globe', spark: 'spark' };
function HushSections({ navigation }: { navigation: any }) {
  const secs = useMeSections('chat', navigation);
  if (!secs.length) return null;
  return <CollapsibleSection hush screen="ChatMe" id="more" index={5} title={$t("app.chat.screens.Me.more", "More")}><View style={{ marginTop: S.lg, gap: S.sm }}>{secs.map(sec => <CCard key={sec.key}>
    <CRow icon={HUSH_ICON[sec.icon] ?? 'more'} title={sec.label} sub={sec.rows.length === 1 ? (sec.rows[0].sub ?? shownName(sec.rows[0].label)) : sec.rows.map(r => shownName(r.label)).join(' · ')}
      onPress={() => sec.rows.length === 1 ? navigation.navigate(sec.rows[0].route) : navigation.navigate('MeSection', { module: 'chat', key: sec.key })} />
  </CCard>)}</View></CollapsibleSection>;
}
function E2eeRow() { const on = useFeature('e2ee'); const w = deviceWords(on, useMyKey(on)); return <CRow icon="lock" title={w.title} sub={w.body} />; }
