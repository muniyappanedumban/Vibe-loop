// R62 Creator Growth (owner-approved screens D, E–H, I–M, P, Q): hub, guides (help centre), per-post reach windows,
// audience growth. Each row is OFF until VibeLoop turns it on for this mode (Hush/Glow). Reports, never promises; organic and
// paid always apart; counts under 5 people say "fewer than 5"; no age breakdown; where views came from is not measured.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { Screen, Header, Card, Row, Btn, Chip } from '../components/UI';
import { C, T, S } from '../theme/tokens';
import { call, online } from '../lib/api';
import { useConfig } from '../lib/config';
import { visibleSections, sectionOn, WINDOWS, showCount, type WinRow, type Win } from '../lib/creatorGrowth';
const useMode = (route: any): 'hush' | 'glow' => (route?.params?.mode === 'hush' ? 'hush' : 'glow');
const useCfg = () => useConfig(x => ({ features: x.cfg.features as Record<string, unknown>, defaults: (x.cfg as any).defaults }));
const Off = ({ title }: { title: string }) => <Screen><Header title={title} /><Text style={T.small}>This is turned off by VibeLoop.</Text></Screen>;

export function CreatorGrowth({ navigation, route }: any) {
  const mode = useMode(route); const cfg = useCfg(); const rows = visibleSections(cfg, mode); const [g, setG] = useState<any>(null);
  useEffect(() => { if (rows.length && online()) call<any>('GET', '/me/growth?days=7').then(setG).catch(() => setG(null)); }, [rows.length]);
  if (!rows.length) return <Off title="Creator Growth" />;
  const net = (g?.followers ?? []).reduce((a: number, x: any) => a + (typeof x.net === 'number' ? x.net : 0), 0);
  return <Screen><View testID="creator-growth"><Header title="Creator Growth" sub="Learn, check what's working, grow a real audience." />
    {g ? <View style={{ flexDirection: 'row', gap: S.sm, marginBottom: S.md }}>
      <Card style={{ flex: 1 }}><Text style={T.h2}>{showCount(g.reach7d)}</Text><Text style={T.small}>reach, last 7 days</Text></Card>
      <Card style={{ flex: 1 }}><Text style={T.h2}>{net >= 0 ? `+${net}` : net}</Text><Text style={T.small}>followers, last 7 days</Text></Card></View> : null}
    <Card>{rows.map(r => <Row key={r.key} title={r.title} onPress={() => navigation.navigate(r.route, { ...r.params, mode })} />)}</Card>
    <Text style={[T.small, { marginTop: S.sm }]}>A row shows only when VibeLoop turned it on for {mode === 'hush' ? 'Hush' : 'Glow'}.</Text>
  </View></Screen>;
}

export function GuideList({ navigation, route }: any) {
  const mode = useMode(route); const section = String(route?.params?.section ?? 'learningCentre'); const cfg = useCfg();
  const key = ({ growth: 'learningCentre', video: 'videoGuide', captions: 'captionGuide', algorithm: 'algorithmGuide', ads: 'adsGuide' } as Record<string, string>)[section] ?? 'learningCentre';
  const on = sectionOn(cfg, mode, key); const [items, setItems] = useState<any[] | null>(null); const [err, setErr] = useState('');
  useEffect(() => { if (on && online()) call<any>('GET', `/learn/guides?module=${mode}&section=${section}`).then(r => setItems(r?.items ?? [])).catch(e => setErr(e?.message ?? 'Could not load')); }, [on, mode, section]);
  if (!on) return <Off title="Guides" />;
  return <Screen><View testID="guide-list"><Header title="Guides" sub="Written by the VibeLoop team" />
    {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
    {items && !items.length ? <Text style={T.small}>No guides here yet.</Text> : null}
    {(items ?? []).map(i => <Card key={i.slug} style={{ marginBottom: S.sm }} onPress={() => navigation.navigate('HelpArticle', { slug: i.slug, module: mode })}><Text style={T.h3}>{i.title}</Text><Text style={T.small}>{i.summary}{i.minutes ? ` · ${i.minutes} min` : ''}</Text></Card>)}
  </View></Screen>;
}

export function ReachWindows({ route }: any) {
  const mode = useMode(route); const cfg = useCfg(); const on = sectionOn(cfg, mode, 'creatorAnalytics'); const pid = String(route?.params?.postId ?? '');
  const [d, setD] = useState<{ windows: WinRow[]; method?: string } | null>(null); const [w, setW] = useState<Win>('3h'); const [err, setErr] = useState('');
  useEffect(() => { if (on && pid && online()) call<any>('GET', `/posts/${encodeURIComponent(pid)}/insights`).then(setD).catch(e => setErr(e?.message ?? 'Could not load')); }, [on, pid]);
  if (!on) return <Off title="Analytics" />;
  if (!pid) return <Screen><Header title="Analytics" /><Text style={T.small}>Open a Drop of yours and choose “Analytics”.</Text></Screen>;
  const row = d?.windows.find(x => x.label === w);
  const line = (l: string, a: any, b: any) => <View style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 6 }}><Text style={T.body}>{l}</Text><Text style={T.body}>{showCount(a)}{b !== undefined ? ` · ${showCount(b)}` : ''}</Text></View>;
  return <Screen><View testID="reach-windows"><Header title="Analytics" sub="Reports, not delivery promises" />
    {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>{WINDOWS.map(x => <Chip key={x} label={x} active={w === x} onPress={() => setW(x)} />)}</View>
    {row && !row.reached ? <Text style={T.small}>Not yet — this window hasn't passed since you posted.</Text> : null}
    {row && row.reached ? <><Card>{line('Reach (people, both)', row.total?.reach, undefined)}{line('Organic reach', row.organic?.reach, undefined)}{line('Paid reach (Boost)', row.paid?.reach, undefined)}
      {line('Engagement · saves', row.total?.engagement, row.total?.saves)}{line('New followers after viewing', row.followsAfterView, undefined)}</Card>
      {row.sources ? <Card style={{ marginTop: S.sm }}><Text style={T.h3}>Where views came from</Text>{Object.entries(row.sources).map(([k, v]) => line(({ feed: 'Feed', flicks: 'Flicks', profile: 'Profile', search: 'Search', share: 'Shared', other: 'Other' } as Record<string, string>)[k] ?? k, v, undefined))}</Card> : null}
      {row.states ? <Card style={{ marginTop: S.sm }}><Text style={T.h3}>States</Text>{Object.entries(row.states).map(([k, v]) => line(k, v, undefined))}</Card> : null}</> : null}
    <Text style={[T.small, { marginTop: S.sm }]}>Counts under 5 people show as “fewer than 5”. Shares aren't counted per window. States show only with 5+ people.{row?.sameAsEarlier ? ' Few new people since the last window, so the numbers stay as before.' : ''}</Text>
  </View></Screen>;
}

export function AudienceGrowth({ route }: any) {
  const mode = useMode(route); const cfg = useCfg(); const on = sectionOn(cfg, mode, 'audienceGrowth'); const [q, setQ] = useState<any>(null); const [sent, setSent] = useState(false); const [err, setErr] = useState('');
  useEffect(() => { if (on && online()) call<any>('GET', '/me/audience/quality').then(setQ).catch(e => setErr(e?.message ?? 'Could not load')); }, [on]);
  if (!on) return <Off title="Audience growth" />;
  return <Screen><View testID="audience-growth"><Header title="Audience growth" sub="Grow real followers. A person reviews anything suspicious; nobody is removed automatically." />
    {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
    {q ? <Card><Text style={T.h3}>Audience: {q.band ?? '—'}</Text>{q.unusual != null ? <Text style={T.small}>{showCount(q.unusual)} accounts look unusual</Text> : null}<Text style={T.small}>Review: {q.reviewState ?? 'none'}{q.method ? ` · ${q.method}` : ''}</Text>
      {!sent && q.reviewState !== 'requested' ? <Btn small kind="ghost" title="Ask for a human review" onPress={() => call('POST', '/me/audience/review-request').then(() => setSent(true)).catch(e => setErr(e?.status === 429 ? 'You can ask again later' : e?.message ?? 'Not sent'))} style={{ marginTop: S.sm }} /> : <Text style={[T.small, { marginTop: S.sm }]}>Review requested.</Text>}</Card> : null}
  </View></Screen>;
}
