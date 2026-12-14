// EM-04-027 / EM-04-045 launch content: the admin-set splash for the side you're opening (theme.<module>.splash, checked
// on the server by #360: text ≤ 60, image from /media or https, bg #hex). Shown while the app starts and for a moment
// after; tap to skip. Without a splash it's the look's own background: a dark screen
// between Android's white start window and a light home was a flash at every start (APK 219).
import React from 'react';
import { View, Text, Image, Pressable } from 'react-native';
import { C } from '../theme/tokens';
import { TOKENS } from '../theme/applyTheme';
import { useSession } from '../lib/api';

const HEX = /^#[0-9a-fA-F]{6}$/;
export function splashFor(module: string) {
  const s = TOKENS[module === 'chat' ? 'chat' : 'social']?.splash;
  return s && (s.text || s.image) ? s : null;
}
export function LaunchSplash({ module, onDone }: { module: string; onDone?: () => void }) {
  const s = splashFor(module);
  const bg = s?.bg && HEX.test(s.bg) ? s.bg : s ? C.ink : C.bg;
  const img = s?.image ? (s.image.startsWith('/media/') ? useSession.getState().apiUrl + s.image : /^https:\/\//.test(s.image) ? s.image : null) : null;
  return (
    <Pressable onPress={onDone} disabled={!onDone} accessibilityLabel={s?.text || 'LoopVib is starting'} style={{ flex: 1, backgroundColor: bg, alignItems: 'center', justifyContent: 'center', padding: 32 }}>
      {img ? <Image source={{ uri: img }} style={{ width: 180, height: 180, marginBottom: 20 }} resizeMode="contain" accessibilityIgnoresInvertColors /> : null}
      {s?.text ? <Text style={{ color: '#fff', fontSize: 20, fontWeight: '700', textAlign: 'center' }}>{String(s.text).slice(0, 60)}</Text> : null}
    </Pressable>
  );
}
