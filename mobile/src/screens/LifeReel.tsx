// #102 LifeReel — your VibeLoop story as swipeable, animated cards (GET /me/lifereel), shareable to friends or by link,
// sendable into a Hush chat, and downloadable as a PDF. Opening a shared reel ({ id }) shows the same cards read-only.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { View, Text, ScrollView, Pressable, StyleSheet, useWindowDimensions, Animated, Easing, Platform, Linking } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, S, T, VIVID } from '../theme/tokens';
import { Screen, Header, Card, Btn, Row, Toggle, Segmented, Avatar, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { CountUp, FadeInUp, useReduceMotion, SkeletonCard, useMotion, Fx } from '../lib/motion';
import { call, online, useSession } from '../lib/api';
import { useChat, chat } from '../chat/useChat';
import { useFeature } from '../lib/config';

type Period = 'all' | 'year' | 'month';
type Reel = any;
const SECTIONS: [string, string][] = [['glow', 'Glow numbers'], ['moods', 'Moods'], ['places', 'Places'], ['friends', 'Friends'], ['hush', 'Hush counts'], ['creator', 'Creator'], ['bucket', 'Bucket list']];
const PERIOD_LABEL: Record<Period, string> = { all: 'All time', year: 'This year', month: 'This month' };
const monthName = (m: string) => { const [y, mo] = m.split('-').map(Number); return new Date(y, mo - 1, 1).toLocaleDateString('en-IN', { month: 'short' }); };
const fmt = (n: number) => Math.round(n).toLocaleString('en-IN');

function Bars({ data }: { data: { month: string; drops: number }[] }) {
  const rm = useReduceMotion(); const v = useRef(new Animated.Value(rm ? 1 : 0)).current; const max = Math.max(1, ...data.map(d => d.drops));
  useEffect(() => { if (rm) return; v.setValue(0); Animated.timing(v, { toValue: 1, duration: 900, easing: Easing.out(Easing.cubic), useNativeDriver: false }).start(); }, [data.length]);
  return (
    <View style={{ flexDirection: 'row', alignItems: 'flex-end', justifyContent: 'center', gap: 6, height: 150, marginTop: 16 }} accessibilityLabel={`Drops by month: ${data.map(d => `${monthName(d.month)} ${d.drops}`).join(', ')}`}>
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
      <Text style={st.kicker}>{PERIOD_LABEL[(d.period ?? 'all') as Period].toUpperCase()} ON VIBELOOP</Text>
      <Text style={st.big}>{d.you?.name}</Text>
      <Text style={st.sub}>{d.you?.handle}</Text>
      <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 8, marginTop: 18 }}><LRCount value={d.you?.memberDays ?? 0} format={fmt} style={st.huge} /><Text style={st.sub}>days with us</Text></View>
    </> },
  ];
  if (g.drops != null) cards.push({ key: 'glow', colors: ['#1B2A7A', '#3A3FB8'], body: <>
    <Text style={st.kicker}>YOUR GLOW</Text>
    {[['Drops', g.drops], ['Views', g.views], ['Reactions', g.reactions], ['Comments in', g.commentsReceived], ['Blinks', g.blinks], ['New followers', g.followersGained]].map(([l, n]) => (
      <View key={l as string} style={st.statRow}><Text style={st.statL}>{l}</Text><LRCount value={(n as number) ?? 0} format={fmt} style={st.statV} /></View>))}
  </> });
  if (g.byMonth?.length) cards.push({ key: 'months', colors: ['#E5488A', '#7B4DFF'], body: <>
    <Text style={st.kicker}>DROPS BY MONTH</Text>
    <Text style={st.big}>{g.busiestMonth ? `${monthName(g.busiestMonth)} was your month` : 'Your rhythm'}</Text>
    <Bars data={g.byMonth} />
  </> });
  if (g.topDrop) cards.push({ key: 'top', colors: ['#111A55', '#E5488A'], body: <>
    <Text style={st.kicker}>TOP DROP</Text>
    <Text style={[st.big, { fontSize: 24 }]} numberOfLines={5}>“{g.topDrop.text || 'A photo Drop'}”</Text>
    <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 8, marginTop: 14 }}><LRCount value={g.topDrop.reactions ?? 0} format={fmt} style={st.huge} /><Text style={st.sub}>reactions</Text></View>
    {g.topTags?.length ? <Text style={[st.sub, { marginTop: 10 }]}>{g.topTags.map((t: string) => (t.startsWith('#') ? t : '#' + t)).join('  ')}</Text> : null}
  </> });
  if (pl.count != null || mo.shared != null) cards.push({ key: 'places', colors: ['#0E7C86', '#173B66'], body: <>
    <Text style={st.kicker}>PLACES & MOODS</Text>
    <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 8 }}><LRCount value={pl.count ?? 0} format={fmt} style={st.huge} /><Text style={st.sub}>places tagged</Text></View>
    {(pl.top ?? []).map((p: string) => <Text key={p} style={st.line}>📍 {p}</Text>)}
    {mo.shared != null ? <Text style={[st.sub, { marginTop: 14 }]}>{mo.shared} Moods shared{mo.topPostMood ? ` · mostly ${mo.topPostMood}` : ''}</Text> : null}
  </> });
  if (f.new != null) cards.push({ key: 'friends', colors: ['#19A79B', '#1E4C80'], body: <>
    <Text style={st.kicker}>YOUR PEOPLE</Text>
    <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 8 }}><LRCount value={f.new ?? 0} format={fmt} style={st.huge} /><Text style={st.sub}>new friends</Text></View>
    <View style={{ flexDirection: 'row', marginTop: 12 }}>{(f.newest ?? []).map((x: any, k: number) => <View key={x.handle} style={{ marginLeft: k ? -12 : 0, borderRadius: 24, borderWidth: 2, borderColor: '#fff' }}><Avatar name={x.name} hue={x.hue} size={44} /></View>)}</View>
    {f.bestFlame ? <Text style={[st.sub, { marginTop: 12 }]}>🔥 Best streak: {f.bestFlame} days</Text> : null}
  </> });
  const bk = (d as any).bucket;
  if (bk && bk.total) cards.push({ key: 'bucket', colors: ['#2FB67C', '#1E4C80'], body: <>
    <Text style={st.kicker}>BUCKET LIST</Text>
    <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 8 }}><LRCount value={bk.done ?? 0} format={fmt} style={st.huge} /><Text style={st.sub}>of {fmt(bk.total)} dreams done</Text></View>
    {(bk.recentDone ?? []).slice(0, 3).map((x: any) => <Text key={x.text + x.at} style={[st.sub, { marginTop: 8 }]} numberOfLines={1}>✓ {x.text}</Text>)}
  </> });
  if (hush && h.messagesSent != null) cards.push({ key: 'hush', colors: ['#173B66', '#0B1F24'], body: <>
    <Text style={st.kicker}>HUSH (ONLY BECAUSE YOU CHOSE TO SHOW IT)</Text>
    {[['Messages sent', h.messagesSent], ['Calls', h.calls], ['Minutes on calls', h.callMinutes]].map(([l, n]) => (
      <View key={l as string} style={st.statRow}><Text style={st.statL}>{l}</Text><LRCount value={(n as number) ?? 0} format={fmt} style={st.statV} /></View>))}
    <Text style={[st.sub, { marginTop: 10 }]}>Counts only — never what you said.</Text>
  </> });
  return (
    <View style={{ alignItems: 'center' }}>
      <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false} focusable accessibilityLabel="LifeReel cards, swipe or use arrow keys" {...({ tabIndex: 0 } as any)} style={{ width: w }} onScroll={e => setI(Math.round(e.nativeEvent.contentOffset.x / w))} scrollEventThrottle={32}>
        {cards.map(c => (
          <LinearGradient key={c.key} colors={c.colors as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[st.card, { width: w }]}>
            <ChapterIn k={`${c.key}-${i === cards.indexOf(c)}`}>{c.body}</ChapterIn>
            <Text style={st.credit}>{d.credit}</Text>
          </LinearGradient>))}
      </ScrollView>
      <View style={{ flexDirection: 'row', gap: 6, marginTop: 10 }}>{cards.map((c, k) => <View key={c.key} style={{ width: k === i ? 18 : 6, height: 6, borderRadius: 3, backgroundColor: k === i ? C.lime : C.line }} />)}</View>
      <Text style={[T.small, { marginTop: 6 }]}>Swipe · {i + 1} of {cards.length}</Text>
    </View>
  );
}

async function downloadPdf(path: string, name: string) {
  const { apiUrl, token } = useSession.getState();
  if (Platform.OS === 'web') {
    const r = await fetch(apiUrl + path, { headers: { authorization: `Bearer ${token}` } }); if (!r.ok) throw new Error(`PDF failed (${r.status})`);
    const url = URL.createObjectURL(await r.blob()); const a = document.createElement('a'); a.href = url; a.download = `${name}.pdf`; a.click(); setTimeout(() => URL.revokeObjectURL(url), 4000); return 'Downloaded';
  }
  const { File, Directory, Paths } = require('expo-file-system');
  const f = await File.downloadFileAsync(apiUrl + path, new Directory(Paths.document), { headers: { authorization: `Bearer ${token}` } });
  await Linking.openURL(f.uri).catch(() => {});
  return 'Saved to the app’s files';
}

export function LifeReel({ navigation, route }: any) {
  const moShareLR = useMotion('glow.lifereel_share');
  const sharedId: string | undefined = route?.params?.id; const on = useFeature('lifeReel'); const { toast, show } = useToast();
  const [period, setPeriod] = useState<Period>('all'); const [d, setD] = useState<Reel | null>(null); const [err, setErr] = useState<string | null>(null);
  const [hush, setHush] = useState(false); const [sheet, setSheet] = useState(false); const [pick, setPick] = useState<string[]>(['glow', 'moods', 'places', 'friends']);
  const [aud, setAud] = useState<'friends' | 'link'>('friends'); const [shared, setShared] = useState<{ id: string; url: string } | null>(null); const [busy, setBusy] = useState(false);
  const convs = useChat(s => s.convs);
  useEffect(() => { if (!online()) return; setD(null); setErr(null);
    call<any>('GET', sharedId ? `/lifereel/${sharedId}` : `/me/lifereel?period=${period}`).then(r => { setD(r); if (sharedId) setHush((r.sections ?? []).includes('hush')); }).catch(e => setErr(e.status === 403 ? 'LifeReel is switched off right now.' : e.message)); }, [period, sharedId]);
  useEffect(() => { if (sheet && !convs.length) chat.ensure?.(); }, [sheet]);
  const sections = useMemo(() => pick.filter(s => s !== 'hush' || hush), [pick, hush]);
  const share = async () => { setBusy(true); try { const r = await call<any>('POST', '/me/lifereel/share', { period, sections: hush ? Array.from(new Set([...sections, 'hush'])) : sections, audience: aud }); setShared(r); show(aud === 'link' ? 'Link ready' : 'Shared with your friends'); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const send = async (convId: string) => { if (!shared) return; try { await call('POST', `/me/lifereel/shares/${shared.id}/send`, { convId }); show('Sent'); } catch (e: any) { show(e.message, 'err'); } };
  const pdf = async () => { setBusy(true); try { show(await downloadPdf(sharedId ? `/lifereel/${sharedId}.pdf` : `/me/lifereel.pdf?period=${period}${hush ? '&hush=true' : ''}`, `LifeReel-${(d?.you?.handle ?? 'me').replace('@', '')}`)); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  if (!on && !sharedId) return <Screen><Header title="LifeReel" /><Card><Text style={T.small}>LifeReel is switched off right now.</Text></Card></Screen>;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="LifeReel" sub={sharedId ? `${d?.you?.name ?? 'A friend'}'s story` : 'Your VibeLoop story, in cards'} />
      {!sharedId ? <Segmented options={[{ key: 'all', label: 'All time' }, { key: 'year', label: 'This year' }, { key: 'month', label: 'This month' }]} value={period} onChange={setPeriod} style={{ marginBottom: S.md }} /> : null}
      {err ? <Card><Text style={T.small}>{err}</Text></Card> : !d ? <SkeletonCard /> : <Story d={d} hush={hush} />}
      {d && !sharedId ? (<>
        <Card style={{ marginTop: S.lg }}>
          <Row icon="lock" title="Include Hush counts" sub="Messages, calls and minutes — never content. Off unless you turn it on." right={<Toggle value={hush} onChange={setHush} label="Include Hush counts" />} />
        </Card>
        <Card style={{ marginTop: S.md }}>
          <Row icon="check" title="Bucket list" sub="Add dreams, tick them off with a photo; they show up in your LifeReel" onPress={() => navigation.navigate('BucketBoard')} />
        </Card>
        <View style={{ flexDirection: 'row', gap: 8, marginTop: S.md }}>
          <Btn title="Share" icon="send" style={{ flex: 1 }} onPress={() => setSheet(s => !s)} />
          <Btn title={busy ? 'Working…' : 'PDF'} kind="ghost" icon="download" disabled={busy} style={{ flex: 1 }} onPress={pdf} />
        </View>
        {sheet ? <Card style={{ marginTop: S.md }}>
          <Text style={[T.h3, { marginBottom: 6 }]}>What to share</Text>
          {SECTIONS.filter(([k]) => k !== 'hush' || hush).map(([k, l]) => <Row key={k} icon={pick.includes(k) ? 'check' : 'close'} title={l} onPress={() => setPick(p => (p.includes(k) ? p.filter(x => x !== k) : [...p, k]))} />)}
          <Text style={[T.tiny, { marginTop: 10, marginBottom: 6 }]}>WHO CAN OPEN IT</Text>
          <Segmented options={[{ key: 'friends', label: 'My friends' }, { key: 'link', label: 'Anyone with the link' }]} value={aud} onChange={setAud} />
          <Btn title={busy ? 'Sharing…' : shared ? 'Share again' : 'Create share'} icon="link" disabled={busy || !sections.length} style={{ marginTop: 12 }} onPress={share} />
          {shared ? (<>
            <Fx on={moShareLR} kind="slide" trigger={shared?.id} style={{ alignSelf: 'flex-start', marginTop: 10 }}><Icon name="send" size={22} color={C.violet} /></Fx>
            <Text style={[T.small, { marginTop: 10 }]}>Shared for 90 days · {aud === 'link' ? 'anyone signed in with the link can open it' : 'your friends can open it'}.</Text>
            <Text style={[T.tiny, { marginTop: 12, marginBottom: 4 }]}>SEND TO A FRIEND</Text>
            {convs.filter(c => !c.request).slice(0, 8).map(c => <Row key={c.id} icon="chat" title={c.title} onPress={() => send(c.id)} right={<Icon name="send" size={16} color={C.violet} />} />)}
            {!convs.length ? <Text style={T.small}>Open Hush once to load your chats.</Text> : null}
          </>) : null}
        </Card> : null}
      </>) : d && sharedId ? <Btn title={busy ? 'Working…' : 'Download PDF'} kind="ghost" icon="download" disabled={busy} style={{ marginTop: S.lg }} onPress={pdf} /> : null}
    </Screen>{toast}</View>
  );
}

const st = StyleSheet.create({
  card: { minHeight: 420, borderRadius: 28, padding: 24, justifyContent: 'space-between' },
  kicker: { color: 'rgba(255,255,255,.75)', fontWeight: '700', fontSize: 12, letterSpacing: 1.2, marginTop: 14, marginBottom: 6 },
  big: { color: '#fff', fontWeight: '700', fontSize: 30, letterSpacing: -0.6 }, huge: { color: '#fff', fontWeight: '700', fontSize: 56, letterSpacing: -1.5 },
  sub: { color: 'rgba(255,255,255,.85)', fontWeight: '600', fontSize: 15 }, line: { color: '#fff', fontWeight: '600', fontSize: 16, marginTop: 6 },
  statRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline', paddingVertical: 8, borderBottomWidth: 1, borderBottomColor: 'rgba(255,255,255,.18)' },
  statL: { color: 'rgba(255,255,255,.85)', fontWeight: '600', fontSize: 15 }, statV: { color: '#fff', fontWeight: '700', fontSize: 26 },
  barN: { color: '#fff', fontWeight: '700', fontSize: 11 }, barM: { color: 'rgba(255,255,255,.8)', fontWeight: '600', fontSize: 10 },
  credit: { color: 'rgba(255,255,255,.6)', fontSize: 11, fontWeight: '600', marginTop: 18 },
});

/** glow.lifereel_intro: numbers count up; off → shown at their value. */
function LRCount(p: React.ComponentProps<typeof CountUp>) {
  const on = useMotion('glow.lifereel_intro');
  return on ? <CountUp {...p} /> : <Text style={p.style}>{(p.format ?? ((n: number) => String(Math.round(n))))(p.value)}</Text>;
}
/** glow.lifereel_chapters: each chapter card eases in when it comes into view. */
function ChapterIn({ k, children }: { k: string; children: React.ReactNode }) {
  return useMotion('glow.lifereel_chapters') ? <FadeInUp key={k}>{children}</FadeInUp> : <>{children}</>;
}
