// A sign written as a letter (a cross, an arrow, a turn) comes from the phone's spare font: another shape, size and height on every phone, so it stood off the middle
// of its round button (owner 26 Dec). Here the sign is drawn with our own icons; words and numbers stay text.
import { tall } from '../lib/tall';
import React from 'react';
import { StyleProp, StyleSheet, Text, TextStyle, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { Icon, IconName } from './Icon';

const OURS: Record<string, [IconName, string?]> = { close: ['close'], back: ['back'], chevron: ['chevron'], plus: ['plus'], turn: ['redo'], again: ['undo'], more: ['more'], up: ['back', '90deg'], down: ['back', '-90deg'] };
const LINES: Record<string, string> = { minus: 'M5 12h14', fill: 'M14 5h5v5M19 5l-6 6M10 19H5v-5M5 19l6-6', fit: 'M19 10h-5V5M14 10l6-6M5 14h5v5M10 14l-6 6' };

/** t: a sign of the lists above, or words ("1:1", "Retry"), which stay text. */
export function Glyph({ t, style, size = 20 }: { t: string; style: StyleProp<TextStyle>; size?: number }) {
  const color = (StyleSheet.flatten(style)?.color as string) ?? '#fff'; const [name, turn] = OURS[t] ?? [];
  if (name) return <View style={turn ? { transform: [{ rotate: turn }] } : undefined}><Icon name={name} size={size} color={color} /></View>;
  if (LINES[t]) return <Svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round"><Path d={LINES[t]} /></Svg>;
  return <Text style={[{ color }, style]}>{t}</Text>;
}
/** An icon beside words of several lines: on the middle of the FIRST line, at every letter size. of: how large the first line's letters are. */
export const FirstLine = ({ of, children }: { of: number; children: React.ReactNode }) => <View style={{ height: tall(Math.round(of * 1.35)), justifyContent: 'center' }}>{children}</View>;
