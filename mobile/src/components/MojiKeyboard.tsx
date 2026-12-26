// Emoji keyboard (owner, 4 Dec; features.emojiKeyboard, OFF): our drawn emojis typed into chat, comments and posts.
// Recent, favourites (long-press keeps one), search in English and Hindi, the packs staff left on. The set has no skin tones.
// What it writes is the normal emoji plus invisible tags (lib/mojiText), so older apps and other phones show the normal one.
import { vfs, vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import React, { useCallback, useMemo, useRef, useState } from 'react';
import { FlatList, Keyboard, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { C } from '../theme/tokens';
import { Icon } from './Icon';
import { MojiArt, MojiInline } from './MojiText';
import { MOJI_ICONS } from '../lib/mojiIcons';
import { spaced } from '../lib/mojiSuggest';
import { VIBEMOJI, VIBEMOJI_CATEGORIES } from '../lib/vibemoji';
import { BUBBLEMOJI, BUBBLE_CATEGORIES } from '../chat/bubblemoji';
import { useHiddenMoji, offered } from '../lib/mojiOffer';
import { mojiMatches, MOOD_HI } from '../lib/mojiSearch';
import { deleteBefore, insertAt, mojiToText, parseMoji, type MojiPack } from '../lib/mojiText';
import { fromKey, keyOf, packOrder } from '../lib/mojiKeyRules';
import { useEmojiKeyboardOn, useMojiKeys, useMojiPacks, useMyMojiKeys } from '../lib/mojiKeys';

export type MojiItem = { key: string; pack: MojiPack; id: number; name: string; category: string; words?: string };
type Item = MojiItem;
const item = (pack: MojiPack, m: { id: number; name: string; category: string }): Item => ({ key: keyOf(pack, m.id), pack, id: m.id, name: m.name, category: m.category });
const ICON_ITEMS: Item[] = MOJI_ICONS.map(m => ({ ...item('icon', m), words: m.words }));
/** Everything the keyboard and the suggestions may offer here: the packs staff left on, without what they took out. */
export function useMojiItems(hush: boolean): Item[] {
  const packs = packOrder(useMojiPacks(), hush); const hidden = useHiddenMoji();
  return useMemo(() => packs.flatMap(p => p === 'vibe' ? offered(VIBEMOJI, hidden).map(m => item('vibe', m)) : p === 'icon' ? ICON_ITEMS : BUBBLEMOJI.map(m => item('bubble', m))), [packs.join(), hidden]);
}
const byKey = (k: string): Item | null => { const f = fromKey(k); if (f?.pack === 'icon') return ICON_ITEMS[f.id - 1] ?? null; const m = f && (f.pack === 'vibe' ? VIBEMOJI : BUBBLEMOJI)[f.id - 1]; return f && m ? item(f.pack, m) : null; };

/** For a composer: where the cursor is, putting an emoji there, and opening the panel (which closes the phone's keyboard). */
export function useMojiField(text: string, setText: (s: string) => void) {
  const on = useEmojiKeyboardOn(); const [open, setOpen] = useState(false);
  const sel = useRef<{ start: number; end: number } | undefined>(undefined);
  const onSelectionChange = useCallback((e: { nativeEvent: { selection: { start: number; end: number } } }) => { sel.current = e.nativeEvent.selection; }, []);
  const put = (add: string) => { const r = insertAt(text, sel.current, add); sel.current = { start: r.cursor, end: r.cursor }; setText(r.text); };
  /** One of ours into the text, where the cursor is. */
  const putMoji = (m: MojiItem) => { put(spaced(text, sel.current?.start, mojiToText(m.pack, m.id, m.category, m.pack === 'icon' ? String.fromCodePoint(MOJI_ICONS[m.id - 1].cp) : undefined))); useMojiKeys.getState().used(m.key); };
  const back = () => { const r = deleteBefore(text, sel.current?.start ?? text.length); sel.current = { start: r.cursor, end: r.cursor }; setText(r.text); };
  const toggle = () => { if (!open) Keyboard.dismiss(); setOpen(!open); };
  return { on, open: on && open, setOpen, toggle, put, putMoji, back, onSelectionChange };
}

/** The smile button next to a text box; nothing while the keyboard is off. */
export function MojiKeyButton({ f }: { f: ReturnType<typeof useMojiField> }) {
  if (!f.on) return null;
  return <Pressable onPress={f.toggle} accessibilityRole="button" accessibilityState={{ expanded: f.open }}
    accessibilityLabel={f.open ? $t('app.components.MojiKeyboard.close', 'Close emoji keyboard') : $t('app.components.MojiKeyboard.open', 'Emoji keyboard')}
    hitSlop={6} style={s.btn}><Icon name={f.open ? 'text' : 'smile'} size={22} color={f.open ? C.violet : C.inkSoft} /></Pressable>;
}

/** The phone's own text box can only draw normal emojis, so what is written shows here as the others will see it. */
export function MojiPreview({ text }: { text: string }) {
  const any = useMemo(() => parseMoji(text).some(p => 'moji' in p), [text]); if (!any) return null;
  return <View style={s.preview}><Text style={s.previewT} numberOfLines={3} accessibilityLabel={$t('app.components.MojiKeyboard.preview', 'How it will look')}><MojiInline s={text} size={22} /></Text></View>;
}

/** The panel under the text box. hush: the BubbleMoji pack comes first. */
export function MojiKeyboard({ f, hush = false }: { f: ReturnType<typeof useMojiField>; hush?: boolean }) {
  const packs = packOrder(useMojiPacks(), hush); const all = useMojiItems(hush); const mine = useMyMojiKeys();
  const [q, setQ] = useState(''); const [tab, setTab] = useState<string>('recent');
  const tabs = useMemo(() => ['recent', 'favs', ...packs.flatMap(p => (p === 'vibe' ? VIBEMOJI_CATEGORIES : p === 'icon' ? ['Icons'] : BUBBLE_CATEGORIES).map(c => `${p}:${c}`))], [packs.join()]);
  const list: Item[] = useMemo(() => {
    const allowed = new Set(all.map(m => m.key));
    if (q.trim()) return all.filter(m => mojiMatches(m, q));
    if (tab === 'recent' || tab === 'favs') return (tab === 'recent' ? mine.recent : mine.favs).filter(k => allowed.has(k)).map(byKey).filter((m): m is Item => !!m);
    const [p, c] = tab.split(':'); return all.filter(m => m.pack === p && m.category === c);
  }, [all, q, tab, mine]);
  if (!f.open) return null;
  const pick = f.putMoji;
  const label = (t: string) => t === 'recent' ? $t('app.components.MojiKeyboard.recent', 'Recent') : t === 'favs' ? $t('app.components.MojiKeyboard.favs', 'Favourites') : t === 'icon:Icons' ? $t('app.components.MojiKeyboard.icons', 'Icons') : `${t.split(':')[1]} · ${MOOD_HI[t.split(':')[1]] ?? ''}`;
  const empty = q.trim() ? $t('app.components.MojiKeyboard.none_found', 'Nothing found. Try another word, in English or Hindi.')
    : tab === 'favs' ? $t('app.components.MojiKeyboard.no_favs', 'Press and hold an emoji to keep it here.') : $t('app.components.MojiKeyboard.no_recent', 'Emojis you use show here.');
  return <View style={s.panel}>
    <View style={s.row}>
      <TextInput value={q} onChangeText={setQ} placeholder={$t('app.components.MojiKeyboard.search', 'Search emojis (English or Hindi)')} placeholderTextColor={C.inkSoft} style={s.search}
        accessibilityLabel={$t('app.components.MojiKeyboard.search', 'Search emojis (English or Hindi)')} />
      <Pressable onPress={f.back} accessibilityRole="button" accessibilityLabel={$t('app.components.MojiKeyboard.delete', 'Delete')} hitSlop={6} style={s.btn}><Icon name="undo" size={22} color={C.ink} /></Pressable>
    </View>
    {q.trim() ? null : <FlatList horizontal keyboardShouldPersistTaps="handled" data={tabs} keyExtractor={t => t} showsHorizontalScrollIndicator={false} style={s.tabs} contentContainerStyle={{ gap: 6 }}
      renderItem={({ item: t }) => <Pressable onPress={() => setTab(t)} accessibilityRole="tab" accessibilityState={{ selected: tab === t }} style={[s.chip, tab === t && s.chipOn]}>
        {t === 'recent' ? <Icon name="clock" size={16} color={tab === t ? C.white : C.ink} /> : t === 'favs' ? <Icon name="star" size={16} color={tab === t ? C.white : C.ink} /> : null}
        <Text style={{ flexShrink: 1, fontWeight: '700', color: tab === t ? C.white : C.ink }}>{label(t)}</Text></Pressable>} />}
    <FlatList data={list} numColumns={8} keyExtractor={m => m.key} initialNumToRender={48} windowSize={5} keyboardShouldPersistTaps="handled"
      columnWrapperStyle={{ gap: 4 }} contentContainerStyle={{ gap: 4, paddingBottom: vsp(8) }} style={{ flex: 1 }}
      ListEmptyComponent={<Text style={s.empty}>{empty}</Text>}
      renderItem={({ item: m }) => { const kept = mine.favs.includes(m.key);
        return <Pressable onPress={() => pick(m)} onLongPress={() => useMojiKeys.getState().toggle(m.key)} accessibilityRole="button" accessibilityLabel={m.name}
          accessibilityHint={kept ? $t('app.components.MojiKeyboard.hint_kept', 'Hold to take out of favourites') : $t('app.components.MojiKeyboard.hint', 'Hold to keep in favourites')} style={s.cell}>
          <MojiArt pack={m.pack} id={m.id} size={30} />
          {kept ? <View style={s.kept} /> : null}
        </Pressable>; }} />
  </View>;
}
const s = liveSheet(() => StyleSheet.create({
  panel: { height: 300, backgroundColor: C.surface, borderTopWidth: 1, borderColor: C.line, paddingHorizontal: vsp(10), paddingTop: vsp(8) },
  row: { flexDirection: 'row', alignItems: 'center', gap: 6, marginBottom: 6 },
  search: { flex: 1, height: 40, borderRadius: 12, backgroundColor: C.track, color: C.ink, paddingHorizontal: vsp(12), fontWeight: '600' },
  btn: { minWidth: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center' },
  preview: { paddingHorizontal: vsp(12), paddingVertical: vsp(8), borderRadius: 14, backgroundColor: C.track, marginBottom: 6 },
  previewT: { color: C.ink, fontSize: vfs(16), lineHeight: 26 },
  tabs: { flexGrow: 0, flexShrink: 0, minHeight: 36, marginBottom: 6 },
  chip: { minHeight: 36, paddingHorizontal: vsp(12), borderRadius: 18, flexDirection: 'row', alignItems: 'center', gap: 4, backgroundColor: C.bg, borderWidth: 1, borderColor: C.line },
  chipOn: { backgroundColor: C.violet, borderColor: C.violet },
  cell: { flex: 1, maxWidth: '12.5%', aspectRatio: 1, minHeight: 40, alignItems: 'center', justifyContent: 'center', borderRadius: 10 },
  kept: { position: 'absolute', top: 3, right: 3, width: 6, height: 6, borderRadius: 3, backgroundColor: C.violet },
  empty: { color: C.inkSoft, textAlign: 'center', paddingVertical: vsp(24), paddingHorizontal: vsp(16) },
}));
