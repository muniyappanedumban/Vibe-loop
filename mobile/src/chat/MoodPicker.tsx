// The LoopVib mood set's picker (owner 26 Dec; features.chatMoodSet, OFF): three tabs inside the existing emoji keyboard and reaction sheet.
// Mood emoji and Icons: a preview, a row of moods (or icons), a row of shades and a row of patterns ("All" walks shades and patterns
// diagonally so neighbours differ), "Surprise me", and a grid that adds 168 cells at a time while scrolling (never all 5,376 at once).
// Standard emoji: 1,906 real emoji, read only when the tab is first opened, with search, six skin tones and groups.
// Only what the admin left on is offered (config.chatMoodSet gates). What is picked is text: ":joy-mango-dots:" or the emoji itself.
import React, { useMemo, useState } from 'react';
import { FlatList, Pressable, StyleSheet, Text, TextInput, View, type LayoutChangeEvent } from 'react-native';
import { SvgXml } from 'react-native-svg';
import { t as $t } from '../lib/config';
import { PressScale, useMotion } from '../lib/motion';
import { C, vfs, vsp } from '../theme/tokens';
import { liveSheet } from '../theme/liveSheet';
import { cap, combos, home, iconTok, ICON_IDS, MOODS, onMoods, onPatterns, onShades, readToken, SHADES, surprise, swatchSvg, tokName } from '../lib/moodSet';
import { useMoodGates } from '../lib/moodGates';
import { GRID_STEP, loadStd, stdFilter, stdGroups, toned, TONE_COLOURS, TONES, type StdEmoji } from '../lib/standardEmoji';
import { MoodEmoji, MoodMoving } from '../components/MoodEmoji';
import { hover, useMoodCss } from './SendFx';

export type PickTab = 'mood' | 'icon' | 'std';
/** The tab names (literal keys for the string sweep). */
export const pickTabName = (t: PickTab): string => (t === 'mood' ? $t('app.chat.MoodPicker.moods', 'Mood emoji') : t === 'icon' ? $t('app.chat.MoodPicker.icons', 'Icons') : $t('app.chat.MoodPicker.standard', 'Standard emoji'));

/** tab: which of the three; onPick gets the text to put in (a token or an emoji). */
export function MoodPicker({ tab, onPick }: { tab: PickTab; onPick: (s: string) => void }) {
  useMoodCss(true);
  return tab === 'std' ? <StdGrid onPick={onPick} /> : <TokGrid icon={tab === 'icon'} onPick={onPick} />;
}

function Chip({ on, label, onPress, children }: { on: boolean; label: string; onPress: () => void; children: React.ReactNode }) {
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityState={{ selected: on }} accessibilityLabel={label} hitSlop={4} style={[s.chip, on && s.chipOn]} {...hover('icon')}>{children}</Pressable>;
}
const allWord = () => $t('app.chat.MoodPicker.all', 'All');

function TokGrid({ icon, onPick }: { icon: boolean; onPick: (s: string) => void }) {
  const g = useMoodGates(); const moCell = useMotion('both.mood_picker_cell'); const [size, onGrid] = useCellSize();
  const subjects = icon ? ICON_IDS : onMoods(g); const shades = onShades(g); const patterns = onPatterns(g);
  const [subj, setSubj] = useState(''); const [shade, setShade] = useState(''); const [pat, setPat] = useState('');
  const [n, setN] = useState(GRID_STEP); const [seen, setSeen] = useState('');
  const all = useMemo(() => combos(subj ? [subj] : subjects, shade ? [shade] : shades, pat ? [pat] : patterns, icon), [subj, shade, pat, subjects.join(), shades.join(), patterns.join(), icon]);
  const list = useMemo(() => all.slice(0, n), [all, n]);
  const shown = seen && readToken(seen) ? seen : list[0] ?? '';
  const t = readToken(shown);
  const choose = (x: string) => { if (!x) return; setSeen(x); onPick(x); };
  const reset = (f: () => void) => { f(); setN(GRID_STEP); };
  if (!subjects.length || !shades.length || !patterns.length) return <Text style={s.empty}>{$t('app.chat.MoodPicker.none_on', 'None of these are switched on right now.')}</Text>;
  const subjTok = (k: string) => (icon ? iconTok(k) : home(k));
  return <View style={{ flex: 1 }}>
    <View style={s.preview}>
      {shown ? <MoodMoving tok={shown} size={40} on={moCell} hidden /> : null}
      <Text style={s.previewT} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} accessibilityLiveRegion="polite">{t ? tokName(t) : ''}</Text>
      <PressScale onPress={() => choose(surprise(subj ? [subj] : subjects, shade ? [shade] : shades, pat ? [pat] : patterns, icon))} accessibilityRole="button" style={s.surprise} {...hover('icon')}>
        <Text style={s.surpriseT}>{$t('app.chat.MoodPicker.surprise', 'Surprise me')}</Text></PressScale>
    </View>
    <FlatList horizontal data={['', ...subjects]} keyExtractor={k => k || 'all'} showsHorizontalScrollIndicator={false} style={s.row} contentContainerStyle={s.rowIn} keyboardShouldPersistTaps="handled"
      renderItem={({ item: k }) => <Chip on={subj === k} label={k ? (icon ? cap(k) : MOODS[k][0]) : allWord()} onPress={() => reset(() => setSubj(k))}>
        {k ? <MoodEmoji tok={subjTok(k)} size={26} hidden /> : <Text style={[s.chipT, subj === k && s.chipTOn]}>{allWord()}</Text>}</Chip>} />
    <FlatList horizontal data={['', ...shades]} keyExtractor={k => k || 'all'} showsHorizontalScrollIndicator={false} style={s.row} contentContainerStyle={s.rowIn} keyboardShouldPersistTaps="handled"
      renderItem={({ item: k }) => <Chip on={shade === k} label={k ? `${$t('app.chat.MoodPicker.shade', 'Shade')} ${k}` : `${$t('app.chat.MoodPicker.shade', 'Shade')}: ${allWord()}`} onPress={() => reset(() => setShade(k))}>
        {k ? <View style={[s.dot, { backgroundColor: SHADES[k][1], borderColor: SHADES[k][2] }]} /> : <Text style={[s.chipT, shade === k && s.chipTOn]}>{allWord()}</Text>}</Chip>} />
    <FlatList horizontal data={['', ...patterns]} keyExtractor={k => k || 'all'} showsHorizontalScrollIndicator={false} style={s.row} contentContainerStyle={s.rowIn} keyboardShouldPersistTaps="handled"
      renderItem={({ item: k }) => <Chip on={pat === k} label={k ? `${$t('app.chat.MoodPicker.pattern', 'Pattern')} ${k}` : `${$t('app.chat.MoodPicker.pattern', 'Pattern')}: ${allWord()}`} onPress={() => reset(() => setPat(k))}>
        {k ? <View style={s.swatch}><SvgXml xml={swatchSvg(shade || 'ocean', k)} width={24} height={24} /></View> : <Text style={[s.chipT, pat === k && s.chipTOn]}>{allWord()}</Text>}</Chip>} />
    <FlatList data={list} numColumns={COLS} keyExtractor={x => x} initialNumToRender={48} windowSize={5} keyboardShouldPersistTaps="handled" style={{ flex: 1 }} onLayout={onGrid}
      columnWrapperStyle={{ gap: GAP }} contentContainerStyle={{ gap: GAP, paddingBottom: vsp(8) }} extraData={size}
      onEndReachedThreshold={0.6} onEndReached={() => { if (n < all.length) setN(x => x + GRID_STEP); }}
      renderItem={({ item: x }) => <Cell tok={x} mo={moCell} size={size} onPress={() => choose(x)} />} />
  </View>;
}
/** Eight cells a row that always fit: the grid's width is measured and a cell is (width - 7 gaps) / 8 in whole points (a 360 dp phone: 8 x 38 + 28). */
const COLS = 8, GAP = 4;
function useCellSize(): [number, (e: LayoutChangeEvent) => void] {
  const [w, setW] = useState(0);
  return [w ? Math.floor((w - GAP * (COLS - 1)) / COLS) : 38, e => { const x = e.nativeEvent.layout.width; setW(v => (Math.abs(v - x) > 0.5 ? x : v)); }];
}
const cellBox = (size: number) => ({ width: size, height: Math.max(size, 40) });
const Cell = React.memo(function Cell({ tok, mo, size, onPress }: { tok: string; mo: boolean; size: number; onPress: () => void }) {
  const t = readToken(tok);
  return <PressScale scaleTo={mo ? 0.88 : 1} onPress={onPress} accessibilityRole="button" accessibilityLabel={t ? tokName(t) : tok} style={[s.cell, cellBox(size)]} {...hover('cell')}>
    <MoodEmoji tok={tok} size={30} hidden /></PressScale>;
});

function StdGrid({ onPick }: { onPick: (s: string) => void }) {
  const g = useMoodGates(); const moCell = useMotion('both.mood_picker_cell'); const [size, onGrid] = useCellSize();
  const listAll = useMemo(() => loadStd(), []);
  const groups = useMemo(() => stdGroups(listAll).filter(x => !g.stdOff.includes(x)), [listAll, g.stdOff.join()]);
  const [q, setQ] = useState(''); const [group, setGroup] = useState(''); const [tone, setTone] = useState(0); const [n, setN] = useState(GRID_STEP);
  const all = useMemo(() => stdFilter(listAll, q, group, g.stdOff), [listAll, q, group, g.stdOff.join()]);
  const list = useMemo(() => all.slice(0, n), [all, n]);
  return <View style={{ flex: 1 }}>
    <TextInput value={q} onChangeText={v => { setQ(v); setN(GRID_STEP); }} placeholder={$t('app.chat.MoodPicker.search', 'Search emoji')} placeholderTextColor={C.inkSoft} style={s.search} accessibilityLabel={$t('app.chat.MoodPicker.search', 'Search emoji')} />
    <View style={[s.rowIn, { flexDirection: 'row', marginBottom: 4 }]} accessibilityRole="radiogroup" accessibilityLabel={$t('app.chat.MoodPicker.tone', 'Skin tone')}>
      {TONES.map((_, k) => <Pressable key={k} onPress={() => setTone(k)} accessibilityRole="radio" accessibilityState={{ selected: tone === k }} hitSlop={6}
        accessibilityLabel={`${$t('app.chat.MoodPicker.tone', 'Skin tone')} ${k + 1}`} style={[s.tone, { backgroundColor: TONE_COLOURS[k] }, tone === k && s.toneOn]} {...hover('icon')} />)}
    </View>
    {q.trim() ? null : <FlatList horizontal data={['', ...groups]} keyExtractor={k => k || 'all'} showsHorizontalScrollIndicator={false} style={s.row} contentContainerStyle={s.rowIn} keyboardShouldPersistTaps="handled"
      renderItem={({ item: k }) => <Chip on={group === k} label={k || allWord()} onPress={() => { setGroup(k); setN(GRID_STEP); }}><Text style={[s.chipT, group === k && s.chipTOn]}>{k || allWord()}</Text></Chip>} />}
    <FlatList data={list} numColumns={COLS} keyExtractor={e => e.ch} initialNumToRender={48} windowSize={5} keyboardShouldPersistTaps="handled" style={{ flex: 1 }} onLayout={onGrid}
      columnWrapperStyle={{ gap: GAP }} contentContainerStyle={{ gap: GAP, paddingBottom: vsp(8) }} extraData={size}
      ListEmptyComponent={<Text style={s.empty}>{$t('app.chat.MoodPicker.none_found', 'Nothing found. Try another word.')}</Text>}
      onEndReachedThreshold={0.6} onEndReached={() => { if (n < all.length) setN(x => x + GRID_STEP); }}
      renderItem={({ item: e }) => <StdCell e={e} tone={tone} mo={moCell} size={size} onPick={onPick} />} />
  </View>;
}
const StdCell = React.memo(function StdCell({ e, tone, mo, size, onPick }: { e: StdEmoji; tone: number; mo: boolean; size: number; onPick: (s: string) => void }) {
  const ch = toned(e, tone);
  return <PressScale scaleTo={mo ? 0.88 : 1} onPress={() => onPick(ch)} accessibilityRole="button" accessibilityLabel={e.name} style={[s.cell, cellBox(size)]} {...hover('cell')}>
    <Text style={{ fontSize: vfs(26), color: C.ink }} allowFontScaling={false}>{ch}</Text></PressScale>;
});

const s = liveSheet(() => StyleSheet.create({
  preview: { flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 44, marginBottom: 4 },
  previewT: { flex: 1, color: C.ink, fontWeight: '700', fontSize: vfs(13) },
  surprise: { minHeight: 36, paddingHorizontal: vsp(12), borderRadius: 18, justifyContent: 'center', backgroundColor: C.violet },
  surpriseT: { color: C.white, fontWeight: '700', fontSize: vfs(12) },
  row: { flexGrow: 0, flexShrink: 0, minHeight: 40, marginBottom: 4 },
  rowIn: { gap: 6, alignItems: 'center', paddingHorizontal: 2 },
  chip: { minHeight: 36, minWidth: 36, paddingHorizontal: vsp(6), borderRadius: 18, alignItems: 'center', justifyContent: 'center', backgroundColor: C.bg, borderWidth: 1, borderColor: C.line },
  chipOn: { borderColor: C.violet, borderWidth: 2 },
  chipT: { fontWeight: '700', color: C.ink, fontSize: vfs(12), paddingHorizontal: vsp(4) },
  chipTOn: { color: C.violet },
  dot: { width: 22, height: 22, borderRadius: 11, borderWidth: 2 },
  swatch: { width: 24, height: 24, borderRadius: 6, overflow: 'hidden' },
  cell: { alignItems: 'center', justifyContent: 'center', borderRadius: 10 },
  search: { height: 40, borderRadius: 12, backgroundColor: C.track, color: C.ink, paddingHorizontal: vsp(12), fontWeight: '600', marginBottom: 6 },
  tone: { width: 28, height: 28, borderRadius: 14, borderWidth: 2, borderColor: 'transparent' },
  toneOn: { borderColor: C.violet },
  empty: { color: C.inkSoft, textAlign: 'center', paddingVertical: vsp(24), paddingHorizontal: vsp(16) },
}));
