// R62 Creator Growth (owner-approved screens D, E–H, I–M, P, Q): hub, guides (help centre), per-post reach windows,
// audience growth. Each row is OFF until LoopVib turns it on for this mode (Hush/Glow). Reports, never promises; organic and
// paid always apart; counts under 5 people say "fewer than 5"; no age breakdown; where views came from is not measured.
import { useMoneyTop } from '../components/MoneyTop';
import { dateTime } from '../lib/locale';
import { vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { StatStrip, Screen, Header, Card, Row, Btn, Chip, LoadState, Tag } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { C, T, S } from '../theme/tokens';
import { useNavigation } from '@react-navigation/native';
import { call, online, useSession } from '../lib/api';
import { IN_STATES } from '../lib/india';
import { useConfig } from '../lib/config';
import { OpeningCard, stayedLabel, type OpeningResult } from '../components/OpeningCard';
import { SectionCertificate, useGuideDone } from './GuideDone';
import { visibleSections, sectionOn, WINDOWS, showCount, sameAge, more, type WinRow, type Win } from '../lib/creatorGrowth';
const useMode = (route: any): 'hush' | 'glow' => (route?.params?.mode === 'hush' ? 'hush' : 'glow');
// Two plain selectors: a selector that builds a new object each time re-renders forever (React #185 on Creator Growth and Guides).
const useCfg = () => { const features = useConfig(x => x.cfg.features as Record<string, unknown>); const defaults = useConfig(x => (x.cfg as any).defaults); return { features, defaults }; };
const Off = ({ title, of }: { title: string; of?: string[] }) => <Screen><Header title={title} /><OffNote text={$t("app.screens.CreatorGrowth.this_is_turned_off_by_vibeloop", "This is turned off by LoopVib.")} of={of} /></Screen>;

export function CreatorGrowth({ navigation, route }: any) {
  const mode = useMode(route); const cfg = useCfg(); const rows = visibleSections(cfg, mode); const [g, setG] = useState<any>(null); const loop = useMoneyTop();
  useEffect(() => { if (rows.length && online()) call<any>('GET', '/me/growth?days=7').then(setG).catch(() => setG(null)); }, [rows.length]);
  if (!rows.length) return <Off title={$t("app.screens.CreatorGrowth.creator_growth", "Creator Growth")} of={['creatorGrowth']} />;
  const net = (g?.followers ?? []).reduce((a: number, x: any) => a + (typeof x.net === 'number' ? x.net : 0), 0);
  return <Screen><View testID="creator-growth"><Header title={$t("app.screens.CreatorGrowth.creator_growth", "Creator Growth")} sub={$t("app.screens.CreatorGrowth.learn_check_what_s_working_grow_a_real_a", "Learn, check what's working, grow a real audience.")} />
    {g && loop ? <StatStrip style={{ marginBottom: S.md }} items={[{ label: $t("app.screens.CreatorGrowth.reach_last_7_days", "reach, last 7 days"), value: showCount(g.reach7d) }, { label: $t("app.screens.CreatorGrowth.followers_last_7_days", "followers, last 7 days"), value: net > 0 ? `+${net}` : String(net) }]} /> : g ? <View style={{ flexDirection: 'row', gap: S.sm, marginBottom: S.md }}>
      <Card style={{ flex: 1 }}><Text style={T.h2}>{showCount(g.reach7d)}</Text><Text style={T.small}>{$t("app.screens.CreatorGrowth.reach_last_7_days", "reach, last 7 days")}</Text></Card>
      <Card style={{ flex: 1 }}><Text style={T.h2}>{net > 0 ? `+${net}` : net}</Text><Text style={T.small}>{$t("app.screens.CreatorGrowth.followers_last_7_days", "followers, last 7 days")}</Text></Card></View> : null}
    <Card>{rows.map(r => <Row key={r.key} title={r.title} onPress={() => navigation.navigate(r.route, { ...r.params, mode })} />)}</Card>
  </View></Screen>;
}

export function GuideList({ navigation, route }: any) {
  const mode = useMode(route); const section = String(route?.params?.section ?? 'learningCentre'); const cfg = useCfg();
  const key = ({ growth: 'learningCentre', video: 'videoGuide', captions: 'captionGuide', algorithm: 'algorithmGuide', ads: 'adsGuide' } as Record<string, string>)[section] ?? 'learningCentre';
  const on = sectionOn(cfg, mode, key); const [items, setItems] = useState<any[] | null>(null); const [err, setErr] = useState(''); const marks = useGuideDone(mode);
  const load = () => { if (!on || !online()) return; setErr(''); call<any>('GET', `/learn/guides?module=${mode}&section=${section}`).then(r => setItems(r?.items ?? [])).catch(e => setErr(e?.message ?? 'Could not load')); }; useEffect(load, [on, mode, section]);
  if (!on) return <Off title={$t("app.screens.CreatorGrowth.guides", "Guides")} of={['creatorGrowth', key]} />;
  return <Screen><View testID="guide-list"><Header title={$t("app.screens.CreatorGrowth.guides", "Guides")} sub={$t("app.screens.CreatorGrowth.written_by_the_vibeloop_team", "Written by the LoopVib team")} />
    {err ? <LoadState err={err} onRetry={load} /> : null}
    {items && !items.length ? <LoadState empty={$t("app.screens.CreatorGrowth.no_guides_here_yet", "No guides here yet.")} /> : null}
    <SectionCertificate section={marks.d?.sections.find(s => s.key === key)} mode={mode} />
    {(items ?? []).map(i => <Card key={i.slug} style={{ marginBottom: S.sm }} onPress={() => navigation.navigate('HelpArticle', { slug: i.slug, module: mode })}><Text style={T.h3}>{i.title}</Text>{marks.d && i.slug in marks.d.done ? <Tag label={$t('app.screens.GuideDone.done_tag', 'Finished')} color={C.ink} bg={C.lime} /> : null}<Text style={T.small}>{i.summary}{i.minutes ? ` · ${i.minutes} min` : ''}</Text></Card>)}
  </View></Screen>;
}

/** No post chosen yet: the person's own newest posts, one tap to the numbers of each. */
function PickPost({ mode, against }: { mode: 'hush' | 'glow'; against?: string }) {
  const navigation = useNavigation<any>(); const me = useSession(x => x.activeId); const [own, setOwn] = useState<{ id: string; text?: string; at: number; mediaKind?: string | null }[] | null>(null); const [err, setErr] = useState('');
  const load = () => { if (!me || !online()) return; setErr(''); call<any>('GET', `/users/${encodeURIComponent(me)}/posts`).then(r => setOwn(r.items ?? [])).catch(e => setErr(e?.message ?? 'Could not load')); }; useEffect(load, [me]);
  const day = (at: number) => dateTime(at, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
  const kind = (k?: string | null) => (k === 'video' ? $t("app.components.SaveMedia.video", "Video") : k === 'image' ? $t("app.components.SaveMedia.photo", "Photo") : $t("app.screens.CreatorLearn.drop", "Drop"));
  return <Screen><Header title={$t("app.screens.CreatorGrowth.analytics", "Analytics")} sub={against ? $t("app.screens.CreatorGrowth.pick_other", "Choose the post to compare with") : $t("app.screens.CreatorGrowth.pick_post", "Choose a post to see its numbers")} />
    {err ? <LoadState err={err} onRetry={load} /> : null}
    {own && !own.length ? <LoadState empty={$t("app.screens.CreatorGrowth.no_posts", "You haven't posted yet.")} {...nextStep({ route: 'NewPost', params: { mode: 'post' }, title: $t('app.next.post', 'Make a post') })} /> : null}
    {own?.length ? <Card>{own.filter(p => p.id !== against).slice(0, 20).map(p => <Row key={p.id} icon="chart" title={(p.text ?? '').split('\n')[0].slice(0, 60) || kind(p.mediaKind)} sub={day(p.at)} onPress={() => against ? navigation.replace('ReachWindows', { postId: against, other: p.id, mode }) : navigation.push('ReachWindows', { postId: p.id, mode })} />)}</Card> : null}
  </Screen>;
}

/** Two of the person's own posts side by side, at the same age (features.comparePosts, OFF). The numbers are the ones Analytics shows for each. */
function TwoPosts({ ids }: { ids: [string, string] }) {
  const me = useSession(x => x.activeId); const [d, setD] = useState<WinRow[][] | null>(null); const [names, setNames] = useState<Record<string, string>>({}); const [w, setW] = useState<Win | null>(null); const [err, setErr] = useState(''); const [start, setStart] = useState<(number | undefined)[]>([]); const [nth, setNth] = useState(0);
  useEffect(() => { if (!online()) return; let live = true;
    Promise.all(ids.map(i => call<{ windows: WinRow[]; opening?: OpeningResult }>('GET', `/posts/${encodeURIComponent(i)}/insights`))).then(r => { if (live) { const x = r.map(y => y.windows); setD(x); setStart(r.map(y => y.opening?.stayed)); setW(sameAge(x[0], x[1])); } }).catch(e => { if (live) setErr(e?.message ?? 'Could not load'); });
    if (me) call<any>('GET', `/users/${encodeURIComponent(me)}/posts`).then(r => { if (live) setNames(Object.fromEntries((r.items ?? []).map((p: any) => [p.id, (p.text ?? '').split('\n')[0].slice(0, 40)]))); }).catch(() => undefined);
    return () => { live = false; }; }, [ids[0], ids[1], me, nth]);
  const at = (i: 0 | 1) => d?.[i].find(x => x.label === w); const a = at(0), b = at(1); const both = WINDOWS.filter(x => d?.every(y => y.some(r => r.label === x && r.reached)));
  const cell = (v: any, win: boolean) => <Text style={[T.body, { flex: 1, textAlign: 'right', fontWeight: win ? '800' : '400' }]}>{showCount(v)}</Text>;
  const line = (l: string, x: any, y: any) => { const m = more(x, y); return <View style={{ flexDirection: 'row', gap: 8, paddingVertical: vsp(6) }}><Text style={[T.body, { flex: 1.3 }]}>{l}</Text>{cell(x, m === 'a')}{cell(y, m === 'b')}</View>; };
  const name = (i: 0 | 1) => names[ids[i]] || `${$t("app.screens.CreatorGrowth.post_n", "Post")} ${i + 1}`;
  return <Screen><View testID="two-posts"><Header title={$t("app.screens.CreatorGrowth.compare", "Compare two posts")} sub={$t("app.screens.CreatorGrowth.compare_sub", "Both at the same age")} />
    {err ? <LoadState err={err} onRetry={() => { setErr(''); setNth(n => n + 1); }} /> : null}
    {d && !w ? <Text style={T.small}>{$t("app.screens.CreatorGrowth.too_new", "One of these posts is too new. Look again 15 minutes after it was posted.")}</Text> : null}
    {both.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>{both.map(x => <Chip key={x} label={x} active={w === x} onPress={() => setW(x)} />)}</View> : null}
    {a && b ? <Card><View style={{ flexDirection: 'row', gap: 8, paddingBottom: vsp(6) }}><View style={{ flex: 1.3 }} />{([0, 1] as const).map(i => <Text key={i} numberOfLines={2} style={[T.small, { flex: 1, textAlign: 'right' }]}>{name(i)}</Text>)}</View>
      {line($t("app.screens.CreatorGrowth.reach_people", "Reach"), a.total?.reach, b.total?.reach)}{line($t("app.screens.CreatorGrowth.organic", "Without a boost"), a.organic?.reach, b.organic?.reach)}{line($t("app.screens.CreatorGrowth.paid", "With a boost"), a.paid?.reach, b.paid?.reach)}
      {line($t("app.screens.CreatorGrowth.engagement", "Comments and reactions"), a.total?.engagement, b.total?.engagement)}{line($t("app.screens.CreatorGrowth.saves", "Saves"), a.total?.saves, b.total?.saves)}{line($t("app.screens.CreatorGrowth.new_followers", "New followers"), a.followsAfterView, b.followsAfterView)}
      {start[0] !== undefined && start[1] !== undefined ? <View style={{ flexDirection: 'row', gap: 8, paddingVertical: vsp(6) }}><Text style={[T.body, { flex: 1.3 }]}>{stayedLabel()}</Text>{start.map((x, i) => <Text key={i} style={[T.body, { flex: 1, textAlign: 'right', fontWeight: (x ?? 0) > (start[1 - i] ?? 0) ? '800' : '400' }]}>{x}%</Text>)}</View> : null}</Card> : null}
    <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.CreatorGrowth.compare_note", "Counts under 5 people show as “fewer than 5”. Two posts are too few to say why one did better.")}</Text>
  </View></Screen>;
}

export function ReachWindows({ route }: any) {
  const navigation = useNavigation<any>(); const canCompare = useConfig(x => (x.cfg.features as any).comparePosts === true); const other = String(route?.params?.other ?? '');
  const mode = useMode(route); const cfg = useCfg(); const on = sectionOn(cfg, mode, 'creatorAnalytics'); const pid = String(route?.params?.postId ?? '');
  const [d, setD] = useState<{ windows: WinRow[]; method?: string; opening?: OpeningResult } | null>(null); const [w, setW] = useState<Win>('3h'); const [err, setErr] = useState(''); const [site, setSite] = useState<number | null>(null);      // opened on the website without signing in: only when the server counts it
  useEffect(() => { setSite(null); if (on && pid && online()) call<any>('GET', `/posts/${encodeURIComponent(pid)}/web-views`).then(x => setSite(x?.on === true ? Number(x.webViews) || 0 : null)).catch(() => undefined); }, [on, pid]);
  const moodOn = useConfig(x => (x.cfg.features as any).commentMood === true); const [cm, setCm] = useState<{ good: number; bad: number; neutral: number; total: number } | null>(null);   // owner 21 Dec: comment mood, own post only
  useEffect(() => { setCm(null); if (on && moodOn && pid && online()) call<any>('GET', `/me/posts/${encodeURIComponent(pid)}/comment-mood`).then(setCm).catch(() => undefined); }, [on, moodOn, pid]);
  const load = () => { if (!on || !pid || !online()) return; setErr(''); call<any>('GET', `/posts/${encodeURIComponent(pid)}/insights`).then(setD).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(load, [on, pid]);
  if (!on) return <Off title={$t("app.screens.CreatorGrowth.analytics", "Analytics")} of={['creatorGrowth', 'creatorAnalytics']} />;
  if (!pid) return <PickPost mode={mode} />;
  if (canCompare && route?.params?.compare === true) return <PickPost mode={mode} against={pid} />;
  if (canCompare && other) return <TwoPosts ids={[pid, other]} />;
  const row = d?.windows.find(x => x.label === w);
  const line = (l: string, a: any, b: any) => <View style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: vsp(6) }}><Text style={T.body}>{l}</Text><Text style={T.body}>{showCount(a)}{b !== undefined ? ` · ${showCount(b)}` : ''}</Text></View>;
  return <Screen><View testID="reach-windows"><Header title={$t("app.screens.CreatorGrowth.analytics", "Analytics")} sub={$t("app.screens.CreatorGrowth.reports_not_delivery_promises", "Reports, not delivery promises")} />
    {err || !d ? <LoadState loading={!err} err={err} onRetry={load} offline={!online()} /> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>{WINDOWS.map(x => <Chip key={x} label={x} active={w === x} onPress={() => setW(x)} />)}</View>
    {d?.opening ? <OpeningCard o={d.opening} /> : null}
    {cm && cm.total ? <Card style={{ marginBottom: S.sm }}><Text style={T.h3}>{$t("app.screens.CreatorGrowth.comment_mood", "Comment mood")}</Text>{line($t("app.screens.CreatorGrowth.mood_good", "Warm"), cm.good, undefined)}{line($t("app.screens.CreatorGrowth.mood_bad", "Harsh"), cm.bad, undefined)}{line($t("app.screens.CreatorGrowth.mood_neutral", "Neutral"), cm.neutral, undefined)}<Text style={T.small}>{$t("app.screens.CreatorGrowth.mood_how", "Counted from common words in English, Hindi and Tamil: a guide, not a judgement.")}</Text></Card> : null}
    {site !== null ? <Card style={{ marginBottom: S.sm }}>{line($t("app.screens.CreatorGrowth.website_views", "Opened on the website, all time"), site, undefined)}</Card> : null}
    {row && !row.reached ? <Text style={T.small}>{$t("app.screens.CreatorGrowth.not_yet_this_window_hasn_t_passed_since_", "Not yet — this window hasn't passed since you posted.")}</Text> : null}
    {row && row.reached ? <><Card>{line('Reach (people, both)', row.total?.reach, undefined)}{line('Organic reach', row.organic?.reach, undefined)}{line('Paid reach (Boost)', row.paid?.reach, undefined)}
      {line('Engagement · saves', row.total?.engagement, row.total?.saves)}{line('New followers after viewing', row.followsAfterView, undefined)}</Card>
      {row.sources && Object.keys(row.sources).length ? <Card style={{ marginTop: S.sm }}><Text style={T.h3}>{$t("app.screens.CreatorGrowth.where_views_came_from", "Where views came from")}</Text>{Object.entries(row.sources).map(([k, v]) => line(({ feed: 'Feed', flicks: 'Videos', profile: 'Profile', search: 'Search', share: 'Shared', other: 'Other' } as Record<string, string>)[k] ?? k, v, undefined))}</Card> : null}
      {row.states && Object.keys(row.states).length ? <Card style={{ marginTop: S.sm }}><Text style={T.h3}>{$t("app.screens.CreatorGrowth.states", "States")}</Text>{Object.entries(row.states).map(([k, v]) => line(IN_STATES.find(x => x.code === k)?.name ?? k, v, undefined))}</Card> : null}</> : null}
    {canCompare && d ? <Btn small kind="ghost" icon="chart" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t("app.screens.CreatorGrowth.compare_with", "Compare with another post")} onPress={() => navigation.push('ReachWindows', { postId: pid, compare: true, mode })} /> : null}
    <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.CreatorGrowth.counts_under_5_people_show_as_fewer_than", "Counts under 5 people show as “fewer than 5”. Shares aren't counted per window. States show only with 5+ people.")}{row?.sameAsEarlier ? ' Few new people since the last window, so the numbers stay as before.' : ''}</Text>
  </View></Screen>;
}

export function AudienceGrowth({ route }: any) {
  const mode = useMode(route); const cfg = useCfg(); const on = sectionOn(cfg, mode, 'audienceGrowth'); const [q, setQ] = useState<any>(null); const [sent, setSent] = useState(false); const [err, setErr] = useState('');
  const load = () => { if (!on || !online()) return; setErr(''); call<any>('GET', '/me/audience/quality').then(setQ).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(load, [on]);
  if (!on) return <Off title={$t("app.screens.CreatorGrowth.audience_growth", "Audience growth")} of={['creatorGrowth', 'audienceGrowth']} />;
  return <Screen><View testID="audience-growth"><Header title={$t("app.screens.CreatorGrowth.audience_growth", "Audience growth")} sub={$t("app.screens.CreatorGrowth.grow_real_followers_a_person_reviews_any", "Grow real followers. A person reviews anything suspicious; nobody is removed automatically.")} />
    {!q ? <LoadState loading={!err} err={err} onRetry={load} offline={!online()} /> : err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
    {q ? <Card><Text style={T.h3}>{$t("app.screens.CreatorGrowth.audience", "Audience:")} {q.band ?? '—'}</Text>{q.unusual != null ? <Text style={T.small}>{showCount(q.unusual)} {$t("app.screens.CreatorGrowth.accounts_look_unusual", "accounts look unusual")}</Text> : null}<Text style={T.small}>{$t("app.screens.CreatorGrowth.review", "Review:")} {q.reviewState ?? 'none'}{q.method ? ` · ${q.method}` : ''}</Text>
      {!sent && q.reviewState !== 'requested' ? <Btn small kind="ghost" title={$t("app.screens.CreatorGrowth.ask_for_a_human_review", "Ask for a human review")} onPress={() => call('POST', '/me/audience/review-request').then(() => setSent(true)).catch(e => setErr(e?.status === 429 ? 'You can ask again later' : e?.message ?? 'Not sent'))} style={{ marginTop: S.sm }} /> : <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.CreatorGrowth.review_requested", "Review requested.")}</Text>}</Card> : null}
  </View></Screen>;
}
