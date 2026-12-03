// The two people in a two-phone game, with their pictures. A found player is a stranger: no name or picture of theirs is shown.
import React from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Avatar } from './UI';
import { useSession } from '../lib/api';
import { useChat } from '../chat/useChat';

export function GamePlayers({ other, route }: { other: string; route: any }) {
  const me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const mine = useChat(s => s.profile) as { avatar_social?: string | null; avatar_chat?: string | null } | null; const p = route?.params ?? {};
  const one = (name: string, hue?: number, uri?: string | null) => <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, flex: 1, minWidth: 0 }}><Avatar name={name} hue={hue} uri={uri} size={30} /><Text numberOfLines={1} style={[T.small, { flex: 1 }]}>{name}</Text></View>;
  return <View testID="game-players" style={{ flexDirection: 'row', gap: S.sm, marginBottom: S.sm }}>{one(me?.name || 'You', me?.hue, mine?.avatar_social ?? mine?.avatar_chat)}{one(other, p.hue, p.pic)}</View>;
}
