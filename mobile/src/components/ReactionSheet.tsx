// Full reaction library picker: 1000 VibeMoji (Glow) or 1000 BubbleMoji (Hush), searchable, lazily rendered small.
import { t as $t } from '../lib/config';
import { MoModal } from '../lib/motion';
import React, { useEffect, useMemo, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { catalogOn, itemId } from '../lib/catalog10k';
import { View, Text, Pressable, FlatList, TextInput, Modal, StyleSheet } from 'react-native';
import { VIBEMOJI } from '../lib/vibemoji';
import { BUBBLEMOJI } from '../chat/bubblemoji';
import { VibeMoji } from './VibeMoji';
import { BubbleMoji } from '../chat/BubbleMojiView';
import { C } from '../theme/tokens';

export function ReactionSheet({ kind, open, onClose, onPick }: { kind: 'vibe' | 'bubble'; open: boolean; onClose: () => void; onPick: (id: number) => void }) {
  const [q, setQ] = useState('');
  // CAT10K M053.A08 pack mute: hide whole categories you never use (this phone). M053.A07 preview: long-press shows it big.
  const app = kind === 'bubble' ? 'hush' : 'glow'; const muteOn = catalogOn(itemId(53, 8, 1), app); const prevOn = catalogOn(itemId(53, 7, 1), app);
  const KEY = `vl.mutedPacks.${kind}`; const [muted, setMuted] = useState<string[]>([]); const [packs, setPacks] = useState(false); const [peek, setPeek] = useState<{ id: number; name: string } | null>(null);
  useEffect(() => { AsyncStorage.getItem(KEY).then(v => v && setMuted(JSON.parse(v))).catch(() => {}); }, [KEY]);
  const toggle = (c: string) => { const n = muted.includes(c) ? muted.filter(x => x !== c) : [...muted, c]; setMuted(n); AsyncStorage.setItem(KEY, JSON.stringify(n)).catch(() => {}); };
  const all = kind === 'vibe' ? VIBEMOJI : BUBBLEMOJI; const cats = useMemo(() => Array.from(new Set(all.map(m => m.category))), [all]);
  const list = useMemo(() => all.filter(m => (!muteOn || q || !muted.includes(m.category)) && (!q || (m.name + ' ' + m.category).toLowerCase().includes(q.toLowerCase()))), [kind, q, muted, muteOn]);
  return (
    <MoModal visible={open} transparent animationType="slide" onRequestClose={onClose}>
      <Pressable accessibilityRole="button" style={s.backdrop} onPress={onClose} accessibilityLabel={$t("app.components.ReactionSheet.close_reactions", "Close reactions")} />
      <View style={s.sheet}>
        <View style={s.grab} />
        <Text style={s.title}>{kind === 'vibe' ? 'VibeMoji' : 'BubbleMoji'} · {list.length}</Text>
        <TextInput value={q} onChangeText={setQ} placeholder={$t("app.components.ReactionSheet.search_1000_reactions", "Search 1000 reactions")} placeholderTextColor="#999" style={s.search} />
        {muteOn ? <Pressable onPress={() => setPacks(!packs)} accessibilityRole="button" style={{ marginBottom: 8 }}><Text style={{ color: C.violet, fontWeight: '700' }}>{packs ? 'Done' : `Choose packs${muted.length ? ` · ${muted.length} hidden` : ''}`}</Text></Pressable> : null}
        {packs ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>{cats.map(c => <Pressable key={c} onPress={() => toggle(c)} accessibilityRole="checkbox" accessibilityState={{ checked: !muted.includes(c) }}
          style={{ paddingHorizontal: 10, paddingVertical: 6, borderRadius: 999, backgroundColor: muted.includes(c) ? '#EEE' : C.violetSoft }}><Text style={{ color: muted.includes(c) ? '#999' : C.ink, fontWeight: '600' }}>{muted.includes(c) ? `${c} (hidden)` : c}</Text></Pressable>)}</View> : null}
        {peek ? <Pressable onPress={() => setPeek(null)} style={{ alignItems: 'center', marginBottom: 8 }} accessibilityLabel={`Preview ${peek.name}, tap to close`}>
          {kind === 'vibe' ? <VibeMoji id={peek.id} size={120} /> : <BubbleMoji id={peek.id} size={120} />}<Text style={{ color: C.ink, fontWeight: '700' }}>{peek.name}</Text></Pressable> : null}
        <FlatList data={list} numColumns={7} keyExtractor={m => String(m.id)} initialNumToRender={70} windowSize={5} columnWrapperStyle={{ gap: 6 }} contentContainerStyle={{ gap: 6, paddingBottom: 30 }}
          renderItem={({ item }) => (
            <Pressable accessibilityRole="button" onPress={() => { onPick(item.id); onClose(); }} onLongPress={prevOn ? () => setPeek({ id: item.id, name: item.name }) : undefined} style={s.cell} accessibilityLabel={item.name} accessibilityHint={prevOn ? 'Long-press to preview' : undefined}>
              {kind === 'vibe' ? <VibeMoji id={item.id} size={34} /> : <BubbleMoji id={item.id} size={34} />}
            </Pressable>)} />
      </View>
    </MoModal>
  );
}
const s = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.35)' },
  sheet: { position: 'absolute', left: 0, right: 0, bottom: 0, height: '62%', backgroundColor: C.surface, borderTopLeftRadius: 28, borderTopRightRadius: 28, padding: 16 },
  grab: { alignSelf: 'center', width: 44, height: 5, borderRadius: 3, backgroundColor: '#DDD', marginBottom: 10 },
  title: { fontWeight: '700', fontSize: 17, marginBottom: 8, color: C.ink },
  search: { height: 44, borderRadius: 14, backgroundColor: '#F2F1F7', paddingHorizontal: 14, marginBottom: 10, fontWeight: '600' },
  cell: { flex: 1, maxWidth: '14.28%', aspectRatio: 1, alignItems: 'center', justifyContent: 'center', borderRadius: 12, backgroundColor: '#F7F6FB' },
});
