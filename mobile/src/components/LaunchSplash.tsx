// EM-04-027 / EM-04-045 launch content: the admin-set splash for the side you're opening (theme.<module>.splash, checked
// on the server by #360: text ≤ 60, image from /media or https, bg #hex). Shown while the app starts and for a moment
// after; tap to skip. Without a splash it's the plain dark screen as before.
import React, { useEffect, useState } from 'react';
import { View, Text, Image, Pressable } from 'react-native';
import { C } from '../theme/tokens';
import { TOKENS } from '../theme/applyTheme';
import { useSession } from '../lib/api';

const HEX = /^#[0-9a-fA-F]{6}$/;
export function splashFor(module: string) {
  const s = TOKENS[module === 'chat' ? 'chat' : 'social']?.splash;
  return s && (s.text || s.image) ? s : null;
}
export const SLOW_AFTER_MS = 10_000;
/** onRetry: the app is still reading what is saved on this phone. After ten seconds that is said, and can be tried again; nothing here signs out or deletes. */
export function LaunchSplash({ module, onDone, onRetry }: { module: string; onDone?: () => void; onRetry?: () => void }) {
  const [slow, setSlow] = useState(false);
  useEffect(() => { if (!onRetry) { setSlow(false); return; } const t = setTimeout(() => setSlow(true), SLOW_AFTER_MS); return () => clearTimeout(t); }, [!onRetry]);
  const s = splashFor(module);
  const bg = s?.bg && HEX.test(s.bg) ? s.bg : C.ink;
  const img = s?.image ? (s.image.startsWith('/media/') ? useSession.getState().apiUrl + s.image : /^https:\/\//.test(s.image) ? s.image : null) : null;
  return (
    <Pressable onPress={onDone} disabled={!onDone} accessibilityLabel={s?.text || 'VibeLoop is starting'} style={{ flex: 1, backgroundColor: bg, alignItems: 'center', justifyContent: 'center', padding: 32 }}>
      {img ? <Image source={{ uri: img }} style={{ width: 180, height: 180, marginBottom: 20 }} resizeMode="contain" accessibilityIgnoresInvertColors /> : null}
      {s?.text ? <Text style={{ color: '#fff', fontSize: 20, fontWeight: '700', textAlign: 'center' }}>{String(s.text).slice(0, 60)}</Text> : null}
      {slow && onRetry ? <View accessibilityRole="alert" style={{ alignItems: 'center', marginTop: 24 }}>
        <Text style={{ color: '#fff', fontSize: 16, textAlign: 'center', lineHeight: 22 }}>VibeLoop can't read its saved data on this phone yet. Trying again…</Text>
        <Pressable onPress={onRetry} accessibilityRole="button" accessibilityLabel="Try again" style={{ marginTop: 18, backgroundColor: '#C8F45A', paddingHorizontal: 28, paddingVertical: 14, borderRadius: 999 }}><Text style={{ fontWeight: '900', color: '#0B0B12' }}>Try again</Text></Pressable>
      </View> : null}
    </Pressable>
  );
}
