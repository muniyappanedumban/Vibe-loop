// STUDIO-003: a small "you're offline" note for Hush tabs that show saved data, so an empty list isn't mistaken for "nothing new".
import { vsp } from '../theme/tokens';
import React from 'react';
import { View, Text } from 'react-native';
import { CC } from './theme';
import { useOutbox } from '../lib/outbox';

export function OfflineNote({ what }: { what: string }) {
  const netOn = useOutbox(s => s.online);
  if (netOn) return null;
  return (
    <View accessibilityRole="alert" style={{ backgroundColor: CC.sunSoft, padding: vsp(10), borderRadius: 12, marginBottom: 10 }}>
      <Text style={{ fontWeight: '700', color: CC.ink }}>{`You're offline — showing saved ${what}. New ones appear when you're back.`}</Text>
    </View>
  );
}
