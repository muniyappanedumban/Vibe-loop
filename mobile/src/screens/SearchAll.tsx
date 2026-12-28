// R165 / R169 s10: one search over every category (GET /search/all). Switch features.unifiedSearch (OFF): the screen isn't offered without it.
// Each category is a section; a result can be reported (POST /speakup with the target the server names). "Private" keeps no history.
// Marks: the server names a VL_* id per category (vibemarks.json, tab vibeloop6); they are drawn once the shared mark component is in this copy.
import { AlsoHere } from '../components/AlsoHere';
import { SkyTop } from '../lift/look';
import { PromoSlot } from '../components/PromoSlot';
import { glowShown } from '../lib/sides';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Text, TextInput, View } from 'react-native';
import { call, online, useSession } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { Screen, Header, Card, Chip, Row, useToast, KeptReset, IconBtn } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { useKept } from '../lib/recovery';
import { C, S, T } from '../theme/tokens';
import { resultRoute } from '../lib/searchRoute';
import { useSkyline } from '../theme/skylineHooks';
import { searchLook } from '../lib/searchSkyline';
import { Icon } from '../components/Icon';
import { clearRecent, loadRecent, removeRecent, saveRecent } from '../lib/recentSearches';
import { noResultHelp, withRecent } from '../lib/recentSearchList';
import { FitCategories, TopCategories } from '../components/TopCategories';
import { goes, type Cat, type Fits } from '../lib/topCategories';
import { findParts } from '../lib/appParts';
import { inr } from '../lib/locale';
import { lexName } from '../lib/lexicon';
import { useMeSections } from './MeSections';
import { ENTRIES } from './extras/entries';
import { extraShown } from '../lib/sectionSwitches';

const K = 'app.screens.SearchAll.';
const TITLES: Record<string, string> = {
  people: 'People', creators: 'Creators', posts: 'Posts', flicks: 'Videos', blinks: 'Stories', hashtags: 'Hashtags', groups: 'Groups', hoods: 'Local groups',
  places: 'Places', travel: 'Travel', food: 'Food', stays: 'Stays', events: 'Events', jobs: 'Jobs', ads: 'Sponsored',
  businesses: 'Businesses', products: 'Products', services: 'Services', offers: 'Offers', partnerships: 'Creator partnerships', audio: 'Audio',
  items: 'In the Shop', stores: 'Stores', helpers: 'Help at home', orders: 'My orders',
};
type Answer = { q: string; results: Record<string, any[]>; failed: string[]; /** top categories that fit (searchCategories, OFF) */ categories?: Fits; /** nothing was called that: the results are for this word (searchBestFirst, OFF) */ instead?: string; marks?: Record<string, string>; emptyMark?: string; more?: Record<string, boolean> };
type Extra = { items: any[]; page: number; more: boolean };
const FILTERS = [['checked=1', 'f_checked', 'Checked accounts'], ['following=1', 'f_follow', 'People I follow'], ['since=7', 'f_week', 'Last 7 days'], ['mystate=1', 'f_state', 'My state']] as const;
const LAST_PAGE = 9;
// R187 §2: the tabs; each shows only while its switch is on (the server refuses a tab that's off and leaves its kinds out of All)
const TABS: { key: string; label: string; flag: string | null }[] = [
  { key: 'all', label: 'All', flag: null }, { key: 'people', label: 'People', flag: 'searchTabPeople' }, { key: 'posts', label: 'Posts', flag: 'searchTabPosts' },
  { key: 'videos', label: 'Videos', flag: 'searchTabVideos' }, { key: 'hashtags', label: 'Hashtags', flag: 'searchTabHashtags' },
  { key: 'places', label: 'Places', flag: 'searchTabPlaces' }, { key: 'audio', label: 'Audio', flag: 'searchTabAudio' },
  { key: 'businesses', label: 'Businesses', flag: 'searchTabBusinesses' }];      // the server answers pages 0–9

function label(c: string, x: any): { title: string; sub?: string } {
  if (c === 'people' || c === 'creators') return { title: x.name ?? x.handle, sub: x.handle };
  if (c === 'hashtags') return { title: `#${String(x.tag ?? '').replace(/^#/, '')}`, sub: x.posts != null ? `${x.posts}` : undefined };
  if (c === 'businesses') return { title: x.name, sub: x.category };
  if (c === 'items') return { title: x.name, sub: [x.price == null ? null : inr(x.price), x.store].filter(Boolean).join(' · ') };
  if (c === 'stores' || c === 'helpers') return { title: x.name, sub: x.town ?? undefined };
  if (c === 'orders') return { title: x.number, sub: inr(x.total) };
  if (c === 'offers') return { title: x.text, sub: x.business?.name };
  if (c === 'ads') return { title: x.title, sub: `${$t(K + 'sponsored', 'Sponsored')} · ${x.sponsor ?? ''}` };
  return { title: x.title ?? x.name ?? x.text ?? '', sub: x.area ?? x.place ?? x.category ?? x.kind ?? undefined };
}

export function SearchAll({ navigation, route }: any) {
  const on = useConfig(s => (s.cfg.features as any).unifiedSearch === true);
  const feats = useConfig(s => s.cfg.features as Record<string, unknown>);
  const tabs = TABS.filter(x => (!x.flag || feats?.[x.flag] === true) && (glowShown() || !['posts', 'videos', 'hashtags', 'audio'].includes(x.key))); 
  // UX lane 1 kept place (keptPlace, OFF): the words and the tab stay when the person comes back; a link that asked for a tab or a profile starts fresh
  const place = route?.params?.tab || route?.params?.author ? null : 'SearchAll'; const kv = useKept(place, { q: '', tab: String(route?.params?.tab ?? 'all') });
  const tabPick = kv.view.tab; const setTab = (t: string) => kv.set({ tab: t });
  // from a profile: only that person's posts (the server keeps to its own visibility rules); the chip clears it
  const [author, setAuthor] = useState(String(route?.params?.author ?? '')); const authorName = route?.params?.authorName;
  const tab = tabs.some(x => x.key === tabPick) ? tabPick : 'all';
  // a private search is never written down
  const q = kv.view.q; const setQ = (x: string) => kv.set({ q: x }, !priv); const [priv, setPriv] = useState(false); const [d, setD] = useState<Answer | null>(null); const [err, setErr] = useState('');
  const { toast, show } = useToast();
  // R187 §3: recent searches on this device (never a private search), a retry after an error, suggestions while typing
  const account = useSession(x => x.activeId);
  const [mine, setMine] = useState<string[]>([]); const [tries, setTries] = useState(0); const [sugg, setSugg] = useState<{ kind: string; text: string }[]>([]);
  useEffect(() => { let live = true; loadRecent(account).then(l => { if (live) setMine(l); }); return () => { live = false; }; }, [account]);
  const remember = (text: string) => { if (priv || !text.trim()) return; const next = withRecent(mine, text); setMine(next); saveRecent(account, next); };
  // R187: "Show more" for one kind (features.searchPaging, OFF): the next page of that kind only; a result already shown is never shown again.
  const paging = useConfig(s => (s.cfg.features as any).searchPaging === true);
  const bestOn = feats?.searchBestFirst === true; const [sort, setSort] = useState<'best' | 'new'>('best'); const by1 = bestOn && sort === 'new' ? '&sort=new' : '';
  // UX 10 (searchFilters, OFF): the server leaves out a kind that can't answer a chosen filter
  const filtersOn = feats?.searchFilters === true; const [flt, setFlt] = useState<string[]>([]); const picked = filtersOn ? flt : []; const bySort = by1 + picked.map(k => '&' + k).join('');
  const [extra, setExtra] = useState<Record<string, Extra>>({}); const [busy, setBusy] = useState('');
  const shownQ = useRef(''); useEffect(() => { setExtra({}); shownQ.current = d?.q ?? ''; }, [d]);
  const showMore = (c: string) => { if (!d || busy) return;
    const page = (extra[c]?.page ?? 0) + 1; if (page > LAST_PAGE) return; const asked = d.q; setBusy(c);
    call<Answer>('GET', `/search/all?q=${encodeURIComponent(d.instead ?? d.q)}&cats=${c}&limit=5&page=${page}${bySort}${author ? `&author=${encodeURIComponent(author)}` : ''}${priv ? '&private=1' : ''}`)
      // a late answer for an earlier search is dropped
      .then(x => shownQ.current === asked && setExtra(e => { const had = new Set([...(d.results[c] ?? []), ...(e[c]?.items ?? [])].map(i => i.id).filter(Boolean));
        const add = (x.results[c] ?? []).filter(i => !i.id || !had.has(i.id));
        return { ...e, [c]: { items: [...(e[c]?.items ?? []), ...add], page, more: !!x.more?.[c] } }; }))
      .catch(err2 => show(err2.message, 'err')).finally(() => setBusy('')); };
  useEffect(() => {
    const k = q.trim(); if (!on || k.length < 1 || !online()) { setD(null); return; }
    let live = true; const t = setTimeout(() => call<Answer>('GET', `/search/all?q=${encodeURIComponent(k)}&limit=5${bySort}${tab !== 'all' ? `&tab=${tab}` : ''}${author ? `&author=${encodeURIComponent(author)}` : ''}${priv ? '&private=1' : ''}`)
      .then(x => { if (live) { setD(x); setErr(''); } }).catch(e => { if (live) setErr(e.message); }), 300);
    return () => { live = false; clearTimeout(t); };
  }, [q, priv, on, tries, tab, author, bySort]);
  useEffect(() => {
    const k = q.trim(); if (!on || !k || priv || !online()) { setSugg([]); return; }
    let live = true; const t = setTimeout(() => call<{ kind: string; text: string }[]>('GET', `/search/suggest?q=${encodeURIComponent(k)}`)
      .then(x => { if (live) setSugg(Array.isArray(x) ? x.slice(0, 6) : []); }).catch(() => { if (live) setSugg([]); }), 150);
    return () => { live = false; clearTimeout(t); };
  }, [q, on, priv]);
  const [trend, setTrend] = useState<{ q: string }[]>([]);
  const loadHome = () => { if (!on || !online()) return;
    call<{ q: string }[]>('GET', '/search/trending?limit=8').then(setTrend).catch(() => setTrend([])); };
  useEffect(loadHome, [on]);
  const oneOff = useConfig(s => (s.cfg.features as any).searchRecentRemove === true);   // R72's remove-one switch, now here too
  const noneHelp = useConfig(s => (s.cfg.features as any).searchNoneHelp === true);   // UX lane 1: a search with no results offers other words
  const dropOne = (r: string) => { call('DELETE', `/me/search-history?q=${encodeURIComponent(r)}&module=all`).then(() => setMine(l => removeRecent(account, l, r))).catch(e => show(e.message, 'err')); };   // off the list only once it is really deleted
  const clearAll = () => { setMine([]); clearRecent(account);
    call('DELETE', '/me/search-history?module=all').then(() => show($t(K + 'cleared', 'Search history cleared'))).catch(e => show(e.message, 'err')); };
  const report = (r: { targetType: string; targetId: string }) => call('POST', '/speakup', { category: 'other', targetType: r.targetType, targetId: r.targetId, details: 'Reported from search' })
    .then(() => show($t(K + 'reported', 'Reported. Staff will look at it.'))).catch(e => show(e.message, 'err'));
  const glowRows = useMeSections('social', navigation), hushRows = useMeSections('chat', navigation); const partsOn = feats?.searchMore === true; const addons = useConfig(c => (c.cfg as any).addons);
  const rows = [...[...glowRows, ...hushRows].flatMap(x => x.rows), ...ENTRIES.filter(x => !x.needsConv && extraShown(x, addons, feats as Record<string, boolean>)).map(x => ({ route: x.route, label: x.title, sub: x.sub, icon: x.icon }))], rowsKey = rows.map(r => r.route).join();
  const parts = useMemo(() => (partsOn && tab === 'all' && !author && !picked.length ? findParts(rows, q, lexName) : []), [partsOn, tab, author, q, rowsKey, picked.length]);
  const sk = searchLook(useSkyline('glow'));   // R190 Skyline (choice 1); null while skyline is OFF = today's look
  if (!on) return <Screen><Header title={$t(K + 'title', 'Search')} /><OffNote text={$t(K + 'off', 'Not available yet.')} of={['unifiedSearch']} /></Screen>;
  const cats = d ? Object.keys(d.results).filter(c => d.results[c]?.length) : [];
  /** A category opens the part it belongs to; posts and businesses are shown right here. */
  const openCat = (c: Cat) => { const to = goes(c, q); if (!to) return; if ('name' in to) { remember(q); navigation.navigate(to.name, to.params); } else { setTab(tabs.some(x => x.key === to.tab) ? to.tab : 'all'); setQ(to.q); } };
  return (
    <View style={{ flex: 1 }}><Screen keep={place ?? undefined}>
      <SkyTop title={$t(K + 'title', 'Search')} />
      <KeptReset show={kv.changed} onPress={kv.reset} style={{ marginTop: -8 }} />
      <View style={sk ? sk.bar : undefined}>{sk ? <Icon name="search" size={18} color={sk.icon} /> : null}
      <TextInput value={q} onChangeText={setQ} onSubmitEditing={() => remember(q)} returnKeyType="search" placeholder={$t(K + 'placeholder', 'Search people, places, food, jobs…')} placeholderTextColor={C.inkSoft}
        accessibilityLabel={$t(K + 'title', 'Search')} style={sk ? sk.input : { borderWidth: 1, borderColor: C.line, borderRadius: 12, padding: S.md, color: C.ink, marginBottom: S.md }} /></View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>
        <Chip label={$t(K + 'private', 'Private search')} active={priv} onPress={() => { const p = !priv; setPriv(p); if (p) kv.set({ q }, false); }} />
        {feats.rji === true && feats.rjiEverywhere === true ? <Chip label={$t(K + 'ask_rji', 'Ask RAJI')} onPress={() => navigation.navigate('RjiSupport', { screen: 'Search', q: q.trim() || undefined })} /> : null}
      </View>
      {author ? <View style={{ flexDirection: 'row', marginBottom: S.md }}><Chip active icon="close" label={`${$t(K + 'only', 'Only')} ${authorName ?? $t(K + 'this_profile', 'this profile')}`} onPress={() => setAuthor('')} /></View> : null}
      {tabs.length > 1 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>
        {tabs.map(x => <Chip key={x.key} label={$t(K + 'tab_' + x.key, x.label)} active={tab === x.key} onPress={() => setTab(x.key)} />)}</View> : null}
      {q.trim() && !online() ? <Card style={{ marginBottom: S.md }}><Text style={T.body}>{$t(K + 'offline', "You're offline. Search needs a connection.")}</Text></Card> : null}
      {err ? <Card style={{ marginBottom: S.md }}><Text style={T.small}>{err}</Text><Chip label={$t(K + 'retry', 'Try again')} onPress={() => { setErr(''); setTries(n => n + 1); }} /></Card> : null}
      {q.trim() && sugg.length && !(noneHelp && d && !cats.length) ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{sugg.map(x => <Chip key={'s' + x.kind + x.text} label={x.text} onPress={() => setQ(x.text)} />)}</View> : null}
      {!q.trim() && mine.length ? <Card style={sk ? sk.card : { marginBottom: S.md }}><Text style={sk ? sk.title : [T.h3, { marginBottom: 6 }]}>{$t(K + 'recent', 'Recent searches')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{mine.map(r => oneOff ? <View key={'r' + r} style={{ flexDirection: 'row', alignItems: 'center' }}><Chip label={r} onPress={() => setQ(r)} /><IconBtn name="close" size={32} label={$t('app.screens.Connect.remove_recent', 'Remove {q} from recent searches').replace('{q}', r)} onPress={() => dropOne(r)} /></View> : <Chip key={'r' + r} label={r} onPress={() => setQ(r)} />)}</View>
        <Chip label={$t(K + 'clear', 'Clear history')} onPress={clearAll} /></Card> : null}
      {!q.trim() ? <TopCategories open={openCat} look={sk} /> : null}
      {!q.trim() && trend.length ? <Card style={sk ? sk.card : { marginBottom: S.md }}><Text style={sk ? sk.title : [T.h3, { marginBottom: 6 }]}>{$t(K + 'trending', 'Trending')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{trend.map(r => <Chip key={'t' + r.q} label={r.q} onPress={() => setQ(r.q)} />)}</View></Card> : null}
      {!q.trim() && !priv ? <PromoSlot placement="search" /> : null}
      {parts.length ? <Card style={sk ? sk.card : { marginBottom: S.md }}><Text style={sk ? sk.title : [T.h3, { marginBottom: 6 }]}>{$t(K + 'parts', 'In LoopVib')}</Text>
        {parts.map(p => <Row key={p.route} icon={p.icon as any} title={lexName(p.label)} sub={p.sub} onPress={() => { remember(q); navigation.navigate(p.route); }} />)}</Card> : null}
      {filtersOn && q.trim() ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{FILTERS.map(([k, id, name]) => <Chip key={k} label={$t(K + id, name)} active={flt.includes(k)} onPress={() => setFlt(l => (l.includes(k) ? l.filter(x => x !== k) : [...l, k]))} />)}</View> : null}
      {d?.instead && q.trim() ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginBottom: S.md }]}>{$t(K + 'instead', 'Nothing for “{q}”. Showing “{w}”.').replace('{q}', d.q).replace('{w}', d.instead)}</Text> : null}
      {bestOn && q.trim() && cats.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}><Chip label={$t(K + 'sort_best', 'Best match')} active={sort === 'best'} onPress={() => setSort('best')} /><Chip label={$t(K + 'sort_new', 'Newest')} active={sort === 'new'} onPress={() => setSort('new')} /></View> : null}
      {q.trim() && d && tab === 'all' && !author ? <FitCategories d={d.categories} open={openCat} look={sk} /> : null}
      {d && !cats.length && !parts.length && !d.categories?.fits.length ? noneHelp ? <NoneHelp q={d.q} sugg={sugg} trend={trend} pick={setQ} sk={sk} /> : <Card><Text style={T.body}>{$t(K + 'none', 'Nothing found. Try other words.')}</Text></Card> : null}
      {cats.map(c => <Card key={c} style={sk ? sk.card : { marginBottom: S.md }}>
        <Text style={sk ? sk.title : [T.h3, { marginBottom: 6 }]}>{$t(K + c, TITLES[c] ?? c)}</Text>
        {[...d!.results[c], ...(extra[c]?.items ?? [])].filter(x => !(c === 'creators' && tab === 'all' && (d!.results.people ?? []).some((p: any) => p.id === x.id))).map((x, i) => { const l = label(c, x); const to = resultRoute(c, x, feats); return <Row key={`${c}${x.id ?? i}`} title={l.title} sub={l.sub}
          onPress={to ? () => { remember(q); navigation.navigate(to.name, to.params); } : undefined}
          right={x.report ? <Chip label={$t(K + 'report', 'Report')} onPress={() => report(x.report)} /> : undefined} />; })}
        {paging && (extra[c]?.page ?? 0) < LAST_PAGE && (extra[c] ? extra[c].more : d!.more?.[c]) ? <Chip label={busy === c ? $t(K + 'loading', 'Loading…') : $t(K + 'more', 'Show more')} onPress={() => showMore(c)} /> : null}
      </Card>)}
      {d?.failed?.length ? <Text style={T.small}>{$t(K + 'failed', 'Some kinds of results could not be searched just now.')}</Text> : null}
      <AlsoHere routes={['Search']} navigation={navigation} />
    </Screen>{toast}</View>
  );
}

/** UX lane 1 (searchNoneHelp, OFF): no results, so other words to try: fewer words, close names and what many look for today. */
function NoneHelp({ q, sugg, trend, pick, sk }: { q: string; sugg: { kind: string; text: string }[]; trend: { q: string }[]; pick: (x: string) => void; sk: any }) {
  const h = noResultHelp(q, sugg, trend); const row = (xs: string[], key: string) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>{xs.map(x => <Chip key={key + x} label={x} onPress={() => pick(x)} />)}</View>;
  return <Card style={sk ? sk.card : { marginBottom: S.md }}>
    <Text accessibilityRole="header" style={sk ? sk.title : T.h3}>{$t(K + 'none_for', 'Nothing found for “{q}”').replace('{q}', q)}</Text>
    {h.fewer ? <><Text style={[T.small, { marginTop: 10 }]}>{$t(K + 'try_fewer', 'Try fewer words')}</Text>{row([h.fewer], 'f')}</> : null}
    {h.close.length ? <><Text style={[T.small, { marginTop: 10 }]}>{$t(K + 'close_names', 'Did you mean')}</Text>{row(h.close, 'c')}</> : null}
    {h.popular.length ? <><Text style={[T.small, { marginTop: 10 }]}>{$t(K + 'popular_now', 'Popular right now')}</Text>{row(h.popular, 'p')}</> : null}
    {!h.fewer && !h.close.length && !h.popular.length ? <Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'check_spelling', 'Check the spelling, or try other words.')}</Text> : null}
  </Card>;
}
