// Drops two in a row, with their real picture: quick saves and the watch history (Saved). A tap opens the Drop.
import React, { useEffect, useRef, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, R, S, T } from '../theme/tokens';
import { lensOf, t as $t } from '../lib/config';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { isGone } from '../lib/gone';
import { creator, useSocial, type Post } from '../store/useSocial';
import { mediaUri } from '../lib/mediaUri';
import { Btn, Screen, Header } from './UI';
import { MarkOr } from './Mark';
import { Icon } from './Icon';
import { Media } from './Lens';
import { ContinueRow } from './ContinueRow';

export function DropGrid({ posts, navigation, onRemove }: { posts: Post[]; navigation: any; onRemove?: (p: Post) => void }) {
  const blocked = useSocial(s => s.blocked);
  return <View accessibilityRole="list" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, justifyContent: 'space-between' }}>
    {posts.filter(p => !isGone(blocked, p)).map(p => { const uri = mediaUri(p.mediaUrl ?? p.media?.[0]?.url ?? null); const who = creator(p.by, p.authors).name;
      return <View key={p.id} style={{ width: '48%' }}>
        <Pressable onPress={() => navigation.navigate('PostDetail', { id: p.id })} accessibilityRole="button" accessibilityLabel={`${who}: ${p.text ?? ''}`} style={{ aspectRatio: 0.8, borderRadius: R.lg, overflow: 'hidden', backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>
          {uri ? <Media uri={uri} hue={p.hue} lens={lensOf(p)} h={300} /> : <View style={{ flex: 1, padding: S.md, justifyContent: 'center' }}><Text style={[T.h3, { color: C.ink }]} numberOfLines={6}>{p.text}</Text></View>}
        </Pressable>
        <View style={{ flexDirection: 'row', alignItems: 'center', minHeight: 44 }}><Text style={[T.small, { flex: 1 }]} numberOfLines={1}>{who}</Text>
          {onRemove ? <Pressable onPress={() => onRemove(p)} accessibilityRole="button" accessibilityLabel={$t("app.components.DropGrid.remove", "Remove from saved")} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><MarkOr id="VL_SOCIAL_SAVE" size={18} state="active"><Icon name="bookmark" size={18} color={C.pink} stroke={3} /></MarkOr></Pressable> : null}</View>
      </View>; })}
  </View>;
}

/** What I watched, newest first; it can be cleared. Server: glow_library.py. */
export function Watched({ navigation, topSlot, seen = true, carry = false }: { navigation: any; topSlot?: React.ReactNode; seen?: boolean; carry?: boolean }) {
  const [items, setItems] = useState<Post[]>([]); const [next, setNext] = useState<number | null>(null); const [busy, setBusy] = useState(true); const [err, setErr] = useState(''); const [sure, setSure] = useState(false);
  const run = useRef(0);
  const load = async (cursor: number | null) => {
    if (!online() || !seen) { setBusy(false); return; }
    const n = ++run.current; const mine = scope(); const now = () => n === run.current && same(mine); setBusy(true); setErr('');
    try { const r = await call<{ items: Post[]; next: number | null }>('GET', `/me/library/history${cursor ? `?cursor=${cursor}` : ''}`);
      if (now()) { setItems(x => { const old = cursor ? x : []; const have = new Set(old.map(p => p.id)); return [...old, ...r.items.filter(p => !have.has(p.id))]; }); setNext(r.next); } }
    catch (e: any) { if (now()) setErr(e?.message ?? $t("app.components.DropGrid.failed", "That didn't load. Try again.")); } finally { if (now()) setBusy(false); }
  };
  useEffect(() => { load(null); return () => { run.current++; }; }, [seen]);
  const clear = async () => {
    if (!sure) return setSure(true);
    const n = ++run.current; const mine = scope(); const now = () => n === run.current && same(mine); setBusy(true); setErr('');
    try { await call('DELETE', '/me/library/history'); if (now()) { setItems([]); setNext(null); setSure(false); } }
    catch (e: any) { if (now()) setErr(e?.message ?? $t("app.components.DropGrid.not_cleared", "Not cleared. Try again.")); } finally { if (now()) setBusy(false); }
  };
  return <Screen onEndReached={() => { if (next && !busy && !err) load(next); }} onRefresh={() => load(null)}>
    <Header title={$t("app.components.DropGrid.watched", "Watched")} sub={$t("app.components.DropGrid.watched_sub", "Only you see this")} />
    {topSlot}
    {carry ? <ContinueRow /> : null}
    <DropGrid posts={items} navigation={navigation} />
    {err ? <View><Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginVertical: 8 }]}>{err}</Text><Btn small kind="ghost" title={$t("app.components.DropGrid.again", "Try again")} onPress={() => load(items.length ? next : null)} /></View> : null}
    {seen && !items.length && !busy && !err ? <Text style={T.small}>{$t("app.components.DropGrid.none", "Drops you watch appear here.")}</Text> : null}
    {next && !busy && !err ? <Btn small kind="ghost" title={$t("app.components.DropGrid.more", "Show more")} onPress={() => load(next)} style={{ marginTop: S.md }} /> : null}
    {items.length ? <Btn small kind="ghost" disabled={busy} title={sure ? $t("app.components.DropGrid.sure", "Clear it all? This can't be undone") : $t("app.components.DropGrid.clear", "Clear my watch history")} onPress={clear} style={{ marginTop: S.md }} /> : null}
  </Screen>;
}
