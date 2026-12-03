// The two people in a two-phone game, with their pictures. A found player is a stranger: no name or picture of theirs is shown.
import React from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Avatar } from './UI';
import { useSession } from '../lib/api';

export function GamePlayers({ other, route }: { other: string; route: any }) {
  const me: any = useSession(s => s.accounts.find(a => a.id === s.activeId)); const p = route?.params ?? {};
  const one = (name: string, hue?: number, uri?: string | null) => <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, flex: 1, minWidth: 0 }}><Avatar name={name} hue={hue} uri={uri} size={30} /><Text numberOfLines={1} style={[T.small, { flex: 1 }]}>{name}</Text></View>;
  return <View testID="game-players" style={{ flexDirection: 'row', gap: S.sm, marginBottom: S.sm }}>{one(me?.name || 'You', me?.hue, me?.avatar)}{one(other, p.hue, p.pic)}</View>;
}
