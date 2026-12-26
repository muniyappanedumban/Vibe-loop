// Drawn emojis inside text (emoji keyboard, features.emojiKeyboard, OFF). Off, or an older app: the normal emoji shows (lib/mojiText).
import React from 'react';
import { View } from 'react-native';
import { VibeMoji } from './VibeMoji';
import { BubbleMoji } from '../chat/BubbleMojiView';
import { VIBEMOJI } from '../lib/vibemoji';
import { BUBBLEMOJI } from '../chat/bubblemoji';
import { MOJI_ICONS } from '../lib/mojiIcons';
import { Icon } from './Icon';
import { parseMoji, type MojiPack, plainText } from '../lib/mojiText';
import { useEmojiKeyboardOn } from '../lib/mojiKeys';
import { splitMood } from '../lib/moodSet';
import { useMoodSetOn, type MoodSide } from '../lib/moodGates';
import { MoodEmoji } from './MoodEmoji';

export const mojiName = (pack: MojiPack, id: number): string => (pack === 'vibe' ? VIBEMOJI : pack === 'icon' ? MOJI_ICONS : BUBBLEMOJI)[id - 1]?.name ?? '';

/** One of ours from any pack. An icon stands on its own light tile, so it reads on every message colour and page. */
export function MojiArt({ pack, id, size }: { pack: MojiPack; id: number; size: number }) {
  if (pack !== 'icon') return pack === 'vibe' ? <VibeMoji id={id} size={size} /> : <BubbleMoji id={id} size={size} />;
  const m = MOJI_ICONS[id - 1]; if (!m) return null;
  return <View style={{ width: size, height: size, borderRadius: size * 0.3, backgroundColor: '#FFFFFF', alignItems: 'center', justifyContent: 'center' }}><Icon name={m.icon} size={size * 0.8} color="#4B3FC4" /></View>;
}
/** Mood tokens (":joy-mango-dots:", features.chatMoodSet) inside a run of text: drawn where valid, an invalid one stays as typed. */
export function MoodRuns({ s, size }: { s: string; size: number }): React.ReactElement {
  const parts = splitMood(s);
  if (!parts.some(p => 'tok' in p)) return <>{s}</>;
  return <>{parts.map((p, i) => 'text' in p ? p.text : <MoodEmoji key={i} tok={p.tok.raw} size={size} style={{ marginBottom: -Math.round(size * 0.22) }} />)}</>;
}
/** Put inside a <Text>: plain runs stay text, drawn emojis sit in the line at about the size of the letters; mood emoji at about 1.75 times the
 *  letters (side: where the text is, for the admin's sides; chats pass hush). */
export function MojiInline({ s, size = 20, side = 'glow' }: { s: string; size?: number; side?: MoodSide }): React.ReactElement {
  const on = useEmojiKeyboardOn(); const moods = useMoodSetOn(side);
  if (!on) return <>{plainText(s)}</>;
  const parts = parseMoji(s);
  return <>{parts.map((p, i) => 'text' in p ? (moods ? <MoodRuns key={i} s={p.text} size={Math.round(size * 1.38)} /> : p.text) : !mojiName(p.pack, p.moji) ? p.plain      // a newer app's icon this one doesn't have yet
    : <View key={i} accessible accessibilityLabel={mojiName(p.pack, p.moji) || p.plain} style={{ width: size, height: size, marginBottom: -Math.round(size * 0.2) }}>
        <MojiArt pack={p.pack} id={p.moji} size={size} />
      </View>)}</>;
}
