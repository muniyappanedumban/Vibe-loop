// Sticker studio (owner doc V2): make a sticker from your own words, keep it, send it. Server switch: features.stickerStudio (off by default).
import { t as $t, useConfig } from '../lib/config';
import React, { useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { C, T } from '../theme/tokens';
import { Btn, Field } from './UI';
import { MAX_WORDS, PAINTS, SCENES, SHAPES, Sticker, tidy, valid as hasWords, wordSize } from '../lib/stickerRules';
import { CanvasArt } from './CanvasArt';
import { useMyStickers, useStickers } from '../lib/stickers';

export function StickerView({ s, size = 120 }: { s: Sticker; size?: number }) {
  const [bg, ink] = PAINTS[s.paint]; const k = SHAPES[s.shape]; const r = size / 2; const art = SCENES[k];
  return <View accessible accessibilityRole="image" accessibilityLabel={`Sticker: ${s.words}`} style={{ width: size, height: k === 'pill' ? size * 0.5 : size, padding: size * 0.1, alignItems: 'center', justifyContent: 'center', backgroundColor: bg, borderWidth: 2, borderColor: ink,
    borderRadius: k === 'square' || art ? size * 0.12 : r, ...(k === 'bubble' ? { borderBottomLeftRadius: 4 } : null) }}>
    {art ? <CanvasArt art={art} size={size * 0.38} /> : null}
    <Text maxFontSizeMultiplier={1} adjustsFontSizeToFit minimumFontScale={0.5} numberOfLines={k === 'pill' ? 1 : art ? 2 : 3} style={{ color: ink, fontSize: size * wordSize(s.words, k === 'pill'), fontWeight: '800', textAlign: 'center' }}>{s.words}</Text>
  </View>;
}
/** Missing (older server) = off. */
export const useStickersOn = () => useConfig(s => (s.cfg as any)?.features?.stickerStudio === true);
export function StickerStudio({ onSend }: { onSend: (s: Sticker) => void }) {
  const on = useStickersOn(); const scenes = useConfig(s => (s.cfg as any)?.features?.magicLooks === true); const mine = useMyStickers(); const { add, remove } = useStickers.getState();
  const [words, setWords] = useState(''); const [shape, setShape] = useState(0); const [paint, setPaint] = useState(0);
  if (!on) return null;
  const s: Sticker = { shape, paint, words: words.trim() };
  const pick = (sel: boolean) => ({ padding: 4, borderRadius: 14, borderWidth: 2, borderColor: sel ? C.violet : 'transparent' });
  return <View>
    {mine.length ? <ScrollView horizontal keyboardShouldPersistTaps="handled" showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10, paddingBottom: 12 }}>
      {mine.map(x => <View key={`${x.shape}.${x.paint}.${x.words}`} style={{ alignItems: 'center' }}>
        <Pressable accessibilityRole="button" accessibilityLabel={`Send sticker: ${x.words}`} onPress={() => onSend(x)}><StickerView s={x} size={76} /></Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel={`Remove sticker: ${x.words}`} hitSlop={8} onPress={() => remove(x)} style={{ padding: 8 }}><Text style={T.small}>{$t("app.components.StickerStudio.remove", "Remove")}</Text></Pressable></View>)}
    </ScrollView> : null}
    <Field label={`${$t("app.components.StickerStudio.words", "Words on your sticker")} (${Array.from(words).length}/${MAX_WORDS})`} value={words} onChangeText={v => setWords(tidy(v))} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{SHAPES.map((k, i) => SCENES[k] && !scenes ? null : <Pressable key={k} accessibilityRole="radio" accessibilityState={{ selected: shape === i }} accessibilityLabel={`${k} shape`} onPress={() => setShape(i)} style={[pick(shape === i), { justifyContent: 'center' }]}><StickerView s={{ shape: i, paint, words: 'Aa' }} size={48} /></Pressable>)}</View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}>{PAINTS.map(([bg, ink], i) => <Pressable key={bg} accessibilityRole="radio" accessibilityState={{ selected: paint === i }} accessibilityLabel={`Colour ${i + 1}`} onPress={() => setPaint(i)} style={pick(paint === i)}><View style={{ width: 36, height: 36, borderRadius: 18, backgroundColor: bg, borderWidth: 2, borderColor: ink }} /></Pressable>)}</View>
    {hasWords(s) ? <View style={{ alignItems: 'center', marginBottom: 12 }}><StickerView s={s} /></View> : null}
    <Btn title={$t("app.components.StickerStudio.save_send", "Save and send")} icon="send" disabled={!hasWords(s)} onPress={() => { add(s); onSend(s); setWords(''); }} />
  </View>;
}
