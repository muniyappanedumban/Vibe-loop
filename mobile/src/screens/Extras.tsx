import { useConfig } from '../lib/config';
import { openLink } from '../lib/guard';
import { switchModule } from '../components/ModuleSwitch';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { MadeBy } from '../components/MadeBy';
import { SettingsFinder } from './SettingsFinder';
import { useAppLock } from '../lib/appLock';
import { View, Text, Pressable, StyleSheet, FlatList, ScrollView, TextInput, Platform } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Rect, Path, Circle } from 'react-native-svg';
import { C, PRISM, R, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Tag, DemoTag, Section, Row, Toggle, NotReady, useToast, Field, Bar, Segmented } from '../components/UI';
import { QuickTapEditor } from '../components/QuickTaps';
import { a11yPrefs, setA11y, appearanceMode, setAppearance, AppearanceMode, appearanceModes, previewPalette, keyboardChoice, setKeyboardLook, amoledOn, setAmoled, resetAppearance } from '../theme/appearance';
import { HomeWallpaperPicker } from '../chat/Wallpaper';
import { ThemeStudio } from './ThemeStudio';
import { useVibeLite } from '../lib/vibeLite';
import { Icon } from '../components/Icon';
import { VibeMoji } from '../components/VibeMoji';
import { VIBEMOJI, VIBEMOJI_CATEGORIES, REACTIONS } from '../lib/vibemoji';
import { useSocial, creator, CREATORS, compact } from '../store/useSocial';
import { useStore } from '../store/useStore';
import { useSession, online } from '../lib/api';
import { readPrivate, savePrivate } from '../lib/privateAccount';
import { privateDeps } from '../lib/privateDeps';
import { signOut, refresh } from '../lib/sync';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

export function Emoji({ route }: any) {
  const ins = useSafeAreaInsets();
  const st = useSocial(); const [cat, setCat] = useState('All'); const [q, setQ] = useState(route?.params?.q ?? ''); const [sel, setSel] = useState<number | null>(null);
  const list = useMemo(() => VIBEMOJI.filter(m => (cat === 'All' || m.category === cat || (cat === 'My Pack' && st.reactionPack.includes(m.id))) && m.name.toLowerCase().includes(q.toLowerCase())), [cat, q, st.reactionPack]);
  const m = sel ? VIBEMOJI[sel - 1] : null;
  return (
    <View style={{ flex: 1, backgroundColor: C.bg }}>
      <FlatList data={list} numColumns={5} keyExtractor={x => String(x.id)} initialNumToRender={60} columnWrapperStyle={{ gap: 8, paddingHorizontal: 20 }} contentContainerStyle={{ gap: 8, paddingBottom: 160 }}
        ListHeaderComponent={<View style={{ paddingHorizontal: 20, paddingTop: ins.top + 8 }}>
          <Header title="VibeMoji" sub={`1000 original emoji · ${list.length} shown`} />
          <LinearGradient colors={['#1B2F86', '#0E1838']} style={s.packHero}>
            <Text style={{ color: '#fff', fontWeight: '700', fontSize: 16 }}>Reaction set</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', rowGap: 10, marginTop: 12 }}>{REACTIONS.map(r => <View key={r.key} style={{ alignItems: 'center', width: '33.33%' }}><VibeMoji id={r.id} size={40} /><Text style={{ color: 'rgba(255,255,255,0.75)', fontSize: 9, fontWeight: '700', textAlign: 'center', marginTop: 4 }}>{r.label}</Text></View>)}</View>
          </LinearGradient>
          <View style={s.search}><Icon name="search" size={18} color={C.inkSoft} /><TextInput value={q} onChangeText={setQ} placeholder="Search 1000 VibeMoji" placeholderTextColor="#A6A2BC" style={{ flex: 1, fontWeight: '600', fontSize: 15, color: C.ink }} /></View>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8, paddingBottom: 14 }}>{['All', 'My Pack', ...VIBEMOJI_CATEGORIES].map(c => <Chip key={c} label={c} active={cat === c} onPress={() => setCat(c)} />)}</ScrollView>
        </View>}
        renderItem={({ item }) => (
          <Pressable accessibilityRole="button" onPress={() => setSel(item.id)} style={[s.cell, st.reactionPack.includes(item.id) && { borderColor: C.violet }]} accessibilityLabel={item.name}>
            <VibeMoji id={item.id} size={46} />
          </Pressable>)} />
      {m ? (
        <View style={s.sheet}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 14 }}>
            <VibeMoji id={m.id} size={84} />
            <View style={{ flex: 1 }}><Text style={T.h2}>{m.name}</Text><Text style={T.small}>#{m.id} · {m.category}</Text></View>
            <Pressable accessibilityRole="button" onPress={() => setSel(null)} accessibilityLabel="Close"><Icon name="close" /></Pressable>
          </View>
          <Btn style={{ marginTop: 14 }} icon={st.reactionPack.includes(m.id) ? 'check' : 'plus'} kind={st.reactionPack.includes(m.id) ? 'ink' : 'prism'} title={st.reactionPack.includes(m.id) ? 'In your Reaction Pack' : 'Add to Reaction Pack'} onPress={() => st.togglePack(m.id)} />
          <Btn style={{ marginTop: 8 }} kind="ghost" icon="smile" title="Set as Profile Mood" onPress={() => { st.setMood(m.id); setSel(null); }} />
        </View>) : null}
    </View>
  );
}

export function Growth() {
  const st = useSocial(); const mine = st.posts.filter(p => p.mine); const all = st.posts;
  const sum = (ps: typeof all, f: (p: any) => number) => ps.reduce((a, p) => a + f(p), 0);
  const base = mine.length ? mine : all;
  const hearts = sum(base, p => Object.values(p.reactions as Record<string, number>).reduce((a, b) => a + b, 0)); const views = sum(base, p => p.views); const shares = sum(base, p => p.shares);
  const hours = [2, 3, 1, 1, 2, 4, 7, 9, 8, 6, 5, 6, 7, 6, 5, 6, 8, 10, 12, 14, 13, 10, 7, 4];
  const top = [...base].sort((a, b) => b.shares - a.shares).slice(0, 3);
  return (
    <Screen>
      <Header title="Pulse Board" sub={mine.length ? 'Your posts' : 'Sample posts — you haven’t posted yet'} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>
        {[['eye', 'Views', compact(views)], ['heart', 'Reactions', compact(hearts)], ['send', 'Shares', compact(shares)], ['users', 'Circle', String(st.following.length)]].map(([i, l, v]) => (
          <Card key={l} style={{ width: '48%' }}><Icon name={i as any} color={C.violet} /><Text style={[T.h1, { marginTop: 8 }]}>{v}</Text><Text style={T.small}>{l}</Text><Text style={[T.small, { fontSize: 10, marginTop: 4 }]}>Confidence: {base.length < 5 ? 'low' : 'medium'} · updated now</Text></Card>))}
      </View>
      <Section title="Active hours">
        <Card><Svg width="100%" height={110} viewBox="0 0 288 110">{hours.map((h, i) => <Rect key={i} x={i * 12 + 1} y={100 - h * 6.5} width={9} height={h * 6.5} rx={4} fill={h > 11 ? C.pink : C.violet} opacity={h > 11 ? 1 : 0.55} />)}</Svg>
          <Text style={T.small}>Your audience peaks around 7–9 pm (sample distribution).</Text></Card>
      </Section>
      <Section title="Engagement rate">
        <Card><Text style={T.h1}>{views ? ((hearts + shares) / views * 100).toFixed(1) : '—'}%</Text><Bar pct={views ? (hearts + shares) / views * 100 * 4 : 0} /><Text style={[T.small, { marginTop: 6 }]}>(reactions + shares) ÷ views — real counts only, no estimated reach</Text></Card>
      </Section>
      <Section title="Top drops">{top.map((p, i) => <Row key={p.id} icon="trophy" tint={C.tangerine} title={`${i + 1}. ${p.text}`} sub={`${p.shares} shares · ${compact(p.views)} views`} />)}</Section>
      <NotReady feature="Audience map" why="Aggregated geography needs server analytics." />
    </Screen>
  );
}

export function Trust() {
  const st = useSocial(); const p = st.privacy; const [w, setW] = useState(''); const { toast, show } = useToast();
  const live = online(); const account = useSession(x => x.activeId); const [priv, setPrivState] = useState<boolean | null | undefined>(); const asked = useRef(0);
  const load = () => { const n = ++asked.current; if (online()) readPrivate(privateDeps).then(v => { if (n === asked.current) setPrivState(v); }); };
  useEffect(() => { setPrivState(undefined); load(); }, [account, live]);
  const setPriv = (v: boolean) => {
    if (!online()) return st.setPrivacy('privateAccount', v);
    const n = ++asked.current; savePrivate(privateDeps, v).then(r => { if (n === asked.current && r !== null) setPrivState(r); }).catch(e => show(e.message));
  };
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title="Privacy & Safety" sub="Privacy Lock · Block Shield · Comment Guard" />
        <LinearGradient colors={['#1B2F86', '#0E1838']} style={s.trustHero}><Icon name="shield" color={C.lime} size={30} /><View style={{ flex: 1 }}><Text style={{ color: '#fff', fontWeight: '700', fontSize: 18 }}>You're in control</Text><Text style={{ color: 'rgba(255,255,255,0.7)', fontWeight: '600' }}>{st.blocked.length} blocked · {st.restricted.length} restricted · {st.reports.length} reports</Text></View></LinearGradient>
        <Card style={{ marginTop: S.lg }}>
          <Row icon="lock" title="Private account" sub={live && priv === undefined ? 'Loading' : live && priv === null ? 'Not loaded. Tap here to try again.' : 'Only approved followers see your posts'} onPress={priv === null && live ? load : undefined}
            right={live && typeof priv !== 'boolean' ? undefined : <Toggle value={live ? !!priv : p.privateAccount} onChange={setPriv} label="Private account" />} />
          <Row icon="heart" title="Hide reaction counts" sub="On your own posts, on your own screen only. Others still see them." right={<Toggle value={p.hideLikes} onChange={v => st.setPrivacy('hideLikes', v)} label="Hide reaction counts on your own screen" />} />
        </Card>
        <Section title="Comment Guard">
          <Card>
            <Row icon="shield" title="Filter comments" sub="Comments with these words are hidden" right={<Toggle value={p.commentGuard} onChange={v => st.setPrivacy('commentGuard', v)} label="Comment guard" />} />
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>{p.guardWords.map(x => <Chip key={x} label={x} icon="close" onPress={() => st.setPrivacy('guardWords', p.guardWords.filter(y => y !== x))} />)}</View>
            <View style={{ flexDirection: 'row', gap: 8 }}><View style={{ flex: 1 }}><Field placeholder="Add a word" value={w} onChangeText={setW} /></View><Btn small kind="ink" title="Add" style={{ marginTop: 6 }} onPress={() => { if (w.trim()) { st.setPrivacy('guardWords', [...p.guardWords, w.trim()]); setW(''); } }} /></View>
          </Card>
        </Section>
        <Section title="Accounts">
          {st.creators.slice(0, 4).map(c => (
            <Card key={c.id} style={{ marginBottom: 8, padding: 10 }}>
              <Row title={c.name} sub={c.handle} right={<View style={{ flexDirection: 'row', gap: 6 }}>
                <Chip label={st.restricted.includes(c.id) ? 'Restricted' : 'Restrict'} active={st.restricted.includes(c.id)} onPress={() => st.restrict(c.id)} />
                <Chip label={st.blocked.includes(c.id) ? 'Blocked' : 'Block'} active={st.blocked.includes(c.id)} onPress={() => st.block(c.id)} />
              </View>} />
            </Card>))}
        </Section>
        <Section title="Report Hub">
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{['Spam', 'Harassment', 'Impersonation', 'Misinformation', 'Copyright'].map(r => <Chip key={r} label={r} icon="flag" onPress={() => { st.report('general', r); show(`Report filed: ${r} — sent to moderation`); }} />)}</View>
          {st.reports.slice(0, 4).map(r => <Row key={r.id} icon="flag" tint={C.danger} title={r.reason} sub={`Target: ${r.target} · in review`} />)}
        </Section>
      </Screen>
      {toast}
    </View>
  );
}

const SET_SECTIONS = [
  { key: 'account', t: 'Account & security', d: 'Profile, two-factor, biometrics, sessions', icon: 'lock' },
  { key: 'privacy', t: 'Privacy & data', d: 'Who can join, visibility, export, deletion', icon: 'eye' },
  { key: 'notifications', t: 'Notifications', d: 'Push categories, quiet hours', icon: 'bell' },
  { key: 'creation', t: 'Creation & costs', d: 'AI caps, render quality, language', icon: 'wand' },
  { key: 'monetisation', t: 'Monetisation', d: 'Payout minimum, currency', icon: 'wallet' },
  { key: 'audit', t: 'Audit trail', d: 'Everything you did on this device', icon: 'shield' },
];
function LiteCard() {  // EM-14-016 / EM-18-013/016
  const l = useVibeLite(); const { toast, show } = useToast();
  return (
    <Card style={{ marginBottom: 12 }}>
      {toast}
      <Row icon="bolt" title="Vibe Lite (data saver)" sub="Smaller uploads (720p), no auto-download of chat media on mobile data, videos don't autoplay. Off puts your settings back." right={<Toggle value={l.on} onChange={v => { if (!l.busy) l.set(v).then(e => show(e ?? (v ? 'Vibe Lite on' : 'Vibe Lite off — settings restored'), e ? 'err' : 'ok')); }} label="Vibe Lite" />} />
    </Card>
  );
}
function AppLockCard() {  // curated #014
  const l = useAppLock(); const { toast, show } = useToast();
  const set = (c: { on?: boolean; afterSec?: number }) => l.set(c).then(e => show(e ?? (c.on === undefined ? 'Saved' : c.on ? 'App lock on' : 'App lock off'), e ? 'err' : 'ok'));
  return (
    <Card style={{ marginBottom: 12 }}>
      {toast}
      <Row icon="lock" title="App lock" sub="Ask for your fingerprint, face or phone passcode to open VibeLoop" right={<Toggle value={l.on} onChange={v => set({ on: v })} label="App lock" />} />
      {l.on ? <Segmented options={[{ key: '0', label: 'Immediately' }, { key: '60', label: '1 min' }, { key: '300', label: '5 min' }, { key: '1800', label: '30 min' }]} value={String(l.afterSec)} onChange={(v: string) => set({ afterSec: Number(v) })} /> : null}
    </Card>
  );
}
const LOOKS = [
  { key: 'light', label: 'Both light', v: { social: 'light', chat: 'light' } },
  { key: 'dark', label: 'Both dark', v: { social: 'dark', chat: 'dark' } },
  { key: 'mix', label: 'Glow light · Hush dark', v: { social: 'light', chat: 'dark' } },
  { key: 'system', label: 'Follow phone', v: { social: 'system', chat: 'system' } },
] as const;
function AppearanceCard() {
  const a = useConfig(s => s.cfg.appearance);
  const [m, setM] = useState(appearanceModes());
  const [kb, setKb] = useState(keyboardChoice());
  const allowed = (mod: 'social' | 'chat') => a?.modes?.[mod] ?? ['light', 'dark', 'system', 'schedule'];
  const [amo, setAmo] = useState(amoledOn());
  const [draft, setDraft] = useState<any>(null);   // previewed, not yet applied (applying restarts the app)
  const fits = (v: { social: string; chat: string }) => allowed('social').includes(v.social as any) && allowed('chat').includes(v.chat as any) && (a?.split !== false || v.social === v.chat);
  const looks = LOOKS.filter(l => fits(l.v));
  const cur = LOOKS.find(l => l.v.social === (draft ?? m).social && l.v.chat === (draft ?? m).chat)?.key ?? 'custom';
  const pick = (v: any) => setDraft({ ...m, ...(draft ?? {}), ...v });
  const shown = draft ?? m;
  const LBL: Record<string, string> = { light: 'Light', dark: 'Dark', system: 'System', schedule: `Night ${a?.schedule?.from ?? '19:00'}–${a?.schedule?.to ?? '07:00'}` };
  const one = (mod: 'social' | 'chat') => <Segmented options={allowed(mod).map(k => ({ key: k, label: LBL[k] ?? k }))} value={shown[mod]} onChange={(v: string) => pick({ [mod]: v })} />;
  return (
    <Card style={{ marginBottom: 12 }}>
      <Text style={T.h3}>Appearance</Text>
      <Text style={[T.small, { marginTop: 2, marginBottom: 10 }]}>Glow and Hush can each be light, dark or follow your phone. The app restarts once to apply it.</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {looks.map(l => <Chip key={l.key} label={l.label} active={cur === l.key} onPress={() => pick(l.v)} />)}
      </View>
      {a?.split !== false ? <>
        <Text style={[T.small, { marginTop: 12, marginBottom: 6 }]}>Glow</Text>{one('social')}
        <Text style={[T.small, { marginTop: 10, marginBottom: 6 }]}>Hush</Text>{one('chat')}
      </> : null}
      {draft ? <View style={{ marginTop: 12 }}>
        <Text style={[T.small, { marginBottom: 6 }]}>Preview</Text>
        <View style={{ flexDirection: 'row', gap: 10 }}>
          {(['social', 'chat'] as const).map(mod => { const p = previewPalette(mod, draft[mod]); return (
            <View key={mod} style={{ flex: 1, borderRadius: 14, padding: 10, backgroundColor: p.bg, borderWidth: 1, borderColor: C.line }} accessibilityLabel={`${mod === 'social' ? 'Glow' : 'Hush'} preview`}>
              <Text style={{ color: p.ink, fontWeight: '700' }}>{mod === 'social' ? 'Glow' : 'Hush'}</Text>
              <View style={{ backgroundColor: p.surface, borderRadius: 10, padding: 8, marginTop: 6 }}><Text style={{ color: p.ink, fontSize: 12 }}>Hello there 👋</Text></View>
              <View style={{ backgroundColor: p.primary, borderRadius: 999, paddingVertical: 6, marginTop: 6, alignItems: 'center' }}><Text style={{ color: '#FFFFFF', fontSize: 12, fontWeight: '700' }}>Button</Text></View>
            </View>); })}
        </View>
        <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}>
          <Btn small title="Apply (restarts once)" onPress={() => { setM(draft); setAppearance(draft); }} />
          <Btn small kind="ghost" title="Cancel" onPress={() => setDraft(null)} />
        </View>
      </View> : null}
      {a?.amoled?.enabled !== false ? <Row icon="eye" title="Pure black (AMOLED)" sub="Darker dark mode — saves battery on OLED screens" right={<Toggle value={amo} label="Pure black" onChange={(v: boolean) => { setAmo(v); setAmoled(v); }} />} /> : null}
      {a?.keyboard?.enabled !== false && Platform.OS === 'ios' ? <>
        <Text style={[T.small, { marginTop: 12, marginBottom: 6 }]}>Keyboard</Text>
        <Segmented options={[{ key: 'auto', label: 'Match app' }, { key: 'light', label: 'Light' }, { key: 'dark', label: 'Dark' }]} value={kb} onChange={(v: string) => { setKb(v as any); setKeyboardLook(v as any); }} />
      </> : null}
      <Text style={[T.small, { marginTop: 12 }]}>Glow home background</Text>
      <HomeWallpaperPicker />
      <ThemeStudio />
      <Btn small kind="ghost" title="Reset looks to default" style={{ marginTop: 12 }} onPress={() => resetAppearance()} />
    </Card>
  );
}
/** EM-18-022 / 024: bigger text and high contrast (applied at start-up like Dark; the app restarts once). */
function AccessibilityCard() {
  const [a, setA] = useState(a11yPrefs());
  const save = (n: typeof a) => { setA(n); setA11y(n); };
  return (
    <Card style={{ marginBottom: 12 }}>
      <Text style={T.h3}>Text and contrast</Text>
      <Text style={[T.small, { marginTop: 2, marginBottom: 10 }]}>Your phone's text size still applies; this adds a step on top. The app restarts once to apply it.</Text>
      <Segmented options={[{ key: 's', label: 'Small' }, { key: 'm', label: 'Default' }, { key: 'l', label: 'Large' }, { key: 'xl', label: 'Largest' }]} value={a.text}
        onChange={(v: string) => save({ ...a, text: v as any })} />
      <View style={{ marginTop: 10 }}><Toggle label="High contrast — darker text and clearer borders" value={a.contrast} onChange={v => save({ ...a, contrast: v })} /></View>
    </Card>
  );
}
export function SettingsHub({ navigation }: any) {
  const menuCfg = useConfig(c => (c.cfg as any).menus?.settings) as any[] | undefined; const strings = useConfig(c => (c.cfg as any).languages?.strings) as Record<string, string> | undefined;
  const cfgRoutes = new Set((menuCfg ?? []).filter((x: any) => x.route).map((x: any) => x.route)); const keep = (r: string) => !menuCfg?.length || !cfgRoutes.has(r);
  return (
    <Screen>
      <SyncCard navigation={navigation} />
      <Header title="Control Room" sub="Everything, in one place" />
      <SettingsFinder navigation={navigation} />
      <AppLockCard />
      <LiteCard />
      <QuickTapEditor />
      <AppearanceCard />
      <AccessibilityCard />
      <Card>{SET_SECTIONS.map(x => <Row key={x.key} icon={x.icon as any} title={x.t} sub={x.d} onPress={() => navigation.navigate('Settings', { section: x.key })} />)}</Card>
      {menuCfg?.length ? <Card style={{ marginTop: 12 }}>
        {/* EM-05 #354: the admin's settings menu; rows the admin hasn't listed (e.g. newer screens) still show below */}
        {menuCfg.filter((it: any) => it.enabled !== false).sort((a: any, b: any) => (a.order ?? 0) - (b.order ?? 0)).map((it: any) =>
          <Row key={it.key} icon={(it.icon as any) || 'spark'} tint={C.violet} title={strings?.[`menu.settings.${it.key}`] ?? it.label}
            onPress={() => it.action === 'openHush' ? switchModule(navigation, 'chat') : it.url ? openLink(it.url) : it.route && navigation.navigate(it.route)} />)}
      </Card> : null}
      <Card style={{ marginTop: 12 }}>
        {keep('ContentHub') ? <Row icon="bulb" tint={C.violet} title="Help & Support" sub="Help Hub, House Rules, Privacy Promise, SOS Lane, Hit Us Up" onPress={() => navigation.navigate('ContentHub')} /> : null}
        {keep('SpeakUp') ? <Row icon="flag" tint={C.danger} title="Speak Up" sub="Report harassment, violations, scams" onPress={() => navigation.navigate('SpeakUp')} /> : null}
        {keep('VibeSafe') ? <Row icon="shield" tint={C.danger} title="Vibe Safe" sub="Scam warning signs, reporting, cyber-crime help (1930)" onPress={() => navigation.navigate('VibeSafe')} /> : null}
        {keep('GlowExtras') ? <Row icon="spark" tint={C.violet} title="Glow Extras" sub="Daily Spark, Time Capsules, Kudos" onPress={() => navigation.navigate('GlowExtras')} /> : null}
        {keep('Outbox') ? <Row icon="send" tint={C.violet} title="Outbox" sub="Offline posts, messages & uploads" onPress={() => navigation.navigate('Outbox')} /> : null}
        {keep('Accounts') ? <Row icon="users" tint="#14B88D" title="Five Faces" sub="Switch between up to 5 @IDs" onPress={() => navigation.navigate('Accounts')} /> : null}
        {keep('LanguageRegion') ? <Row icon="globe" tint={C.violet} title="Region & Lingo" sub="App language, country, zone & tier" onPress={() => navigation.navigate('LanguageRegion')} /> : null}
        {keep('Trust') ? <Row icon="shield" tint={C.pink} title="Privacy & Safety" sub="Private account, block, restrict, Comment Guard, reports" onPress={() => navigation.navigate('Trust')} /> : null}
        {keep('Emoji') ? <Row icon="smile" tint={C.tangerine} title="VibeMoji & Reaction Pack" sub="1000 original emoji" onPress={() => navigation.navigate('Emoji')} /> : null}
      </Card>
      <Card style={{ marginTop: 12 }}>
        <Row icon="lock" tint={C.violet} title="What uses your data" sub="Optional features and whether their data stays on this phone" onPress={() => navigation.navigate('DataUse')} />
        {keep('PrivacyDashboard') ? <Row icon="eye" tint={C.violet} title="Privacy dashboard" sub="What we hold about you, devices, who saw your Blinks" onPress={() => navigation.navigate('PrivacyDashboard')} /> : null}
        {keep('Wellbeing') ? <Row icon="clock" tint="#14B88D" title="Wellbeing" sub="Daily limit, break reminders, bedtime, quiet mode" onPress={() => navigation.navigate('Wellbeing')} /> : null}
        {keep('FocusModes') ? <Row icon="bell" tint={C.violet} title="Focus modes" sub="Work, study, sleep — hold back notifications" onPress={() => navigation.navigate('FocusModes')} /> : null}
        {keep('Tasks') ? <Row icon="check" tint="#14B88D" title="Tasks" sub="To-dos, shared lists, reminders" onPress={() => navigation.navigate('Tasks')} /> : null}
        {keep('Calendar') ? <Row icon="clock" tint={C.violet} title="Calendar" sub="Plans, birthdays, countdowns, invites" onPress={() => navigation.navigate('Calendar')} /> : null}
        {keep('Timers') ? <Row icon="clock" tint={C.pink} title="Timers" sub="Focus and study sessions, weekly summary" onPress={() => navigation.navigate('Timers')} /> : null}
        {keep('Notes') ? <Row icon="text" tint={C.tangerine} title="Notes" sub="Quick notes, saved links, private notes" onPress={() => navigation.navigate('Notes')} /> : null}
        {keep('PrivateChatSettings') ? <Row icon="lock" tint={C.pink} title="Private chats" sub="PIN for locked chats, hide them, no previews" onPress={() => navigation.navigate('PrivateChatSettings')} /> : null}
        {keep('CreatorInsights') ? <Row icon="chart" tint={C.pink} title="Creator insights" sub="Views, engagement, followers, earnings" onPress={() => navigation.navigate('CreatorInsights')} /> : null}
        {keep('BlinkArchive') ? <Row icon="archive" tint={C.tangerine} title="Blink archive & highlights" sub="Expired Blinks, profile highlights, stickers" onPress={() => navigation.navigate('BlinkArchive')} /> : null}
        {keep('Copyright') ? <Row icon="flag" tint={C.danger} title="Copyright" sub="File a notice or answer one about your post" onPress={() => navigation.navigate('Copyright')} /> : null}
      </Card>
      <Card style={{ marginTop: 12 }}>
        {keep('Boosts') ? <Row icon="bolt" tint={C.violet} title="My Boosts" sub="Boosted Drops & Blinks · paid vs organic reach" onPress={() => navigation.navigate('Boosts')} /> : null}
        {keep('Business') ? <Row icon="chart" tint={C.violet} title="Ads Manager" sub="Promote your business on Glow" onPress={() => navigation.navigate('Business')} /> : null}
        {keep('AccountMode') ? <Row icon="user" tint={C.violet} title="Account mode" sub="General, Professional or Organisation" onPress={() => navigation.navigate('AccountMode')} /> : null}
        {keep('FeedPrefs') ? <Row icon="spark" tint={C.violet} title="Stream preferences" sub="Interests, dial, hidden posts, search history" onPress={() => navigation.navigate('FeedPrefs')} /> : null}
        {keep('AdPreferences') ? <Row icon="shop" tint={C.violet} title="Ad preferences" sub="Personalised ads, hide & report" onPress={() => navigation.navigate('AdPreferences')} /> : null}
        {keep('PostArchive') ? <Row icon="eye" tint={C.violet} title="Archive" sub="Drops only you can see" onPress={() => navigation.navigate('PostArchive')} /> : null}
        {keep('PrivacyCheckup') ? <Row icon="shield" tint={C.violet} title="Privacy & safety checkup" sub="Quick checks for Glow and Hush, one tap to fix" onPress={() => navigation.navigate('PrivacyCheckup')} /> : null}
        {keep('Recall') ? <Row icon="clock" tint={C.violet} title="Recall" sub="Drops you viewed recently" onPress={() => navigation.navigate('Recall')} /> : null}
        {keep('CollabRequests') ? <Row icon="users" tint={C.violet} title="Collab requests" sub="Drops you were tagged on as a collaborator" onPress={() => navigation.navigate('CollabRequests')} /> : null}
        {keep('HushAbout') ? <Row icon="loops" tint={C.violet} title="About VibeLoop" sub="Version, who makes it" onPress={() => navigation.navigate('HushAbout', { module: 'glow' })} /> : null}
      </Card>
      <MadeBy style={{ marginTop: 8 }} />
    </Screen>
  );
}
function SyncCard({ navigation }: any) {
  const ss = useSession(); const on = ss.mode === 'online';
  return (
    <Card style={{ marginBottom: S.lg, borderColor: on ? C.mint : C.tangerine }}>
      <Row icon={on ? 'globe' : 'eye'} tint={on ? '#0D795C' : C.tangerine} title={on ? `Signed in · ${ss.email}` : 'Offline demo mode'} sub={on ? `${ss.apiUrl} · ${ss.lastSync ? 'synced ' + new Date(ss.lastSync).toLocaleTimeString('en-IN') : 'not synced'}${ss.error ? ' · ' + ss.error : ''}` : 'Data stays on this device. Sign in to sync with the server.'} />
      <View style={{ flexDirection: 'row', gap: 8 }}>
        {on ? <Btn small kind="ghost" icon="undo" title="Sync now" onPress={() => refresh()} style={{ flex: 1 }} /> : null}
        <Btn small kind={on ? 'danger' : 'prism'} title={on ? 'Sign out' : 'Sign in'} onPress={async () => { if (on) await signOut(); navigation.reset({ index: 0, routes: [{ name: 'SignIn' }] }); }} style={{ flex: 1 }} />
      </View>
    </Card>
  );
}
export const SETTINGS_SECTIONS = SET_SECTIONS.map(s => s.key);

const s = StyleSheet.create({
  packHero: { borderRadius: 26, padding: 16, marginBottom: 14 },
  search: { flexDirection: 'row', alignItems: 'center', gap: 10, height: 50, borderRadius: 18, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, paddingHorizontal: 16, marginBottom: 12 },
  cell: { flex: 1, aspectRatio: 1, borderRadius: 18, backgroundColor: C.surface, borderWidth: 1.5, borderColor: C.line, alignItems: 'center', justifyContent: 'center', maxWidth: '20%' },
  sheet: { position: 'absolute', left: 12, right: 12, bottom: 24, backgroundColor: C.surface, borderRadius: 28, padding: 18, borderWidth: 1, borderColor: C.line, shadowColor: '#000', shadowOpacity: 0.15, shadowRadius: 20 },
  secIcon: { width: 44, height: 44, borderRadius: 15, alignItems: 'center', justifyContent: 'center' },
  feat: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 10, borderTopWidth: 1, borderTopColor: C.line, marginTop: 6 },
  fIcon: { width: 36, height: 36, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
  trustHero: { flexDirection: 'row', alignItems: 'center', gap: 14, borderRadius: 26, padding: 18 },
  learnHero: { borderRadius: 26, padding: 20, marginBottom: S.lg },
});
