// STUDIO-004: a small "offline" pill for full-bleed Glow screens (Flicks), where a full-width banner would cover the video.
// Light screens use OutboxBanner instead (same wording family). Renders nothing while online.
import React from 'react';
import { View, Text, ViewStyle } from 'react-native';
import { Icon } from './Icon';
import { useOutbox } from '../lib/outbox';

export function OfflinePill({ style, label = 'Offline · showing saved' }: { style?: ViewStyle; label?: string }) {
  const online = useOutbox(s => s.online);
  if (online) return null;
  return (
    <View pointerEvents="none" accessibilityRole="alert" accessibilityLabel={`You're offline. ${label}`}
      style={[{ flexDirection: 'row', alignItems: 'center', gap: 6, alignSelf: 'flex-start', paddingHorizontal: 10, paddingVertical: 5, borderRadius: 999, backgroundColor: 'rgba(0,0,0,0.55)' }, style]}>
      <Icon name="globe" size={13} color="#fff" />
      <Text style={{ color: '#fff', fontWeight: '700', fontSize: 12 }}>{label}</Text>
    </View>
  );
}
