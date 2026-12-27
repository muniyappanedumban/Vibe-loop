import { rowAt } from '../lib/rtl';
import { sayWith } from '../lib/sayWith';
import { vfs, vsp } from '../theme/tokens';
import { hushShown } from '../lib/sides';
import { noGreen } from '../theme/skylineTheme';
import { liveSheet } from '../theme/liveSheet';
import { SkyGlyph } from '../components/SkyGlyph';
import { t as $t } from '../lib/config';
import { downloadPdf } from '../lib/downloadPdf';
import { DUR } from '../theme/motionTokens';
// #102 LifeReel — your LoopVib story as swipeable, animated cards (GET /me/lifereel), shareable to friends or by link,
// sendable into a Hush chat, and downloadable as a PDF. Opening a shared reel ({ id }) shows the same cards read-only.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { View, Text, ScrollView, Pressable, StyleSheet, useWindowDimensions, Animated, Easing, Platform, Linking } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, S, T, VIVID } from '../theme/tokens';
import { Screen, Header, Card, Btn, LoadError, Row, Toggle, Segmented, Avatar, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Icon } from '../components/Icon';
import { CountUp, FadeInUp, useStillFor, SkeletonCard } from '../lib/motion';
import { Ev } from '../lib/motionEvent';
import { call, online, useSession } from '../lib/api';
import { useNewest } from '../lib/newest';
import { mayGoPlain } from '../chat/sealGate';
import { useChat, chat } from '../chat/useChat';
import { PartEnd } from '../chat/PartEnd';
import { useFeature, useConfig } from '../lib/config';
import { vibeTraceOn } from '../lib/vibeModules';
import { ENTRIES } from './extras/entries';
import { extraShown } from '../lib/sectionSwitches';
import { useShown } from '../chat/vault';
import { HushLockInline } from '../components/HushLock';
import { Mo } from '../lib/motionKit';
import { num } from '../lib/locale';

type Period = 'all' | 'year' | 'month';
type Reel = any;
const SECTIONS: [string, string][] = [['glow', 'Glow numbers'], ['moods', 'Moods'], ['places', 'Places'], ['friends', 'Friends'], ['hush', 'Hush counts'], ['creator', 'Creator'], ['bucket', 'Bucket list']];
const PERIOD_LABEL: Record<Period, string> = { all: 'All time', year: 'This year', month: 'This month' };
const monthName = (m: string) => { const [y, mo] = m.split('-').map(Number); return new Date(y, mo - 1, 1).toLocaleDateString('en-IN', { month: 'short' }); };
const fmt = (n: number) => num(Math.round(n));

function Bars({ data }: { data: { month: string; drops: number }[] }) {
  const rm = useStillFor('glow.life_reel_bars'); const v = useRef(new Animated.Value(rm ? 1 : 0)).current; const max = Math.max(1, ...data.map(d => d.drops));
  useEffect(() => { if (rm) return; v.setValue(0); Animated.timing(v, { toValue: 1, duration: DUR.long, easing: Easing.out(Easing.cubic), useNativeDriver: false }).start(); }, [data.length]);
  return (
    <View style={{ flexDirection: 'row', alignItems: 'flex-end', justifyContent: 'center', gap: 6, height: 150, marginTop: 16 }} accessibilityLabel={`Posts by month: ${data.map(d => `${monthName(d.month)} ${d.drops}`).join(', ')}`}>
      {data.map(d => (
        <View key={d.month} style={{ flex: 1, maxWidth: 44, alignItems: 'center', gap: 4 }}>
          <Text style={st.barN}>{d.drops}</Text>
          <Animated.View style={{ width: '100%', borderRadius: 8, backgroundColor: 'rgba(255,255,255,.9)', height: v.interpolate({ inputRange: [0, 1], outputRange: [4, 4 + (110 * d.drops) / max] }) }} />
          <Text style={st.barM}>{monthName(d.month)}</Text>
        </View>))}
    </View>
  );
}

function Story({ d, hush }: { d: Reel; hush: boolean }) {
  const { width } = useWindowDimensions(); const w = Math.min(width - 32, 460); const [i, setI] = useState(0);
  const g = d.glow ?? {}; const f = d.friends ?? {}; const pl = d.places ?? {}; const h = d.hush ?? {}; const mo = d.moods ?? {};
  const cards: { key: string; colors: readonly string[]; body: React.ReactNode }[] = [
    { key: 'you', colors: VIVID, body: <>
      <Avatar name={d.you?.name ?? 'You'} hue={d.you?.hue ?? 260} size={72} ring />
      <Text style={st.kicker}>{PERIOD_LABEL[(d.period ?? 'all') as Period].toUpperCase()} {$t("app.screens.LifeReel.on_vibeloop", "ON LOOPVIB")}</Text>
      <Text style={st.big}>{d.you?.name}</Text>
      <Text style={st.sub}>{d.you?.handle}</Text>
      <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 8, marginTop: 18 }}><CountUp value={d.you?.memberDays ?? 0} format={fmt} style={st.huge} /><Text style={st.sub}>{$t("app.screens.LifeReel.days_with_us", "days with us")}</Text></View>
    </> },
  ];
  if (g.drops != null) cards.push({ key: 'glow', colors: ['#1B2A7A', '#3A3FB8'], body: <>
    <Text style={st.kicker}>{$t("app.screens.LifeReel.your_glow", "YOUR GLOW")}</Text>
    {[['Posts', g.drops], ['Views', g.views], ['Reactions', g.reactions], ['Comments in', g.commentsReceived], ['Stories', g.blinks], ['New followers', g.followersGained]].map(([l, n]) => (
      <View key={l as string} style={st.statRow}><Text style={st.statL}>{l}</Text><CountUp value={(n as number) ?? 0} format={fmt} style={st.statV} /></View>))}
  </> });
  if (g.byMonth?.length) cards.push({ key: 'months', colors: ['#CF2F73', '#7B4DFF'], body: <>
    <Text style={st.kicker}>{$t("app.screens.LifeReel.drops_by_month", "DROPS BY MONTH")}</Text>
    <Text style={st.big}>{g.busiestMonth ? `${monthName(g.busiestMonth)} was your month` : 'Your rhythm'}</Text>
    <Bars data={g.byMonth} />
  </> });
  if (g.topDrop) cards.push({ key: 'top', colors: ['#111A55', '#CF2F73'], body: <>
    <Text style={st.kicker}>{$t("app.screens.LifeReel.top_drop", "TOP DROP")}</Text>
    <Text style={[st.big, { fontSize: vfs(24) }]} numberOfLines={5}>“{g.topDrop.text || 'A photo post'}”</Text>
    <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 8, marginTop: 14 }}><CountUp value={g.topDrop.reactions ?? 0} format={fmt} style={st.huge} /><Text style={st.sub}>{$t("app.screens.LifeReel.reactions", "reactions")}</Text></View>
    {g.topTags?.length ? <Text style={[st.sub, { marginTop: 10 }]}>{g.topTags.map((t: string) => (t.startsWith('#') ? t : '#' + t)).join('  ')}</Text> : null}
  </> });
  if (pl.count != null || mo.shared != null) cards.push({ key: 'places', colors: [noGreen('#0E7C86'), '#173B66'], body: <>
    <Text style={st.kicker}>{$t("app.screens.LifeReel.places_moods", "PLACES & MOODS")}</Text>
    <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 8 }}><CountUp value={pl.count ?? 0} format={fmt} style={st.huge} /><Text style={st.sub}>{$t("app.screens.LifeReel.places_tagged", "places tagged")}</Text></View>
    {(pl.top ?? []).map((p: string) => <Text key={p} style={st.line}>{p}</Text>)}
    {mo.shared != null ? <Text style={[st.sub, { marginTop: 14 }]}>{mo.shared} {$t("app.screens.LifeReel.moods_shared", "Moods shared")}{mo.topPostMood ? ` · mostly ${mo.topPostMood}` : ''}</Text> : null}
  </> });
  if (f.new != null) cards.push({ key: 'friends', colors: [noGreen('#19A79B'), '#1E4C80'], body: <>
    <Text style={st.kicker}>{$t("app.screens.LifeReel.your_people", "YOUR PEOPLE")}</Text>
    <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 8 }}><CountUp value={f.new ?? 0} format={fmt} style={st.huge} /><Text style={st.sub}>{$t("app.screens.LifeReel.new_friends", "new friends")}</Text></View>
    <View style={{ flexDirection: 'row', marginTop: 12 }}>{(f.newest ?? []).map((x: any, k: number) => <View key={x.handle} style={{ marginLeft: k ? -12 : 0, borderRadius: 24, borderWidth: 2, borderColor: '#fff' }}><Avatar name={x.name} hue={x.hue} size={44} /></View>)}</View>
    {f.bestFlame ? <Text style={[st.sub, { marginTop: 12 }]}>{$t("app.screens.LifeReel.best_flame", "Best flame:")} {f.bestFlame} {$t("app.screens.LifeReel.days", "days")}</Text> : null}
  </> });
  const bk = (d as any).bucket;
  if (bk && bk.total) cards.push({ key: 'bucket', colors: [noGreen('#2FB67C'), '#1E4C80'], body: <>
    <Text style={st.kicker}>{$t("app.screens.LifeReel.bucket_list", "BUCKET LIST")}</Text>
    <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 8 }}><CountUp value={bk.done ?? 0} format={fmt} style={st.huge} /><Text style={[st.sub, { flexShrink: 1 }]}>{sayWith($t('app.screens.LifeReel.of_dreams_done', "of {x} dreams done"), fmt(bk.total))}</Text></View>
    {(bk.recentDone ?? []).slice(0, 3).map((x: any) => <Text key={x.text + x.at} style={[st.sub, { marginTop: 8 }]} numberOfLines={1}><SkyGlyph name="check" off="✓" size={13} /> {x.text}</Text>)}
  </> });
  if (hush && h.messagesSent != null) cards.push({ key: 'hush', colors: ['#173B66', '#0B1F24'], body: <>
    <Text style={st.kicker}>{$t("app.screens.LifeReel.hush_only_because_you_chose_to_show_it", "HUSH (ONLY BECAUSE YOU CHOSE TO SHOW IT)")}</Text>
    {[['Messages sent', h.messagesSent], ['Calls', h.calls], ['Minutes on calls', h.callMinutes]].map(([l, n]) => (
      <View key={l as string} style={st.statRow}><Text style={st.statL}>{l}</Text><CountUp value={(n as number) ?? 0} format={fmt} style={st.statV} /></View>))}
    <Text style={[st.sub, { marginTop: 10 }]}>{$t("app.screens.LifeReel.counts_only_never_what_you_said", "Counts only — never what you said.")}</Text>
  </> });
  return (
    <View style={{ alignItems: 'center' }}>
      <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false} focusable accessibilityLabel={$t("app.screens.LifeReel.lifereel_cards_swipe_or_use_arrow_keys", "Yearbook cards, swipe or use arrow keys")} {...({ tabIndex: 0 } as any)} style={{ width: w }} onScroll={e => setI(Math.round(rowAt(e.nativeEvent) / w))} scrollEventThrottle={32}>
        {cards.map(c => (
          <LinearGradient key={c.key} colors={c.colors as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[st.card, { width: w }]}>
            <FadeInUp key={`${c.key}-${i === cards.indexOf(c)}`}>{c.body}</FadeInUp>
            <Text style={st.credit}>{d.credit}</Text>
          </LinearGradient>))}
      </ScrollView>
      <View style={{ flexDirection: 'row', gap: 6, marginTop: 10 }}>{cards.map((c, k) => <View key={c.key} style={{ width: k === i ? 18 : 6, height: 6, borderRadius: 3, backgroundColor: k === i ? C.lime : C.line }} />)}</View>
      <Ev motionKey="glow.lifereel_chapters" kind="pop" trigger={i}><Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.LifeReel.swipe", "Swipe ·")} {sayWith($t('app.screens.LifeReel.of', "{y} of {x}"), cards.length, i + 1)}</Text></Ev>
    </View>
  );
}


/** S20.7: the other pages about my past, each behind its own switch. */
function Memories({ navigation }: any) {
  const cfg = useConfig(s => s.cfg) as any; const has = (r: string) => { const e = ENTRIES.find(x => x.route === r); return !!e && extraShown(e, cfg.addons, cfg.features); };
  const day = has('MemoryLane'), back = has('ThrowbackThursday'), line = vibeTraceOn(cfg.features);
  return day || back || line ? <Card style={{ marginTop: S.md }}>
    {day ? <Row icon="clock" title={$t("app.screens.LifeReel.on_this_day", "On this day")} sub={$t("app.screens.LifeReel.on_this_day_sub", "Your posts from this day in years past")} onPress={() => navigation.navigate('MemoryLane')} /> : null}
    {line ? <Row icon="fingerprint" title={$t("app.screens.VibeTrace.title", "Trace")} sub={$t("app.screens.VibeTrace.sub", "Your moments, only for you")} onPress={() => navigation.navigate('VibeTrace')} /> : null}
    {back ? <Row icon="undo" title={$t("app.screens.LifeReel.throwback", "Throwback Thursday")} sub={$t("app.screens.LifeReel.throwback_sub", "Bring back an old post")} onPress={() => navigation.navigate('ThrowbackThursday')} /> : null}
  </Card> : null;
}

export function LifeReel({ navigation, route }: any) {
  const sharedId: string | undefined = route?.params?.id; const on = useFeature('lifeReel'); const { toast, show } = useToast();
  const [period, setPeriod] = useState<Period>('all'); const [d, setD] = useState<Reel | null>(null); const [err, setErr] = useState<string | null>(null);
  const [hush, setHush] = useState(false); const [sheet, setSheet] = useState(false); const [pick, setPick] = useState<string[]>(['glow', 'moods', 'places', 'friends']);
  const [aud, setAud] = useState<'friends' | 'link'>('friends'); const [shared, setShared] = useState<{ id: string; url: string } | null>(null); const [busy, setBusy] = useState(false);
  const convs = useChat(s => s.convs); const shown = useShown();
  const ask = useNewest(); const read = () => { if (!online()) return; setD(null); setErr(null);
    ask(call<any>('GET', sharedId ? `/lifereel/${sharedId}` : `/me/lifereel?period=${period}`), r => { setD(r); if (sharedId) setHush((r.sections ?? []).includes('hush')); }, e => setErr(e.status === 403 ? 'LifeReel is switched off right now.' : e.message)); };
  useEffect(read, [period, sharedId]);
  useEffect(() => { if (sheet && !convs.length) chat.ensure?.(); }, [sheet]);
  const sections = useMemo(() => pick.filter(s => s !== 'hush' || hush), [pick, hush]);
  const share = async () => { setBusy(true); try { const r = await call<any>('POST', '/me/lifereel/share', { period, sections: hush ? Array.from(new Set([...sections, 'hush'])) : sections, audience: aud }); setShared(r); show(aud === 'link' ? 'Link ready' : 'Shared with your friends'); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const send = async (convId: string) => { if (!shared) return; try { await mayGoPlain(convs.find(c => c.id === convId), 'share'); await call('POST', `/me/lifereel/shares/${shared.id}/send`, { convId }); show('Sent'); } catch (e: any) { show(e.message, 'err'); } };
  const pdf = async () => { setBusy(true); try { show(await downloadPdf(sharedId ? `/lifereel/${sharedId}.pdf` : `/me/lifereel.pdf?period=${period}${hush ? '&hush=true' : ''}`, `Yearbook-${(d?.you?.handle ?? 'me').replace('@', '')}`)); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  if (!on && !sharedId) return <Screen><Header title={$t("app.screens.LifeReel.lifereel", "Yearbook")} /><OffNote text={$t("app.screens.LifeReel.lifereel_is_switched_off_right_now", "Yearbook is switched off right now.")} of={['lifeReel']} /></Screen>;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.LifeReel.lifereel", "Yearbook")} sub={sharedId ? `${d?.you?.name ?? 'A friend'}'s story` : 'Your LoopVib story, in cards'} />
      {!sharedId ? <Mo motionKey="glow.r72_loops_lifereel_year_scrubber_tick" trigger={period} style={{ marginBottom: S.md }}><Segmented options={[{ key: 'all', label: 'All time' }, { key: 'year', label: 'This year' }, { key: 'month', label: 'This month' }]} value={period} onChange={setPeriod} /></Mo> : null}
      {err ? <LoadError msg={err} onRetry={read} /> : !d ? <SkeletonCard /> : <Ev motionKey="glow.lifereel_intro" kind="rise"><Story d={d} hush={hush} /></Ev>}
      {!sharedId ? <Memories navigation={navigation} /> : null}
      {d && !sharedId ? (<>
        <Card style={{ marginTop: S.lg }}>
          {!hushShown() ? null : <Row icon="lock" title={$t("app.screens.LifeReel.include_hush_counts", "Include Hush counts")} sub={$t("app.screens.LifeReel.messages_calls_and_minutes_never_content", "Messages, calls and minutes — never content. Off unless you turn it on.")} right={<Toggle value={hush} onChange={setHush} label={$t("app.screens.LifeReel.include_hush_counts", "Include Hush counts")} />} />}
        </Card>
        <Card style={{ marginTop: S.md }}>
          <Row icon="check" title={$t("app.screens.LifeReel.bucket_list_2", "Bucket list")} sub={$t("app.screens.LifeReel.add_dreams_tick_them_off_with_a_photo_th", "Add dreams, tick them off with a photo; they show up in your Yearbook")} onPress={() => navigation.navigate('BucketBoard')} />
        </Card>
        <View style={{ flexDirection: 'row', gap: 8, marginTop: S.md }}>
          <Btn title={$t("app.screens.LifeReel.share", "Share")} icon="send" style={{ flex: 1 }} onPress={() => setSheet(s => !s)} />
          <Btn title={busy ? 'Working…' : 'PDF'} kind="ghost" icon="download" disabled={busy} style={{ flex: 1 }} onPress={pdf} />
        </View>
        {sheet ? <Card style={{ marginTop: S.md }}>
          <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.LifeReel.what_to_share", "What to share")}</Text>
          {SECTIONS.filter(([k]) => k !== 'hush' || hush).map(([k, l]) => <Row key={k} icon={pick.includes(k) ? 'check' : 'close'} title={l} onPress={() => setPick(p => (p.includes(k) ? p.filter(x => x !== k) : [...p, k]))} />)}
          <Text style={[T.tiny, { marginTop: 10, marginBottom: 6 }]}>{$t("app.screens.LifeReel.who_can_open_it", "WHO CAN OPEN IT")}</Text>
          <Segmented options={[{ key: 'friends', label: 'My friends' }, { key: 'link', label: 'Anyone with the link' }]} value={aud} onChange={setAud} />
          <Btn title={busy ? 'Sharing…' : shared ? 'Share again' : 'Create share'} icon="link" disabled={busy || !sections.length} style={{ marginTop: 12 }} onPress={share} />
          {shared ? (<>
            <Ev motionKey="glow.lifereel_share" kind="pop"><Text style={[T.small, { marginTop: 10 }]}>{$t("app.screens.LifeReel.shared_for_90_days", "Shared for 90 days ·")} {aud === 'link' ? 'anyone signed in with the link can open it' : 'your friends can open it'}.</Text></Ev>
            <Text style={[T.tiny, { marginTop: 12, marginBottom: 4 }]}>{$t("app.screens.LifeReel.send_to_a_friend", "SEND TO A FRIEND")}</Text>
            <HushLockInline>
            {convs.filter(c => shown(c.id) && !c.request).slice(0, 8).map(c => <Row key={c.id} icon="chat" title={c.title} onPress={() => send(c.id)} right={<Icon name="send" size={16} color={C.violet} />} />)}
            {!convs.length ? <PartEnd part="convs" none={<Text style={T.small}>{$t('app.chat.screens.Chats.no_chats_here_yet', 'No chats here yet')}</Text>} /> : null}
            </HushLockInline>
          </>) : null}
        </Card> : null}
      </>) : d && sharedId ? <Btn title={busy ? 'Working…' : 'Download PDF'} kind="ghost" icon="download" disabled={busy} style={{ marginTop: S.lg }} onPress={pdf} /> : null}
    </Screen>{toast}</View>
  );
}

const st = liveSheet(() => StyleSheet.create({
  card: { minHeight: 420, borderRadius: 28, padding: vsp(24), justifyContent: 'space-between' },
  kicker: { color: 'rgba(255,255,255,.75)', fontWeight: '700', fontSize: vfs(12), letterSpacing: 1.2, marginTop: 14, marginBottom: 6 },
  big: { color: '#fff', fontWeight: '700', fontSize: vfs(30), letterSpacing: -0.6 }, huge: { color: '#fff', fontWeight: '700', fontSize: vfs(56), letterSpacing: -1.5 },
  sub: { color: 'rgba(255,255,255,.85)', fontWeight: '600', fontSize: vfs(15) }, line: { color: '#fff', fontWeight: '600', fontSize: vfs(16), marginTop: 6 },
  statRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline', paddingVertical: vsp(8), borderBottomWidth: 1, borderBottomColor: 'rgba(255,255,255,.18)' },
  statL: { color: 'rgba(255,255,255,.85)', fontWeight: '600', fontSize: vfs(15) }, statV: { color: '#fff', fontWeight: '700', fontSize: vfs(26) },
  barN: { color: '#fff', fontWeight: '700', fontSize: vfs(11) }, barM: { color: 'rgba(255,255,255,.8)', fontWeight: '600', fontSize: vfs(10) },
  credit: { color: 'rgba(255,255,255,.6)', fontSize: vfs(11), fontWeight: '600', marginTop: 18 },
}));
