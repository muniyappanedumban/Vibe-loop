// Hush privacy cover (hush.screen_hidden): while the app is in the background or the app switcher, Hush chats are
// covered so message previews don't show in the recent-apps thumbnail. The eye closes when motion is on.
import React, { useEffect, useState } from 'react';
import { AppState, View, Text } from 'react-native';
import { Fx, useMotion } from '../lib/motion';
import { CC } from './theme';
import { useSession } from '../lib/api';

export function PrivacyCover() {
  const [hidden, setHidden] = useState(false); const module = useSession(x => x.module);
  const mo = useMotion('hush.screen_hidden');
  useEffect(() => { const sub = AppState.addEventListener('change', st => setHidden(st !== 'active')); return () => sub.remove(); }, []);
  if (!hidden || module !== 'chat') return null;   // mounted at the app root: an open chat is a stack screen above the Hush tabs
  return (
    <View pointerEvents="none" accessibilityLabel="Hush hidden" style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: CC.bg, alignItems: 'center', justifyContent: 'center', zIndex: 999 }}>
      <Fx on={mo} kind="pop" trigger={hidden}><Text style={{ fontSize: 48 }}>🙈</Text></Fx>
      <Text style={{ color: CC.inkSoft, marginTop: 10, fontWeight: '700' }}>Hush is hidden</Text>
    </View>
  );
}
