// "Play on": hands a video that is on a page to the app's player (PlayerHost), from where it is now. Nothing is drawn while the player is off.
// hush: a video from a private chat, a Mood or a story. It starts small so the chat stays in use, stops when the app is left, and is never remembered.
import { vfs, vsp } from '../theme/tokens';
import React from 'react';
import { Pressable, StyleProp, Text, ViewStyle } from 'react-native';
import { t as $t } from '../lib/config';
import { outside, type Item } from '../lib/playing';
import { play, usePlayerCfg } from '../lib/playingNow';

export function OpenInPlayer({ uri, title = '', hush, post, list, at, before, style }: { uri: string; title?: string; hush?: boolean; post?: string; list?: Item[]; at?: () => number; /** closes the page it is on first: two full pages can't be open together on an iPhone */ before?: () => void; style?: StyleProp<ViewStyle> }) {
  const c = usePlayerCfg(); if (!c?.everywhere || !uri) return null;
  const go = () => { let from = 0; try { from = at?.() || 0; } catch {} const run = () => play(outside(uri, title, hush, post), list, { from, small: !!hush }); if (before) { before(); setTimeout(run, 350); } else run(); };
  return <Pressable onPress={go} hitSlop={8} accessibilityRole="button" accessibilityLabel={hush ? $t('app.components.OpenInPlayer.chat', 'Keep playing while you chat') : $t('app.components.OpenInPlayer.open', 'Open in the player')}
    style={[{ minHeight: 36, paddingHorizontal: vsp(12), borderRadius: 18, justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.5)' }, style]}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(13) }}>{$t('app.components.OpenInPlayer.short', 'Play on')}</Text></Pressable>;
}
