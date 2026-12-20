// Keyword → emoji/icon suggestions from our own libraries (VibeMoji for Glow, BubbleMoji + Hush IconKit for chat).
import { vsp } from '../theme/tokens';
import React, { useMemo, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { catalogOn, itemId } from '../lib/catalog10k';
import { ScrollView, Pressable, View, Text } from 'react-native';
import { VIBEMOJI } from '../lib/vibemoji';
import { BUBBLEMOJI } from '../chat/bubblemoji';
import { VibeMoji } from './VibeMoji';
import { BubbleMoji } from '../chat/BubbleMojiView';
import { feature } from '../lib/config';
import { KEYWORDS, adminWords, suggestMoji } from '../lib/mojiSuggest';
import { useMojiWords, useMyMojiKeys } from '../lib/mojiKeys';
import { t as $t } from '../lib/config';
import { MojiPreview, useMojiItems, type useMojiField } from './MojiKeyboard';
import { MojiArt } from './MojiText';
import { useHiddenMoji, offered } from '../lib/mojiOffer';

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
type F = ReturnType<typeof useMojiField>;
/** With the emoji keyboard on (f.on), a tap puts ours INTO the text; holding one sends it alone as a sticker, where that is possible. Off: a tap sends it, as before. */
export function SuggestBar(p: { text: string; kind: 'vibe' | 'bubble'; onPick?: (id: number) => void; f?: F }) {
  return p.f?.on ? <TypedBar {...p} f={p.f} /> : p.onPick ? <StickerBar text={p.text} kind={p.kind} onPick={p.onPick} /> : null;
}
function TypedBar({ text, kind, onPick, f }: { text: string; kind: 'vibe' | 'bubble'; onPick?: (id: number) => void; f: F }) {
  const all = useMojiItems(kind === 'bubble'); const words = useMojiWords(); const admin = useMemo(() => adminWords(words), [words]); const my = useMyMojiKeys(); const on = feature('emojiSuggest');
  const list = useMemo(() => { if (!on || f.open) return []; const mine = [...my.recent, ...my.favs]; if (text.trim()) return suggestMoji(text, all, { admin, mine }); return all.filter(m => mine.includes(m.key)).sort((a, b) => mine.indexOf(a.key) - mine.indexOf(b.key)).slice(0, 12); }, [on, f.open, text, all, admin, my]);
  return <><MojiPreview text={text} />{list.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="always" style={{ flexGrow: 0, marginBottom: 6 }} contentContainerStyle={{ gap: 6, paddingHorizontal: vsp(4) }}>
    {list.map(m => { const alone = onPick && m.pack === kind ? () => { rememberSticker(kind, m.id); onPick(m.id); } : undefined;
      return <Pressable key={m.key} onPress={() => f.putMoji(m)} onLongPress={alone} accessibilityRole="button" accessibilityLabel={$t('app.components.SuggestBar.add', 'Add {name}').replace('{name}', m.name)}
        accessibilityHint={alone ? $t('app.components.SuggestBar.hold', 'Hold to send it alone') : undefined} accessibilityActions={alone ? [{ name: 'longpress' }] : undefined} onAccessibilityAction={alone}
        style={{ minWidth: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center', borderRadius: 12, backgroundColor: 'rgba(0,0,0,0.04)' }}><MojiArt pack={m.pack} id={m.id} size={32} /></Pressable>; })}
  </ScrollView> : null}</>;
}
function StickerBar({ text, kind, onPick: pick }: { text: string; kind: 'vibe' | 'bubble'; onPick: (id: number) => void }) {
  const [n, bump] = useState(0); const hidden = useHiddenMoji();
  const app = kind === 'bubble' ? 'hush' : 'glow';
  const onPick = (id: number) => { rememberSticker(kind, id); bump(x => x + 1); pick(id); };
  const ids = useMemo(() => (feature('emojiSuggest') ? (text.trim() ? suggest(text, kind, 10, hidden) : catalogOn(itemId(53, 4, 1), app) ? (kind === 'vibe' ? offered(recent.vibe.map(id => ({ id })), hidden).map(x => x.id) : recent.bubble) : []) : []), [text, kind, n, hidden]);
  if (!ids.length) return null;
  return (
    <View style={{ marginBottom: 6 }}>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="always" contentContainerStyle={{ gap: 6, paddingHorizontal: vsp(4) }}>
        {ids.map(id => <Pressable accessibilityRole="button" key={id} onPress={() => onPick(id)} accessibilityLabel={`Send emoji ${id}`} style={{ padding: vsp(3), borderRadius: 10, backgroundColor: 'rgba(0,0,0,0.04)' }}>{kind === 'vibe' ? <VibeMoji id={id} size={30} /> : <BubbleMoji id={id} size={30} />}</Pressable>)}
      </ScrollView>
    </View>
  );
}
/** Stickers travel as a text token so every client (and old builds) can display them: [[b:123]] or [[v:123]]. */
export const stickerToken = (kind: 'vibe' | 'bubble', id: number) => `[[${kind === 'vibe' ? 'v' : 'b'}:${id}]]`;
export const parseSticker = (t: string): { kind: 'vibe' | 'bubble'; id: number } | null => { const m = /^\[\[(v|b):(\d{1,4})\]\]$/.exec(t.trim()); return m ? { kind: m[1] === 'v' ? 'vibe' : 'bubble', id: Number(m[2]) } : null; };
