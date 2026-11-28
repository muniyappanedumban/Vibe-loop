// Full reaction library picker — the ONE picker used everywhere (Glow posts/comments/Echoes, Hush chats, Keepers, Micro).
// 1000 VibeMoji (Glow) or 1000 BubbleMoji (Hush) in 12 named sections, plus Recent. Search matches name and section;
// the section bar jumps to a section; colours follow the module theme (Glow C / Hush CC), so dark mode stays readable.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { View, Text, Pressable, FlatList, TextInput, Modal, StyleSheet, ScrollView, useWindowDimensions } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { VIBEMOJI, VIBEMOJI_CATEGORIES } from '../lib/vibemoji';
import { BUBBLEMOJI, BUBBLE_CATEGORIES } from '../chat/bubblemoji';
import { VibeMoji } from './VibeMoji';
import { BubbleMoji } from '../chat/BubbleMojiView';
import { C } from '../theme/tokens';
import { CC } from '../chat/theme';

const COLS = 7; const RECENT_MAX = 21;
type Item = { id: number; name: string; category: string };
type Row = { key: string; title?: string; count?: number; items?: Item[] };
const recentKey = (k: string) => `vl.moji.recent.${k}`;

export async function rememberMoji(kind: 'vibe' | 'bubble', id: number) {
  try { const cur: number[] = JSON.parse((await AsyncStorage.getItem(recentKey(kind))) || '[]');
    await AsyncStorage.setItem(recentKey(kind), JSON.stringify([id, ...cur.filter(x => x !== id)].slice(0, RECENT_MAX))); } catch { /* best effort */ }
}

function rows(list: Item[], cats: readonly string[], recent: Item[]): Row[] {
  const out: Row[] = [];
  const push = (title: string, items: Item[]) => { if (!items.length) return; out.push({ key: `h-${title}`, title, count: items.length });
    for (let i = 0; i < items.length; i += COLS) out.push({ key: `${title}-${i}`, items: items.slice(i, i + COLS) }); };
  push('Recent', recent);
  for (const c of cats) push(c, list.filter(m => m.category === c));
  return out;
}

export function ReactionSheet({ kind, open, onClose, onPick }: { kind: 'vibe' | 'bubble'; open: boolean; onClose: () => void; onPick: (id: number) => void }) {
  const T = kind === 'vibe' ? C : CC; const all: Item[] = kind === 'vibe' ? VIBEMOJI : BUBBLEMOJI;
  const cats = kind === 'vibe' ? VIBEMOJI_CATEGORIES : BUBBLE_CATEGORIES;
  const [q, setQ] = useState(''); const [recentIds, setRecentIds] = useState<number[]>([]); const [active, setActive] = useState<string>('');
  const listRef = useRef<FlatList<Row>>(null); const { width } = useWindowDimensions();
  const cell = Math.floor((Math.min(width, 520) - 32 - 6 * (COLS - 1)) / COLS);
  useEffect(() => { if (!open) return; setQ('');
    AsyncStorage.getItem(recentKey(kind)).then(v => setRecentIds(JSON.parse(v || '[]'))).catch(() => {}); }, [open, kind]);
  const term = q.trim().toLowerCase();
  const filtered = useMemo(() => term ? all.filter(m => (m.name + ' ' + m.category).toLowerCase().includes(term)) : all, [all, term]);
  const recent = useMemo(() => term ? [] : recentIds.map(id => all[id - 1]).filter(Boolean), [recentIds, all, term]);
  const data = useMemo(() => rows(filtered, cats, recent), [filtered, cats, recent]);
  const jump = (c: string) => { setActive(c); const i = data.findIndex(r => r.title === c); if (i >= 0) listRef.current?.scrollToIndex({ index: i, animated: true }); };
  const pick = (id: number) => { rememberMoji(kind, id); onPick(id); onClose(); };
  const label = kind === 'vibe' ? 'VibeMoji' : 'BubbleMoji';
  return (
    <Modal visible={open} transparent animationType="slide" onRequestClose={onClose}>
      <Pressable style={s.backdrop} onPress={onClose} accessibilityLabel="Close reactions" />
      <View style={[s.sheet, { backgroundColor: T.surface }]}>
        <View style={[s.grab, { backgroundColor: T.line }]} />
        <View style={s.head}>
          <Text style={[s.title, { color: T.ink }]}>{label}</Text>
          <Text style={[s.count, { color: T.inkSoft }]}>{term ? `${filtered.length} of ${all.length}` : `${all.length} · ${cats.length} sections`}</Text>
        </View>
        <TextInput value={q} onChangeText={setQ} placeholder={`Search ${all.length} ${label}`} placeholderTextColor={T.inkSoft}
          style={[s.search, { backgroundColor: T.bg, color: T.ink, borderColor: T.line }]} accessibilityLabel={`Search ${label}`} returnKeyType="search" clearButtonMode="while-editing" />
        {!term ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={s.tabs} style={{ flexGrow: 0 }}>
          {(recent.length ? ['Recent', ...cats] : [...cats]).map(c => { const on = active === c; return (
            <Pressable key={c} onPress={() => jump(c)} style={[s.tab, { backgroundColor: on ? T.ink : T.bg, borderColor: T.line }]} accessibilityRole="tab" accessibilityState={{ selected: on }}>
              <Text style={[s.tabText, { color: on ? T.surface : T.ink }]}>{c}</Text>
            </Pressable>); })}
        </ScrollView> : null}
        {data.length ? <FlatList ref={listRef} data={data} keyExtractor={r => r.key} initialNumToRender={14} windowSize={7} keyboardShouldPersistTaps="handled"
          onScrollToIndexFailed={e => listRef.current?.scrollToOffset({ offset: e.averageItemLength * e.index, animated: true })}
          contentContainerStyle={{ paddingBottom: 30 }}
          renderItem={({ item: r }) => r.title
            ? <Text style={[s.section, { color: T.inkSoft }]}>{r.title.toUpperCase()} · {r.count}</Text>
            : <View style={s.row}>{r.items!.map(m => (
                <Pressable key={m.id} onPress={() => pick(m.id)} style={[s.cell, { width: cell, height: cell, backgroundColor: T.bg }]} accessibilityLabel={m.name}>
                  {kind === 'vibe' ? <VibeMoji id={m.id} size={Math.round(cell * 0.72)} /> : <BubbleMoji id={m.id} size={Math.round(cell * 0.72)} />}
                </Pressable>))}</View>} />
          : <Text style={[s.empty, { color: T.inkSoft }]}>No {label} match “{q}”. Try a feeling like joy, calm or hype.</Text>}
      </View>
    </Modal>
  );
}
const s = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.35)' },
  sheet: { position: 'absolute', left: 0, right: 0, bottom: 0, height: '66%', borderTopLeftRadius: 28, borderTopRightRadius: 28, paddingHorizontal: 16, paddingTop: 10 },
  grab: { alignSelf: 'center', width: 44, height: 5, borderRadius: 3, marginBottom: 12 },
  head: { flexDirection: 'row', alignItems: 'baseline', justifyContent: 'space-between', marginBottom: 10 },
  title: { fontWeight: '800', fontSize: 18 }, count: { fontSize: 12, fontWeight: '600' },
  search: { height: 44, borderRadius: 14, paddingHorizontal: 14, marginBottom: 10, fontWeight: '600', borderWidth: StyleSheet.hairlineWidth },
  tabs: { gap: 8, paddingBottom: 10 },
  tab: { paddingHorizontal: 14, height: 34, borderRadius: 17, alignItems: 'center', justifyContent: 'center', borderWidth: StyleSheet.hairlineWidth },
  tabText: { fontSize: 13, fontWeight: '700' },
  section: { fontSize: 11, fontWeight: '800', letterSpacing: 0.6, marginTop: 10, marginBottom: 8 },
  row: { flexDirection: 'row', gap: 6, marginBottom: 6 },
  cell: { alignItems: 'center', justifyContent: 'center', borderRadius: 12 },
  empty: { textAlign: 'center', marginTop: 30, fontSize: 13 },
});
