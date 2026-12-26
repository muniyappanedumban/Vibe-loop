// LoopVib mood set in Hush text (features.chatMoodSet, OFF): a message of 1 to 3 emoji alone shows big and moving; the chat list and quotes
// draw tokens small in the line. Off: exactly today's text.
import React from 'react';
import { Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { useMotion } from '../lib/motion';
import { isBig, moodPlain, splitMood } from '../lib/moodSet';
import { useMoodGates, useMoodSetOn, useSendFxOn, type MoodSide } from '../lib/moodGates';
import { MoodMoving } from '../components/MoodEmoji';
import { MoodRuns } from '../components/MojiText';
import { vfs } from '../theme/tokens';

/** Whether this text shows as big emoji here (switch, side and the admin's big-emoji gate). */
export function useBigMoods(text: string | null | undefined, side: MoodSide = 'hush'): boolean {
  const on = useMoodSetOn(side); const g = useMoodGates();
  return on && g.jumbo && !!text && text.includes(':') && isBig(text) && splitMood(text).some(p => 'tok' in p);
}

/** 1 to 3 emoji alone: mood emoji at 64, normal emoji as large letters; each mood moves its own way (motion place hush.mood_emoji_big). */
export function BigMoods({ text, color }: { text: string; color: string }) {
  const on = useMotion('hush.mood_emoji_big');
  return <View accessible accessibilityRole="text" accessibilityLabel={moodPlain(text)} style={{ flexDirection: 'row', alignItems: 'center', gap: 6, paddingVertical: 4 }}>
    {splitMood(text).map((p, i) => 'tok' in p ? <MoodMoving key={i} tok={p.tok.raw} size={64} on={on} hidden />
      : p.text.trim() ? <Text key={i} importantForAccessibility="no" style={{ flexShrink: 1, fontSize: vfs(46), lineHeight: vfs(56), color }}>{p.text.trim()}</Text> : null)}
  </View>;
}

/** One line of a message elsewhere (chat list, a quote): tokens drawn small; a hidden (hush effect) message is named, never shown. */
export function MoodLine({ s, hushed = false, size = 18 }: { s: string; hushed?: boolean; size?: number }) {
  const on = useMoodSetOn('hush'); const fx = useSendFxOn('hush');
  if (hushed && fx) return <>{$t('app.chat.MoodText.hidden_message', 'Hidden message')}</>;
  if (!on) return <>{s}</>;
  return <MoodRuns s={s} size={size} />;
}
