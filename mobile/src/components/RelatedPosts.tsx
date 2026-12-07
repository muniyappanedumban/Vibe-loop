import { t as $t, useConfig } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { C, R, S, T } from '../theme/tokens';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { isGone } from '../lib/gone';
import { pictureLabel } from '../lib/pictureLabel';
import { creator, useSocial, type Post } from '../store/useSocial';
import { mediaUri } from '../screens/Studio';
import { Media } from './Lens';
import { WhatNext } from './WhatNext';
/** Under an opened post: the choices of a video (L2), then related posts. */
export const RelatedPosts = (p: { id: string; navigation: any }) => <><WhatNext {...p} /><Related {...p} /></>;
/** G17 "More like this" under an opened post (features.relatedPosts, strict OFF; vibeloop2 52a03070c). What it is about, never who watched what. */
function Related({ id, navigation }: { id: string; navigation: any }) {
  const on = useConfig(s => (s.cfg.features as any).relatedPosts === true); const blocked = useSocial(s => s.blocked); const [items, setItems] = useState<Post[]>([]);
  useEffect(() => {
    setItems([]); if (!on || !online()) return; let live = true; const who = scope();
    call<{ items: Post[] }>('GET', `/posts/${encodeURIComponent(id)}/related?limit=9`).then(r => { if (live && same(who) && Array.isArray(r?.items)) setItems(r.items); }).catch(() => {});   // an extra: nothing is shown when it fails
    return () => { live = false; };
  }, [id, on]);
  if (!on || !items.some(p => p.id !== id && !isGone(blocked, p))) return null;
  return <View style={{ marginTop: S.lg }}>
    <Text accessibilityRole="header" style={[T.h3, { marginBottom: S.sm }]}>{$t("app.components.RelatedPosts.title", "More like this")}</Text>
    <PostTiles items={items.filter(p => p.id !== id)} navigation={navigation} />
  </View>;
}
/** Three in a row: the picture, or the words of a post without one. Blocked people's posts are left out. */
export function PostTiles({ items, navigation }: { items: Post[]; navigation: any }) {
  const blocked = useSocial(s => s.blocked); const list = items.filter(p => !isGone(blocked, p));
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{list.map(p => { const uri = mediaUri(p.media?.[0]?.url ?? p.mediaUrl); const video = p.media?.[0]?.kind === 'video' || p.mediaKind === 'video';
      return <Pressable key={p.id} onPress={() => navigation.push('PostDetail', { id: p.id })} accessibilityRole="button" accessibilityLabel={[uri ? pictureLabel(p as any, creator(p.by, p.authors).name) : creator(p.by, p.authors).name, p.text?.slice(0, 80)].filter(Boolean).join('. ')}
        style={{ width: '31.5%', height: 120, borderRadius: R.sm, overflow: 'hidden', backgroundColor: C.violetSoft }}>
        {uri && !video ? <Media uri={uri} hue={p.hue} h={120} /> : <View style={{ flex: 1, padding: S.sm, justifyContent: 'center' }}><Text numberOfLines={5} style={[T.small, { color: C.ink }]}>{p.text || creator(p.by, p.authors).name}</Text></View>}
      </Pressable>; })}</View>;
}
