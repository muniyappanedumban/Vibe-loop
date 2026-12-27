import { vfs, vsp } from '../theme/tokens';
import { FriendRowsGlow } from '../components/engines/FriendRows';
import { SkyTop } from '../lift/look';
import { MoreTools } from '../components/MoreTools';
import { DeletedRow, LinksRow, NewPartsRow, WhatsNewRow } from './MoreParts';
import { NewMark } from '../components/Tip';
import { hushShown } from '../lib/sides';
import { noGreen, skyHero, sparkOnHero } from '../theme/skylineTheme';
import { SettingsSimple } from './SettingsSimple';
import { useSimple } from '../lib/simple';
import { liveSheet } from '../theme/liveSheet';
import { Mo } from '../lib/motionKit';
import { useSwitch } from '../lib/config';
import { usePayShown } from '../lib/payShown';
import { CommentRules } from '../components/PersonRules';
import { maySignOut } from '../lib/maySignOut';
import { useGet } from '../lib/useGet';
import { ownTotals } from '../lib/ownTotals';
import { stateName } from '../lib/india';
import { SponsoredCard } from '../components/Sponsored';
import { useMotionPick, useMyPicks } from '../lib/motionPick';
import { MyPlansRow } from './MyPlans'; import { CommentReviewRows } from './HeldComments';
import { Ev } from '../lib/motionEvent';
import { MOTION_MODS, pickShown, type MotionPick } from '../lib/motionRules';
import { t as $t } from '../lib/config';
import { block, restrict } from '../lib/blocked';   // R114 port: wanted state, after the server's yes
import { TabEditor } from '../components/TabEditor';
import { HomeLayoutCard } from '../components/HomeLayoutCard';
import { visibleSections } from '../lib/creatorGrowth';
import { recallDoor } from '../lib/oneDoor';
import { sectionOn } from '../lib/sectionSwitches';
import { CollapsibleSection, SectionsToolbar } from '../components/Collapsible';
import { Fx, useMotion } from '../lib/motion';
import { useConfig, useLimit, useStrings } from '../lib/config';
import { goTo, openLink } from '../lib/guard';
import { vibeArchiveOn } from '../lib/vibeModules';
import { switchModule } from '../components/ModuleSwitch';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { MadeBy } from '../components/MadeBy';
import { SettingsFinder, SettingsSearchCard, OtherSettings } from './SettingsFinder';
import { useAppLock } from '../lib/appLock';
import { View, Text, Pressable, StyleSheet, FlatList, ScrollView, TextInput, Platform } from 'react-native';
import { lookCode, readLookCode } from '../theme/lookCode';
import { signedInLabel } from '../lib/signedInLabel';
import { LinearGradient } from 'expo-linear-gradient';
import { C, PRISM, R, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Tag, DemoTag, Section, Row, Toggle, ToggleRow, useToast, Field, Bar, Segmented, LoadState, Choices, Avatar } from '../components/UI';
import { FieldRow } from '../components/FieldRow';
import { useNavigation } from '@react-navigation/native';
import { QuickTapEditor } from '../components/QuickTaps';
import { TypingThemePick } from '../components/TypingThemePick';
import { fontChoices, type FontId } from '../theme/fonts';
import { LowBatteryCard } from '../components/LowBattery'; import { LightSignalCard } from '../components/LightSignal'; import { PictureWordsCard } from '../engines/PictureWords'; import { HomeWidgetCard } from '../components/HomeWidget';
import { isDark, fontPref, setFont, a11yPrefs, setA11y, appearanceMode, setAppearance, AppearanceMode, appearanceModes, previewPalette, keyboardChoice, setKeyboardLook, resetAppearance } from '../theme/appearance';
import { HomeWallpaperPicker } from '../chat/Wallpaper';
import { ComfortToggles } from '../components/ComfortToggles';
import { comfortChanged } from '../lib/comfortSync';
import { ComfortSyncRow } from '../components/ComfortSyncRow';
import { SettingsBackupRow } from './SettingsBackup';
import { useVibeLite, vibeLiteOn, loadVibeLite, restoreIfOff } from '../lib/vibeLite';
import { Icon } from '../components/Icon';
import { design } from '../theme/designs';
import { settingsTiles } from '../theme/designLook';
import { VibeMoji } from '../components/VibeMoji';
import { VIBEMOJI, VIBEMOJI_CATEGORIES, REACTIONS } from '../lib/vibemoji';
import { useSocial, creator, compact } from '../store/useSocial';
import { useStore, RESETTABLE } from '../store/useStore';
import { useSession, online, call } from '../lib/api';
import { readPrivate, savePrivate } from '../lib/privateAccount';
import { REPORT_CHIPS } from '../lib/report';
import { privateDeps } from '../lib/privateDeps';
import { signOut, refresh } from '../lib/sync';
import { useHiddenMoji, offered } from '../lib/mojiOffer';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { AssessmentsRow } from './Assessments';
import { TrustScoreCard } from '../components/OwnScores';
import { DuskRow } from '../handy/live/Look';
import { countWord } from '../lib/glowGaps';
import { dateTime } from '../lib/locale';

export function Emoji({ route }: any) {
  const ins = useSafeAreaInsets();
  const hidden = useHiddenMoji(); const st = useSocial(); const [cat, setCat] = useState('All'); const [q, setQ] = useState(route?.params?.q ?? ''); const [sel, setSel] = useState<number | null>(null);
  const list = useMemo(() => offered(VIBEMOJI, hidden, cat === 'My Pack' ? st.reactionPack : []).filter(m => (cat === 'All' || m.category === cat || (cat === 'My Pack' && st.reactionPack.includes(m.id))) && m.name.toLowerCase().includes(q.toLowerCase())), [cat, q, st.reactionPack, hidden]);
  const m = sel ? VIBEMOJI[sel - 1] : null;
  return (
    <View style={{ flex: 1, backgroundColor: C.bg }}>
      <FlatList data={list} numColumns={5} keyExtractor={x => String(x.id)} initialNumToRender={60} keyboardShouldPersistTaps="handled" columnWrapperStyle={{ gap: 8, paddingHorizontal: vsp(20) }} contentContainerStyle={{ gap: 8, paddingBottom: vsp(160), width: '100%', maxWidth: 720, alignSelf: 'center' }}
        ListHeaderComponent={<View style={{ paddingHorizontal: vsp(20), paddingTop: ins.top + 8 }}>
          <Header title={$t("app.screens.Extras.vibemoji", "VibeMoji")} sub={`${list.length} to choose from`} />
          <LinearGradient colors={skyHero(['#1B2F86', '#0E1838'])} style={s.packHero}>
            <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(16) }}>{$t("app.screens.Extras.reaction_set", "Reaction set")}</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', rowGap: 10, marginTop: 12 }}>{offered(REACTIONS, hidden, [REACTIONS[0].id]).map(r => <View key={r.key} style={{ alignItems: 'center', width: '33.33%' }}><VibeMoji id={r.id} size={40} /><Text style={{ color: 'rgba(255,255,255,0.75)', fontSize: vfs(9), fontWeight: '700', textAlign: 'center', marginTop: 4 }}>{r.label}</Text></View>)}</View>
          </LinearGradient>
          <View style={s.search}><Icon name="search" size={18} color={C.inkSoft} /><TextInput value={q} onChangeText={setQ} placeholder={$t("app.screens.Extras.search_1000_vibemoji", "Search 1000 VibeMoji")} placeholderTextColor={C.inkSoft} style={{ flex: 1, fontWeight: '600', fontSize: vfs(15), color: C.ink }} /></View>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8, paddingBottom: vsp(14) }}>{['All', 'My Pack', ...VIBEMOJI_CATEGORIES].map(c => <Chip key={c} label={c} active={cat === c} onPress={() => setCat(c)} />)}</ScrollView>
        </View>}
        renderItem={({ item }) => (
          <Mo motionKey="both.r72_shared_emoji_grid_category_jump" trigger={cat} style={s.cellWrap}><Pressable accessibilityRole="button" onPress={() => setSel(item.id)} style={[s.cell, st.reactionPack.includes(item.id) && { borderColor: C.violet }]} accessibilityLabel={item.name}>
            <VibeMoji id={item.id} size={46} />
          </Pressable></Mo>)} />
      {m ? (
        <View style={s.sheet}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 14 }}>
            <VibeMoji id={m.id} size={84} />
            <View style={{ flex: 1 }}><Text style={T.h2}>{m.name}</Text><Text style={T.small}>#{m.id} · {m.category}</Text></View>
            <Pressable hitSlop={{ top: 10, bottom: 10, left: 4, right: 4 }} accessibilityRole="button" onPress={() => setSel(null)} accessibilityLabel={$t("app.screens.Extras.close", "Close")}><Icon name="close" /></Pressable>
          </View>
          <Btn style={{ marginTop: 14 }} icon={st.reactionPack.includes(m.id) ? 'check' : 'plus'} kind={st.reactionPack.includes(m.id) ? 'ink' : 'prism'} title={st.reactionPack.includes(m.id) ? 'In your Reaction Pack' : 'Add to Reaction Pack'} onPress={() => st.togglePack(m.id)} />
          <Btn style={{ marginTop: 8 }} kind="ghost" icon="smile" title={$t("app.screens.Extras.set_as_profile_mood", "Set as Profile Mood")} onPress={() => { st.setMood(m.id); setSel(null); }} />
        </View>) : null}
    </View>
  );
}

type YearTotals = { totals: { views: number; reactions: number; comments: number; shares: number; saves: number; posts: number; engagementRate: number | null }; topPosts: { id: string; text: string; shares: number; views: number }[] };
export function Growth() {
  const st = useSocial(); const live = online();
  // Signed in: the server's own count of everything this person posted in a year. The posts on this phone are only some of them.
  const { d: year, err, load } = useGet<YearTotals>(live ? '/me/creator/analytics?days=365' : null);
  const { d: best } = useGet<{ slots: { day: string; hour: number; drops: number }[]; caveat?: string }>(live ? '/me/best-times' : null);   // 404 while features.creatorTools is off
  const placesOn = useConfig(x => x.cfg.features.creatorAnalytics === true) && live; const places = useGet<{ states: { state: string; people: number }[] }>(placesOn ? '/me/audience/places' : null);
  const streakOn = useSwitch('growthStreak');   // R72 slice 3: days in a row with a Drop (OFF = as before)
  const streak = streakOn ? postingStreak(st.posts.filter(p => p.mine && !(p as any).scheduled).map(p => p.at)) : 0;
  const d = live ? year : ownTotals(st.posts.filter(p => p.mine));
  if (!d) return <Screen><Header title={$t("app.screens.Extras.pulse_board", "Pulse Board")} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const { views, reactions, shares, posts, engagementRate: rate } = d.totals;
  return (
    <Screen onRefresh={live ? load : undefined}>
      <Header title={$t("app.screens.Extras.pulse_board", "Pulse Board")} sub={posts ? $t("app.screens.Extras.your_posts_year", "Your posts in the last year") : $t("app.screens.Extras.no_posts_year", "No posts in the last year")} />
      {streakOn ? <Mo motionKey="both.r72_shared_growth_streak_bar" style={{ marginBottom: 10 }}><Card>
        <Text style={T.h3}>{streak === 1 ? $t("app.screens.Extras.streak_one", "1 day in a row with a Drop") : $t("app.screens.Extras.streak_n", "{n} days in a row with a Drop").replace('{n}', String(streak))}</Text>
        <Bar pct={Math.min(100, (streak / 7) * 100)} /><Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Extras.streak_how", "Counted from the Drops on this phone. A week is a full bar.")}</Text></Card></Mo> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>
        {[['eye', 'Views', compact(views)], ['heart', 'Reactions', compact(reactions)], ['send', 'Shares', compact(shares)], ['users', 'Circle', String(st.following.length)]].map(([i, l, v]) => (
          <Card key={l} style={{ width: '48%' }}><Icon name={i as any} color={C.violet} /><Text style={[T.h1, { marginTop: 8 }]}>{v}</Text><Text style={T.small}>{l}</Text></Card>))}
      </View>
      {best?.slots.length ? <CollapsibleSection screen="Growth" id="active-hours" index={0} title={$t("app.screens.Extras.active_hours", "Active hours")}>
        <Card><Text style={T.small}>{$t("app.screens.Extras.active_hours_why", "The times you posted that got the most reactions and comments (India time)")}</Text>
          {best.slots.map(x => <Row key={x.day + x.hour} icon="clock" title={`${x.day} ${String(x.hour).padStart(2, '0')}:00`} sub={`${x.drops} ${x.drops === 1 ? 'post' : 'posts'}`} />)}
          {best.caveat ? <Text style={[T.small, { marginTop: 6 }]}>{best.caveat}</Text> : null}</Card>
      </CollapsibleSection> : null}
      <CollapsibleSection screen="Growth" id="engagement-rate" index={1} title={$t("app.screens.Extras.engagement_rate", "Engagement rate")}>
        <Card><Text style={T.h1}>{rate === null ? '—' : `${(rate * 100).toFixed(1)}%`}</Text><Bar pct={Math.min(100, (rate ?? 0) * 400)} /><Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Extras.engagement_how", "(reactions + comments + shares + saves) ÷ views")}</Text></Card>
      </CollapsibleSection>
      <CollapsibleSection screen="Growth" id="top-drops" index={2} title={$t("app.screens.Extras.top_drops", "Top drops")}>{d.topPosts.slice(0, 3).map((p, i) => <Row key={p.id} onPress={live ? () => goTo('PostDetail', { id: p.id }) : undefined} icon="trophy" tint={C.tangerine} title={`${i + 1}. ${p.text}`} sub={`${countWord(p.shares, $t("app.glowGaps.share", "share"), $t("app.glowGaps.shares", "shares"))} · ${p.views === 1 ? `1 ${$t("app.glowGaps.view", "view")}` : `${compact(p.views)} ${$t("app.glowGaps.views", "views")}`}`} />)}</CollapsibleSection>
      {placesOn ? <CollapsibleSection screen="Growth" id="audience-map" index={3} title={$t("app.screens.Extras.audience_map", "Audience map")}>
        {places.d ? <Card><Text style={T.small}>{$t("app.screens.Extras.audience_map_how", "Where the people who saw your Drops in the last 28 days live. Shown once 50 people have seen them, for states with 5 or more.")}</Text>
          {places.d.states.map(x => <View key={x.state} style={{ marginTop: 10 }}><Text style={{ fontWeight: '700', color: C.ink }}>{stateName(x.state) ?? x.state} · {x.people}+</Text><Bar pct={x.people / places.d!.states[0].people * 100} /></View>)}
          {places.d.states.length ? null : <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.Extras.audience_map_empty", "Nothing to show yet.")}</Text>}</Card> : <LoadState loading={!places.err} err={places.err} onRetry={places.load} />}
      </CollapsibleSection> : null}
    </Screen>
  );
}

// R44 #6: the person's defaults for new Drops (vibeloop2 d3c20a46). Shown only while LoopVib offers the switches (available).
function PostDefaults() {
  const [d, setD] = useState<{ likesOff: boolean; commentsOff: boolean; available: boolean } | null>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (online()) call<any>('GET', '/me/post-defaults').then(setD).catch(() => setD(null)); }, []);
  if (!d?.available) return null;
  const put = (k: 'likesOff' | 'commentsOff', v: boolean) => call<any>('PUT', '/me/post-defaults', { [k]: v }).then((r: any) => setD(x => x ? { ...x, ...r, [k]: r?.[k] ?? v } : x)).catch((e: any) => setErr(e?.message ?? 'Not changed'));
  return <>
    <Row icon="heart" title={$t("app.screens.Extras.new_drops_likes_off", "New posts: likes off")} sub={$t("app.screens.Extras.your_new_posts_start_with_likes_turned_o", "Your new posts start with likes turned off")} right={<Toggle value={d.likesOff} onChange={v => put('likesOff', v)} label={$t("app.screens.Extras.new_drops_start_with_likes_off", "New posts start with likes off")} />} />
    <Row icon="comment" title={$t("app.screens.Extras.new_drops_comments_off", "New posts: comments off")} sub={$t("app.screens.Extras.your_new_posts_start_with_comments_turne", "Your new posts start with comments turned off")} right={<Toggle value={d.commentsOff} onChange={v => put('commentsOff', v)} label={$t("app.screens.Extras.new_drops_start_with_comments_off", "New posts start with comments off")} />} />
    {err ? <Text style={[T.small, { color: C.danger }]} accessibilityRole="alert">{err}</Text> : null}
  </>;
}

export function Trust({ navigation }: any) {
  const st = useSocial(); const p = st.privacy; const [w, setW] = useState(''); const { toast, show } = useToast();
  const live = online(); const account = useSession(x => x.activeId); const [priv, setPrivState] = useState<boolean | null | undefined>(); const asked = useRef(0);
  const load = () => { const n = ++asked.current; if (online()) readPrivate(privateDeps).then(v => { if (n === asked.current) setPrivState(v); }); };
  useEffect(() => { setPrivState(undefined); load(); }, [account, live]);
  /** Moves only after the server's answer; a block asks twice (it takes them off every page). */
  const going = useRef<string | null>(null); const [edging, setEdging] = useState<string | null>(null); const [sure, setSure] = useState<string | null>(null);
  const edge = async (kind: 'block' | 'restrict', c: { id: string; name: string }) => {
    const k = `${kind} ${c.id}`; if (going.current) return; const want = !(kind === 'block' ? st.blocked : st.restricted).includes(c.id);
    if (kind === 'block' && want && sure !== c.id) return setSure(c.id);
    going.current = k; setEdging(k); setSure(null);
    try { await (kind === 'block' ? block : restrict)(c.id, want); show(kind === 'block' ? (want ? `${c.name} is blocked. Undo in Muted & blocked` : `${c.name} is unblocked`) : want ? `${c.name} is restricted` : `${c.name} isn’t restricted any more`); }
    catch (e: any) { show(e?.message || 'That did not work. Nothing was changed as far as we know.', 'err'); } finally { going.current = null; setEdging(null); }
  };
  const setPriv = (v: boolean) => {
    if (!online()) return st.setPrivacy('privateAccount', v);
    const n = ++asked.current; savePrivate(privateDeps, v).then(r => { if (n === asked.current && r !== null) setPrivState(r); }).catch(e => show(e.message));
  };
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Ev motionKey="both.r132_screen_privacy_enter" kind="rise"><Header title={$t("app.screens.Extras.privacy_safety", "Privacy & Safety")} sub={$t("app.screens.Extras.privacy_plain", "Who sees you, blocking and comments")} /></Ev>
        <LinearGradient colors={skyHero(['#1B2F86', '#0E1838'])} style={s.trustHero}><Icon name="shield" color={sparkOnHero(C.lime)} size={30} /><View style={{ flex: 1 }}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(18) }}>{$t("app.screens.Extras.you_re_in_control", "You're in control")}</Text><Text style={{ color: 'rgba(255,255,255,0.7)', fontWeight: '600' }}>{st.blocked.length} {$t("app.screens.Extras.blocked", "blocked ·")} {st.restricted.length} {$t("app.screens.Extras.restricted", "restricted ·")} {st.reports.length} {$t("app.screens.Extras.reports", "reports")}</Text></View></LinearGradient>
        <TrustScoreCard />
        <Card style={{ marginTop: S.lg }}>
          <Row icon="lock" title={$t("app.screens.Extras.private_account", "Private account")} sub={live && priv === undefined ? 'Loading' : live && priv === null ? 'Not loaded. Tap here to try again.' : 'Only approved followers see your posts'} onPress={priv === null && live ? load : undefined}
            right={live && typeof priv !== 'boolean' ? undefined : <Ev motionKey="both.r132_settings_privacy_toggle" kind="pop" trigger={live ? !!priv : p.privateAccount}><Toggle value={live ? !!priv : p.privateAccount} onChange={setPriv} label={$t("app.screens.Extras.private_account", "Private account")} /></Ev>} />
          <Row icon="heart" title={$t("app.screens.Extras.hide_reaction_counts", "Hide reaction counts")} sub={$t("app.screens.Extras.others_don_t_see_how_many_reactions_your", "Others don’t see how many reactions your posts have; you still do")} right={<Toggle value={p.hideLikes} onChange={v => st.setPrivacy('hideLikes', v)} label={$t("app.screens.Extras.hide_reaction_counts_from_others", "Hide reaction counts from others")} />} />
          <PostDefaults />
          <CommentRules />
        </Card>
        <CollapsibleSection screen="Trust" id="comment-guard" index={0} title={$t("app.screens.Extras.comment_guard", "Comment Guard")}>
          <Card>
            <Row icon="shield" title={$t("app.screens.Extras.filter_comments", "Filter comments")} sub={$t("app.screens.Extras.comments_with_these_words_are_hidden", "Comments with these words are hidden")} right={<Toggle value={p.commentGuard} onChange={v => st.setPrivacy('commentGuard', v)} label={$t("app.screens.Extras.comment_guard_2", "Comment guard")} />} />
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>{p.guardWords.map(x => <Chip key={x} label={x} icon="close" onPress={() => st.setPrivacy('guardWords', p.guardWords.filter(y => y !== x))} />)}</View>
            <FieldRow><View style={{ flex: 1 }}><Field placeholder={$t("app.screens.Extras.add_a_word", "Add a word")} value={w} onChangeText={setW} /></View><Btn small kind="ink" title={$t("app.screens.Extras.add", "Add")} onPress={() => { if (w.trim()) { st.setPrivacy('guardWords', [...p.guardWords, w.trim()]); setW(''); } }} /></FieldRow>
            <CommentReviewRows navigation={navigation} show={show} />
          </Card>
        </CollapsibleSection>
        <CollapsibleSection screen="Trust" id="accounts" index={1} title={$t("app.screens.Extras.accounts", "Accounts")}>
          {st.creators.slice(0, 4).map(c => (
            <Card key={c.id} style={{ marginBottom: 8, padding: vsp(10) }}>
              <Row title={c.name} sub={c.handle} right={<View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'flex-end', maxWidth: '60%', gap: 6 }}>
                <Chip label={st.restricted.includes(c.id) ? 'Restricted' : 'Restrict'} active={st.restricted.includes(c.id)} onPress={() => edge('restrict', c)} />
                <Chip label={edging === `block ${c.id}` ? 'Blocking…' : sure === c.id ? 'Tap again to block' : st.blocked.includes(c.id) ? 'Blocked' : 'Block'} active={st.blocked.includes(c.id) || sure === c.id} onPress={() => edge('block', c)} />
              </View>} />
            </Card>))}
        </CollapsibleSection>
        <CollapsibleSection screen="Trust" id="report-hub" index={2} title={$t("app.screens.Extras.report_hub", "Report Hub")}>
          <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.Extras.tell_us_what_happened_a_person_on_our_te", "Tell us what happened. A person on our team reads it.")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{REPORT_CHIPS.map(r => <Chip key={r.label} label={r.label} icon="flag" onPress={() => navigation.navigate(r.route, r.params)} />)}</View>
          <Row icon="clock" title={$t("app.screens.Extras.my_reports", "My reports")} sub={$t("app.screens.Extras.what_happened_to_what_you_reported", "What happened to what you reported")} onPress={() => navigation.navigate('SpeakUp', { tab: 'mine' })} />
        </CollapsibleSection>
      </Screen>
      {toast}
    </View>
  );
}

const SET_SECTIONS = [
  { key: 'account', t: 'VibeID', d: 'Profile, two-factor, devices, sessions', icon: 'lock' },
  { key: 'privacy', t: 'VibeShield', d: 'Visibility, export, consents, deletion', icon: 'eye' },
  { key: 'notifications', t: 'VibeNotify', d: 'Push categories, quiet hours', icon: 'bell' },
  { key: 'creation', t: 'VibeFlow', d: 'Upload quality', icon: 'wand' },
  { key: 'monetisation', t: 'VibeCreator', d: 'Payout details and minimum', icon: 'wallet' },
  { key: 'audit', t: 'VibeVault', d: 'Everything you did on this device', icon: 'shield' },
];
function AppLockCard() {  // curated #014
  const l = useAppLock(); const { toast, show } = useToast();
  const set = (c: { on?: boolean; afterSec?: number }) => l.set(c).then(e => show(e ?? (c.on === undefined ? 'Saved' : c.on ? 'App lock on' : 'App lock off'), e ? 'err' : 'ok'));
  return (
    <Card style={{ marginBottom: 12 }}>
      {toast}
      <Row icon="lock" title={$t("app.screens.Extras.app_lock", "App lock")} sub={$t("app.screens.Extras.ask_for_your_fingerprint_face_or_phone_p", "Ask for your fingerprint, face or phone passcode to open LoopVib")} right={<Toggle value={l.on} onChange={v => set({ on: v })} label={$t("app.screens.Extras.app_lock", "App lock")} />} />
      {l.on ? <Segmented options={[{ key: '0', label: 'Immediately' }, { key: '60', label: '1 min' }, { key: '300', label: '5 min' }, { key: '1800', label: '30 min' }]} value={String(l.afterSec)} onChange={(v: string) => set({ afterSec: Number(v) })} /> : null}
    </Card>
  );
}
function LiteCard() {  // EM-14-016 / EM-18-013/016
  const l = useVibeLite(); const { toast, show } = useToast();
  return (
    <Card style={{ marginBottom: 12 }}>
      {toast}
      <Ev motionKey="both.data_saver" kind="pop" trigger={l.on}><Row icon="bolt" title={$t("app.screens.Extras.vibe_lite_data_saver", "Vibe Lite (data saver)")} sub={$t("app.screens.Extras.smaller_uploads_720p_no_auto_download_of", "Smaller uploads (720p), no auto-download of chat media on mobile data, videos don't autoplay. Off puts your settings back.")} right={<Toggle value={l.on} onChange={v => { if (!l.busy) l.set(v).then(e => show(e ?? (v ? 'Vibe Lite on' : 'Vibe Lite off — settings restored'), e ? 'err' : 'ok')); }} label={$t("app.screens.Extras.vibe_lite", "Vibe Lite")} />} /></Ev>
    </Card>
  );
}
/** R114 port: the person's own motion choice per Glow/Hush, shown only while admin lets people choose (cfg.motion.userControl).
 *  The phone's own Reduce Motion always wins. Nothing shown = nothing changes. */
function MotionCard() {
  const cfg = useConfig(c => c.cfg); const picks = useMyPicks(); const set = useMotionPick(s => s.set); const mods = MOTION_MODS.filter(m => pickShown(cfg, m.key));
  const moPreview = useMotion('both.r132_settings_motion_setting_preview');   // R132 (OFF until the admin): the title moves when a choice changes, so the person sees what they picked
  const tileOn = cfg.features ? (cfg.features as any).motionPreview === true : false; const [played, setPlayed] = useState(0);   // features.motionPreview (OFF): a tile that plays a sample on tap
  if (!mods.length) return null;
  return (
    <Card style={{ marginBottom: 12 }}>
      <Fx on={moPreview} kind="rise" changesOnly trigger={mods.map(m => picks[m.key]).join()}><Text style={T.h3}>{$t("app.screens.Extras.motion", "Motion")}</Text></Fx>
      <Text style={[T.small, { marginTop: 2, marginBottom: 10 }]}>{$t("app.screens.Extras.motion_phone_wins", "If Reduce Motion is on in your phone, nothing moves, whatever you choose here.")}</Text>
      {tileOn ? <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.Extras.motion_preview", "Play a motion sample")} onPress={() => setPlayed(n => n + 1)} style={{ alignSelf: 'flex-start', marginBottom: 10 }}>
        <Mo motionKey="both.r72_shared_motion_preview_tile" trigger={played}><View style={{ width: 72, height: 48, borderRadius: 12, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' }}><Text style={T.tiny}>{$t("app.screens.Extras.motion_preview_tap", "Tap")}</Text></View></Mo></Pressable> : null}
      {mods.map(m => (
        <View key={m.key} style={{ marginBottom: 10 }}>
          <Text style={[T.body, { marginBottom: 6 }]}>{m.key === 'chat' ? $t("app.screens.Extras.motion_hush", "Hush") : $t("app.screens.Extras.motion_glow", "Glow")}</Text>
          <Segmented options={[{ key: 'on', label: $t("app.screens.Extras.motion_on", "On") }, { key: 'reduced', label: $t("app.screens.Extras.motion_reduced", "Reduced") }, { key: 'off', label: $t("app.screens.Extras.motion_off", "Off") }]} value={picks[m.key]} onChange={(v: string) => set(m.key, v as MotionPick)} />
        </View>
      ))}
    </Card>
  );
}
/** features.settingsReset (OFF): notifications, quiet hours, render quality and autosave back to the defaults (RESETTABLE). Asks once more first. */
function ResetCard() {
  const set = useStore(s => s.setSetting); const [sure, setSure] = useState(false); const [done, setDone] = useState(0);
  const go = () => { if (!sure) return setSure(true); (Object.keys(RESETTABLE) as (keyof typeof RESETTABLE)[]).forEach(k => set(k as any, RESETTABLE[k] as any)); setSure(false); setDone(n => n + 1); };
  return <Mo motionKey="both.r72_shared_reset_defaults_rewind" trigger={done}><Card style={{ marginBottom: 12 }}>
    <Row icon="undo" title={$t("app.screens.Extras.reset_defaults", "Reset to defaults")} sub={$t("app.screens.Extras.reset_defaults_sub", "Notifications, quiet hours, video quality and autosave. Sign-in, privacy and money settings stay as they are.")} />
    <Btn small kind={sure ? 'danger' : 'ghost'} title={sure ? $t("app.screens.Extras.reset_defaults_sure", "Tap again to reset") : $t("app.screens.Extras.reset_defaults_go", "Reset")} onPress={go} style={{ marginTop: 8 }} />
  </Card></Mo>;
}
function AppearanceCard() {
  const [m, setM] = useState<AppearanceMode>(appearanceMode()); const moTheme = useMotion('both.theme_toggle'); const moLook = useMotion('both.appearance');   // R124 (OFF)
  const blackOn = useConfig(x => (x.cfg.features as any).amoledTheme === true);   // R90 AMOLED (OFF by default)
  // R114 port of APPEAR-2/3: everything new shows only when the admin turned it on (strict === true; missing = today's card).
  const a = useConfig(x => x.cfg.appearance as any);
  const allowed = (mod: 'social' | 'chat'): string[] => (Array.isArray(a?.modes?.[mod]) ? a.modes[mod] : ['light', 'dark', 'system']);
  const sched = allowed('social').includes('schedule') && allowed('chat').includes('schedule');
  const LBL = (k: string) => k === 'light' ? $t("app.screens.Extras.mode_light", "Light") : k === 'dark' ? $t("app.screens.Extras.mode_dark", "Dark") : k === 'system' ? $t("app.screens.Extras.mode_system", "System")
    : k === 'black' ? $t("app.screens.Extras.black", "Black") : k === 'glass' ? $t("app.screens.Extras.mode_glass", "Glass") : `${$t("app.screens.Extras.mode_night", "Night")} ${a?.schedule?.from ?? '19:00'}–${a?.schedule?.to ?? '07:00'}`;
  // One choice for both: exactly the modes the admin allows in both modules (owner 11 Dec: light, dark and glass; the server lists glass only while Skyline is on).
  const opts = (mod?: 'social' | 'chat') => [...(mod ? allowed(mod).filter(k => ['light', 'dark', 'system', 'schedule', 'glass'].includes(k)) : ['light', 'dark', 'glass', 'system', 'schedule'].filter(k => allowed('social').includes(k) && allowed('chat').includes(k))), ...(blackOn ? ['black'] : [])].map(k => ({ key: k, label: LBL(k) }));
  const splitOn = a?.split === true; const festOn = useSwitch('festivalLooks');
  const [both, setBoth] = useState(appearanceModes()); const [kb, setKb] = useState(keyboardChoice()); const [draft, setDraft] = useState<any>(null);
  const shown = draft ?? both; const pick = (mod: 'social' | 'chat', v: string) => setDraft({ ...shown, [mod]: v });
  const fix = (v: string) => (blackOn || v !== 'black' ? v : 'dark');
  return (
    <Card style={{ marginBottom: 12 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><Fx on={moTheme} kind="spin" trigger={m}><Icon name="palette" size={20} /></Fx><Fx on={moLook} kind="rise" trigger={shown}><Text style={T.h3}>{$t("app.screens.Extras.appearance", "Appearance")}</Text></Fx></View>
      <Text style={[T.small, { marginTop: 2, marginBottom: 10 }]}>{$t("app.screens.Extras.look_now", "It changes straight away.")}</Text>
      <Choices options={opts()} value={opts().some(o => o.key === fix(m)) ? fix(m) : isDark('social') ? 'dark' : 'light'} onChange={(v: string) => { setM(v as AppearanceMode); setAppearance(v as AppearanceMode); }} />
      <DuskRow />
      {splitOn ? <View style={{ marginTop: 12 }}>
        <Text style={[T.small, { marginBottom: 6 }]}>{$t("app.screens.Extras.glow_and_hush_separately", "Glow and Hush separately")}</Text>
        <Text style={[T.small, { marginBottom: 4 }]}>{$t("app.screens.Extras.motion_glow", "Glow")}</Text><Choices options={opts('social')} value={fix(shown.social)} onChange={(v: string) => pick('social', v)} />
        <Text style={[T.small, { marginTop: 8, marginBottom: 4 }]}>{$t("app.screens.Extras.motion_hush", "Hush")}</Text><Choices options={opts('chat')} value={fix(shown.chat)} onChange={(v: string) => pick('chat', v)} />
        {draft ? <View style={{ marginTop: 10 }}>
          <View style={{ flexDirection: 'row', gap: 10 }}>{(['social', 'chat'] as const).map(mod => { const p = previewPalette(mod, draft[mod]); return (
            <View key={mod} style={{ flex: 1, borderRadius: 14, padding: vsp(10), backgroundColor: p.bg, borderWidth: 1, borderColor: C.line }} accessibilityLabel={mod === 'social' ? $t("app.screens.Extras.glow_preview", "Glow preview") : $t("app.screens.Extras.hush_preview", "Hush preview")}>
              <Text style={{ color: p.ink, fontWeight: '700' }}>{mod === 'social' ? 'Glow' : 'Hush'}</Text>
              <View style={{ backgroundColor: p.surface, borderRadius: 10, padding: vsp(8), marginTop: 6 }}><Text style={{ color: p.ink, fontSize: vfs(12) }}>{$t("app.screens.Extras.hello_there", "Hello there")}</Text></View>
              <View style={{ backgroundColor: p.primary, borderRadius: 999, paddingVertical: vsp(6), marginTop: 6, alignItems: 'center' }}><Text style={{ color: '#FFFFFF', fontSize: vfs(12), fontWeight: '700' }}>{$t("app.screens.Extras.button", "Button")}</Text></View>
            </View>); })}</View>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
            <Btn small title={$t("app.screens.Extras.apply_look", "Apply")} onPress={() => { setBoth(draft); setAppearance(draft); }} />
            <Btn small kind="ghost" title={$t("app.screens.Extras.cancel", "Cancel")} onPress={() => setDraft(null)} />
          </View>
        </View> : null}
      </View> : null}
      {a?.keyboard?.enabled === true && Platform.OS === 'ios' ? <>
        <Text style={[T.small, { marginTop: 12, marginBottom: 6 }]}>{$t("app.screens.Extras.keyboard", "Keyboard")}</Text>
        <Ev motionKey="both.keyboard_look" kind="pop" trigger={kb}><Segmented options={[{ key: 'auto', label: $t("app.screens.Extras.match_app", "Match app") }, { key: 'light', label: $t("app.screens.Extras.mode_light", "Light") }, { key: 'dark', label: $t("app.screens.Extras.mode_dark", "Dark") }]} value={kb} onChange={(v: string) => { setKb(v as any); setKeyboardLook(v as any); }} /></Ev>
      </> : null}
      <TypingThemePick />
      {festOn ? <Row icon="spark" title={$t("app.screens.FestivalDays.title", "Festivals")} sub={$t("app.screens.FestivalDays.row", "The coming days, and whether they may dress the app")} onPress={() => goTo('FestivalDays')} /> : null}
      {a?.wallpapers?.enabled === true && a.wallpapers.home === true ? <><Text style={[T.small, { marginTop: 12 }]}>{$t("app.screens.Extras.glow_home_background", "Glow home background")}</Text><HomeWallpaperPicker /></> : null}
      {/* R190 (owner 12 Dec): the 11 designs and Theme Studio are retired with Skyline ON; stored picks stay readable */}
      {splitOn || a?.keyboard?.enabled === true || (a?.wallpapers?.enabled === true && a.wallpapers.home === true) || a?.colorStudio?.enabled === true ? <Btn small kind="ghost" title={$t("app.screens.Extras.reset_looks_to_default", "Reset looks to default")} style={{ marginTop: 12 }} onPress={() => resetAppearance()} /> : null}
    </Card>
  );
}
/** Owner 21 Dec looks: icon weight, corner style, colour-safe colours. Each shows only when its switch is on; the app restarts once. */
function LookPack({ a, save }: { a: any; save: (n: any) => void }) {
  const ic = useSwitch('lookIcons'), co = useSwitch('lookCorners'), cs = useSwitch('lookColourSafe'), rd = useSwitch('lookReading'), sh = useSwitch('lookShare'); const dn = useSwitch('lookDensity');   // UX lane 1: Comfortable (today) or Compact spacing
  const [paste, setPaste] = useState(''); const [bad, setBad] = useState(false);
  if (!ic && !co && !cs && !rd && !sh && !dn) return null;
  return <View style={{ marginTop: 12, gap: 10 }}>
    {dn ? <View><View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginBottom: 8 }}><Text style={T.small}>{$t("app.screens.Extras.density", "Spacing")}</Text><NewMark id="lookDensity" /></View>
      <Choices options={[{ key: 'comfortable', label: $t("app.screens.Extras.density_comfortable", "Comfortable") }, { key: 'compact', label: $t("app.screens.Extras.density_compact", "Compact") }]} value={a.density ?? 'comfortable'} onChange={(v: string) => save({ ...a, density: v === 'compact' ? 'compact' : undefined })} />
      <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Extras.density_sub", "Compact fits more on each screen. The app restarts once to apply it.")}</Text></View> : null}
    {rd ? <Row title={$t("app.screens.Extras.reading_look", "Reading look: roomier lines for long posts")} right={<Toggle label={$t("app.screens.Extras.reading_look", "Reading look: roomier lines for long posts")} value={a.reading === true} onChange={(v: boolean) => save({ ...a, reading: v })} />} /> : null}
    {sh ? <View style={{ gap: 6 }}><Text style={T.small}>{$t("app.screens.Extras.look_code", "My look code, for a friend to paste")}</Text><Text selectable style={[T.body, { color: C.ink }]}>{lookCode(a)}</Text>
      <TextInput value={paste} onChangeText={x => { setPaste(x); setBad(false); }} placeholder={$t("app.screens.Extras.paste_code", "Paste a look code")} placeholderTextColor={C.inkSoft} accessibilityLabel={$t("app.screens.Extras.paste_code", "Paste a look code")} style={{ minHeight: 44, paddingVertical: 0, borderWidth: 1, borderColor: C.line, borderRadius: 12, paddingHorizontal: 12, color: C.ink }} />
      {paste ? <Btn small title={$t("app.screens.Extras.use_code", "Use this look")} onPress={() => { const n = readLookCode(paste); if (n) save({ ...a, ...n }); else setBad(true); }} /> : null}
      {bad ? <Text style={[T.small, { color: C.danger }]}>{$t("app.screens.Extras.bad_code", "That code isn't a look code. Check it and paste again.")}</Text> : null}</View> : null}
    {ic ? <View><Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.Extras.icon_weight", "Icon weight")}</Text>
      <Choices options={[{ key: 'thin', label: $t("app.screens.Extras.thin", "Thin") }, { key: 'regular', label: $t("app.screens.Extras.regular", "Regular") }, { key: 'bold', label: $t("app.screens.Extras.bold", "Bold") }]} value={a.icons ?? 'regular'} onChange={(v: string) => save({ ...a, icons: v })} /></View> : null}
    {co ? <View><Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.Extras.corners", "Corners")}</Text>
      <Choices options={[{ key: 'round', label: $t("app.screens.Extras.round", "Round") }, { key: 'square', label: $t("app.screens.Extras.square", "Square") }]} value={a.corners ?? 'round'} onChange={(v: string) => save({ ...a, corners: v })} /></View> : null}
    {cs ? <Row title={$t("app.screens.Extras.colour_safe", "Colour-safe colours, easier for colour-blind people")} right={<Toggle label={$t("app.screens.Extras.colour_safe", "Colour-safe colours, easier for colour-blind people")} value={a.colours === 'safe'} onChange={(v: boolean) => save({ ...a, colours: v ? 'safe' : 'normal' })} />} /> : null}
  </View>;
}
/** EM-18-022 / 024: bigger text and high contrast (applied at start-up like Dark; the app restarts once). */
function AccessibilityCard() {
  const fontOn = useConfig(x => x.cfg.features.fontChoice === true);   // OFF until the admin turns it on
  const [a, setA] = useState(a11yPrefs());
  const save = (n: typeof a) => { setA(n); comfortChanged({ ...(n.text !== a.text ? { text: n.text } : {}), ...(n.contrast !== a.contrast ? { contrast: n.contrast } : {}) }).then(() => setA11y(n)); };
  return (
    <Card style={{ marginBottom: 12 }}>
      <Text style={T.h3}>{$t("app.screens.Extras.text_and_contrast", "Text and contrast")}</Text>
      <Text style={[T.small, { marginTop: 2, marginBottom: 10 }]}>{$t("app.screens.Extras.your_phone_s_text_size_still_applies_thi", "Your phone's text size still applies; this adds a step on top. The app restarts once to apply it.")}</Text>
      <Choices options={[{ key: 's', label: 'Small' }, { key: 'm', label: 'Default' }, { key: 'l', label: 'Large' }, { key: 'xl', label: 'Largest' }]} value={a.text}
        onChange={(v: string) => save({ ...a, text: v as any })} />
      <View style={{ marginTop: 10 }}><Row title={$t("app.screens.Extras.high_contrast_darker_text_and_clearer_bo", "High contrast — darker text and clearer borders")} right={<Toggle label={$t("app.screens.Extras.high_contrast_darker_text_and_clearer_bo", "High contrast — darker text and clearer borders")} value={a.contrast} onChange={v => save({ ...a, contrast: v })} />} /></View>
      {fontOn ? <View style={{ marginTop: 12 }}><Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.Extras.font", "Font")}</Text>
        <Choices options={fontChoices(Platform.OS)} value={fontPref()} onChange={(v: string) => { setFont(v as FontId); }} /></View> : null}
      <LookPack a={a} save={save} />
      <ComfortToggles />
      <ComfortSyncRow />
    </Card>
  );
}
export function SettingsHub({ navigation, route }: any) {
  const simple = useSimple() && route?.params?.full !== true;   // Simple LoopVib: 8 groups; "All settings" opens this page in full
  if (simple) return <SettingsSimple navigation={navigation} />;
  return <SettingsHubFull navigation={navigation} />;
}
function SettingsHubFull({ navigation }: any) {
  const maxAcc = useLimit('maxAccounts', 5);   // R96: the admin's number
  const growthOn = useConfig(x => visibleSections({ features: x.cfg.features as any, defaults: (x.cfg as any).defaults }, 'glow').length > 0);   // R62 (OFF)
  const vibePulseOn = useConfig(c => (c.cfg.features as any)?.vibePulse === true);   // R167-12, OFF
  const gamesHubOn = useConfig(x => x.cfg.features.chatGames === true);   // R51 (OFF)
  const plansOn = useConfig(c => (c.cfg.features as any).myPlans === true);   // S20.7: Notes & plans leads to these four
  const archOn = useConfig(x => vibeArchiveOn(x.cfg.features));   // OFF: the two archive rows as before; ON: one Archive that opens both
  const safeOn = useConfig(x => x.cfg.features.vibeSafe === true);   // OFF by default
  const liteOn = useConfig(x => vibeLiteOn(x.cfg.features)); useEffect(() => { if (liteOn) loadVibeLite(); else restoreIfOff(false); }, [liteOn]);   // switch off by LoopVib → the person's own settings come back   // OFF by default
  const feats = useConfig(c => c.cfg.features);
  const menuCfg = useConfig(c => (c.cfg as any).menus?.settings) as any[] | undefined; const strings = useStrings();
  const cfgRoutes = new Set((menuCfg ?? []).filter((x: any) => x.route).map((x: any) => x.route)); const keep = (r: string) => !menuCfg?.length || !cfgRoutes.has(r);
  return (
    <Screen>
      <Mo motionKey="both.r72_shared_language_switch_crossfade" trigger={strings}>{/* redesign 19 Dec (page D-settings): the sky header, as on Settings and Pings */}<SkyTop title={$t("app.screens.Extras.settings", "Settings")} sub={$t("app.screens.Extras.everything_in_one_place", "Everything, in one place")} h={210}><HubMe /></SkyTop></Mo>
      <SyncCard navigation={navigation} />
      <PlanRow navigation={navigation} />
      <SettingsFinder navigation={navigation} side="glow" />
      <MoreTools />
      {(feats as any).vibeControl === true ? <Card style={{ marginBottom: 12 }}><Row icon="spark" title={$t("app.screens.Extras.full_settings_list", "Full settings list")} sub={$t("app.screens.Extras.vibecontrol_sub", "Every setting of yours, in one place")} onPress={() => navigation.navigate('VibeControl')} /></Card> : null}
      {liteOn ? <LiteCard /> : null}
      <AppLockCard />
      <QuickTapEditor />
      {(feats as any).settingsReset === true ? <ResetCard /> : null}
      <MyPlansRow navigation={navigation} />
      <SectionsToolbar screen="SettingsHub" />
      <CollapsibleSection screen="SettingsHub" id="settings" index={0} title={$t("app.screens.Extras.settings", "Settings")} summary={SET_SECTIONS.length}>
      {settingsTiles(design()) ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>{SET_SECTIONS.map(x => <Card key={x.key} onPress={() => navigation.navigate('Settings', { section: x.key })} style={{ width: '47%', flexGrow: 1, minHeight: 118 }}><Icon name={x.icon as any} size={24} color={C.violet} /><Text style={[T.h3, { marginTop: 10 }]}>{x.t}</Text><Text style={T.small}>{x.d}</Text></Card>)}</View>
      : <Card>{SET_SECTIONS.map(x => <Row key={x.key} icon={x.icon as any} title={x.t} sub={x.d} onPress={() => navigation.navigate('Settings', { section: x.key })} />)}</Card>}
      </CollapsibleSection>
      <CollapsibleSection screen="SettingsHub" id="other-settings" index={6} title={$t("app.screens.Extras.other_settings", "Other settings pages")}><OtherSettings navigation={navigation} /></CollapsibleSection>
      <CollapsibleSection screen="SettingsHub" id="look" index={1} title={$t("app.screens.Extras.look_accessibility", "Look & accessibility")}>
      <AppearanceCard />
      <LowBatteryCard /><LightSignalCard /><PictureWordsCard />
      <HomeWidgetCard />
      <MotionCard />
      <SettingsSearchCard />
      <AccessibilityCard />
      <SettingsBackupRow navigation={navigation} />
      <TabEditor />
      <HomeLayoutCard />
      </CollapsibleSection>
      {menuCfg?.length ? <CollapsibleSection screen="SettingsHub" id="from-vibeloop" index={2} title={$t("app.screens.Extras.from_vibeloop", "From LoopVib")}><Card>
        {/* EM-05 #354: the admin's settings menu; rows the admin hasn't listed (e.g. newer screens) still show below */}
        {menuCfg.filter((it: any) => it.enabled !== false && !(it.action === 'openHush' && !hushShown())).sort((a: any, b: any) => (a.order ?? 0) - (b.order ?? 0)).map((it: any) =>
          <Row key={it.key} icon={(it.icon as any) || 'spark'} tint={C.violet} title={strings?.[`menu.settings.${it.key}`] ?? it.label}
            onPress={() => it.action === 'openHush' ? switchModule(navigation, 'chat') : it.url ? openLink(it.url) : it.route && navigation.navigate(it.route)} />)}
      </Card></CollapsibleSection> : null}
      <CollapsibleSection screen="SettingsHub" id="help-safety" index={3} title={$t("app.screens.Extras.help_safety_accounts", "Help, safety & accounts")}>
      <Card>
        {keep('ContentHub') ? <Row icon="bulb" tint={C.violet} title={$t("app.screens.Extras.help_support", "Help & Support")} sub={$t("app.screens.Extras.help_hub_house_rules_privacy_promise_sos", "Help Hub, House Rules, Privacy Promise, SOS Lane, Hit Us Up")} onPress={() => navigation.navigate('ContentHub')} /> : null}
        {keep('SpeakUp') ? <Row icon="flag" tint={C.danger} title={$t("app.screens.Extras.speak_up", "Speak Up")} sub={$t("app.screens.Extras.report_harassment_violations_scams", "Report harassment, violations, scams")} onPress={() => navigation.navigate('SpeakUp')} /> : null}
        {keep('VibeSafe') && safeOn ? <Row icon="shield" tint={C.danger} title={$t("app.screens.Extras.vibe_safe", "Vibe Safe")} sub={$t("app.screens.Extras.scam_warning_signs_reporting_cyber_crime", "Scam warning signs, reporting, cyber-crime help (1930)")} onPress={() => navigation.navigate('VibeSafe')} /> : null}
        {keep('GlowExtras') ? <Row icon="spark" tint={C.violet} title={$t("app.screens.Extras.glow_extras", "Glow Extras")} sub={$t("app.screens.Extras.daily_spark_time_capsules_kudos", "Sparkday, Capsules, Kudos")} onPress={() => navigation.navigate('GlowExtras')} /> : null}
        {keep('Outbox') ? <Row icon="send" tint={C.violet} title={$t("app.screens.Extras.outbox", "Outbox")} sub={$t("app.screens.Extras.offline_posts_messages_uploads", "Offline posts, messages & uploads")} onPress={() => navigation.navigate('Outbox')} /> : null}
        {keep('Accounts') ? <Row icon="users" tint={noGreen("#14B88D")} title={$t("app.screens.Extras.five_faces", "Five Faces")} sub={`Switch between up to ${maxAcc} @IDs`} onPress={() => navigation.navigate('Accounts')} /> : null}
        {keep('LanguageRegion') ? <Row icon="globe" tint={C.violet} title={$t("app.screens.Extras.region_lingo", "Region & Lingo")} sub={$t("app.screens.Extras.app_language_state", "App language and state")} onPress={() => navigation.navigate('LanguageRegion')} /> : null}
        {keep('Trust') ? <Row icon="shield" tint={C.pink} title={$t("app.screens.Extras.privacy_safety", "Privacy & Safety")} sub={$t("app.screens.Extras.private_account_block_restrict_comment_g", "Private account, block, restrict, Comment Guard, reports")} onPress={() => navigation.navigate('Trust')} /> : null}
        {keep('Emoji') && sectionOn('Emoji', feats) ? <Row icon="smile" tint={C.tangerine} title={$t("app.screens.Extras.vibemoji_reaction_pack", "VibeMoji & Reaction Pack")} sub="1000 original emoji" onPress={() => navigation.navigate('Emoji')} /> : null}
      </Card>
      </CollapsibleSection>
      <CollapsibleSection screen="SettingsHub" id="privacy-wellbeing" index={4} title={$t("app.screens.Extras.privacy_wellbeing", "Privacy & wellbeing")}>
      <Card>
        {keep('ScreenProtection') ? <Row icon="lock" tint={C.violet} title={$t("app.screens.Extras.screenshot_protection", "Screenshot protection")} sub={$t("app.screens.Extras.private_posts_and_blinks_where_your_phon", "Private posts and Blinks, where your phone allows it")} onPress={() => navigation.navigate('ScreenProtection')} /> : null}
        {keep('DataUse') ? <Row icon="lock" tint={C.violet} title={$t("app.screens.Extras.what_uses_your_data", "What uses your data")} sub={$t("app.screens.Extras.optional_features_and_whether_their_data", "Optional features and whether their data stays on this phone")} onPress={() => navigation.navigate('DataUse')} /> : null}
        {keep('PrivacyDashboard') ? <Row icon="eye" tint={C.violet} title={$t("app.screens.Extras.privacy_dashboard", "Privacy dashboard")} sub={$t("app.screens.Extras.what_we_hold_about_you_devices_who_saw_y", "What we hold about you, devices, who saw your Blinks")} onPress={() => navigation.navigate('PrivacyDashboard')} /> : null}
        {growthOn ? <Row icon="chart" tint={C.pink} title={$t("app.screens.Extras.creator_growth", "Creator Growth")} sub={$t("app.screens.Extras.guides_reach_over_time_audience_growth", "Guides, reach over time, audience growth")} onPress={() => navigation.navigate('CreatorGrowth', { mode: 'glow' })} /> : null}
        {gamesHubOn ? <Ev motionKey="both.r132_settings_gaming_section_open" kind="rise"><Row icon="star" tint={C.violet} title={$t("app.screens.Extras.games", "Games")} sub="30 classic and new games" onPress={() => navigation.navigate('GamesHub')} /></Ev> : null}
        {keep('Wellbeing') ? <Row icon="clock" tint={noGreen("#14B88D")} title={$t("app.screens.Extras.wellbeing", "Wellbeing")} sub={$t("app.screens.Extras.daily_limit_break_reminders_bedtime_quie", "Daily limit, break reminders, bedtime, quiet mode")} onPress={() => navigation.navigate('Wellbeing')} /> : null}
        {vibePulseOn ? <Row icon="chart" tint={noGreen("#14B88D")} title={$t("app.screens.Extras.vibe_pulse", "VibePulse")} sub={$t("app.screens.Extras.vibe_pulse_sub", "Your week: what you made, replies, time, focus")} onPress={() => navigation.navigate('VibePulse')} /> : null}
        <FriendRowsGlow navigation={navigation} />
        {keep('FocusModes') ? <Row icon="bell" tint={C.violet} title={$t("app.screens.Extras.focus_modes", "Focus modes")} sub={$t("app.screens.Extras.work_study_sleep_hold_back_notifications", "Work, study, sleep — hold back notifications")} onPress={() => navigation.navigate('FocusModes')} /> : null}
        {!plansOn && keep('Tasks') ? <Row icon="check" tint={noGreen("#14B88D")} title={$t("app.screens.Extras.tasks", "Tasks")} sub={$t("app.screens.Extras.to_dos_shared_lists_reminders", "To-dos, shared lists, reminders")} onPress={() => navigation.navigate('Tasks')} /> : null}
        {!plansOn && keep('Calendar') ? <Row icon="clock" tint={C.violet} title={$t("app.screens.Extras.calendar", "Calendar")} sub={$t("app.screens.Extras.plans_birthdays_countdowns_invites", "Plans, birthdays, countdowns, invites")} onPress={() => navigation.navigate('Calendar')} /> : null}
        {!plansOn && keep('Timers') ? <Row icon="clock" tint={C.pink} title={$t("app.screens.Extras.timers", "Timers")} sub={$t("app.screens.Extras.focus_and_study_sessions_weekly_summary", "Focus and study sessions, weekly summary")} onPress={() => navigation.navigate('Timers')} /> : null}
        {!plansOn && keep('Notes') ? <Row icon="text" tint={C.tangerine} title={$t("app.screens.Extras.notes", "Notes")} sub={$t("app.screens.Extras.quick_notes_saved_links_private_notes", "Quick notes, saved links, private notes")} onPress={() => navigation.navigate('Notes')} /> : null}
        {(feats as any)?.flashcards === true ? <Row icon="book" tint={C.violet} title={$t("app.screens.StudyCards.title", "Study cards")} sub={$t("app.screens.StudyCards.sub", "Only you see them")} onPress={() => navigation.navigate('StudyCards')} /> : null}
        {(feats as any)?.deckShare === true && (feats as any)?.flashcards === true ? <Row icon="book" tint={C.pink} title={$t("app.screens.Extras.shared_cards", "Shared study cards")} sub={$t("app.screens.Extras.shared_cards_sub", "Learn with cards that others made")} onPress={() => navigation.navigate('StudyDecks')} /> : null}
        {(feats as any)?.mathSteps === true ? <Row icon="graph" tint={C.violet} title={$t("app.screens.Extras.maths_steps", "Maths in steps")} sub={$t("app.screens.Extras.maths_steps_sub", "A sum, and why each step is right")} onPress={() => navigation.navigate('MathSteps')} /> : null}
        {(feats as any)?.swaraTutor === true ? <Row icon="mic" tint={C.pink} title={$t("app.screens.Extras.swara_tutor", "Swara tutor")} sub={$t("app.screens.Extras.swara_tutor_sub", "Sing, and see if each note is right")} onPress={() => navigation.navigate('SwaraTutor')} /> : null}
        {(feats as any)?.calmSounds === true ? <Row icon="music" tint={C.violet} title={$t("app.screens.Extras.calm_sounds", "Calm sounds")} sub={$t("app.screens.Extras.calm_sounds_sub", "Rain, sea or tanpura, to read or to sleep")} onPress={() => navigation.navigate('CalmSounds')} /> : null}
        {keep('PrivateChatSettings') ? <Row icon="lock" tint={C.pink} title={$t("app.screens.Extras.private_chats", "Private chats")} sub={$t("app.screens.Extras.pin_for_locked_chats_hide_them_no_previe", "PIN for locked chats, hide them, no previews")} onPress={() => navigation.navigate('PrivateChatSettings')} /> : null}
        {keep('CreatorInsights') ? <Row icon="chart" tint={C.pink} title={$t("app.screens.Extras.creator_insights", "Creator insights")} sub={$t("app.screens.Extras.views_engagement_followers_earnings", "Views, engagement, followers, earnings")} onPress={() => navigation.navigate('CreatorInsights')} /> : null}
        {archOn ? <Row icon="archive" tint={C.tangerine} title={$t("app.screens.VibeArchive.title", "Archive")} sub={$t("app.screens.VibeArchive.sub", "Everything you keep, together")} onPress={() => navigation.navigate('VibeArchive')} /> : null}
        {!archOn && keep('BlinkArchive') ? <Row icon="archive" tint={C.tangerine} title={$t("app.screens.Extras.blink_archive_highlights", "Blinkvault & glints")} sub={$t("app.screens.Extras.expired_blinks_profile_highlights_sticke", "Expired Blinks, profile glints, stickers")} onPress={() => navigation.navigate('BlinkArchive')} /> : null}
        {keep('Copyright') ? <Row icon="flag" tint={C.danger} title={$t("app.screens.Extras.copyright", "Copyright")} sub={$t("app.screens.Extras.file_a_notice_or_answer_one_about_your_p", "File a notice or answer one about your post")} onPress={() => navigation.navigate('Copyright')} /> : null}
      </Card>
      </CollapsibleSection>
      <CollapsibleSection screen="SettingsHub" id="creator-more" index={5} title={$t("app.screens.Extras.creator_more", "Creator & more")}>
      <Card>
        {keep('Boosts') && sectionOn('Boosts', feats) ? <Row icon="bolt" tint={C.violet} title={$t("app.screens.Extras.my_boosts", "My Boosts")} sub={$t("app.screens.Extras.boosted_drops_blinks_paid_vs_organic_rea", "Boosted Drops & Blinks · paid vs organic reach")} onPress={() => navigation.navigate('Boosts')} /> : null}
        {keep('Business') && sectionOn('Business', feats) ? <Row icon="chart" tint={C.violet} title={$t("app.screens.Extras.ads_manager", "Ads Manager")} sub={$t("app.screens.Extras.promote_your_business_on_glow", "Promote your business on Glow")} onPress={() => navigation.navigate('Business')} /> : null}
        <Row icon="star" tint={C.violet} title={$t("app.screens.Extras.my_plan", "My plan")} sub={$t("app.screens.Extras.what_you_have_until_when_change_or_cance", "What you have, until when, change or cancel")} onPress={() => navigation.navigate('Subscription')} />
        <Row icon="user" tint={C.violet} title={$t("app.screens.Extras.my_memberships", "My memberships")} sub={$t("app.screens.Extras.creators_you_joined_until_when_cancel", "Creators you joined, until when, cancel")} onPress={() => navigation.navigate('Memberships')} />
        {keep('AccountMode') ? <Row icon="user" tint={C.violet} title={$t("app.screens.Extras.account_mode", "Account mode")} sub={$t("app.screens.Extras.general_professional_or_organisation", "General, Professional or Organisation")} onPress={() => navigation.navigate('AccountMode')} /> : null}
        {keep('FeedPrefs') ? <Row icon="spark" tint={C.violet} title={$t("app.screens.Extras.stream_preferences", "Stream preferences")} sub={$t("app.screens.Extras.interests_dial_hidden_posts_search_histo", "Interests, dial, hidden posts, search history")} onPress={() => navigation.navigate('FeedPrefs')} /> : null}
        {keep('AdPreferences') ? <Row icon="shop" tint={C.violet} title={$t("app.screens.Extras.ad_preferences", "Ad preferences")} sub={$t("app.screens.Extras.personalised_ads_hide_report", "Personalised ads, hide & report")} onPress={() => navigation.navigate('AdPreferences')} /> : null}
        {(feats as any)?.inviteAttribution === true && keep('InviteLink') ? <Row icon="users" tint={C.violet} title={$t('app.screens.InviteLink.title', 'Invite friends')} sub={$t('app.screens.InviteLink.sub', 'Your own link and code')} onPress={() => navigation.navigate('InviteLink')} /> : null}
        <WhatsNewRow navigation={navigation} /><NewPartsRow navigation={navigation} /><DeletedRow navigation={navigation} /><LinksRow navigation={navigation} />
        {!archOn && keep('PostArchive') ? <Row icon="eye" tint={C.violet} title={$t('app.screens.PostArchive.archived_drops', 'Archived drops')} sub={$t("app.screens.Extras.drops_only_you_can_see", "Drops only you can see")} onPress={() => navigation.navigate('PostArchive')} /> : null}
        {keep('PrivacyCheckup') ? <Row icon="shield" tint={C.violet} title={$t("app.screens.Extras.privacy_safety_checkup", "Privacy & safety checkup")} sub={$t("app.screens.Extras.quick_checks_for_glow_and_hush_one_tap_t", "Quick checks for Glow and Hush, one tap to fix")} onPress={() => navigation.navigate('PrivacyCheckup')} /> : null}
        {keep('Recall') ? <Row icon="clock" tint={C.violet} title={$t("app.screens.Extras.recall", "Recall")} sub={$t("app.screens.Extras.drops_you_viewed_recently", "Drops you viewed recently")} onPress={() => navigation.navigate(...recallDoor(feats))} /> : null}
        <AssessmentsRow on={feats.assessments === true} navigation={navigation} />
        {keep('CollabRequests') ? <Row icon="users" tint={C.violet} title={$t("app.screens.Extras.collab_requests", "Collab requests")} sub={$t("app.screens.Extras.drops_you_were_tagged_on_as_a_collaborat", "Drops you were tagged on as a collaborator")} onPress={() => navigation.navigate('CollabRequests')} /> : null}
        {keep('HushAbout') ? <Row icon="loops" tint={C.violet} title={$t("app.screens.Extras.about_vibeloop", "About LoopVib")} sub={$t("app.screens.Extras.version_who_makes_it", "Version, who makes it")} onPress={() => navigation.navigate('HushAbout', { module: 'glow' })} /> : null}
      </Card>
      </CollapsibleSection>
      <MadeBy style={{ marginTop: 8 }} />
      <SponsoredCard place="settings" />
      <SignOutButton navigation={navigation} />
    </Screen>
  );
}
/** Owner 25 Dec: the plans were four taps away. One row at the top of Settings, only while plans are on sale here. */
function PlanRow({ navigation }: any) {
  const shown = usePayShown('subscription'), on = useConfig(s => s.cfg.features.money === true && s.cfg.features.subscriptions === true);
  if (!shown || !on) return null;
  return <Card style={{ marginBottom: S.lg }}><Row icon="star" title={$t('app.screens.Extras.plans', 'Plans')} sub={$t('app.screens.Extras.plans_sub', 'See every plan, what it opens and its price')} onPress={() => navigation.navigate('BackstagePass')} />
    <Row icon="cash" title={$t('app.screens.Money2.my_payments', 'My payments')} sub={$t('app.screens.Extras.payments_sub', 'Finish a payment, see receipts')} onPress={() => navigation.navigate('Payments')} /></Card>;
}
function SyncCard({ navigation }: any) {
  const ss = useSession(); const on = ss.mode === 'online';
  return (
    <Card style={{ marginBottom: S.lg, borderColor: on ? C.mint : C.tangerine }}>
      <Row icon={on ? 'globe' : 'eye'} tint={on ? noGreen('#0D795C') : C.tangerine} title={on ? signedInLabel(ss.accounts.find(a => a.id === ss.activeId)?.handle, ss.email) : 'Signed out'} sub={on ? `${__DEV__ ? ss.apiUrl + ' · ' : ''}${ss.lastSync ? 'synced ' + dateTime(new Date(ss.lastSync), { hour: 'numeric', minute: '2-digit', second: '2-digit' }) : 'not synced'}${ss.error ? ' · ' + ss.error : ''}` : 'Sign in to see your account.'} />
      <View style={{ flexDirection: 'row', gap: 8 }}>
        {on ? <Btn small kind="ghost" icon="undo" title={$t("app.screens.Extras.sync_now", "Sync now")} onPress={() => refresh()} style={{ flex: 1 }} /> : null}
        {on ? null : <Btn small kind="prism" title={$t("app.screens.Extras.sign_in", "Sign in")} onPress={() => navigation.reset({ index: 0, routes: [{ name: 'SignIn' }] })} style={{ flex: 1 }} />}
      </View>
    </Card>
  );
}
/** Last on the page, so nobody hits it on the way to a setting. */
function SignOutButton({ navigation }: any) {
  const on = useSession(x => x.mode === 'online'); if (!on) return null;
  return <Btn kind="danger" title={$t("app.screens.Extras.sign_out", "Sign out")} style={{ marginTop: S.lg }} onPress={async () => { if (!(await maySignOut())) return; await signOut(); if (useSession.getState().activeId) return navigation.reset({ index: 0, routes: [{ name: 'Main' }] }); navigation.reset({ index: 0, routes: [{ name: 'SignIn' }] }); }} />;
}
export const SETTINGS_SECTIONS = SET_SECTIONS.map(s => s.key);

const s = liveSheet(() => StyleSheet.create({
  packHero: { borderRadius: 26, padding: vsp(16), marginBottom: 14 },
  search: { flexDirection: 'row', alignItems: 'center', gap: 10, height: 50, borderRadius: 18, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, paddingHorizontal: vsp(16), marginBottom: 12 },
  // The motion wrapper is the grid cell (it takes the column's width); the tile fills it. With the size on the tile alone the
  // wrapper shrank to nothing and every VibeMoji drew as a dot.
  cellWrap: { flex: 1, maxWidth: '20%' },
  cell: { width: '100%', aspectRatio: 1, borderRadius: 18, backgroundColor: C.surface, borderWidth: 1.5, borderColor: C.line, alignItems: 'center', justifyContent: 'center' },
  sheet: { position: 'absolute', left: 12, right: 12, bottom: 24, backgroundColor: C.surface, borderRadius: 28, padding: vsp(18), borderWidth: 1, borderColor: C.line, shadowColor: '#000', shadowOpacity: 0.15, shadowRadius: 20 },
  secIcon: { width: 44, height: 44, borderRadius: 15, alignItems: 'center', justifyContent: 'center' },
  feat: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: vsp(10), borderTopWidth: 1, borderTopColor: C.line, marginTop: 6 },
  fIcon: { width: 36, height: 36, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
  trustHero: { flexDirection: 'row', alignItems: 'center', gap: 14, borderRadius: 26, padding: vsp(18) },
  learnHero: { borderRadius: 26, padding: vsp(20), marginBottom: S.lg },
}));

/** Days in a row, ending today or yesterday (India time on the phone), with at least one Drop. */
export function postingStreak(ats: number[]): number {
  const day = (t: number) => { const d = new Date(t); return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`; };
  const have = new Set(ats.map(day)); let n = 0; let t = Date.now();
  if (!have.has(day(t))) t -= 86400000;
  while (have.has(day(t))) { n++; t -= 86400000; }
  return n;
}

/** Redesign 19 Dec (page D-settings): you at the top of Settings, your photo, name and @ID; tap to edit your profile. */
function HubMe() {
  const nav = useNavigation<any>(); const u = useStore(x => x.user) as any;
  if (!u?.name) return null;
  return <Pressable onPress={() => nav.navigate('EditProfile')} accessibilityRole="button" accessibilityLabel={`${u.name}, edit profile`} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, paddingHorizontal: vsp(20), paddingTop: vsp(12) }}>
    <Avatar name={u.name} uri={u.avatar ?? null} size={48} /><View style={{ flex: 1 }}><Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={{ color: '#fff', fontWeight: '800', fontSize: vfs(17) }}>{u.name}</Text>{u.handle ? <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={{ color: '#fff', opacity: 0.85, fontSize: vfs(12) }}>{u.handle}</Text> : null}</View></Pressable>;
}
