import { vfs, vsp, TAP44 } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { getOpened, onOpened, clearOpened, nice } from '../lib/recentOpened';
import { glowShown, hushShown } from '../lib/sides';
import { PromoSlot } from '../components/PromoSlot';
import { SpeakToSearch } from '../components/SpeakToSearch';
import { useSwitch } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import { useSkyline } from '../theme/skylineHooks';
import { shown } from '../lib/gone';
import { isShortId, normSid } from '../lib/shortId';   // R138 search by LoopVib ID
import { t as $t } from '../lib/config';
import { count as countWords } from '../lib/plural';
import { useConfig } from '../lib/config';
import { useHiddenMoji, offered } from '../lib/mojiOffer';
import { normSearch, isSaved } from '../lib/savedSearches';
import { Fx, useMotion } from '../lib/motion';
import { tabAlias } from '../lib/tabs';
import { Tip } from '../components/Tip';
import { SponsoredCard } from '../components/Sponsored';   // R191: search ad slot (served only when the admin adds "search" to ad placements)
import { useCatalogOn, itemId } from '../lib/catalog10k';
import React, { useEffect, useMemo, useState } from 'react';
import { Rise, Shake, Mo } from '../lib/motionKit';
import { call, online, useSession } from '../lib/api';
import { RisingPeople } from '../components/FoundParts';
import { View, Text, Pressable, StyleSheet, TextInput, ScrollView } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, PRISM, R, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Tag, DemoTag, Thumb, Avatar, Section, Row, IconBtn, NotReady, useToast, Field } from '../components/UI';
import { Icon } from '../components/Icon';
import { VibeMoji } from '../components/VibeMoji';
import { VIBEMOJI } from '../lib/vibemoji';
import { useSocial, creator, compact, followLabel } from '../store/useSocial';
import { useStore } from '../store/useStore';
import { MoodSearch, ColourSearch } from '../components/MoodSearch';
import { MineSearch } from '../components/MineSearch';
import { ago } from '../lib/util';

// (Direct messages live in the Chat module — src/chat/screens. The old Social-side message screens were removed to avoid duplicates.)

export function Search({ navigation, route }: any) {
  const moFocus = useMotion('both.search_bar_focus'); const [focused, setFocused] = useState(0);
  const sky = useSkyline('glow');   // Skyline: the box already shows focus; drop the browser's second outline on web
  const hidden = useHiddenMoji(); const [q, setQ] = useState(route?.params?.q ?? ''); const [clearN, setClearN] = useState(0);
  const st = useSocial(); const loops = useStore(s => s.loops);
  const k = q.trim().toLowerCase(); const sidOn = useConfig(c => (c.cfg.features as any).short_id_search === true);
  // Signed in: people & Drops come from the server (/search) so results aren't limited to the cached feed.
  const [srv, setSrv] = useState<{ q: string; people: any[]; posts: any[] } | null>(null);
  const [bad, setBad] = useState(false), [again, setAgain] = useState(0);      // the search itself failed: that isn't "no results"
  useEffect(() => { setBad(false); if (!online() || !k) { setSrv(null); return; } let on = true;      // an answer for what was typed before is dropped
    const t = setTimeout(() => call<any>('GET', `/search?q=${encodeURIComponent(sidOn && isShortId(k) ? normSid(k) : k)}`).then(x => { if (on) setSrv(x); }).catch(() => { if (on) { setSrv(null); setBad(true); } }), 250);
    return () => { on = false; clearTimeout(t); }; }, [k, sidOn, again]);
  // Search v2 (server): hashtags, Hoods, Loops, typo-tolerant people; private history + type-ahead suggestions.
  const [v2, setV2] = useState<{ people?: any[]; tags?: any[]; hoods?: any[]; loops?: any[]; fuzzy?: boolean } | null>(null);
  // CAT10K M047.A08 result filters (client-side over the results already fetched)
  const filtOn = useCatalogOn(itemId(47, 8, 1), 'glow'); const [only, setOnly] = useState<'' | 'people' | 'posts' | 'tags' | 'hoods' | 'loops'>('');
  const showSec = (k: string) => !filtOn || !only || only === k;
  const [hist, setHist] = useState<{ q: string }[]>([]); const [sugg, setSugg] = useState<any[]>([]);
  const [histErr, setHistErr] = useState<string | null>(null);
  const oneOff = useSwitch('searchRecentRemove');    // R72 slice 3: remove one recent search (OFF = only Clear all)   // still in the history: never said to be cleared
  const loadHist = () => { if (online()) call<any[]>('GET', '/me/search-history').then(setHist).catch(() => {}); };
  useEffect(loadHist, []);
  // Saved searches: only when the admin switched them on (opt-in)
  const savedOn = useConfig(c => c.cfg.features.savedSearches === true) && online();
  const [saved, setSaved] = useState<{ q: string }[]>([]); const [savingQ, setSavingQ] = useState(false);
  // SS2: per account: a switch clears the list before the next account's arrives
  const acct = useSession(x => x.activeId); const [savedErr, setSavedErr] = useState<string | null>(null);
  useEffect(() => { setSaved([]); if (savedOn) call<any>('GET', '/me/saved-searches').then(r => setSaved(r.items ?? [])).catch(() => {}); }, [savedOn, acct]);
  const toggleSaved = () => { if (savingQ || !normSearch(q)) return; setSavingQ(true);
    (isSaved(saved, q) ? call<any>('DELETE', `/me/saved-searches?q=${encodeURIComponent(normSearch(q))}`) : call<any>('POST', '/me/saved-searches', { q }))
      .then(r => { setSaved(r.items ?? []); setSavedErr(null); }).catch(e => setSavedErr(e?.message ?? 'Could not save this search')).finally(() => setSavingQ(false)); };
  useEffect(() => {
    if (!online() || !k) { setV2(null); setSugg([]); return; }
    let on = true; const t = setTimeout(() => call<any[]>('GET', `/search/suggest?q=${encodeURIComponent(k)}`).then(x => { if (on) setSugg(x); }).catch(() => { if (on) setSugg([]); }), 300);
    return () => { on = false; clearTimeout(t); };
  }, [k]);
  // FSI-5 Search v3: one ranked list with how each result matched, a type filter, and "Related" kept separate.
  const unified = useConfig(x => (x.cfg.features as any).unifiedSearch === true);      // R165 (OFF)
  const [ty, setTy] = useState<'all' | 'people' | 'posts' | 'tags' | 'loops'>('all'); const [tabHits, setTabHits] = useState<Record<string, number>>({});
  const [v3, setV3] = useState<{ results: any[]; related: any[]; expandedWith?: string[]; restricted?: boolean; clickToken?: string } | null>(null);
  useEffect(() => {
    if (!online() || !k) { setV3(null); return; }
    let on = true;
    if (unified) {      // R165 / duplicate report D1: with unifiedSearch ON the app asks one place (/search/all); v3 and v2 stay for released apps
      const cats = ({ all: '', people: 'people', posts: 'posts', tags: 'hashtags', loops: 'posts' } as Record<string, string>)[ty];
      const t1 = setTimeout(() => call<any>('GET', `/search/all?q=${encodeURIComponent(k)}&limit=8${cats ? `&cats=${cats}` : ''}`).then(x => { if (!on) return;
        const TYPE: Record<string, string> = { people: 'people', creators: 'people', posts: 'posts', flicks: 'posts', hashtags: 'tags', hoods: 'hoods' };
        const results = Object.entries(x.results ?? {}).flatMap(([c, xs]: [string, any]) => (xs as any[]).map(it => ({ type: TYPE[c] ?? c, id: it.id ?? it.tag, title: it.name ?? it.title ?? (it.tag ? `#${String(it.tag).replace(/^#/, '')}` : it.text ?? ''), sub: it.handle ?? it.category ?? it.area ?? '' }))).filter((x: any, i: number, l: any[]) => l.findIndex(y => y.type === x.type && y.id === x.id) === i);      // a creator is in both lists: shown once
        setV3({ results, related: [] }); setV2(null); }).catch(() => { if (on) setV3(null); }), 300);
      return () => { on = false; clearTimeout(t1); };
    }
    const t = setTimeout(() => call<any>('GET', `/search/v3?q=${encodeURIComponent(k)}&type=${ty}&module=glow&limit=20`).then(x => { if (on) { setV3(x); setV2(null); } })
      .catch(() => { if (!on) return; setV3(null); call<any>('GET', `/search/v2?q=${encodeURIComponent(k)}&type=all&limit=8`).then(x => { if (on) setV2(x); }).catch(() => { if (on) setV2(null); }); }), 300);      // v2 only where v3 is off
    return () => { on = false; clearTimeout(t); };
  }, [k, ty, again, unified]);
  const subOf = (x: any) => (sky && x.type === 'posts' && x.authorId && x.sub === x.authorId ? null : x.sub);
  const MATCH: Record<string, string> = { exact: 'Exact', phrase: 'Phrase', prefix: 'Starts with', synonym: 'Also known as', title: 'In title', hashtag: 'Hashtag', partial: 'Partial', typo: 'Close spelling' };
  const openV3 = (x: any) => x.type === 'people' ? navigation.navigate('CreatorProfile', { id: x.id }) : x.type === 'posts' ? navigation.navigate('PostDetail', { id: x.id })
    : x.type === 'tags' ? setQ(x.title) : x.type === 'hoods' ? navigation.navigate('TownRoom', { id: x.id }) : x.type === 'loops' ? navigation.navigate('LoopDetail', { id: x.id }) : undefined;
  const ICON: Record<string, any> = { people: 'users', posts: 'image', tags: 'hash', hoods: 'users', loops: 'loops' };
  const saveQ = (w: string = k) => { if (online() && w) call('GET', unified ? `/search/all?q=${encodeURIComponent(w)}&cats=hashtags&limit=1` : `/search/v2?q=${encodeURIComponent(w)}&type=hoods&limit=1&save=1`).then(loadHist).catch(() => {}); };      // ON: one path saves history too
  const clearHist = (one?: string) => call('DELETE', `/me/search-history${one ? `?q=${encodeURIComponent(one)}` : ''}`).then(() => { setHistErr(null); loadHist(); }).catch(e => setHistErr(e?.message ?? 'Not cleared. Please try again.'));
  const r = useMemo(() => k ? {
    creators: srv ? (srv.people.length ? srv.people : (v2?.people ?? []).map((p: any) => ({ ...p, city: '', followers: 0, bio: '' }))).filter((p: any) => !st.blocked.includes(p.id)) : st.creators.filter(c => (c.name + c.handle + c.city + c.bio).toLowerCase().includes(k)),
    posts: srv ? shown(st.blocked, srv.posts) : st.posts.filter(p => (p.text + p.mood + p.interest + (p.place ?? '')).toLowerCase().includes(k)),
    tribes: st.tribes.filter(t => (t.name + t.kind + t.desc).toLowerCase().includes(k)),
    msgs: st.chats.flatMap(c => c.msgs.filter(m => m.text.toLowerCase().includes(k)).map(m => ({ c, m }))),
    moji: offered(VIBEMOJI, hidden).filter(m => (m.name + m.category).toLowerCase().includes(k)).slice(0, 12),
  } : null, [k, st.posts, st.chats, st.blocked, srv, v2, hidden]);
  const count = v3?.results?.length ? v3.results.length + v3.related.length + (r?.moji.length ?? 0) : (r ? Object.values(r).reduce((a, x) => a + x.length, 0) : 0) + (v2?.tags?.length ?? 0) + (v2?.hoods?.length ?? 0) + (v2?.loops?.length ?? 0) + (v3 ? v3.results.length + v3.related.length : 0);
  const none = !!k && !count && !bad && (!!srv || !online()); const [trend, setTrend] = useState<{ q: string }[]>([]);
  useEffect(() => { if ((none || !k) && online()) call<{ q: string }[]>('GET', '/search/trending?limit=6').then(setTrend).catch(() => {}); }, [none, !k]);
  return (
    <Screen>
      <Header title={$t("app.screens.Connect.seek", "Seek")} sub={k ? `${count} ${count === 1 ? 'result' : 'results'} for “${q}”` : ['People', ...(glowShown() ? ['posts'] : []), ...(hushShown() ? ['local groups', 'messages'] : []), 'VibeMoji'].join(', ')} />
      <Fx on={moFocus} kind="pop" trigger={focused} style={s.searchBox}><Icon name="search" size={18} color={C.inkSoft} /><TextInput onFocus={() => setFocused(f => f + 1)} autoFocus value={q} onChangeText={setQ} onSubmitEditing={() => saveQ()} returnKeyType="search" placeholder={$t("app.screens.Connect.search_vibeloop", "Search LoopVib")} placeholderTextColor={C.inkSoft} style={[{ flex: 1, fontSize: vfs(16), fontWeight: '600', color: C.ink }, sky ? ({ outlineStyle: 'none' } as any) : null]} />{q ? <Pressable accessibilityRole="button" accessibilityLabel={$t("app.screens.Connect.clear_search", "Clear search")} hitSlop={12} style={TAP44} onPress={() => { setQ(''); setClearN(n => n + 1); }}><Icon name="close" size={18} color={C.inkSoft} /></Pressable> : null}<SpeakToSearch onWords={setQ} /></Fx>
      {savedOn && k ? <Pressable onPress={toggleSaved} disabled={savingQ} accessibilityRole="button" style={{ alignSelf: 'flex-start', minHeight: 44, flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 4 }}>
        <Icon name="star" size={16} color={C.violet} /><Text style={{ color: linkInk(), fontWeight: '700' }}>{isSaved(saved, q) ? 'Saved, tap to remove' : 'Save this search'}</Text></Pressable> : null}
      {savedOn && k && savedErr ? <Text style={[T.small, { color: C.danger }]}>{savedErr}</Text> : null}
      {k ? <Tip id="search-save" text="Search for something often? Save it — saved searches show up here next time." /> : null}
      {k && filtOn && !v3 ? <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginTop: 8 }} contentContainerStyle={{ gap: 6 }}>{([['', 'All'], ['people', 'People'], ['posts', 'Posts'], ['tags', 'Hashtags'], ['hoods', 'Local groups'], ['loops', 'Test groups']] as const).map(([kk, l]) => <Chip key={kk || 'all'} label={l} active={only === kk} onPress={() => setOnly(kk)} />)}</ScrollView> : null}
      {savedOn && !k && saved.length ? <Section title={$t("app.screens.Connect.saved_searches", "Saved searches")}>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{saved.map(h => <Chip key={h.q} label={h.q} icon="star" onPress={() => setQ(h.q)} />)}</View>
      </Section> : null}
      {!k ? <View style={{ marginTop: 12 }}><PromoSlot placement="search" /></View> : null}
      {!k && glowShown() ? <><MoodSearch navigation={navigation} /><ColourSearch navigation={navigation} /></> : null}
      {!k ? <RecentOpened navigation={navigation} /> : null}
      <Mo motionKey="glow.r72_discover_search_clear_query_collapse" trigger={clearN}>{!k && hist.length ? <Section title={$t("app.screens.Connect.recent_searches", "Recent searches")} action="Clear all" onAction={() => clearHist()}>{histErr ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: 8 }]}>{histErr}</Text> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{hist.map((h, hi) => <Rise motionKey="glow.recent_searches" index={hi} key={h.q}>{oneOff ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 2 }}>{/* R72: useLeave('glow.r72_discover_search_recent_remove_swipe') (vl4-r72) when joined */}<Chip label={h.q} icon="clock" onPress={() => setQ(h.q)} /><Pressable onPress={() => { clearHist(h.q); }} hitSlop={{ top: 11, bottom: 11, left: 4, right: 4 }} accessibilityRole="button" accessibilityLabel={$t("app.screens.Connect.remove_recent", "Remove {q} from recent searches").replace('{q}', h.q)} style={{ padding: vsp(4) }}><Icon name="close" size={14} color={C.inkSoft} /></Pressable></View> : <Chip label={h.q} icon="clock" onPress={() => setQ(h.q)} />}</Rise>)}</View>
      </Section> : null}</Mo>
      {!k ? <RisingPeople navigation={navigation} /> : null}
      {!k && trend.length ? <Section title={$t("app.screens.Connect.others_search_for", "Others search for")}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{trend.map(x => <Chip key={x.q} label={x.q} icon="search" onPress={() => setQ(x.q)} />)}</View></Section> : null}
      {k && sugg.length ? <Mo motionKey="glow.r72_discover_search_typeahead_row_stagger" now trigger={sugg.map((x: any) => x.text).join('|')}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>{sugg.map((x: any) => <Chip key={x.kind + x.text} label={x.text} icon={x.kind === 'history' ? 'clock' : x.kind === 'tag' ? 'hash' : x.kind === 'hood' ? 'users' : 'user'} onPress={() => setQ(x.text)} />)}</View></Mo> : null}
      {k && v3 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>{(glowShown() ? ['all', 'people', 'posts', 'tags', 'loops'] as const : ['all', 'people'] as const).map(t => <Mo key={t} motionKey="glow.r72_discover_search_search_tabs_underline" trigger={tabHits[t] ?? 0}><Chip label={{ all: 'All', people: 'People', posts: 'Posts', tags: 'Hashtags', loops: 'Test groups' }[t]} active={ty === t} onPress={() => { setTy(t); setTabHits(h => ({ ...h, [t]: (h[t] ?? 0) + 1 })); }} /></Mo>)}</View> : null}
      <MineSearch q={q} navigation={navigation} />
      {k && v3?.restricted ? <Shake motionKey="glow.no_results" trigger={k}><Card style={{ marginTop: 10 }}><Text style={T.small}>{$t("app.screens.Connect.no_results_for_this_search", "No results for this search.")}</Text></Card></Shake> : null}
      {k && v3?.results?.length ? <Section title={$t("app.screens.Connect.best_matches", "Best matches")}>{shown(st.blocked, v3.results).map((x: any, ri: number) => <Rise motionKey="glow.search_results" index={ri} key={x.type + x.id}><Row icon={ICON[x.type] ?? 'search'} title={x.type === 'tags' ? `#${String(x.title).replace(/^#/, '')}` : x.title} sub={[MATCH[x.match] ?? x.match, subOf(x)].filter(Boolean).join(' · ')} onPress={() => { if (v3.clickToken) call('POST', '/search/click', { token: v3.clickToken, pos: ri }).catch(() => {}); openV3(x); }} /></Rise>)}</Section> : null}
      {k && v3?.expandedWith?.length ? <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Connect.also_searched", "Also searched:")} {v3.expandedWith.join(', ')}</Text> : null}
      {k && v3?.related?.length ? <Section title={$t("app.screens.Connect.related", "Related")}>{shown(st.blocked, v3.related).map((x: any) => <Row key={'r' + x.type + x.id} icon={ICON[x.type] ?? 'search'} title={x.title} sub={[MATCH[x.match] ?? x.match, subOf(x)].filter(Boolean).join(' · ')} onPress={() => openV3(x)} />)}</Section> : null}
      {!v3 && showSec('tags') && v2?.tags?.length ? <Section title={$t("app.screens.Connect.hashtags", "Hashtags")}>{v2.tags.map((t: any) => <Row key={t.tag} icon="hash" title={t.tag} sub={`${countWords(t.posts, $t("app.screens.Connect.post_one", "post"), $t("app.screens.Connect.post_other", "posts"))}`} onPress={() => { setQ(t.tag); saveQ(t.tag); }} />)}</Section> : null}
      {!v3 && showSec('hoods') && v2?.hoods?.length ? <Section title={$t("app.screens.Connect.hoods", "Hoods")}>{v2.hoods.map((h: any) => <Row key={h.id} icon="users" title={h.name} sub={h.about || (h.open ? 'Open local group' : 'Invite only')} onPress={() => navigation.navigate('TownRoom', { id: h.id })} />)}</Section> : null}
      {!v3 && showSec('loops') && v2?.loops?.length ? <Section title={$t("app.screens.Connect.loops", "Loops")}>{v2.loops.map((l: any) => <Row key={l.id} icon="loops" title={l.title} sub={l.template} onPress={() => navigation.navigate('LoopDetail', { id: l.id })} />)}</Section> : null}
      {k && (v3?.results?.length || r?.creators.length || r?.posts.length) ? <SponsoredCard place="search" words={k} /> : null}
      {!v3?.results?.length && showSec('people') && r?.creators.length ? <Section title={$t("app.screens.Connect.creators", "Creators")}>{r.creators.map(c => <Row key={c.id} title={c.name} sub={[c.handle, c.city, c.followers == null ? '' : `${compact(c.followers)} followers`].filter(Boolean).join(' · ')} onPress={() => navigation.navigate('CreatorProfile', { id: c.id })} right={<Chip label={followLabel(st, c.id)} active={followLabel(st, c.id) === 'Follow'} onPress={() => st.follow(c.id)} />} />)}</Section> : null}
      {!v3?.results?.length && showSec('posts') && r?.posts.length ? <Section title={$t("app.screens.Connect.posts", "Posts")}>{r.posts.map(p => <Row key={p.id} icon={p.kind === 'motion' ? 'film' : p.kind === 'thought' ? 'text' : 'image'} tint={C.pink} title={p.text} sub={`${(p as any).user?.handle ?? creator(p.by, (p as any).authors).handle} · ${p.mood}`} onPress={online() ? () => navigation.navigate('Comments', { id: p.id }) : undefined} />)}</Section> : null}
      {k && hushShown() ? <Row icon="users" title={`Find local groups matching “${q}”`} sub={$t("app.screens.Connect.communities_live_in_hush_hoods", "Communities live in Hush → Hoods")} onPress={() => navigation.navigate('ChatMain', { screen: tabAlias('Towns') })} /> : null}
      {k && hushShown() ? <Row icon="chat" title={`Search messages for “${q}” in Hush`} sub={$t("app.screens.Connect.opens_find_anything_in_hush", "Opens Find Anything in Hush")} onPress={() => navigation.navigate('ChatSearch')} /> : null}
      {r?.moji.length ? <Section title={$t("app.screens.Connect.vibemoji", "VibeMoji")}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>{r.moji.map(m => <Pressable accessibilityLabel={m.name} key={m.id} onPress={() => navigation.navigate('Emoji', { q: m.name })} style={{ alignItems: 'center', width: 70 }}><VibeMoji id={m.id} size={48} /><Text style={{ fontSize: vfs(10), fontWeight: '700', textAlign: 'center', color: C.ink }} numberOfLines={1}>{m.name}</Text></Pressable>)}</View></Section> : null}
      {none ? <><Text style={[T.small, { marginTop: 24, textAlign: 'left' }]}>{$t("app.screens.Connect.no_results_try_another_word", "No results. Try another word.")}</Text>
        {trend.length ? <Section title={$t("app.screens.Connect.others_search_for", "Others search for")}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{trend.map(x => <Chip key={x.q} label={x.q} icon="search" onPress={() => setQ(x.q)} />)}</View></Section> : null}</> : null}
      {k && bad && !count ? <View style={{ alignItems: 'center', gap: 10, marginTop: 24 }}><Text style={T.small}>{$t("app.screens.Connect.search_failed", "Search didn't work. Check your connection.")}</Text>
        <Chip label={$t("app.screens.Connect.try_again", "Try again")} onPress={() => setAgain(n => n + 1)} /></View> : null}
    </Screen>
  );
}

const s = liveSheet(() => StyleSheet.create({
  groupAv: { width: 50, height: 50, borderRadius: 18, alignItems: 'center', justifyContent: 'center' },
  bub: { maxWidth: 270, paddingHorizontal: vsp(14), paddingVertical: vsp(10), borderRadius: 22 }, bubMe: { borderBottomRightRadius: 6 }, bubThem: { backgroundColor: C.surface, borderBottomLeftRadius: 6, borderWidth: 1, borderColor: C.line },
  reactTag: { position: 'absolute', bottom: -10, backgroundColor: C.surface, borderRadius: 14, padding: vsp(2), borderWidth: 1, borderColor: C.line },
  pick: { flexDirection: 'row', gap: 6, backgroundColor: C.surface, borderRadius: 999, padding: vsp(6), marginTop: 10, borderWidth: 1, borderColor: C.line },
  composer: { position: 'absolute', left: 12, right: 12, bottom: 24, flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: C.surface, borderRadius: 999, padding: vsp(6), borderWidth: 1, borderColor: C.line },
  mic: { width: 40, height: 40, borderRadius: 20, backgroundColor: C.bg, alignItems: 'center', justifyContent: 'center' },
  input: { flex: 1, height: 40, fontSize: vfs(15), fontWeight: '600', color: C.ink }, send: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center' },
  searchBox: { flexDirection: 'row', alignItems: 'center', gap: 10, height: 52, borderRadius: R.md, backgroundColor: C.surface, borderWidth: 1.5, borderColor: C.violet, paddingHorizontal: vsp(16) },
  liveHero: { borderRadius: 28, padding: vsp(20), marginBottom: 6 }, liveDot: { width: 10, height: 10, borderRadius: 5, backgroundColor: '#fff' },
}));

/** 26 Dec (owner OK six gaps): the last places this person opened, on this phone only. Admin switch recentOpened (OFF). */
function RecentOpened({ navigation }: any) {
  const on = useSwitch('recentOpened'); const [rows, setRows] = useState(getOpened());
  useEffect(() => onOpened(() => setRows([...getOpened()])), []);
  if (!on || !rows.length) return null;
  return <Section title={$t('app.screens.Connect.recent_opened', 'Recently opened')} action={$t('app.screens.Connect.clear', 'Clear')} onAction={clearOpened}>
    <Card>{rows.slice(0, 6).map(r => <Row key={r.name + r.at} icon="clock" title={r.title} sub={nice(r.name) === r.title ? undefined : nice(r.name)} onPress={() => navigation.navigate(r.name, r.params)} />)}</Card>
  </Section>;
}
