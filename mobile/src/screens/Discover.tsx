import { t as $t } from '../lib/config';
import { lensOf } from '../lib/config';
import { useLiveSync } from '../lib/sync';
// Drift — discovery grid (Explore): search, trending tags, a 3-column grid of Drops & Flicks, Hoods to join.
import { Pop, Rise, Shine } from '../lib/motionKit';
import React, { useEffect, useMemo, useState } from 'react';
import { call, online } from '../lib/api';
import { stateName } from '../lib/india';
import { OutboxBanner } from './OutboxScreen';
import { SponsoredCard } from '../components/Sponsored';
import { View, Text, Pressable, ScrollView, StyleSheet } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Chip } from '../components/UI';
import { Icon } from '../components/Icon';
import { Media } from '../components/Lens';
import { mediaUri } from './Studio';
import { useSocial } from '../store/useSocial';
import { useT } from '../lib/config';
import { PromoSlot } from '../components/PromoSlot';

export function Explore({ navigation }: any) {
  useLiveSync();
  const so = useSocial(); const tr = useT(); const [tag, setTag] = useState<string | null>(null);
  // VibeReach T2: server-side trending tags for your state (GET /trends/regional, vibeloop3 #185). Falls back to the
  // tags counted from posts already on this phone when the server doesn't have it yet or you're offline.
  const [reg, setReg] = useState<{ state: string | null; tags: { key: string; pinned?: boolean }[] } | null>(null);
  const loadTrends = () => call<any>('GET', '/trends/regional?hours=48').then(r => setReg({ state: r.state ?? null, tags: (r.tags ?? []).slice(0, 10) })).catch(() => setReg(null));
  useEffect(() => { if (online()) loadTrends(); }, []);
  const tags = useMemo(() => { const c: Record<string, number> = {}; so.posts.forEach(p => [...(p.tags ?? []), '#' + p.interest.toLowerCase()].forEach(t => t.startsWith('#') && (c[t] = (c[t] || 0) + 1))); return Object.entries(c).sort((a, b) => b[1] - a[1]).slice(0, 10).map(x => x[0]); }, [so.posts]);
  const hot = (reg?.tags ?? []).map(t => (t.key.startsWith('#') ? t.key : '#' + t.key).toLowerCase());
  const chips = hot.length ? [...hot, ...tags.filter(t => !hot.includes(t))].slice(0, 12) : tags;
  const grid = so.posts.filter(p => !so.blocked.includes(p.by) && p.kind !== 'thought' && (!tag || (p.tags ?? []).includes(tag) || '#' + p.interest.toLowerCase() === tag));
  return (
    <Screen onRefresh={() => Promise.all([import('../lib/sync').then(m => m.pullSync()), online() ? loadTrends() : null])}>
      <Text style={[T.h1, { marginBottom: S.md }]}>{tr('nav.Explore', 'Drift')}</Text>
      <Pressable onPress={() => navigation.navigate('Search')} style={s.search} accessibilityRole="search"><Icon name="search" size={18} color={C.inkSoft} /><Text style={{ color: C.inkSoft, fontWeight: '600' }}>{$t("app.screens.Discover.seek_people_drops_tags_hoods", "Seek people, Drops, #tags, Hoods…")}</Text></Pressable>
      {hot.length ? <Text style={[T.tiny, { marginBottom: 6 }]}>{reg?.state ? `TRENDING IN ${(stateName(reg.state) ?? reg.state).toUpperCase()}` : 'TRENDING NEAR YOU'}</Text> : null}
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }} style={{ marginBottom: S.md }}>
        <Chip label={$t("app.screens.Discover.all", "All")} active={!tag} onPress={() => setTag(null)} />{chips.map(t => <Pop motionKey="glow.interest_chips" trigger={tag === t} key={t}>{(() => { const ch = <Chip label={hot.includes(t) ? `🔥 ${t.slice(1)}` : t} icon={hot.includes(t) ? undefined : 'hash'} active={tag === t} onPress={() => setTag(t)} />; return hot.includes(t) ? <Shine motionKey="glow.trending_tag" loops={2}>{ch}</Shine> : ch; })()}</Pop>)}
      </ScrollView>
      <OutboxBanner onPress={() => navigation.navigate('Outbox')} />
      <PromoSlot placement="explore" />
      <SponsoredCard place="explore" />
      <View style={s.grid}>
        {grid.map((p, i) => (
          <Rise motionKey="glow.explore_grid" index={i} key={p.id} style={[s.cell, i % 7 === 0 && s.big]}><Pressable accessibilityRole="button" onPress={() => navigation.navigate('Comments', { id: p.id })} accessibilityLabel={p.text}>
            <Media uri={mediaUri(p.mediaUrl)} hue={p.hue} lens={lensOf(p)} h={i % 7 === 0 ? 250 : 124} radius={4}>
              {(p as any).mediaKind === 'video' || p.kind === 'motion' ? <View style={s.badge}><Icon name="play" size={12} color="#fff" /></View> : null}
            </Media>
          </Pressable></Rise>))}
      </View>
      {!grid.length ? <Text style={T.small}>{tag ? 'Nothing for this tag yet.' : 'Nothing to drift through yet. Check back soon.'}</Text> : null}
    </Screen>
  );
}
const s = StyleSheet.create({
  search: { flexDirection: 'row', alignItems: 'center', gap: 10, height: 48, borderRadius: 14, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, paddingHorizontal: 14, marginBottom: S.md },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 3 }, cell: { width: '32.6%' }, big: { width: '65.6%' },
  badge: { position: 'absolute', top: 6, right: 6, backgroundColor: 'rgba(0,0,0,.45)', borderRadius: 8, padding: 3 },
});
