// Keyword → emoji/icon suggestions from our own libraries (VibeMoji for Glow, BubbleMoji + Hush IconKit for chat).
import React, { useMemo, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { catalogOn, itemId } from '../lib/catalog10k';
import { ScrollView, Pressable, View, Text } from 'react-native';
import { VIBEMOJI } from '../lib/vibemoji';
import { BUBBLEMOJI } from '../chat/bubblemoji';
import { VibeMoji } from './VibeMoji';
import { BubbleMoji } from '../chat/BubbleMojiView';
import { feature } from '../lib/config';
import { useHiddenMoji, offered } from '../lib/mojiOffer';

const KEYWORDS: Record<string, string[]> = {
  Joy: ['happy', 'yay', 'nice', 'good', 'great', 'smile', 'mast', 'super'], Love: ['love', 'heart', 'cute', 'miss', 'crush', 'luv'], Silly: ['lol', 'haha', 'lmao', 'funny', 'joke', 'dead'],
  Wow: ['wow', 'omg', 'whoa', 'shock', 'what', 'really'], Feels: ['sad', 'cry', 'sorry', 'miss', 'tired', 'ugh'], Fierce: ['angry', 'mad', 'grr', 'fight', 'beast'],
  Hype: ['fire', 'lit', 'hype', 'win', 'goat', 'slay', 'lets', 'go'], Calm: ['calm', 'chill', 'relax', 'sleep', 'peace', 'zen'], Party: ['party', 'bday', 'birthday', 'celebrate', 'congrats', 'cheers'], Chill: ['chill', 'vibe', 'cool', 'ok'],
  Chatty: ['hi', 'hey', 'hello', 'sup', 'yo', 'talk'], Cheer: ['congrats', 'yay', 'proud', 'win'], Curious: ['what', 'why', 'how', 'hmm', '?'], Cozy: ['tea', 'chai', 'home', 'cozy', 'night'], Cheeky: ['lol', 'wink', 'tease', 'hehe'],
};
export function suggest(text: string, kind: 'vibe' | 'bubble', n = 10, hidden?: unknown): number[] {
  const words = text.toLowerCase().split(/[^a-z?]+/).filter(Boolean).slice(-4); if (!words.length) return [];
  const lib: { id: number; name: string; category: string }[] = kind === 'vibe' ? offered(VIBEMOJI, hidden) : BUBBLEMOJI;
  const cats = Object.entries(KEYWORDS).filter(([, ks]) => ks.some(k => words.includes(k))).map(([c]) => c);
  const byName = lib.filter(m => words.some(w => w.length > 2 && m.name.toLowerCase().includes(w)));
  const byCat = lib.filter(m => cats.includes(m.category));
  return Array.from(new Set([...byName, ...byCat].map(m => m.id))).slice(0, n);
}
// CAT10K M053.A04 recent stickers: the last 12 you sent, kept on this phone; shown when the composer is empty.
const RKEY = (k: string) => `vl.recentStickers.${k}`; const recent: Record<string, number[]> = { vibe: [], bubble: [] };
(['vibe', 'bubble'] as const).forEach(k => AsyncStorage.getItem(RKEY(k)).then(v => { if (v) recent[k] = JSON.parse(v); }).catch(() => {}));
export function rememberSticker(kind: 'vibe' | 'bubble', id: number) {
  recent[kind] = [id, ...recent[kind].filter(x => x !== id)].slice(0, 12); AsyncStorage.setItem(RKEY(kind), JSON.stringify(recent[kind])).catch(() => {});
}
export function SuggestBar({ text, kind, onPick: pick }: { text: string; kind: 'vibe' | 'bubble'; onPick: (id: number) => void }) {
  const [n, bump] = useState(0); const hidden = useHiddenMoji();
  const app = kind === 'bubble' ? 'hush' : 'glow';
  const onPick = (id: number) => { rememberSticker(kind, id); bump(x => x + 1); pick(id); };
  const ids = useMemo(() => (feature('emojiSuggest') ? (text.trim() ? suggest(text, kind, 10, hidden) : catalogOn(itemId(53, 4, 1), app) ? (kind === 'vibe' ? offered(recent.vibe.map(id => ({ id })), hidden).map(x => x.id) : recent.bubble) : []) : []), [text, kind, n, hidden]);
  if (!ids.length) return null;
  return (
    <View style={{ marginBottom: 6 }}>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="always" contentContainerStyle={{ gap: 6, paddingHorizontal: 4 }}>
        {ids.map(id => <Pressable accessibilityRole="button" key={id} onPress={() => onPick(id)} accessibilityLabel={`Send emoji ${id}`} style={{ padding: 3, borderRadius: 10, backgroundColor: 'rgba(0,0,0,0.04)' }}>{kind === 'vibe' ? <VibeMoji id={id} size={30} /> : <BubbleMoji id={id} size={30} />}</Pressable>)}
      </ScrollView>
    </View>
  );
}
/** Stickers travel as a text token so every client (and old builds) can display them: [[b:123]] or [[v:123]]. */
export const stickerToken = (kind: 'vibe' | 'bubble', id: number) => `[[${kind === 'vibe' ? 'v' : 'b'}:${id}]]`;
export const parseSticker = (t: string): { kind: 'vibe' | 'bubble'; id: number } | null => { const m = /^\[\[(v|b):(\d{1,4})\]\]$/.exec(t.trim()); return m ? { kind: m[1] === 'v' ? 'vibe' : 'bubble', id: Number(m[2]) } : null; };
