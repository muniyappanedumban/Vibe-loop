// Blueprint renderer (EM-03 server-driven screens; API in vibeloop1's #304). A published layout replaces a screen's
// built-in UI with sections from a fixed list of 11 components and typed props. No remote code, no HTML; actions only
// navigate to app screens or open https links. Without a layout (or with features.blueprint off) the built-in screen
// shows. The last good layout per screen is cached so a bad network or a failed fetch never blanks a screen.
import React, { useEffect, useState } from 'react';
import { View, Text, Image, ScrollView, Pressable, ActivityIndicator, Linking } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Row } from './UI';
import { SkeletonCard } from '../lib/motion';
import { call, online, useSession } from '../lib/api';
import { useConfig } from '../lib/config';

type Action = { type: 'navigate'; screen: string; params?: Record<string, any> } | { type: 'url'; url: string };
type Section = { id: string; component: string; props: Record<string, any>; visible: boolean };
export type Layout = { id: string; version: number; spec: { sections: Section[] } };
const KEY = (s: string, p: string) => `vibeloop.blueprint.${p}.${s}`;
const KNOWN = new Set(['header', 'banner', 'card', 'buttons', 'feed', 'carousel', 'empty', 'loading', 'error', 'spacer', 'divider']);

/** Returns the published layout for a screen, or null (built-in UI). Cached copy first, then the server. */
export function useBlueprint(screen: string): Layout | null {
  const on = useConfig(s => (s.cfg.features as any)?.blueprint === true); const module = useSession(s => s.module);
  const platform = module === 'chat' ? 'hush' : 'glow'; const [l, setL] = useState<Layout | null>(null);
  useEffect(() => {
    if (!on) { setL(null); return; }
    let alive = true;
    AsyncStorage.getItem(KEY(screen, platform)).then(v => { if (alive && v) { try { setL(JSON.parse(v)); } catch {} } }).catch(() => {});
    if (online()) call<{ layout: Layout | null }>('GET', `/ui/screens/${screen}?platform=${platform}`).then(r => {
      if (!alive) return;
      const ok = r.layout && Array.isArray(r.layout.spec?.sections) ? r.layout : null;
      setL(ok); ok ? AsyncStorage.setItem(KEY(screen, platform), JSON.stringify(ok)).catch(() => {}) : AsyncStorage.removeItem(KEY(screen, platform)).catch(() => {});
    }).catch(() => {});  // keep the cached layout (or the built-in screen) on any error
    return () => { alive = false; };
  }, [screen, platform, on]);
  return l;
}

const abs = (u?: string | null) => (u ? (u.startsWith('/') ? useSession.getState().apiUrl + u : u) : undefined);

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

export function BlueprintScreen({ layout, navigation, onRetry }: { layout: Layout; navigation: any; onRetry?: () => void }) {
  const secs = layout.spec.sections.filter(s => s.visible !== false && KNOWN.has(s.component));
  return (
    <Screen>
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
          case 'empty': return <Card key={s.id} style={{ marginBottom: 8, alignItems: 'center' }}><Text style={T.h3}>{p.title}</Text>{p.body ? <Text style={[T.small, { textAlign: 'center' }]}>{p.body}</Text> : null}{p.action ? <Btn small kind="ghost" title="Open" onPress={act(p.action, navigation)} /> : null}</Card>;
          case 'loading': return p.style === 'spinner' ? <ActivityIndicator key={s.id} color={C.violet} style={{ marginVertical: 12 }} /> : <View key={s.id}>{Array.from({ length: Math.min(12, p.rows ?? 2) }).map((_, i) => <SkeletonCard key={i} media={false} />)}</View>;
          case 'error': return <Card key={s.id} style={{ marginBottom: 8 }}><Text style={T.h3}>{p.title}</Text>{onRetry ? <Btn small kind="ghost" title={p.retryLabel || 'Try again'} onPress={onRetry} /> : null}</Card>;
          case 'spacer': return <View key={s.id} style={{ height: Math.max(4, Math.min(64, p.size ?? 8)) }} />;
          case 'divider': return <View key={s.id} style={{ height: 1, backgroundColor: /^#[0-9a-fA-F]{6}$/.test(p.color ?? '') ? p.color : C.line, marginVertical: S.sm }} />;
          default: return null;
        }
      })}
    </Screen>
  );
}
