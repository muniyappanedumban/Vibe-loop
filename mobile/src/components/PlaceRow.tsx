// One found place in a list: the typed part bold, then what it is, where, how far, and why it is shown.
import { vsp } from '../theme/tokens';
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, T } from '../theme/tokens';
import { Icon } from './Icon';
import { Found, foundLine, hit } from '../lib/placeFind';

export function PressRow({ f, q, onPress }: { f: Found; q: string; onPress: () => void }) {
  const [bold, rest] = hit(f.name, q); const line = foundLine(f);
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={[f.name, line, f.why].filter(Boolean).join(', ')}
    style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: vsp(10), paddingHorizontal: vsp(12), minHeight: 52, opacity: pressed ? 0.6 : 1 })}>
    <Icon name={f.kind === 'street' ? 'compass' : f.kind === 'area' ? 'layers' : 'pin'} size={20} color={C.violet} />
    <View style={{ flex: 1 }}><Text style={[T.body, { color: C.ink }]} numberOfLines={2}>{bold ? <Text style={{ fontWeight: '800' }}>{bold}</Text> : null}{rest}</Text>
      {line ? <Text style={T.small} numberOfLines={2}>{line}</Text> : null}
      {f.why ? <Text style={[T.small, { color: C.inkSoft }]} numberOfLines={2}>{f.why}</Text> : null}</View>
  </Pressable>;
}
