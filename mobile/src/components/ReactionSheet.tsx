import { vfs, vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { Ev } from '../lib/motionEvent';
// Full reaction library picker: 1000 VibeMoji (Glow) or 1000 BubbleMoji (Hush), searchable, lazily rendered small.
import { t as $t, useConfig } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import { MoModal } from '../lib/motion';
import React, { useEffect, useMemo, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { catalogOn, itemId } from '../lib/catalog10k';
import { View, Text, Pressable, FlatList, TextInput, Modal, StyleSheet } from 'react-native';
import { VIBEMOJI, VIBEMOJI_CATEGORIES } from '../lib/vibemoji';
import { BUBBLEMOJI, BUBBLE_CATEGORIES } from '../chat/bubblemoji';
import { VibeMoji } from './VibeMoji';
import { BubbleMoji } from '../chat/BubbleMojiView';
import { C } from '../theme/tokens';
import { useCovered } from './VaultGate';
import { useHiddenMoji, offered } from '../lib/mojiOffer';
import { useMoodSetOn } from '../lib/moodGates';
import { MoodPicker, pickTabName } from '../chat/MoodPicker';

/** onPickToken (LoopVib mood set, features.chatMoodSet, OFF): with the switch on, two more tabs (Mood emoji, Icons) react with a mood token. */
export function ReactionSheet({ kind, open, onClose, onPick, onPickToken }: { kind: 'vibe' | 'bubble'; open: boolean; onClose: () => void; onPick: (id: number) => void; onPickToken?: (tok: string) => void }) {
  const covered = useCovered(); const hidden = useHiddenMoji();
  const moodOn = useMoodSetOn(kind === 'bubble' ? 'hush' : 'glow') && !!onPickToken; const [moodTab, setMoodTab] = useState<'' | 'mood' | 'icon'>('');
  const [q, setQ] = useState(''); const [cat, setCat] = useState('All');
  const sectionsOn = useConfig(x => (x.cfg.features as any).emojiSections === true);   // R90 emoji library sections (OFF by default)
  const cats = kind === 'vibe' ? VIBEMOJI_CATEGORIES : BUBBLE_CATEGORIES;
  // hide whole packs you never use (kept on this phone); long-press shows one big
  const app = kind === 'bubble' ? 'hush' : 'glow'; const muteOn = catalogOn(itemId(53, 8, 1), app), prevOn = catalogOn(itemId(53, 7, 1), app);
  const KEY = `vl.mutedPacks.${kind}`; const [muted, setMuted] = useState<string[]>([]); const [packs, setPacks] = useState(false); const [peek, setPeek] = useState<{ id: number; name: string } | null>(null);
  useEffect(() => { AsyncStorage.getItem(KEY).then(v => v && setMuted(JSON.parse(v))).catch(() => {}); }, [KEY]);
  const toggle = (c: string) => { const n = muted.includes(c) ? muted.filter(x => x !== c) : [...muted, c]; setMuted(n); AsyncStorage.setItem(KEY, JSON.stringify(n)).catch(() => {}); };
  const list = useMemo(() => inSection<{ id: number; name: string; category: string }>(kind === 'vibe' ? offered(VIBEMOJI, hidden) : BUBBLEMOJI, sectionsOn ? cat : 'All', q).filter(m => !muteOn || !!q || (sectionsOn && cat !== 'All') || !muted.includes(m.category)), [kind, q, cat, sectionsOn, muted, muteOn, hidden]);
  return (
    <MoModal visible={open && !covered} transparent animationType="slide" onRequestClose={onClose}>
      <Pressable accessibilityRole="button" style={s.backdrop} onPress={onClose} accessibilityLabel={$t("app.components.ReactionSheet.close_reactions", "Close reactions")} />
      <View style={s.sheet}>
        <View style={s.grab} />
        {moodOn ? <View style={{ flexDirection: 'row', gap: 6, marginBottom: 8 }} accessibilityRole="tablist">{(['', 'mood', 'icon'] as const).map(k => <Pressable key={k || 'own'} hitSlop={{ top: 4, bottom: 4, left: 2, right: 2 }} onPress={() => setMoodTab(k)} accessibilityRole="tab" accessibilityState={{ selected: moodTab === k }} style={[s.chip, moodTab === k && s.chipOn]}>
          <Text style={{ fontWeight: '700', color: moodTab === k ? C.white : C.ink }}>{k ? pickTabName(k) : kind === 'vibe' ? 'VibeMoji' : 'BubbleMoji'}</Text></Pressable>)}</View> : null}
        {moodOn && moodTab ? <MoodPicker tab={moodTab} onPick={x => { onPickToken!(x); onClose(); }} /> : <>
        <Text style={s.title}>{kind === 'vibe' ? 'VibeMoji' : 'BubbleMoji'} · {list.length}</Text>
        <TextInput value={q} onChangeText={setQ} placeholder={$t("app.components.ReactionSheet.search_1000_reactions", "Search 1000 reactions")} placeholderTextColor={C.inkSoft} style={s.search} />
        {muteOn ? <Pressable hitSlop={{ top: 4, bottom: 4, left: 12, right: 12 }} onPress={() => setPacks(!packs)} accessibilityRole="button" style={{ minHeight: 36, justifyContent: 'center' }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{packs ? $t("app.components.ReactionSheet.done", "Done") : $t("app.components.ReactionSheet.packs", "Choose packs")}</Text></Pressable> : null}
        {packs ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>{cats.map(c => <Pressable hitSlop={{ top: 4, bottom: 4, left: 4, right: 4 }} key={c} onPress={() => toggle(c)} accessibilityRole="checkbox" accessibilityState={{ checked: !muted.includes(c) }} style={[s.chip, !muted.includes(c) && s.chipOn]}><Text style={{ fontWeight: '700', color: muted.includes(c) ? C.ink : C.white }}>{catLabel(c)}</Text></Pressable>)}</View> : null}
        {peek ? <Pressable onPress={() => setPeek(null)} accessibilityRole="button" accessibilityLabel={`${$t("app.components.ReactionSheet.close_preview", "Close preview")}: ${peek.name}`} style={{ alignItems: 'center', marginBottom: 8 }}><Ev motionKey="hush.peek_preview" kind="pop" trigger={peek.id}>{kind === 'vibe' ? <VibeMoji id={peek.id} size={120} /> : <BubbleMoji id={peek.id} size={120} />}</Ev><Text style={{ color: C.ink, fontWeight: '700' }}>{peek.name}</Text></Pressable> : null}
        {sectionsOn ? <FlatList horizontal keyboardShouldPersistTaps="handled" data={['All', ...cats]} keyExtractor={c => c} showsHorizontalScrollIndicator={false} style={{ flexGrow: 0, flexShrink: 0, minHeight: 36, marginBottom: 10 }} contentContainerStyle={{ gap: 6 }}
          renderItem={({ item: c }) => <Pressable hitSlop={{ top: 4, bottom: 4, left: 12, right: 12 }} accessibilityRole="button" accessibilityState={{ selected: cat === c }} onPress={() => setCat(c)} style={[s.chip, cat === c && s.chipOn]}><Text style={{ fontWeight: '700', color: cat === c ? C.white : C.ink }}>{c === 'All' ? $t("app.components.ReactionSheet.all", "All") : catLabel(c)}</Text></Pressable>} /> : null}
        <FlatList keyboardShouldPersistTaps="handled" keyboardDismissMode="on-drag" data={list} numColumns={7} keyExtractor={m => String(m.id)} initialNumToRender={70} windowSize={5} columnWrapperStyle={{ gap: 6 }} contentContainerStyle={{ gap: 6, paddingBottom: vsp(30) }}
          renderItem={({ item }) => (
            <Pressable accessibilityRole="button" onPress={() => { onPick(item.id); onClose(); }} onLongPress={prevOn ? () => setPeek({ id: item.id, name: item.name }) : undefined} style={s.cell} accessibilityLabel={item.name} accessibilityHint={prevOn ? 'Long-press to preview' : undefined}>
              {kind === 'vibe' ? <VibeMoji id={item.id} size={34} /> : <BubbleMoji id={item.id} size={34} />}
            </Pressable>)} />
        </>}
      </View>
    </MoModal>
  );
}
/** Section names in the person's language (literal keys so the string sweep finds them). */
const catLabel = (c: string): string => ({ Joy: $t("app.components.ReactionSheet.cat_joy", "Joy"), Love: $t("app.components.ReactionSheet.cat_love", "Love"), Chill: $t("app.components.ReactionSheet.cat_chill", "Chill"), Wow: $t("app.components.ReactionSheet.cat_wow", "Wow"), Feels: $t("app.components.ReactionSheet.cat_feels", "Feels"), Fierce: $t("app.components.ReactionSheet.cat_fierce", "Fierce"), Silly: $t("app.components.ReactionSheet.cat_silly", "Silly"), Hype: $t("app.components.ReactionSheet.cat_hype", "Hype"), Calm: $t("app.components.ReactionSheet.cat_calm", "Calm"), Party: $t("app.components.ReactionSheet.cat_party", "Party"), Chatty: $t("app.components.ReactionSheet.cat_chatty", "Chatty"), Cheer: $t("app.components.ReactionSheet.cat_cheer", "Cheer"), Curious: $t("app.components.ReactionSheet.cat_curious", "Curious"), Cozy: $t("app.components.ReactionSheet.cat_cozy", "Cozy"), Cheeky: $t("app.components.ReactionSheet.cat_cheeky", "Cheeky") } as Record<string, string>)[c] ?? c;
/** Section first, then search inside it (search still matches names and section words). Pure, tested. */
export function inSection<T extends { name: string; category: string }>(all: T[], cat: string, q: string): T[] {
  const n = q.trim().toLowerCase();
  return all.filter(m => (cat === 'All' || m.category === cat) && (!n || (m.name + ' ' + m.category).toLowerCase().includes(n)));
}
const s = liveSheet(() => StyleSheet.create({
  chip: { minHeight: 36, paddingHorizontal: vsp(14), borderRadius: 18, justifyContent: 'center', backgroundColor: C.surface, borderWidth: 1, borderColor: C.line },   // tokens, so Dark/Black stay readable
  chipOn: { backgroundColor: C.violet, borderColor: C.violet },
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.35)' },
  sheet: { position: 'absolute', left: 0, right: 0, bottom: 0, height: '62%', backgroundColor: C.surface, borderTopLeftRadius: 28, borderTopRightRadius: 28, padding: vsp(16) },
  grab: { alignSelf: 'center', width: 44, height: 5, borderRadius: 3, backgroundColor: C.line, marginBottom: 10 },
  title: { fontWeight: '700', fontSize: vfs(17), marginBottom: 8, color: C.ink },
  search: { height: 44, flexShrink: 0, paddingVertical: 0, borderRadius: 14, backgroundColor: C.track, color: C.ink, paddingHorizontal: vsp(14), marginBottom: 10, fontWeight: '600' },
  cell: { flex: 1, maxWidth: '14.28%', aspectRatio: 1, alignItems: 'center', justifyContent: 'center', borderRadius: 12, backgroundColor: C.bg },
}));
