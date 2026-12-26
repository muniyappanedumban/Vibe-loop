import { useSearchRoute } from '../lib/searchPage';
import { vsp } from '../theme/tokens';
import { StormDoor } from '../components/engines/live27/crowd';      // live engines, 26 Dec (each OFF)
import { linkInk } from '../lib/linkInk';
import { t as $t, useFeature } from '../lib/config';
import { FindDoors } from '../components/OwnLook';
import { useOwn, useOwnWord } from '../lib/own';
import { useSimple } from '../lib/simple';
import { SoundModeBar } from '../components/SoundControls';
import { liveSheet } from '../theme/liveSheet';
import { Lx } from '../lib/lexicon';
import { spotlightOn } from './Spotlight';
import { vibeIdOn } from './VibeId';
import { constellationOn } from './Constellation';
import { vibeTraceOn, vibeCapsuleOn, vibeArchiveOn, vibeFlowOn, vibeSphereOn, vibeBridgeOn } from '../lib/vibeModules';
import { lensOf } from '../lib/config';
import { useLiveSync } from '../lib/sync';
// Drift — discovery grid (Explore): search, trending tags, a 3-column grid of Drops & Flicks, Hoods to join.
import { Pop, Rise, Shine, Mo } from '../lib/motionKit';
import React, { useEffect, useMemo, useState } from 'react';
import { call, online } from '../lib/api';
import { stateName } from '../lib/india';
import { OutboxBanner } from './OutboxScreen';
import { SponsoredCard } from '../components/Sponsored';
import { View, Text, Pressable, ScrollView, StyleSheet, useWindowDimensions } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Chip, LoadState, Row } from '../components/UI';
import { Icon } from '../components/Icon';
import { Media } from '../components/Lens';
import { pictureOf } from '../lib/uploads';
import { useSocial } from '../store/useSocial';
import { useT, useConfig } from '../lib/config';
import { loadExplorePage, exploreEmpty, type ExploreState } from '../lib/explorePages';
import { PromoSlot } from '../components/PromoSlot';
import { GlowFinds } from '../components/GlowFinds';
import { WorldWindow } from '../components/WorldWindow';
import { TileExtras, ExplorePeek, ExploreSuggestions } from '../components/ExploreParts';
import { useSwitch } from '../lib/config';
import { LanguagePulse } from '../components/LanguagePulse';
import { NammaVoice } from '../components/NammaVoice';
import { MatchVibes } from '../components/MatchVibes';
import { useMotion } from '../lib/motion';
import { SearchEntry } from '../components/SearchEntry';
import { useSkyline } from '../theme/skylineHooks';
import { searchLook } from '../lib/searchSkyline';

export function Explore({ navigation }: any) {
  const lookC = useFeature('lookCompact');      // 19 Dec compact look: 2 px grid gaps (lookCompact OFF = today)
  const sk = searchLook(useSkyline('glow'));   // R190 Skyline (OFF = today's look)
  const own = useOwn(), word = useOwnWord();   // LoopVib names and places (OFF)
  useLiveSync(); const spot = useConfig(s => spotlightOn(s.cfg.features));   // R164 (OFF)
  const vid = useConfig(s => vibeIdOn(s.cfg.features)); const stars = useConfig(s => constellationOn(s.cfg.features));   // R167-01, R167-04 (OFF)
  const trace = useConfig(s => vibeTraceOn(s.cfg.features)); const caps = useConfig(s => vibeCapsuleOn(s.cfg.features)); const arch = useConfig(s => vibeArchiveOn(s.cfg.features)); const flowOn = useConfig(s => vibeFlowOn(s.cfg.features));   // R167-07/08/10/15 (OFF)
  const sphere = useConfig(s => vibeSphereOn(s.cfg.features)); const bridge = useConfig(s => vibeBridgeOn(s.cfg.features));   // R167-02, R167-19 (OFF)
  const readsOn = useSwitch('reads'); const lr1 = useSwitch('learnRoute'), lr2 = useSwitch('learnRouteMobile'), lr3 = useSwitch('learnRouteGlow');   // R186: Learn Route on the Find page (OFF)
  const so = useSocial(); const tr = useT(); const [tag, setTag] = useState<string | null>(null); const [railSwipes, setRailSwipes] = useState(0);
  const peekOn = useSwitch('explorePeek'); const [peek, setPeek] = useState<any>(null); const [lift, setLift] = useState<{ id: string; n: number }>({ id: '', n: 0 });   // R72 slice 3 parts (OFF = as before)
  const tiltOn = useMotion('glow.r72_glow_feed_card_tilt_on_scroll'); const [tilt, setTilt] = useState(0); const tiltAt = React.useRef(0);
  // VibeReach T2: server-side trending tags for your state (GET /trends/regional, vibeloop3 #185). Falls back to the
  // tags counted from posts already on this phone when the server doesn't have it yet or you're offline.
  const [reg, setReg] = useState<{ state: string | null; tags: { key: string; pinned?: boolean }[] } | null>(null);
  const localOn = useSwitch('trendsLocal') === true; const [scope, setScope] = useState<'' | 'district' | 'city' | 'lang'>('');   // trends by district, city, language (trendsLocal OFF)
  const loadTrends = (sc: string = scope) => call<any>('GET', `/trends/regional?hours=48${sc ? `&scope=${sc}` : ''}`).then(r => setReg({ state: r.state ?? null, tags: (r.tags ?? []).slice(0, 10) })).catch(() => setReg(null));
  useEffect(() => { if (online()) loadTrends(); }, []);
  const tags = useMemo(() => { const c: Record<string, number> = {}; so.posts.forEach(p => [...(p.tags ?? []), '#' + p.interest.toLowerCase()].forEach(t => t.startsWith('#') && (c[t] = (c[t] || 0) + 1))); return Object.entries(c).sort((a, b) => b[1] - a[1]).slice(0, 10).map(x => x[0]); }, [so.posts]);
  const hot = (reg?.tags ?? []).map(t => (t.key.startsWith('#') ? t.key : '#' + t.key).toLowerCase());
  const chips = hot.length ? [...hot, ...tags.filter(t => !hot.includes(t))].slice(0, 12) : tags;
  // Paged from the server (GET /feed/v2 trending, cursor until next = null; admin pageSize). Offline: the posts on this phone.
  const pkey = tag ?? ''; const [pg, setPg] = useState<ExploreState>(exploreEmpty(pkey)); const pgRef = React.useRef(pg); pgRef.current = pg;
  const loadPage = (reset = false) => {
    if (!online()) return; const base = reset || pgRef.current.key !== pkey ? exploreEmpty(pkey) : pgRef.current;
    if (base.loading || (!reset && base.done)) return;
    setPg({ ...base, loading: true });
    loadExplorePage(p => call<any>('GET', p), base, tag).then(n => setPg(x => (x.key === pkey ? n : x))).catch(e => setPg(x => (x.key === pkey ? { ...x, loading: false, err: e?.message ?? 'Could not load' } : x)));
  };
  useEffect(() => { loadPage(true); }, [pkey]);
  // A first page too short to scroll never reaches onEndReached: while the grid ends above the bottom of the screen, load the next page.
  const simple = useSimple(); const [more, setMore] = useState(false); const reel = useFeature('lifeReel'), find = useSearchRoute();   // S20.7: the identity card is in Tools (simple), Trace is in My year
  const extras = spot || (vid && !simple) || stars || (trace && !reel) || caps || arch || flowOn || sphere || bridge;
  const { height: winH } = useWindowDimensions(); const [gridBottom, setGridBottom] = useState(0);   // measured: does the grid end above the screen's bottom?
  const autoN = React.useRef({ key: '', n: 0 });   // at most 3 automatic pages per tag, so a server that repeats a cursor can't loop us
  useEffect(() => { if (autoN.current.key !== pkey) autoN.current = { key: pkey, n: 0 };
    if (pg.key === pkey && !pg.done && !pg.loading && !pg.err && pg.items.length > 0 && gridBottom > 0 && gridBottom < winH && autoN.current.n < 3) { autoN.current.n += 1; loadPage(); } }, [pg, gridBottom, winH]);
  const paged = online() && pg.key === pkey && (pg.items.length > 0 || pg.done);
  const exploreHasMore = paged ? !pg.done : false;   // "all caught up" only after the server's last page (never offline)
  const grid = (paged ? pg.items as typeof so.posts : so.posts).filter(p => !so.blocked.includes(p.by) && p.kind !== 'thought' && (paged || !tag || (p.tags ?? []).includes(tag) || '#' + (p.interest ?? '').toLowerCase() === tag));
  return (
    <Screen onScrollY={tiltOn ? (y => { const b = Math.floor(y / 400); if (b !== tiltAt.current) { tiltAt.current = b; setTilt(n => n + 1); } }) : undefined} onEndReached={() => { if (exploreHasMore && !pg.err) loadPage(); }} onRefresh={() => Promise.all([import('../lib/sync').then(m => m.pullSync()), online() ? loadTrends() : null, loadPage(true)])}>
      <Text style={[T.h1, { marginBottom: own ? 0 : S.md }, sk ? { fontFamily: sk.title.fontFamily, color: sk.title.color } : null]}>{own ? word('find', 'Find') : <Lx s={tr('nav.Explore', 'Drift')} />}</Text>
      {own ? <Text style={[T.small, { marginBottom: S.md }]}>{$t("app.components.OwnLook.find_sub", "People, places and posts")}</Text> : null}
      {sk ? null : <View style={{ alignItems: 'flex-end', marginTop: -S.md }}><SearchEntry navigation={navigation} from="explore" /></View>}{/* Skyline: the search bar below is the one search control */}
      <Pressable onPress={() => navigation.navigate(find)} style={sk ? sk.bar : s.search} accessibilityRole="search"><Icon name="search" size={18} color={sk ? sk.icon : C.inkSoft} /><Text style={{ flexShrink: 1, color: C.inkSoft, fontWeight: '600' }}>{own ? $t("app.components.OwnLook.find_box", "What are you looking for?") : <Lx s={$t("app.screens.Discover.seek_people_drops_tags_hoods", "Seek people, Drops, #tags, Hoods…")} />}</Text></Pressable>
      {own ? <FindDoors navigation={navigation} /> : null}
      <SoundModeBar navigation={navigation} />
      {/* Simple: posts first; the other pages wait behind one row */}
      {simple && extras ? <Row icon="compass" title={more ? $t("app.screens.Discover.less", "Show less") : $t("app.screens.Discover.more_to_explore", "More to explore")} onPress={() => setMore(v => !v)} /> : null}
      {!simple || more ? <>
      <GlowFinds navigation={navigation} />
      {readsOn && online() ? <Row icon="book" title={$t('app.screens.Reads.title', 'Reads')} sub={$t('app.screens.Reads.sub', 'Longer stories from people here')} onPress={() => navigation.navigate('Reads')} /> : null}
      {lr1 && lr2 && lr3 && online() ? <Row icon="book" title={$t("app.learn.LearnRoute.title", "Learn Route")} sub={$t("app.learn.LearnRoute.sub", "Find a place or a course to learn")} onPress={() => navigation.navigate('LearnRouteHome')} /> : null}
      {spot ? <Row icon="star" title={$t("app.screens.Spotlight.title", "Stage")} sub={$t("app.screens.Spotlight.sub", "Most-watched short videos")} onPress={() => navigation.navigate('Spotlight')} /> : null}
      {vid && !simple ? <Row icon="user" title={$t("app.screens.VibeId.title", "VibeID")} sub={$t("app.screens.VibeId.sub", "Your identity in one card")} onPress={() => navigation.navigate('VibeId')} /> : null}
      {stars ? <Row icon="users" title={$t("app.screens.Constellation.title", "Constellation")} sub={$t("app.screens.Constellation.sub", "People who share your interests")} onPress={() => navigation.navigate('Constellation')} /> : null}
      {trace && !reel ? <Row icon="fingerprint" title={$t("app.screens.VibeTrace.title", "Trace")} sub={$t("app.screens.VibeTrace.sub", "Your moments, only for you")} onPress={() => navigation.navigate('VibeTrace')} /> : null}
      {caps ? <Row icon="clock" title={$t("app.screens.VibeCapsules.title", "Capsules")} sub={$t("app.screens.VibeCapsules.sub", "Words for your future self")} onPress={() => navigation.navigate('VibeCapsules')} /> : null}
      {arch ? <Row icon="archive" title={$t("app.screens.VibeArchive.title", "Archive")} sub={$t("app.screens.VibeArchive.sub", "Everything you keep, together")} onPress={() => navigation.navigate('VibeArchive')} /> : null}
      {flowOn ? <Row icon="compass" title={$t("app.screens.VibeFlow.title", "Flow")} sub={$t("app.screens.VibeFlow.sub", "A journey through your interests")} onPress={() => navigation.navigate('VibeFlow')} /> : null}
      {sphere ? <Row icon="pin" title={$t("app.screens.VibeSphere.title", "Sphere")} sub={$t("app.screens.VibeSphere.sub", "Friends, Hoods and places around you")} onPress={() => navigation.navigate('VibeSphere')} /> : null}
      {bridge ? <Row icon="link" title={$t("app.screens.VibeBridge.title", "Bridge")} sub={$t("app.screens.VibeBridge.sub", "Jobs, shifts, skills and collabs in one place")} onPress={() => navigation.navigate('VibeBridge')} /> : null}
      </> : null}
      {localOn ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }} style={{ marginBottom: 6 }}>{([['', $t('app.screens.Discover.scope_state', 'My state')], ['district', $t('app.screens.Discover.scope_district', 'My district')], ['city', $t('app.screens.Discover.scope_city', 'My city')], ['lang', $t('app.screens.Discover.scope_lang', 'My language')]] as const).map(([k, l]) => <Chip key={k || 'state'} label={l} active={scope === k} onPress={() => { setScope(k); loadTrends(k); }} />)}</ScrollView> : null}
      {hot.length ? <Text style={[T.tiny, { marginBottom: 6 }]}>{reg?.state ? `TRENDING IN ${(stateName(reg.state) ?? reg.state).toUpperCase()}` : 'TRENDING NEAR YOU'}</Text> : null}
      <Mo motionKey="glow.r72_discover_search_category_rail_bounce" trigger={railSwipes}><ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }} style={{ marginTop: S.sm, marginBottom: S.md }} onScrollEndDrag={() => setRailSwipes(n => n + 1)}>
        <Mo motionKey="glow.r72_glow_feed_feed_filter_chip_slide" trigger={tag}><Chip label={$t("app.screens.Discover.all", "All")} active={!tag} onPress={() => setTag(null)} /></Mo>{chips.map(t => <Pop motionKey="glow.interest_chips" trigger={tag === t} key={t}>{(() => { const ch = <Chip label={hot.includes(t) ? `Hot: ${t.slice(1)}` : sk ? t.replace(/^#/, '') : t} icon={hot.includes(t) ? undefined : 'hash'} active={tag === t} onPress={() => setTag(t)} />; return hot.includes(t) ? <Shine motionKey="glow.trending_tag" loops={2}>{ch}</Shine> : ch; })()}</Pop>)}
      </ScrollView></Mo>
      <StormDoor navigation={navigation} />
      <WorldWindow navigation={navigation} home={reg?.state} />
      <LanguagePulse navigation={navigation} />
      <NammaVoice />
      <MatchVibes />
      <ExploreSuggestions navigation={navigation} />
      <OutboxBanner onPress={() => navigation.navigate('Outbox')} />
      <PromoSlot placement="explore" />
      <SponsoredCard place="explore" />
      <View style={[s.grid, lookC && { gap: 2 }]} onLayout={e => setGridBottom(e.nativeEvent.layout.y + e.nativeEvent.layout.height)}>
        {grid.map((p, i) => (
          <Rise motionKey="glow.explore_grid" index={i} key={p.id} style={[s.cell, i % 7 === 0 && s.big]}><Mo motionKey="glow.r72_glow_feed_card_tilt_on_scroll" trigger={tilt}><Mo motionKey="glow.r72_discover_search_explore_tile_hover_lift" trigger={lift.id === p.id ? lift.n : 0}><Pressable accessibilityRole="button" onPress={() => navigation.navigate('Comments', { id: p.id })} onLongPress={peekOn ? () => { setLift(l => ({ id: p.id, n: l.n + 1 })); setPeek(p); } : undefined} accessibilityLabel={p.text}>
            <Mo motionKey="glow.r72_glow_feed_image_blur_up"><Media uri={pictureOf(p)} hue={p.hue} lens={lensOf(p)} h={i % 7 === 0 ? 250 : 124} radius={4}>
              {(p as any).mediaKind === 'video' || p.kind === 'motion' ? <View style={s.badge}><Icon name="play" size={12} color="#fff" /></View> : null}
            </Media></Mo>
          </Pressable></Mo></Mo><TileExtras p={p} /></Rise>))}
      </View>
      {paged && pg.err && grid.length ? <Pressable onPress={() => { setPg(x => ({ ...x, err: undefined })); setTimeout(() => loadPage(), 0); }} accessibilityRole="button" style={{ paddingVertical: S.md, alignItems: 'center' }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t("app.screens.Discover.couldn_t_load_more_retry", "Couldn't load more · Retry")}</Text></Pressable> : null}
      {!grid.length && online() && (pg.err || pg.loading || !(pg.done || pg.items.length)) ? <LoadState loading={!pg.err} err={pg.err} onRetry={() => loadPage(true)} />
        : !grid.length ? <Text style={T.small}>{tag ? 'Nothing for this tag yet.' : 'Nothing to drift through yet. Check back soon.'}</Text> : paged && pg.done ? <Mo motionKey="glow.r72_glow_feed_seen_all_caught_up"><Text style={[T.small, { textAlign: 'center', marginTop: S.lg }]}>{$t("app.screens.Discover.you_re_all_caught_up", "You're all caught up")}</Text></Mo> : null}
      {peekOn && peek ? <ExplorePeek p={peek} navigation={navigation} onClose={() => setPeek(null)} /> : null}
    </Screen>
  );
}
const s = liveSheet(() => StyleSheet.create({
  search: { flexDirection: 'row', alignItems: 'center', gap: 10, height: 48, borderRadius: 14, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, paddingHorizontal: vsp(14), marginBottom: S.md },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 3 }, cell: { width: '32.6%' }, big: { width: '65.6%' },
  badge: { position: 'absolute', top: 6, right: 6, backgroundColor: 'rgba(0,0,0,.45)', borderRadius: 8, padding: vsp(3) },
}));
