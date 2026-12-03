// Glow discovery (audit B/59; server: glow_discovery.py): short lists that end. Switches: features.timeBox, discoveryReset, loopPulse, dailyDigest (off).
// Finding Drops by mood is in Search (components/MoodSearch.tsx), not here.
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Card, Chip, Header, LoadState, Row, Screen, Toggle, useToast } from '../components/UI';
import { call } from '../lib/api';
import { hour } from '../lib/glowFinds';
import { IN_STATES, stateName } from '../lib/india';
import { useGet } from '../lib/useGet';
import type { Post } from '../store/useSocial';
import { PostCard } from './Social';
import { useWatch } from './useWatch';

type Opts = { timebox: { durations: number[] } | null; reset: string[] | null };
const wrap = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: 8, marginBottom: S.md };
const useList = (navigation: any, list: Post[]) => { const w = useWatch(navigation, { list, more: false, loading: false, failed: false, loadMore: () => {} }); return { w, card: (p: Post) => <PostCard key={p.id} p={p} navigation={navigation} active={!w.open} onWatch={w.onWatch} onHide={w.onHide} /> }; };

export function TimeBox({ navigation }: any) {
  const o = useGet<Opts>('/discovery/options'); const [min, setMin] = useState<number | null>(null); const r = useGet<{ items: Post[]; seconds: number }>(min ? `/discovery/timebox?minutes=${min}` : null); const { w, card } = useList(navigation, r.d?.items ?? []);
  return <Screen>{w.view}
    <Header title={$t("app.screens.GlowDiscovery.timebox", "TimeBox")} sub={$t("app.screens.GlowDiscovery.a_set_amount_to_watch_then_you_re_done", "A set amount to watch, then you're done")} />
    {!o.d ? <LoadState loading={!o.err} err={o.err} onRetry={o.load} /> : !o.d.timebox ? <LoadState empty="TimeBox isn't switched on right now." /> : <>
      <Text style={[T.h3, { marginBottom: S.sm }]}>{$t("app.screens.GlowDiscovery.how_long_do_you_have", "How long do you have?")}</Text>
      <View style={wrap}>{o.d.timebox.durations.map(m => <Chip key={m} label={`${m} min`} active={min === m} onPress={() => setMin(m)} />)}</View>
      {r.d?.items.length ? <><Text style={[T.small, { marginBottom: S.md }]}>{`About ${Math.max(1, Math.round(r.d.seconds / 60))} min`}</Text>{r.d.items.map(card)}<Card style={{ marginBottom: S.lg }}><Text style={T.h3}>{$t("app.screens.GlowDiscovery.that_s_your_time", "That's your time")}</Text><Text style={T.small}>{$t("app.screens.GlowDiscovery.nothing_more_loads_here", "Nothing more loads here.")}</Text></Card></>
        : min ? <LoadState loading={!r.d && !r.err} err={r.err} onRetry={r.load} empty={r.d ? 'Nothing fits that time yet. Try a longer one.' : null} /> : null}</>}
  </Screen>;
}

const LABEL: Record<string, [string, string]> = { history: ['Viewing history', 'What you watched stops shaping your feed'], interests: ['Interests you picked', 'Clears your chosen topics'], notInterested: ['Hidden suggestions', 'Brings back what you marked Not interested'] };
export function DiscoveryReset() {
  const o = useGet<Opts>('/discovery/options'); const [sure, setSure] = useState<string | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast(); const list = o.d?.reset ?? [];
  const run = async (scope: string) => { if (busy) return; if (sure !== scope) return setSure(scope); setBusy(true); try { await call('POST', '/me/discovery/reset', { scope }); show('Done'); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); setSure(null); } };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.GlowDiscovery.start_fresh", "Start fresh")} sub={$t("app.screens.GlowDiscovery.reset_what_shapes_your_suggestions", "Reset what shapes your suggestions")} />
    {!o.d ? <LoadState loading={!o.err} err={o.err} onRetry={o.load} /> : !list.length ? <LoadState empty="This isn't switched on right now." /> : <Card>
      {list.map(s => <Row key={s} icon="undo" title={LABEL[s]?.[0] ?? s} sub={sure === s ? 'Tap again to reset' : LABEL[s]?.[1]} onPress={() => run(s)} />)}
      {list.length > 1 ? <Row icon="trash" tint={C.danger} title={$t("app.screens.GlowDiscovery.all_of_these", "All of these")} sub={sure === 'all' ? 'Tap again to reset everything above' : undefined} onPress={() => run('all')} /> : null}</Card>}
  </Screen>{toast}</View>;
}

export function LoopPulse({ navigation }: any) {
  const [st, setSt] = useState<string | null>(null); const r = useGet<{ state: string; windowHours: number; items: (Post & { pulse?: { commenters: number } })[] }>(`/discovery/pulse${st ? `?state=${st}` : ''}`); const { w, card } = useList(navigation, r.d?.items ?? []); const at = st ?? r.d?.state;
  return <Screen onRefresh={r.load}>{w.view}
    <Header title={$t("app.screens.GlowDiscovery.pulse", "Pulse")} sub={r.d ? `What ${stateName(r.d.state) ?? r.d.state} talks about · last ${r.d.windowHours} h` : 'What people near you talk about'} />
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }} style={{ marginBottom: S.md, flexGrow: 0 }}>{IN_STATES.map(x => <Chip key={x.code} label={x.name} active={at === x.code} onPress={() => setSt(x.code)} />)}</ScrollView>
    {r.d?.items.map(p => <View key={p.id}><Text style={[T.small, { marginBottom: 4 }]}>{`${p.pulse?.commenters ?? 0} people talking`}</Text>{card(p)}</View>)}
    {!r.d?.items.length ? <LoadState loading={!r.d && !r.err} err={r.err} onRetry={r.load} empty={r.d ? 'No busy discussions here right now.' : null} /> : null}
  </Screen>;
}

type Digest = { on: boolean; hour: number; categories: string[]; hours: number[]; allCategories: string[] };
export function DailyDigest({ navigation }: any) {
  const s = useGet<Digest>('/me/digest'); const t = useGet<{ ready: boolean; items: Post[] }>('/me/digest/today'); const [busy, setBusy] = useState(false); const { toast, show } = useToast(); const { w, card } = useList(navigation, t.d?.items ?? []); const d = s.d;
  const save = async (x: Partial<Digest>) => { if (busy || !d) return; setBusy(true); try { s.setD(await call<Digest>('PUT', '/me/digest', { on: d.on, ...x })); t.load(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><Screen onRefresh={() => Promise.all([s.load(), t.load()])}>{w.view}
    <Header title={$t("app.screens.GlowDiscovery.today_s_picks", "Today's picks")} sub={$t("app.screens.GlowDiscovery.one_short_list_of_drops_a_day", "One short list of Drops a day")} />
    {!d ? <LoadState loading={!s.err} err={s.err} onRetry={s.load} /> : <>
      <Card style={{ marginBottom: S.md }}><Row title={$t("app.screens.GlowDiscovery.make_my_list_every_day", "Make my list every day")} right={<Toggle label={$t("app.screens.GlowDiscovery.make_my_list_every_day", "Make my list every day")} value={d.on} onChange={on => save({ on })} />} />
        {d.on ? <><Text style={[T.h3, { marginVertical: S.sm }]}>{$t("app.screens.GlowDiscovery.ready_at_india_time", "Ready at (India time)")}</Text><View style={wrap}>{d.hours.map(h => <Chip key={h} label={hour(h)} active={d.hour === h} onPress={() => save({ hour: h })} />)}</View>
          <Text style={[T.h3, { marginBottom: S.sm }]}>{$t("app.screens.GlowDiscovery.topics_none_means_all", "Topics (none means all)")}</Text><View style={wrap}>{d.allCategories.map(c => <Chip key={c} label={c} active={d.categories.includes(c)} onPress={() => save({ categories: d.categories.includes(c) ? d.categories.filter(x => x !== c) : [...d.categories, c] })} />)}</View></> : null}</Card>
      {d.on && t.d?.ready ? t.d.items.length ? <>{t.d.items.map(card)}<Card style={{ marginBottom: S.lg }}><Text style={T.h3}>{$t("app.screens.GlowDiscovery.that_s_all_for_today", "That's all for today")}</Text></Card></> : <LoadState empty="Nothing new for your topics today." />
        : d.on ? <LoadState loading={!t.d && !t.err} err={t.err} onRetry={t.load} empty={t.d ? `Ready after ${hour(d.hour)}.` : null} /> : null}</>}
  </Screen>{toast}</View>;
}
