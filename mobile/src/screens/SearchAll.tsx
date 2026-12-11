// R165 / R169 s10: one search over every category (GET /search/all). Switch features.unifiedSearch (OFF): the screen isn't offered without it.
// Each category is a section; a result can be reported (POST /speakup with the target the server names). "Private" keeps no history.
// Marks: the server names a VL_* id per category (vibemarks.json, tab vibeloop6); they are drawn once the shared mark component is in this copy.
import React, { useEffect, useRef, useState } from 'react';
import { Text, TextInput, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { Screen, Header, Card, Chip, Row, useToast } from '../components/UI';
import { C, S, T } from '../theme/tokens';
import { resultRoute } from '../lib/searchRoute';

const K = 'app.screens.SearchAll.';
const TITLES: Record<string, string> = {
  people: 'People', creators: 'Creators', posts: 'Drops', flicks: 'Flicks', blinks: 'Blinks', hashtags: 'Hashtags', groups: 'Groups', hoods: 'Hoods',
  places: 'Places', travel: 'Travel', food: 'Food', stays: 'Stays', events: 'Events', jobs: 'Jobs', ads: 'Sponsored',
  businesses: 'Businesses', products: 'Products', services: 'Services', offers: 'Offers', partnerships: 'Creator partnerships',
};
type Answer = { q: string; results: Record<string, any[]>; failed: string[]; marks?: Record<string, string>; emptyMark?: string; more?: Record<string, boolean> };
type Extra = { items: any[]; page: number; more: boolean };
const LAST_PAGE = 9;      // the server answers pages 0–9

function label(c: string, x: any): { title: string; sub?: string } {
  if (c === 'people' || c === 'creators') return { title: x.name ?? x.handle, sub: x.handle };
  if (c === 'hashtags') return { title: `#${String(x.tag ?? '').replace(/^#/, '')}`, sub: x.posts != null ? `${x.posts}` : undefined };
  if (c === 'businesses') return { title: x.name, sub: x.category };
  if (c === 'offers') return { title: x.text, sub: x.business?.name };
  if (c === 'ads') return { title: x.title, sub: `${$t(K + 'sponsored', 'Sponsored')} · ${x.sponsor ?? ''}` };
  return { title: x.title ?? x.name ?? x.text ?? '', sub: x.area ?? x.place ?? x.category ?? x.kind ?? undefined };
}

export function SearchAll({ navigation }: any) {
  const on = useConfig(s => (s.cfg.features as any).unifiedSearch === true);
  const feats = useConfig(s => s.cfg.features as Record<string, unknown>);
  const [q, setQ] = useState(''); const [priv, setPriv] = useState(false); const [d, setD] = useState<Answer | null>(null); const [err, setErr] = useState('');
  const { toast, show } = useToast();
  // R187: "Show more" for one kind (features.searchPaging, OFF): the next page of that kind only; a result already shown is never shown again.
  const paging = useConfig(s => (s.cfg.features as any).searchPaging === true);
  const [extra, setExtra] = useState<Record<string, Extra>>({}); const [busy, setBusy] = useState('');
  const shownQ = useRef(''); useEffect(() => { setExtra({}); shownQ.current = d?.q ?? ''; }, [d]);
  const showMore = (c: string) => { if (!d || busy) return;
    const page = (extra[c]?.page ?? 0) + 1; if (page > LAST_PAGE) return; const asked = d.q; setBusy(c);
    call<Answer>('GET', `/search/all?q=${encodeURIComponent(d.q)}&cats=${c}&limit=5&page=${page}${priv ? '&private=1' : ''}`)
      // a late answer for an earlier search is dropped
      .then(x => shownQ.current === asked && setExtra(e => { const had = new Set([...(d.results[c] ?? []), ...(e[c]?.items ?? [])].map(i => i.id).filter(Boolean));
        const add = (x.results[c] ?? []).filter(i => !i.id || !had.has(i.id));
        return { ...e, [c]: { items: [...(e[c]?.items ?? []), ...add], page, more: !!x.more?.[c] } }; }))
      .catch(err2 => show(err2.message, 'err')).finally(() => setBusy('')); };
  useEffect(() => {
    const k = q.trim(); if (!on || k.length < 1 || !online()) { setD(null); return; }
    let live = true; const t = setTimeout(() => call<Answer>('GET', `/search/all?q=${encodeURIComponent(k)}&limit=5${priv ? '&private=1' : ''}`)
      .then(x => { if (live) { setD(x); setErr(''); } }).catch(e => { if (live) setErr(e.message); }), 300);
    return () => { live = false; clearTimeout(t); };
  }, [q, priv, on]);
  const [recent, setRecent] = useState<{ q: string }[]>([]); const [trend, setTrend] = useState<{ q: string }[]>([]);
  const loadHome = () => { if (!on || !online()) return;
    call<{ q: string }[]>('GET', '/me/search-history').then(setRecent).catch(() => setRecent([]));
    call<{ q: string }[]>('GET', '/search/trending?limit=8').then(setTrend).catch(() => setTrend([])); };
  useEffect(loadHome, [on]);
  const clearAll = () => call('DELETE', '/me/search-history?module=all').then(() => { setRecent([]); show($t(K + 'cleared', 'Search history cleared')); }).catch(e => show(e.message, 'err'));
  const report = (r: { targetType: string; targetId: string }) => call('POST', '/speakup', { category: 'other', targetType: r.targetType, targetId: r.targetId, details: 'Reported from search' })
    .then(() => show($t(K + 'reported', 'Reported. Staff will look at it.'))).catch(e => show(e.message, 'err'));
  if (!on) return <Screen><Header title={$t(K + 'title', 'Search')} /><Text style={T.small}>{$t(K + 'off', 'Not available yet.')}</Text></Screen>;
  const cats = d ? Object.keys(d.results).filter(c => d.results[c]?.length) : [];
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t(K + 'title', 'Search')} />
      <TextInput value={q} onChangeText={setQ} placeholder={$t(K + 'placeholder', 'Search people, places, food, jobs…')} placeholderTextColor={C.inkSoft}
        accessibilityLabel={$t(K + 'title', 'Search')} style={{ borderWidth: 1, borderColor: C.line, borderRadius: 12, padding: S.md, color: C.ink, marginBottom: S.md }} />
      <View style={{ flexDirection: 'row', gap: 8, marginBottom: S.md }}>
        <Chip label={$t(K + 'private', 'Private search')} active={priv} onPress={() => setPriv(!priv)} />
      </View>
      {err ? <Text style={T.small}>{err}</Text> : null}
      {!q.trim() && recent.length ? <Card style={{ marginBottom: S.md }}><Text style={[T.h3, { marginBottom: 6 }]}>{$t(K + 'recent', 'Recent searches')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{recent.slice(0, 10).map(r => <Chip key={'r' + r.q} label={r.q} onPress={() => setQ(r.q)} />)}</View>
        <Chip label={$t(K + 'clear', 'Clear history')} onPress={clearAll} /></Card> : null}
      {!q.trim() && trend.length ? <Card style={{ marginBottom: S.md }}><Text style={[T.h3, { marginBottom: 6 }]}>{$t(K + 'trending', 'Trending')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{trend.map(r => <Chip key={'t' + r.q} label={r.q} onPress={() => setQ(r.q)} />)}</View></Card> : null}
      {d && !cats.length ? <Card><Text style={T.body}>{$t(K + 'none', 'Nothing found. Try other words.')}</Text></Card> : null}
      {cats.map(c => <Card key={c} style={{ marginBottom: S.md }}>
        <Text style={[T.h3, { marginBottom: 6 }]}>{$t(K + c, TITLES[c] ?? c)}</Text>
        {[...d!.results[c], ...(extra[c]?.items ?? [])].map((x, i) => { const l = label(c, x); const to = resultRoute(c, x, feats); return <Row key={`${c}${x.id ?? i}`} title={l.title} sub={l.sub}
          onPress={to ? () => navigation.navigate(to.name, to.params) : undefined}
          right={x.report ? <Chip label={$t(K + 'report', 'Report')} onPress={() => report(x.report)} /> : undefined} />; })}
        {paging && (extra[c]?.page ?? 0) < LAST_PAGE && (extra[c] ? extra[c].more : d!.more?.[c]) ? <Chip label={busy === c ? $t(K + 'loading', 'Loading…') : $t(K + 'more', 'Show more')} onPress={() => showMore(c)} /> : null}
      </Card>)}
      {d?.failed?.length ? <Text style={T.small}>{$t(K + 'failed', 'Some kinds of results could not be searched just now.')}</Text> : null}
    </Screen>{toast}</View>
  );
}
