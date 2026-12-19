import { vsp } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { BUBBLEMOJI } from './bubblemoji';
import { BubbleMoji } from './BubbleMojiView';
import { ChatIcon } from './ChatIcon';
import { CC } from './theme';
import { ct } from './ui';
import { useMojiFavs, useMyMojis } from '../lib/mojiFavs';
import { MAX_FAVS } from '../lib/mojiFavRules';

/** Missing (older server) = off. */
export const useMojiFavsOn = () => useConfig(s => (s.cfg as any)?.features?.mojiFavs === true);

/** In a chat: the person's favourites, one tap sends. */
export function FavMojis({ onSend, onMore }: { onSend: (id: number) => void; onMore: () => void }) {
  const mine = useMyMojis();
  return <View>
    {mine.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{mine.map(id => <Pressable key={id} onPress={() => onSend(id)} accessibilityRole="button" accessibilityLabel={`Send ${BUBBLEMOJI[id - 1].name}`} style={{ width: 48, height: 48, alignItems: 'center', justifyContent: 'center' }}><BubbleMoji id={id} size={38} /></Pressable>)}</View>
      : <Text style={ct.small}>{$t("app.chat.FavMojis.none", "No favourites yet. Open a BubbleMoji and tap the star to keep it here.")}</Text>}
    <Pressable onPress={onMore} accessibilityRole="button" style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: CC.ink, fontWeight: '700' }}>{$t("app.chat.FavMojis.all", "All BubbleMojis")}</Text></Pressable>
  </View>;
}

/** In the gallery: keep this one, or take it out again. */
export function FavStar({ id }: { id: number }) {
  const on = useMojiFavsOn(); const mine = useMyMojis(); const kept = mine.includes(id); const full = !kept && mine.length >= MAX_FAVS;
  if (!on) return null;
  return <Pressable onPress={() => useMojiFavs.getState().toggle(id)} disabled={full} accessibilityRole="button" accessibilityState={{ selected: kept, disabled: full }} accessibilityLabel={kept ? $t("app.chat.FavMojis.remove", "Remove from favourites") : $t("app.chat.FavMojis.add", "Add to favourites")}
    style={{ flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 44, paddingHorizontal: vsp(10), borderRadius: 14, backgroundColor: kept ? CC.bg : 'transparent' }}>
    <ChatIcon name="star" /><Text style={ct.small}>{kept ? $t("app.chat.FavMojis.kept", "Kept") : full ? $t("app.chat.FavMojis.full", "List full") : $t("app.chat.FavMojis.keep", "Keep")}</Text></Pressable>;
}
