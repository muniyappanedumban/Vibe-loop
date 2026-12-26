// Creator tools, part 3 (backend/app/routes_creator_tools.py, switch creatorTools, OFF): a planner, what works, a series as others see it,
// and what one Drop says about itself. All from your own data, no AI.
import { LANG_NAMES, t as $t, useConfig } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Section, Toggle, useToast } from '../components/UI';
import { withParams } from '../components/RouteGuard';
import { call } from '../lib/api';
import { useGet } from '../lib/useGet';
import { useSkyline } from '../theme/skylineHooks';
import { SkylinePills } from '../components/SkylinePills';
import { showIsoDate, toIsoDate } from '../lib/whenField';
import { date as fmtDate } from '../lib/locale';

type Drop = { id: string; text: string };
const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8 } as const;
const left = { alignSelf: 'flex-start', marginTop: 8 } as const;
const name = (p?: { text?: string }) => (p?.text ?? '').split('\n')[0].slice(0, 60) || $t("app.screens.CreatorLearn.drop", "Drop");
/** One action at a time; what went wrong is said on the screen. */
function useAct() {
  const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const act = async (f: () => Promise<unknown>, done?: string) => { if (busy) return false; setBusy(true);
    try { await f(); if (done) show(done); return true; } catch (e: any) { show(e?.message ?? $t("app.screens.CreatorLearn.wrong", "Something went wrong"), 'err'); return false; } finally { setBusy(false); } };
  return { busy, act, toast };
}

/** The rows of these pages on the Creator tools page. */
export function LearnRows({ navigation }: any) {
  const memory = useConfig(s => (s.cfg.features as any).creatorMemory === true);
  return <>{memory ? <Row icon="bulb" title={$t("app.screens.CreatorMemory.title", "What worked for me")} sub={$t("app.screens.CreatorMemory.sub", "Your own notes. Only you see them")} onPress={() => navigation.navigate('CreatorMemory')} /> : null}<Row icon="calendar" title={$t("app.screens.CreatorLearn.planner", "Planner")} sub={$t("app.screens.CreatorLearn.planner_sub", "Dates for the kinds of Drops that work for you")} onPress={() => navigation.navigate('CreatorPlan', { tab: 'dates' })} />
    <Row icon="chart" title={$t("app.screens.CreatorLearn.learn", "What works")} sub={$t("app.screens.CreatorLearn.learn_sub", "Best openings, languages, festivals and partners")} onPress={() => navigation.navigate('CreatorLearn')} /></>;
}

export const SeriesView = withParams(SeriesViewScreen, ['id'], 'Series');
function SeriesViewScreen({ navigation, route }: any) {
  const { d, err, load } = useGet<{ title: string; episodes: Drop[] }>(`/series/${encodeURIComponent(route.params.id)}`);
  return <Screen><Header title={d?.title ?? $t("app.screens.CreatorLearn.series", "Series")} />
    {d?.episodes.length ? <Card>{d.episodes.map((p, i) => <Row key={p.id} title={`${i + 1}. ${name(p)}`} onPress={() => navigation.navigate('PostDetail', { id: p.id })} />)}</Card>
      : <LoadState loading={!d && !err} err={err} onRetry={load} empty={$t("app.screens.CreatorLearn.no_episodes", "No Drops in this series yet.")} />}
  </Screen>;
}

type Plan = { items: { id: string; date: string; format: string; title: string }[] };
export function CreatorPlanner() {
  const { busy, act, toast } = useAct();
  return <View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.CreatorLearn.planner", "Planner")} sub={$t("app.screens.CreatorLearn.planner_sub", "Dates for the kinds of Drops that work for you")} />
    <PlannerDates busy={busy} act={act} /></Screen>{toast}</View>;
}
/** The dates themselves: the Dates tab of Planning, and the page above for its old address. */
export function PlannerDates({ busy, act }: { busy: boolean; act: (f: () => Promise<unknown>, done?: string) => Promise<unknown> }) {
  const cal = useGet<Plan>('/me/calendar'); const fm = useGet<{ proven: string[] }>('/me/proven-formats');
  const sky = useSkyline('glow');      // R190 Skyline: formats as pills; null (switch OFF) = today's chips
  const [date, setDate] = useState(''); const [title, setTitle] = useState(''); const [format, setFormat] = useState<string | null>(null); const iso = toIsoDate(date);
  const add = () => act(async () => { await call('POST', '/me/calendar', { date: iso, title: title.trim(), format }); setDate(''); setTitle(''); await cal.load(); });
  return <>
    {fm.d?.proven.length ? <Card style={{ marginBottom: S.md }}>
      <Field label={$t("app.screens.CreatorLearn.date", "Date (DD-MM-YYYY)")} value={date} onChangeText={setDate} maxLength={10} placeholder="24-12-2026" />
      <Field label={$t("app.screens.CreatorLearn.about", "What it's about")} value={title} onChangeText={setTitle} maxLength={80} />
      {sky ? <SkylinePills sky={sky} options={fm.d.proven.map(f => ({ key: f, label: f }))} value={format ?? ''} onChange={setFormat} /> : <View style={wrap}>{fm.d.proven.map(f => <Chip key={f} label={f} active={format === f} onPress={() => setFormat(f)} />)}</View>}
      <Btn small icon="plus" title={$t("app.screens.CreatorLearn.add", "Add")} disabled={busy || !iso || !format} onPress={add} style={left} /></Card>
      : <LoadState loading={!fm.d && !fm.err} err={fm.err} onRetry={fm.load} empty={$t("app.screens.CreatorLearn.no_formats", "Post at least two Drops of one kind first. Then you can plan more of the kinds people like.")} />}
    {cal.d?.items.length ? <Card>{cal.d.items.map(x => <Row key={x.id} icon="calendar" title={x.title || x.format} sub={`${showIsoDate(x.date)} · ${x.format}`}
      right={<Btn small kind="ghost" title={$t("app.screens.CreatorLearn.remove", "Remove")} disabled={busy} onPress={() => act(async () => { await call('DELETE', `/me/calendar/${x.id}`); await cal.load(); })} />} />)}</Card>
      : <LoadState loading={!cal.d && !cal.err} err={cal.err} onRetry={cal.load} empty={$t("app.screens.CreatorLearn.no_plans", "Nothing planned yet.")} />}
  </>;
}

const script = (k: string) => (k === 'latin' ? $t("app.screens.CreatorLearn.latin", "English letters") : LANG_NAMES[k] ?? k);
export function CreatorLearn({ navigation }: any) {
  const open = useGet<{ items: { postId: string; hook: string; at?: number; engagement: number }[] }>('/me/best-openings'); const lang = useGet<{ overall: Record<string, number> }>('/me/audience-languages');
  const fest = useGet<{ festivals: Record<string, { postId: string; at: number; text: string }[]> }>('/me/festival-memory'); const team = useGet<{ items: { partner: string; drops: number; last: number }[] }>('/me/collab-memory');
  const langs = Object.entries(lang.d?.overall ?? {}).sort((a, b) => b[1] - a[1]); const fests = Object.entries(fest.d?.festivals ?? {}); const all = [open, lang, fest, team]; const bad = all.find(x => x.err);
  const none = all.every(x => x.d) && !open.d!.items.length && !langs.length && !fests.length && !team.d!.items.length;
  return <Screen><Header title={$t("app.screens.CreatorLearn.learn", "What works")} sub={$t("app.screens.CreatorLearn.learn_from", "From your own Drops. Only you see this")} />
    {bad || none || !all.some(x => x.d) ? <LoadState loading={!bad && !none} err={bad?.err} onRetry={() => all.forEach(x => { if (x.err) x.load(); })} empty={$t("app.screens.CreatorLearn.no_learn", "Post a few more Drops first.")} /> : null}
    {open.d?.items.length ? <Section title={$t("app.screens.CreatorLearn.openings", "Videos people answered most: watch the first 3 seconds again")}><Card>{open.d.items.map(x => <Row key={x.postId} icon="play" title={x.hook ? name({ text: x.hook }) : `${$t("app.components.SaveMedia.video", "Video")}, ${x.at ? fmtDate(new Date(x.at), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : ''}`} onPress={() => navigation.navigate('PostDetail', { id: x.postId })} />)}</Card></Section> : null}
    {langs.length ? <Section title={$t("app.screens.CreatorLearn.languages", "Scripts people comment in")}><Card>{langs.map(([k, n]) => <Row key={k} icon="globe" title={script(k)} sub={`${n} ${$t("app.screens.CreatorLearn.comments", "comments")}`} />)}</Card></Section> : null}
    {fests.length ? <Section title={$t("app.screens.CreatorLearn.festivals", "Your festival Drops")}><Card>{fests.flatMap(([k, ps]) => ps.map(p => <Row key={k + p.postId} icon="spark" title={name(p)} sub={`#${k} · ${new Date(p.at).getFullYear()}`} onPress={() => navigation.navigate('PostDetail', { id: p.postId })} />))}</Card></Section> : null}
    {team.d?.items.length ? <Section title={$t("app.screens.CreatorLearn.partners", "People you made Drops with")}><Card>{team.d.items.map(x => <Row key={x.partner} icon="users" title={x.partner} sub={`${x.drops} ${$t("app.screens.CreatorLearn.drops_count", "Drops")}`} />)}</Card></Section> : null}
  </Screen>;
}

type Tags = { realVoice: boolean; series: { id: string; title: string } | null; mine: boolean };
/** On a Drop's page: the series it belongs to, and whether its maker says the voice is theirs. The maker can change both. */
export function DropTags({ id, navigation }: any) {
  const on = useConfig(s => s.cfg.features.creatorTools === true); const { d, load } = useGet<Tags>(on ? `/posts/${encodeURIComponent(id)}/creator-tags` : null);
  useEffect(() => navigation.addListener?.('focus', load), [navigation, load]);      // back from Series and voice
  if (!d || !(d.series || d.realVoice || d.mine)) return null;
  return <View style={[wrap, { alignItems: 'center', marginTop: 8, paddingHorizontal: S.xs }]}>
    {d.series ? <Chip icon="layers" label={d.series.title} onPress={() => navigation.navigate('SeriesView', { id: d.series!.id })} /> : null}
    {d.realVoice ? <Text style={T.small}>{$t("app.screens.CreatorLearn.real_voice_tag", "The maker says: my own voice")}</Text> : null}
    {d.mine ? <Btn small kind="ghost" title={$t("app.screens.CreatorLearn.series_and_voice", "Series and voice")} onPress={() => navigation.navigate('DropLabels', { id })} /> : null}</View>;
}

type Series = { id: string; title: string; posts: string[] };
export const DropLabels = withParams(DropLabelsScreen, ['id'], 'Post');
function DropLabelsScreen({ navigation, route }: any) {
  const id: string = route.params.id; const tags = useGet<Tags>(`/posts/${encodeURIComponent(id)}/creator-tags`); const all = useGet<{ items: Series[] }>('/me/series'); const { busy, act, toast } = useAct();
  const bad = tags.err ?? all.err; const voice = $t("app.screens.CreatorLearn.real_voice", "My own voice");
  const speak = (on: boolean) => act(async () => { await call('PUT', `/posts/${encodeURIComponent(id)}/real-voice`, { on }); tags.setD(x => x && ({ ...x, realVoice: on })); });
  const put = (s: Series) => act(async () => { const r = await call<Series>('PUT', `/me/series/${s.id}`, { posts: s.posts.includes(id) ? s.posts.filter(x => x !== id) : [...s.posts, id] }); all.setD(x => x && ({ items: x.items.map(y => (y.id === s.id ? r : y)) })); });
  return <View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.CreatorLearn.series_and_voice", "Series and voice")} />
    {!tags.d || !all.d ? <LoadState loading={!bad} err={bad} onRetry={() => { tags.load(); all.load(); }} /> : <>
      <Card><Row title={voice} sub={$t("app.screens.CreatorLearn.real_voice_sub", "Says on the Drop that the voice is yours")} right={<Toggle label={voice} value={tags.d.realVoice} onChange={v => { speak(v); }} />} /></Card>
      <Section title={$t("app.screens.CreatorLearn.part_of", "Part of a series")}><Card>{all.d.items.length ? <View style={wrap}>{all.d.items.map(s => <Chip key={s.id} label={s.title} active={s.posts.includes(id)} onPress={() => { put(s); }} />)}</View>
        : <Text style={T.small}>{$t("app.screens.CreatorLearn.no_series", "No series yet.")}</Text>}
        <Btn small kind="ghost" title={$t("app.screens.CreatorLearn.your_series", "Your series")} disabled={busy} onPress={() => navigation.navigate('CreatorPlan', { tab: 'series' })} style={left} /></Card></Section></>}
  </Screen>{toast}</View>;
}
