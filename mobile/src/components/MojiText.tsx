// Drawn emojis inside text (emoji keyboard, features.emojiKeyboard, OFF). Off, or an older app: the normal emoji shows (lib/mojiText).
import React from 'react';
import { View } from 'react-native';
import { VibeMoji } from './VibeMoji';
import { BubbleMoji } from '../chat/BubbleMojiView';
import { VIBEMOJI } from '../lib/vibemoji';
import { BUBBLEMOJI } from '../chat/bubblemoji';
import { parseMoji, plainText } from '../lib/mojiText';
import { useEmojiKeyboardOn } from '../lib/mojiKeys';

export const mojiName = (pack: 'vibe' | 'bubble', id: number): string => (pack === 'vibe' ? VIBEMOJI : BUBBLEMOJI)[id - 1]?.name ?? '';

/** Put inside a <Text>: plain runs stay text, drawn emojis sit in the line at about the size of the letters. */
export function MojiInline({ s, size = 20 }: { s: string; size?: number }): React.ReactElement {
  const on = useEmojiKeyboardOn();
  if (!on) return <>{plainText(s)}</>;
  const parts = parseMoji(s);
  return <>{parts.map((p, i) => 'text' in p ? p.text
    : <View key={i} accessible accessibilityLabel={mojiName(p.pack, p.moji) || p.plain} style={{ width: size, height: size, marginBottom: -Math.round(size * 0.2) }}>
        {p.pack === 'vibe' ? <VibeMoji id={p.moji} size={size} /> : <BubbleMoji id={p.moji} size={size} />}
      </View>)}</>;
}
