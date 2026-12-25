// While RAJI works: the words change as the wait grows, so a slow answer never looks frozen (owner 26 Dec: smooth for users).
import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { waitStep } from '../lib/rajiChat';
import { C, T } from '../theme/tokens';

export function RajiWait({ color = C.inkSoft, first }: { color?: string; first?: string }) {      // first: the words of the first seconds, where nothing is being written
  const [sec, setSec] = useState(0);
  useEffect(() => { const t = setInterval(() => setSec(s => s + 1), 1000); return () => clearInterval(t); }, []);
  const s = waitStep(sec);
  return <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 8 }}><ActivityIndicator size="small" color={color} />
    <Text accessibilityLiveRegion="polite" style={[T.small, { color, flexShrink: 1 }]}>{s === 'writing' ? first ?? $t('app.screens.RjiAi.thinking', 'RAJI is writing…') : s === 'still' ? $t('app.components.RajiWait.still', 'Still working on your answer…') : $t('app.components.RajiWait.slow', 'This is taking longer than usual. You can wait, or stop and ask again.')}</Text></View>;
}
