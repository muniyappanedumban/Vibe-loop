// R62 Creator Growth (owner-approved screens D, E–H, I–M, P, Q): hub, guides (help centre), per-post reach windows,
// audience growth. Each row is OFF until LoopVib turns it on for this mode (Hush/Glow). Reports, never promises; organic and
// paid always apart; counts under 5 people say "fewer than 5"; no age breakdown; where views came from is not measured.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { Screen, Header, Card, Row, Btn, Chip } from '../components/UI';
import { C, T, S } from '../theme/tokens';
import { useNavigation } from '@react-navigation/native';
import { call, online, useSession } from '../lib/api';
import { IN_STATES } from '../lib/india';
import { useConfig } from '../lib/config';
import { visibleSections, sectionOn, WINDOWS, showCount, type WinRow, type Win } from '../lib/creatorGrowth';
const useMode = (route: any): 'hush' | 'glow' => (route?.params?.mode === 'hush' ? 'hush' : 'glow');
// Two plain selectors: a selector that builds a new object each time re-renders forever (React #185 on Creator Growth and Guides).
const useCfg = () => { const features = useConfig(x => x.cfg.features as Record<string, unknown>); const defaults = useConfig(x => (x.cfg as any).defaults); return { features, defaults }; };
const Off = ({ title }: { title: string }) => <Screen><Header title={title} /><Text style={T.small}>{$t("app.screens.CreatorGrowth.this_is_turned_off_by_vibeloop", "This is turned off by LoopVib.")}</Text></Screen>;

export function CreatorGrowth({ navigation, route }: any) {
  const mode = useMode(route); const cfg = useCfg(); const rows = visibleSections(cfg, mode); const [g, setG] = useState<any>(null);
  useEffect(() => { if (rows.length && online()) call<any>('GET', '/me/growth?days=7').then(setG).catch(() => setG(null)); }, [rows.length]);
  if (!rows.length) return <Off title={$t("app.screens.CreatorGrowth.creator_growth", "Creator Growth")} />;
  const net = (g?.followers ?? []).reduce((a: number, x: any) => a + (typeof x.net === 'number' ? x.net : 0), 0);
  return <Screen><View testID="creator-growth"><Header title={$t("app.screens.CreatorGrowth.creator_growth", "Creator Growth")} sub={$t("app.screens.CreatorGrowth.learn_check_what_s_working_grow_a_real_a", "Learn, check what's working, grow a real audience.")} />
    {g ? <View style={{ flexDirection: 'row', gap: S.sm, marginBottom: S.md }}>
      <Card style={{ flex: 1 }}><Text style={T.h2}>{showCount(g.reach7d)}</Text><Text style={T.small}>{$t("app.screens.CreatorGrowth.reach_last_7_days", "reach, last 7 days")}</Text></Card>
      <Card style={{ flex: 1 }}><Text style={T.h2}>{net > 0 ? `+${net}` : net}</Text><Text style={T.small}>{$t("app.screens.CreatorGrowth.followers_last_7_days", "followers, last 7 days")}</Text></Card></View> : null}
    <Card>{rows.map(r => <Row key={r.key} title={r.title} onPress={() => navigation.navigate(r.route, { ...r.params, mode })} />)}</Card>
  </View></Screen>;
}

export function GuideList({ navigation, route }: any) {
  const mode = useMode(route); const section = String(route?.params?.section ?? 'learningCentre'); const cfg = useCfg();
  const key = ({ growth: 'learningCentre', video: 'videoGuide', captions: 'captionGuide', algorithm: 'algorithmGuide', ads: 'adsGuide' } as Record<string, string>)[section] ?? 'learningCentre';
  const on = sectionOn(cfg, mode, key); const [items, setItems] = useState<any[] | null>(null); const [err, setErr] = useState('');
  useEffect(() => { if (on && online()) call<any>('GET', `/learn/guides?module=${mode}&section=${section}`).then(r => setItems(r?.items ?? [])).catch(e => setErr(e?.message ?? 'Could not load')); }, [on, mode, section]);
  if (!on) return <Off title={$t("app.screens.CreatorGrowth.guides", "Guides")} />;
  return <Screen><View testID="guide-list"><Header title={$t("app.screens.CreatorGrowth.guides", "Guides")} sub={$t("app.screens.CreatorGrowth.written_by_the_vibeloop_team", "Written by the LoopVib team")} />
    {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
    {items && !items.length ? <Text style={T.small}>{$t("app.screens.CreatorGrowth.no_guides_here_yet", "No guides here yet.")}</Text> : null}
    {(items ?? []).map(i => <Card key={i.slug} style={{ marginBottom: S.sm }} onPress={() => navigation.navigate('HelpArticle', { slug: i.slug, module: mode })}><Text style={T.h3}>{i.title}</Text><Text style={T.small}>{i.summary}{i.minutes ? ` · ${i.minutes} min` : ''}</Text></Card>)}
  </View></Screen>;
}

/** No post chosen yet: the person's own newest posts, one tap to the numbers of each. */
function PickPost({ mode }: { mode: 'hush' | 'glow' }) {
  const navigation = useNavigation<any>(); const me = useSession(x => x.activeId); const [own, setOwn] = useState<{ id: string; text?: string; at: number; mediaKind?: string | null }[] | null>(null); const [err, setErr] = useState('');
  useEffect(() => { if (me && online()) call<any>('GET', `/users/${encodeURIComponent(me)}/posts`).then(r => setOwn(r.items ?? [])).catch(e => setErr(e?.message ?? 'Could not load')); }, [me]);
  const day = (at: number) => new Date(at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
  const kind = (k?: string | null) => (k === 'video' ? $t("app.components.SaveMedia.video", "Video") : k === 'image' ? $t("app.components.SaveMedia.photo", "Photo") : $t("app.screens.CreatorLearn.drop", "Drop"));
  return <Screen><Header title={$t("app.screens.CreatorGrowth.analytics", "Analytics")} sub={$t("app.screens.CreatorGrowth.pick_post", "Choose a post to see its numbers")} />
    {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
    {own && !own.length ? <Text style={T.small}>{$t("app.screens.CreatorGrowth.no_posts", "You haven't posted yet.")}</Text> : null}
    {own?.length ? <Card>{own.slice(0, 20).map(p => <Row key={p.id} icon="chart" title={(p.text ?? '').split('\n')[0].slice(0, 60) || kind(p.mediaKind)} sub={day(p.at)} onPress={() => navigation.push('ReachWindows', { postId: p.id, mode })} />)}</Card> : null}
  </Screen>;
}

export function ReachWindows({ route }: any) {
  const mode = useMode(route); const cfg = useCfg(); const on = sectionOn(cfg, mode, 'creatorAnalytics'); const pid = String(route?.params?.postId ?? '');
  const [d, setD] = useState<{ windows: WinRow[]; method?: string } | null>(null); const [w, setW] = useState<Win>('3h'); const [err, setErr] = useState(''); const [site, setSite] = useState<number | null>(null);      // opened on the website without signing in: only when the server counts it
  useEffect(() => { setSite(null); if (on && pid && online()) call<any>('GET', `/posts/${encodeURIComponent(pid)}/web-views`).then(x => setSite(x?.on === true ? Number(x.webViews) || 0 : null)).catch(() => undefined); }, [on, pid]);
  useEffect(() => { if (on && pid && online()) call<any>('GET', `/posts/${encodeURIComponent(pid)}/insights`).then(setD).catch(e => setErr(e?.message ?? 'Could not load')); }, [on, pid]);
  if (!on) return <Off title={$t("app.screens.CreatorGrowth.analytics", "Analytics")} />;
  if (!pid) return <PickPost mode={mode} />;
  const row = d?.windows.find(x => x.label === w);
  const line = (l: string, a: any, b: any) => <View style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 6 }}><Text style={T.body}>{l}</Text><Text style={T.body}>{showCount(a)}{b !== undefined ? ` · ${showCount(b)}` : ''}</Text></View>;
  return <Screen><View testID="reach-windows"><Header title={$t("app.screens.CreatorGrowth.analytics", "Analytics")} sub={$t("app.screens.CreatorGrowth.reports_not_delivery_promises", "Reports, not delivery promises")} />
    {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>{WINDOWS.map(x => <Chip key={x} label={x} active={w === x} onPress={() => setW(x)} />)}</View>
    {site !== null ? <Card style={{ marginBottom: S.sm }}>{line($t("app.screens.CreatorGrowth.website_views", "Opened on the website, all time"), site, undefined)}</Card> : null}
    {row && !row.reached ? <Text style={T.small}>{$t("app.screens.CreatorGrowth.not_yet_this_window_hasn_t_passed_since_", "Not yet — this window hasn't passed since you posted.")}</Text> : null}
    {row && row.reached ? <><Card>{line('Reach (people, both)', row.total?.reach, undefined)}{line('Organic reach', row.organic?.reach, undefined)}{line('Paid reach (Boost)', row.paid?.reach, undefined)}
      {line('Engagement · saves', row.total?.engagement, row.total?.saves)}{line('New followers after viewing', row.followsAfterView, undefined)}</Card>
      {row.sources && Object.keys(row.sources).length ? <Card style={{ marginTop: S.sm }}><Text style={T.h3}>{$t("app.screens.CreatorGrowth.where_views_came_from", "Where views came from")}</Text>{Object.entries(row.sources).map(([k, v]) => line(({ feed: 'Feed', flicks: 'Videos', profile: 'Profile', search: 'Search', share: 'Shared', other: 'Other' } as Record<string, string>)[k] ?? k, v, undefined))}</Card> : null}
      {row.states && Object.keys(row.states).length ? <Card style={{ marginTop: S.sm }}><Text style={T.h3}>{$t("app.screens.CreatorGrowth.states", "States")}</Text>{Object.entries(row.states).map(([k, v]) => line(IN_STATES.find(x => x.code === k)?.name ?? k, v, undefined))}</Card> : null}</> : null}
    <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.CreatorGrowth.counts_under_5_people_show_as_fewer_than", "Counts under 5 people show as “fewer than 5”. Shares aren't counted per window. States show only with 5+ people.")}{row?.sameAsEarlier ? ' Few new people since the last window, so the numbers stay as before.' : ''}</Text>
  </View></Screen>;
}

export function AudienceGrowth({ route }: any) {
  const mode = useMode(route); const cfg = useCfg(); const on = sectionOn(cfg, mode, 'audienceGrowth'); const [q, setQ] = useState<any>(null); const [sent, setSent] = useState(false); const [err, setErr] = useState('');
  useEffect(() => { if (on && online()) call<any>('GET', '/me/audience/quality').then(setQ).catch(e => setErr(e?.message ?? 'Could not load')); }, [on]);
  if (!on) return <Off title={$t("app.screens.CreatorGrowth.audience_growth", "Audience growth")} />;
  return <Screen><View testID="audience-growth"><Header title={$t("app.screens.CreatorGrowth.audience_growth", "Audience growth")} sub={$t("app.screens.CreatorGrowth.grow_real_followers_a_person_reviews_any", "Grow real followers. A person reviews anything suspicious; nobody is removed automatically.")} />
    {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
    {q ? <Card><Text style={T.h3}>{$t("app.screens.CreatorGrowth.audience", "Audience:")} {q.band ?? '—'}</Text>{q.unusual != null ? <Text style={T.small}>{showCount(q.unusual)} {$t("app.screens.CreatorGrowth.accounts_look_unusual", "accounts look unusual")}</Text> : null}<Text style={T.small}>{$t("app.screens.CreatorGrowth.review", "Review:")} {q.reviewState ?? 'none'}{q.method ? ` · ${q.method}` : ''}</Text>
      {!sent && q.reviewState !== 'requested' ? <Btn small kind="ghost" title={$t("app.screens.CreatorGrowth.ask_for_a_human_review", "Ask for a human review")} onPress={() => call('POST', '/me/audience/review-request').then(() => setSent(true)).catch(e => setErr(e?.status === 429 ? 'You can ask again later' : e?.message ?? 'Not sent'))} style={{ marginTop: S.sm }} /> : <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.CreatorGrowth.review_requested", "Review requested.")}</Text>}</Card> : null}
  </View></Screen>;
}
