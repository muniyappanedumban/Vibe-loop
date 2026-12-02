// R138: the person's 5-character VibeLoop ID under their name. Shown only when the server gave one and features.short_id === true.
import React from 'react';
import { Pressable, Text } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { C, S } from '../theme/tokens';
import { useConfig } from '../lib/config';
import { isShortId, normSid, spokenSid } from '../lib/shortId';

export function ShortIdChip({ id, onCopied }: { id?: string | null; onCopied?: () => void }) {
  const on = useConfig(x => (x.cfg.features as any).short_id === true);
  if (!on || !id || !isShortId(id)) return null;
  const sid = normSid(id);
  return <Pressable accessibilityRole="button" accessibilityLabel={`VibeLoop ID ${spokenSid(sid)}. Tap to copy.`} onPress={() => Clipboard.setStringAsync(sid).then(() => onCopied?.()).catch(() => {})}
    style={{ alignSelf: 'flex-start', flexDirection: 'row', alignItems: 'center', gap: S.xs, backgroundColor: C.ink, borderRadius: 10, paddingHorizontal: S.sm, paddingVertical: S.xs, marginTop: S.sm, minHeight: 44 }}>
    <Text style={{ color: '#FFB13D', fontSize: 10, fontWeight: '700' }}>VibeLoop ID</Text>
    <Text style={{ color: '#FFFFFF', fontSize: 18, fontWeight: '700', letterSpacing: 3, fontVariant: ['tabular-nums'] }}>{sid}</Text>
  </Pressable>;
}
