// Blueprint renderer (EM-03 server-driven screens; API in vibeloop1's #304). A published layout replaces a screen's
// built-in UI with sections from a fixed list of 11 components and typed props. No remote code, no HTML; actions only
// navigate to app screens or open https links. Without a layout (or with features.blueprint off) the built-in screen
// shows. The last good layout per screen is cached so a bad network or a failed fetch never blanks a screen.
import { t as $t } from '../lib/config';
import { clipSource, showUrl } from '../lib/showUrl';
import React, { useEffect, useState } from 'react';
import { View, Text, Image, ScrollView, Pressable, ActivityIndicator, Linking, StyleSheet } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Row } from './UI';
import { SkeletonCard } from '../lib/motion';
import { call, online, useSession, APP_VERSION } from '../lib/api';
import { useConfig } from '../lib/config';
import { useVideoPlayer, VideoView } from 'expo-video';
import { VideoControls } from './VideoControls';
import { useAudioPlayer } from 'expo-audio';
import { SponsoredCard } from './Sponsored';

type Action = { type: 'navigate'; screen: string; params?: Record<string, any> } | { type: 'url'; url: string };
type Section = { id: string; component: string; props: Record<string, any>; visible: boolean };
export type Layout = { id: string; version: number; spec: { sections: Section[] } & Screenish };
const KEY = (s: string, p: string) => `vibeloop.blueprint.${p}.${s}`;
const KNOWN = new Set(['header', 'banner', 'card', 'buttons', 'feed', 'carousel', 'empty', 'loading', 'error', 'spacer', 'divider',
  'text', 'image', 'video', 'audio', 'iconButton', 'profileCard', 'contentCard', 'storyCard', 'reelCard', 'adCard', 'businessCard', 'jobCard', 'grid', 'list',
  'searchBar', 'filters', 'tabs', 'footer', 'bottomSheet', 'dialog', 'toast', 'badge', 'progress', 'leadForm', 'expandable', 'fab', 'helpWidget', 'skeleton', 'offline']);
type Screenish = { title?: string; description?: string; theme?: { background?: string }; access?: { minAge?: number; signedIn?: boolean }; errors?: Record<string, string>; minAppVersion?: string };

/** Returns the published layout for a screen, or null (built-in UI). Cached copy first, then the server. */
export function useBlueprint(screen: string): Layout | null {
  const on = useConfig(s => (s.cfg.features as any)?.blueprint === true); const module = useSession(s => s.module);
  const platform = module === 'chat' ? 'hush' : 'glow'; const [l, setL] = useState<Layout | null>(null);
  useEffect(() => {
    if (!on) { setL(null); return; }
    let alive = true;
    AsyncStorage.getItem(KEY(screen, platform)).then(v => { if (alive && v) { try { setL(JSON.parse(v)); } catch {} } }).catch(() => {});
    if (online()) call<{ layout: Layout | null }>('GET', `/ui/screens/${screen}?platform=${platform}&appVersion=${encodeURIComponent(APP_VERSION)}`).then(r => {
      if (!alive) return;
      // A layout with any component this build doesn't know is ignored whole, so the built-in screen shows instead of a half screen.
      const ok = r.layout && Array.isArray(r.layout.spec?.sections) && r.layout.spec.sections.every(x => KNOWN.has(x.component)) && verOk(r.layout.spec.minAppVersion)
        && !(r.layout.spec.access?.signedIn && !useSession.getState().activeId) ? r.layout : null;
      setL(ok); ok ? AsyncStorage.setItem(KEY(screen, platform), JSON.stringify(ok)).catch(() => {}) : AsyncStorage.removeItem(KEY(screen, platform)).catch(() => {});
    }).catch(() => {});  // keep the cached layout (or the built-in screen) on any error
    return () => { alive = false; };
  }, [screen, platform, on]);
  return l;
}

// minAppVersion: an older build keeps its built-in screen (server also filters on ?appVersion=).
const verOk = (min?: string) => { if (!min) return true; const a = APP_VERSION.split('.').map(Number), b = min.split('.').map(Number);
  for (let i = 0; i < 3; i++) { if ((a[i] || 0) !== (b[i] || 0)) return (a[i] || 0) > (b[i] || 0); } return true; };
const abs = (u?: string | null) => showUrl(u) ?? undefined;

function act(a: Action | undefined, navigation: any) {
  if (!a) return undefined;
  if (a.type === 'navigate') return () => { try { navigation.navigate(a.screen, a.params ?? {}); } catch {} };
  if (a.type === 'url' && /^https:\/\//.test(a.url)) return () => { Linking.openURL(a.url).catch(() => {}); };
  return undefined;
}

function FeedBlock({ source, pageSize = 10, navigation }: { source: string; pageSize?: number; navigation: any }) {
  const mode = ({ forYou: 'foryou', circle: 'circle', trending: 'trending', fresh: 'fresh', interest: 'interests', local: 'trending' } as any)[source] ?? 'foryou';
  const [items, setItems] = useState<any[] | null>(null);
  useEffect(() => { call<any>('GET', `/feed?mode=${mode}`).then(r => setItems((r.items ?? r ?? []).slice(0, pageSize))).catch(() => setItems([])); }, [mode]);
  if (!items) return <SkeletonCard media={false} />;
  return <>{items.map(p => <Card key={p.id} style={{ marginBottom: 8 }} onPress={() => navigation.navigate('PostDetail', { id: p.id })}><Text style={T.body} numberOfLines={3}>{p.text}</Text></Card>)}</>;
}

function CarouselBlock({ source, title, navigation }: { source: string; title?: string; navigation: any }) {
  const [items, setItems] = useState<{ id: string; label: string; go: () => void }[] | null>(null);
  useEffect(() => {
    const load: Record<string, () => Promise<any[]>> = {
      creators: () => call<any[]>('GET', '/onboarding/suggestions?limit=12').then(r => r.map(x => ({ id: x.user.id, label: x.user.name, go: () => navigation.navigate('CreatorProfile', { id: x.user.id }) }))),
      hoods: () => call<any[]>('GET', '/towns').then(r => r.slice(0, 12).map(t => ({ id: t.id, label: t.name, go: () => navigation.navigate('TownRoom', { id: t.id }) }))),
      sounds: () => call<any>('GET', '/sounds').then(r => (r.items ?? r ?? []).slice(0, 12).map((x: any) => ({ id: x.id, label: x.title, go: () => navigation.navigate('Audio') }))),
      festcraft: () => Promise.resolve([{ id: 'fest', label: 'Poster Maker', go: () => navigation.navigate('PosterMaker') }]),
    };
    (load[source] ?? (() => Promise.resolve([])))().then(setItems).catch(() => setItems([]));
  }, [source]);
  if (!items?.length) return null;
  return (
    <View style={{ marginBottom: 10 }}>
      {title ? <Text style={[T.h3, { marginBottom: 6 }]}>{title}</Text> : null}
      <ScrollView horizontal showsHorizontalScrollIndicator={false}>{items.map(i => <Pressable key={i.id} onPress={i.go} accessibilityRole="button" style={{ paddingHorizontal: 14, paddingVertical: 10, borderRadius: 14, backgroundColor: C.surface, marginRight: 8 }}><Text style={T.small}>{i.label}</Text></Pressable>)}</ScrollView>
    </View>
  );
}


const TONE: Record<string, string> = { success: C.mint, warning: C.tangerine, brand: C.violet, danger: C.pink, info: C.violetSoft };
const media = (u?: string) => (u && u.startsWith('/media/') ? abs(u) : undefined);   // only our own media store

// Id-only cards: each loads with the viewer's own session; 403/404 (blocked, private, deleted) renders nothing.
function useObj<T = any>(path: string | null) {
  const [v, setV] = useState<T | null>(null);
  useEffect(() => { if (path) call<T>('GET', path).then(setV).catch(() => setV(null)); }, [path]);
  return v;
}
function ProfileCardB({ handle, navigation }: any) {
  const u = useObj<any>(handle ? `/users/lookup?handle=${encodeURIComponent(handle)}` : null);
  if (!u?.id) return null;
  return <Card style={{ marginBottom: 8 }} onPress={() => navigation.navigate('CreatorProfile', { id: u.id })}><Row icon={"user" as any} title={u.name || u.handle} sub={'@' + (u.handle || handle)} /></Card>;
}
function PostCardB({ postId, navigation, kind }: any) {
  const p = useObj<any>(postId ? `/posts/${encodeURIComponent(postId)}` : null);
  if (!p?.id) return null;
  return <Card style={{ marginBottom: 8 }} onPress={() => navigation.navigate('PostDetail', { id: p.id })}>
    <Text style={T.body} numberOfLines={3}>{p.text || (kind === 'reel' ? 'Video' : 'Post')}</Text></Card>;
}
function StoryCardB({ userHandle, navigation }: any) {
  const u = useObj<any>(userHandle ? `/users/lookup?handle=${encodeURIComponent(userHandle)}` : null);
  if (!u?.id) return null;
  return <Pressable accessibilityRole="button" accessibilityLabel={`Open ${u.name || u.handle}'s profile`} onPress={() => navigation.navigate('CreatorProfile', { id: u.id })} style={{ alignItems: 'center', marginBottom: 8, width: 72 }}>
    <View style={{ width: 60, height: 60, borderRadius: 30, borderWidth: 2, borderColor: C.violet, alignItems: 'center', justifyContent: 'center' }}><Text style={T.h3}>{(u.name || '?')[0]}</Text></View>
    <Text style={T.small} numberOfLines={1}>{u.handle}</Text></Pressable>;
}
// No brand or job screen is registered yet, so these two show the facts and can't be tapped.
function BusinessCardB({ brandId }: any) {
  const b = useObj<any>(brandId ? `/brands/${encodeURIComponent(brandId)}` : null);
  if (!b?.id) return null;
  return <Card style={{ marginBottom: 8 }}><Row icon={"shop" as any} title={b.name} sub={b.tagline || b.city} /></Card>;
}
function JobCardB({ jobId }: any) {
  const j = useObj<any>(jobId ? `/hiring/jobs/${encodeURIComponent(jobId)}` : null);
  if (!j?.id) return null;
  return <Card style={{ marginBottom: 8 }}><Row icon={"briefcase" as any} title={j.title} sub={[j.company?.name ?? j.company_name, j.city].filter(Boolean).join(' · ')} /></Card>;
}
function GridB({ source, columns = 2, navigation }: any) {
  const n = Math.max(2, Math.min(4, columns | 0));
  const mode = ({ forYou: 'foryou', circle: 'circle', trending: 'trending', fresh: 'fresh' } as any)[source] ?? 'trending';
  const [items, setItems] = useState<any[]>([]);
  useEffect(() => { call<any>('GET', `/feed?mode=${mode}`).then(r => setItems((r.items ?? r ?? []).slice(0, n * 3))).catch(() => setItems([])); }, [mode, n]);
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 10 }}>{items.map(p =>
    <Pressable key={p.id} accessibilityRole="button" onPress={() => navigation.navigate('PostDetail', { id: p.id })} style={{ width: `${100 / n - 2}%` as any, aspectRatio: 1, borderRadius: 12, backgroundColor: C.surface, padding: 6 }}><Text style={T.small} numberOfLines={4}>{p.text}</Text></Pressable>)}</View>;
}
function VideoB({ src, caption, autoplay }: any) {
  const uri = media(src);
  const player = useVideoPlayer(clipSource(uri ?? null), pl => { pl.muted = true; pl.loop = true; if (autoplay) pl.play(); });
  if (!uri) return null;
  return <View style={{ marginBottom: 10 }}><View style={{ width: '100%', aspectRatio: 9 / 16, maxHeight: 420, borderRadius: 14, overflow: 'hidden' }}><VideoView player={player} style={StyleSheet.absoluteFill} nativeControls={false} /><VideoControls player={player} inline /></View>{caption ? <Text style={T.small}>{caption}</Text> : null}</View>;
}
function AudioB({ src, title }: any) {
  const uri = media(src);
  const player = useAudioPlayer(clipSource(uri ?? null));
  const [on, setOn] = useState(false);
  if (!uri) return null;
  return <Card style={{ marginBottom: 8 }} onPress={() => { on ? player.pause() : player.play(); setOn(!on); }}><Row icon={on ? 'pause' as any : 'play' as any} title={title || 'Audio'} sub={on ? 'Playing' : 'Tap to play'} /></Card>;
}
function ExpandB({ title, body }: any) {
  const [o, setO] = useState(false);
  return <Card style={{ marginBottom: 8 }} onPress={() => setO(!o)}><Text style={T.h3}>{(o ? '▾ ' : '▸ ') + (title ?? '')}</Text>{o && body ? <Text style={T.body}>{body}</Text> : null}</Card>;
}
function ChoiceB({ options, max }: { options: any[]; max: number }) {
  const opts = (options ?? []).slice(0, max);
  const [a, setA] = useState(0);
  return <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginBottom: 10 }}>{opts.map((o: any, i: number) =>
    <Pressable key={i} accessibilityRole="button" accessibilityState={{ selected: a === i }} onPress={() => setA(i)} style={{ paddingHorizontal: 14, paddingVertical: 8, borderRadius: 999, marginRight: 6, backgroundColor: a === i ? C.violet : C.surface }}>
      <Text style={[T.small, { color: a === i ? '#fff' : C.ink }]}>{typeof o === 'string' ? o : o.label}</Text></Pressable>)}</ScrollView>;
}
function DialogB({ p, navigation }: any) {
  const [shut, setShut] = useState(false);
  if (shut) return null;
  return <Card style={{ marginBottom: 10, borderWidth: 1, borderColor: C.line }}>{p.title ? <Text style={T.h3}>{p.title}</Text> : null}{p.body ? <Text style={T.body}>{p.body}</Text> : null}
    <View style={{ flexDirection: 'row', gap: 8, marginTop: 8, flexWrap: 'wrap' }}>
      {(p.buttons ?? (p.confirm ? [{ label: p.confirm, action: p.action }] : [])).map((b: any, i: number) => <Btn key={i} small kind={i ? 'ghost' : undefined} title={b.label} onPress={() => { act(b.action, navigation)?.(); setShut(true); }} />)}
      <Btn small kind="ghost" title={$t("app.components.Blueprint.close", "Close")} onPress={() => setShut(true)} /></View></Card>;
}
function LeadFormB({ formId, navigation }: any) {
  const f = useObj<any>(formId ? `/f/${encodeURIComponent(formId)}` : null);
  if (!f) return null;
  return <Card style={{ marginBottom: 8 }} onPress={() => navigation.navigate('LeadFormFill', { code: formId })}><Row icon="send" title={f.name || 'Form'} sub={f.purpose || 'Tap to fill in'} /></Card>;
}
function SearchBarB({ placeholder, scope, navigation }: any) {
  return <Pressable accessibilityRole="search" onPress={() => navigation.navigate('Search', scope ? { scope } : {})} style={{ borderRadius: 14, backgroundColor: C.surface, padding: 12, marginBottom: 10 }}><Text style={[T.small, { color: C.inkSoft }]}>{placeholder || 'Search'}</Text></Pressable>;
}

export function BlueprintScreen({ layout, navigation, onRetry }: { layout: Layout; navigation: any; onRetry?: () => void }) {
  const secs = layout.spec.sections.filter(s => s.visible !== false && KNOWN.has(s.component));
  const hush = useSession(st => st.module) === 'chat';
  const sp = layout.spec, bg = /^#[0-9a-fA-F]{6}$/.test(sp.theme?.background ?? '') ? sp.theme!.background : undefined;
  return (
    <Screen style={bg ? { backgroundColor: bg } : undefined}>
      {sp.title && secs[0]?.component !== 'header' ? <Header title={sp.title} sub={sp.description} /> : null}
      {secs.map(s => {
        const p = s.props || {};
        switch (s.component) {
          case 'header': return <Header key={s.id} title={String(p.title ?? '')} sub={p.subtitle} />;
          case 'banner': { const bg = ({ success: C.mint, warning: C.tangerine, brand: C.violet } as any)[p.tone] ?? C.violetSoft; return (
            <Pressable key={s.id} onPress={act(p.action, navigation)} disabled={!p.action} style={{ borderRadius: 18, padding: 16, marginBottom: 10, backgroundColor: bg }} accessibilityRole={p.action ? 'button' : undefined}>
              {p.image ? <Image source={{ uri: abs(p.image) }} style={{ height: 120, borderRadius: 12, marginBottom: 8 }} resizeMode="cover" accessibilityIgnoresInvertColors /> : null}
              <Text style={[T.h3, { color: p.tone === 'brand' ? '#fff' : C.ink }]}>{p.title}</Text>{p.body ? <Text style={[T.small, { color: p.tone === 'brand' ? '#fff' : C.ink }]}>{p.body}</Text> : null}
            </Pressable>); }
          case 'card': return <Card key={s.id} style={{ marginBottom: 8 }} onPress={act(p.action, navigation)}><Row icon={(p.icon as any) || 'spark'} title={p.title} sub={p.body} /></Card>;
          case 'buttons': return <View key={s.id} style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 10 }}>{(p.items ?? []).map((b: any, i: number) => <Btn key={i} small kind={i ? 'ghost' : undefined} title={b.label} onPress={act(b.action, navigation)} />)}</View>;
          case 'feed': return <FeedBlock key={s.id} source={p.source} pageSize={p.pageSize} navigation={navigation} />;
          case 'carousel': return <CarouselBlock key={s.id} source={p.source} title={p.title} navigation={navigation} />;
          case 'empty': return <Card key={s.id} style={{ marginBottom: 8, alignItems: 'center' }}><Text style={T.h3}>{p.title}</Text>{p.body ? <Text style={[T.small, { textAlign: 'center' }]}>{p.body}</Text> : null}{p.action ? <Btn small kind="ghost" title={$t("app.components.Blueprint.open", "Open")} onPress={act(p.action, navigation)} /> : null}</Card>;
          case 'loading': return p.style === 'spinner' ? <ActivityIndicator key={s.id} color={C.violet} style={{ marginVertical: 12 }} /> : <View key={s.id}>{Array.from({ length: Math.min(12, p.rows ?? 2) }).map((_, i) => <SkeletonCard key={i} media={false} />)}</View>;
          case 'error': return <Card key={s.id} style={{ marginBottom: 8 }}><Text style={T.h3}>{p.title}</Text>{onRetry ? <Btn small kind="ghost" title={p.retryLabel || 'Try again'} onPress={onRetry} /> : null}</Card>;
          case 'spacer': return <View key={s.id} style={{ height: Math.max(4, Math.min(64, p.size ?? 8)) }} />;
          case 'divider': return <View key={s.id} style={{ height: 1, backgroundColor: /^#[0-9a-fA-F]{6}$/.test(p.color ?? '') ? p.color : C.line, marginVertical: S.sm }} />;
          case 'text': return <Text key={s.id} style={[({ h1: T.h1, h2: T.h2, h3: T.h3, small: T.small } as any)[p.style] ?? T.body, { marginBottom: 8 }]}>{String(p.body ?? '')}</Text>;
          case 'image': { const u = media(p.src); return u ? <Pressable accessibilityRole="button" key={s.id} onPress={act(p.action, navigation)} disabled={!p.action}><Image source={{ uri: u }} accessibilityLabel={p.alt || undefined} style={{ width: '100%', aspectRatio: 16 / 9, borderRadius: 14, marginBottom: 10 }} resizeMode="cover" /></Pressable> : null; }
          case 'video': return <VideoB key={s.id} {...p} />;
          case 'audio': return <AudioB key={s.id} {...p} />;
          case 'iconButton': return <Card key={s.id} style={{ marginBottom: 8 }} onPress={act(p.action, navigation)}><Row icon={(p.icon as any) || 'spark'} title={p.label} /></Card>;
          case 'profileCard': return <ProfileCardB key={s.id} handle={p.handle} navigation={navigation} />;
          case 'contentCard': return <PostCardB key={s.id} postId={p.postId} navigation={navigation} />;
          case 'reelCard': return <PostCardB key={s.id} postId={p.postId} navigation={navigation} kind="reel" />;
          case 'storyCard': return <StoryCardB key={s.id} userHandle={p.userHandle} navigation={navigation} />;
          case 'adCard': return hush || !['feed', 'explore'].includes(p.slot) ? null : <SponsoredCard key={s.id} place={p.slot} />;
          case 'businessCard': return hush ? null : <BusinessCardB key={s.id} brandId={p.brandId} navigation={navigation} />;
          case 'jobCard': return hush ? null : <JobCardB key={s.id} jobId={p.jobId} navigation={navigation} />;
          case 'grid': return <GridB key={s.id} source={p.source} columns={p.columns} navigation={navigation} />;
          case 'list': return <FeedBlock key={s.id} source={p.source} pageSize={Math.min(50, p.limit ?? 10)} navigation={navigation} />;
          case 'searchBar': return <SearchBarB key={s.id} {...p} navigation={navigation} />;
          case 'filters': return <ChoiceB key={s.id} options={p.options} max={8} />;
          case 'tabs': return <ChoiceB key={s.id} options={p.options} max={6} />;
          case 'footer': return <Text key={s.id} style={[T.small, { textAlign: 'center', color: C.inkSoft, marginVertical: 12 }]}>{p.text}</Text>;
          case 'bottomSheet': case 'dialog': return <DialogB key={s.id} p={p} navigation={navigation} />;
          case 'toast': return <View key={s.id} style={{ borderRadius: 12, padding: 10, marginBottom: 8, backgroundColor: TONE[p.tone] ?? C.violetSoft }}><Text style={T.small}>{p.text}</Text></View>;
          case 'badge': return <View key={s.id} style={{ alignSelf: 'flex-start', borderRadius: 999, paddingHorizontal: 10, paddingVertical: 3, marginBottom: 8, backgroundColor: TONE[p.tone] ?? C.violetSoft }}><Text style={T.small}>{p.text}</Text></View>;
          case 'progress': { const v = Math.max(0, Math.min(100, Number(p.value) || 0)); return <View key={s.id} style={{ marginBottom: 10 }} accessibilityRole="progressbar" accessibilityValue={{ min: 0, max: 100, now: v }}>{p.label ? <Text style={T.small}>{p.label}</Text> : null}<View style={{ height: 8, borderRadius: 4, backgroundColor: C.line }}><View style={{ width: `${v}%`, height: 8, borderRadius: 4, backgroundColor: C.violet }} /></View></View>; }
          case 'leadForm': return <LeadFormB key={s.id} formId={p.formId} navigation={navigation} />;
          case 'expandable': return <ExpandB key={s.id} {...p} />;
          case 'fab': return <View key={s.id} style={{ alignItems: 'flex-end', marginBottom: 8 }}><Btn small icon={p.icon} title={p.label || ''} onPress={act(p.action, navigation)} /></View>;
          case 'helpWidget': return <Card key={s.id} style={{ marginBottom: 8 }} onPress={() => navigation.navigate('HelpArticle', { topic: p.topic })}><Row icon={'help' as any} title={$t("app.components.Blueprint.help", "Help")} sub={p.topic} /></Card>;
          case 'skeleton': return <View key={s.id}>{Array.from({ length: Math.min(12, p.rows ?? 2) }).map((_, i) => <SkeletonCard key={i} media={false} />)}</View>;
          case 'offline': return online() ? null : <Card key={s.id} style={{ marginBottom: 8 }}><Text style={T.h3}>{p.title || 'You are offline'}</Text>{p.body ? <Text style={T.small}>{p.body}</Text> : null}</Card>;
          default: return null;
        }
      })}
    </Screen>
  );
}
