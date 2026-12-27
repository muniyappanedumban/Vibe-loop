// Who is in a group's talk room, before you go in (voiceRooms, OFF): their own photo or their letter, the host with a crown. Who speaks is heard and seen only inside the room (components/engines/RoomStage.tsx).
import React from 'react';
import { Text, View } from 'react-native';
import { CC } from './theme';
import { CAvatar, ct } from './ui';
import { ChatIcon } from './ChatIcon';
import { t as $t } from '../lib/config';
import { S } from '../theme/tokens';
export type Face = { id: string; name: string; hue?: number; avatar?: string | null; host?: boolean };
export function RoomFaces({ people, n }: { people?: Face[]; n: number }) {
  if (!people?.length) return null; const more = Math.max(0, n - people.length), host = $t('app.components.engines.RoomStage.host', 'host');
  return <View accessible accessibilityLabel={`${$t('app.chat.RoomFaces.here', 'In the room now')}: ${people.map(p => (p.host ? `${p.name}, ${host}` : p.name)).join('; ')}${more ? ` +${more}` : ''}`} style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, alignItems: 'flex-start' }}>
    {people.map(p => <View key={p.id} style={{ width: 56, alignItems: 'center' }}><View><CAvatar name={p.name} h={p.hue ?? 190} size={44} uri={p.avatar} />{p.host ? <View style={{ position: 'absolute', left: -5, top: -5, width: 20, height: 20, borderRadius: 10, alignItems: 'center', justifyContent: 'center', backgroundColor: CC.surface }}><ChatIcon name="crown" size={13} color={CC.ink} /></View> : null}</View>
      <Text numberOfLines={1} style={[ct.small, { marginTop: 2 }]}>{p.name.split(' ')[0]}</Text></View>)}
    {more ? <View style={{ height: 44, justifyContent: 'center' }}><Text style={ct.small}>+{more}</Text></View> : null}
  </View>;
}
