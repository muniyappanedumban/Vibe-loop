// RAJI screens: the shared Card with the Skyline gap between cards (Skyline check 13 Dec: cards sat edge to edge).
// Not a new card: it is UI.tsx's Card plus a bottom margin from the Skyline spacing scale, only while Skyline is on.
import React from 'react';
import { Text as RNText, StyleSheet, View, type TextProps } from 'react-native';
import { Card as UICard } from '../components/UI';
import { useSkyline } from '../theme/skylineHooks';
import { t as $t, useSwitch } from '../lib/config';
import { sentence } from '../lib/sentence';
import { C, T, vfs } from '../theme/tokens';

export function Card(p: React.ComponentProps<typeof UICard>) {
  const sky = useSkyline('glow');
  return <UICard {...p} style={[...(sky ? [{ marginBottom: sky.space.md }] : []), ...(Array.isArray(p.style) ? p.style : p.style ? [p.style] : [])]} />;
}

/** React Native's Text with the Skyline typefaces (Skyline check 13 Dec: RAJI body text rendered in the system font).
 *  Headings (18 and up) take the heading face, the rest the body face; a style that names its own face keeps it. Skyline off: plain Text. */
export function Text(p: TextProps) {
  const sky = useSkyline('glow');
  if (!sky) return <RNText {...p} />;
  const f = StyleSheet.flatten(p.style) ?? {};
  return <RNText {...p} style={[p.style, f.fontFamily ? null : { fontFamily: Number(f.fontSize ?? 0) >= 18 ? sky.font.heading : sky.font.body }]} />;
}

/** The small heading over a part of a RAJI page. loopLook OFF: the small line it always was. ON: a clear heading, read as one by a screen reader (package, 27 Dec). */
export function Head({ soft, children, style }: { soft: string; children: React.ReactNode; style?: TextProps['style'] }) {
  const loop = useSwitch('loopLook');
  if (!loop) return <Text style={[T.tiny, { color: soft }, style]}>{children}</Text>;
  return <Text accessibilityRole="header" style={[{ color: C.ink, fontSize: vfs(18), lineHeight: vfs(24), fontWeight: '800', marginBottom: 6 }, style]}>{React.Children.map(children, c => typeof c === 'string' ? sentence(c) : c)}</Text>;
}

/** One step of a plan. loopLook OFF: `plain`, the line the page always drew. ON: the number in a yellow round beside the words. */
export function Step({ n, title, sub, now, dim, plain }: { n: number; title: string; sub?: string; now?: boolean; dim?: boolean; plain: React.ReactElement }) {
  if (!useSwitch('loopLook')) return plain;
  return <View accessible accessibilityLabel={[`${n}`, title, sub].filter(Boolean).join('. ')} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, padding: 11, marginTop: 8, borderRadius: 22, borderWidth: now ? 2 : 1, borderColor: now ? C.violet : C.line, backgroundColor: C.surface, opacity: dim ? 0.6 : 1 }}>
    <View style={{ width: 34, height: 34, borderRadius: 17, backgroundColor: '#FFB21E', alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: '#1C1200', fontSize: 15, fontWeight: '800' }} maxFontSizeMultiplier={1.3}>{n}</Text></View>
    <View style={{ flex: 1 }}><Text style={{ color: C.ink, fontSize: vfs(16), fontWeight: '600' }}>{title}</Text>{sub ? <Text style={[T.small, { color: C.inkSoft, marginTop: 2 }]}>{sub}</Text> : null}</View></View>;
}

/** The line under every page where RAJI answers or writes (LoopVib look). loopLook OFF: nothing. */
export function Care() {
  if (!useSwitch('loopLook')) return null;
  return <Text style={{ color: C.inkSoft, fontSize: vfs(13), textAlign: 'center', marginTop: 8 }}>{$t('app.raji.c.loop_care', 'RAJI can be wrong. Look before you say yes.')}</Text>;
}
