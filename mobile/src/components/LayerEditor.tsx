// Create: add text, our drawings and a place to a photo or Blink (filters part 2). Off unless features.lookRecipes. Everything is a button, so
// it works without dragging and with a screen reader.
import { vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Chip, Field } from './UI';
import { CanvasArt } from './CanvasArt';
import { useTextStyles, type Use } from '../lib/textFonts';
import { MoreStickers, Shades, TextStylePanel } from './TextStylePanel';
import { usePhotoInks } from '../engines/photoPair';
import { ANIMS, ARTS, COLORS, MAX_TEXT, SIZES, SPOTS, THEMES, problem, themeOf, withTheme, type Layer, type ThemeKey } from '../lib/layers';

const ANIM_NAME: Record<string, string> = { fade: 'Fade in', rise: 'Rise', type: 'Typing', pop: 'Pop', wave: 'Wave' };
const THEME_NAME: Record<ThemeKey, string> = { petals: 'Marigolds', rain: 'Rain', diyas: 'Diyas', confetti: 'Confetti', stars: 'Stars', grain: 'Film grain' };
const SPOT_NAME = ['top left', 'top', 'top right', 'left', 'middle', 'right', 'bottom left', 'bottom', 'bottom right'];
export function LayerEditor({ list, onChange, max, teenPublic, onError, color, use = 'post', still, held }: { held?: [string[], React.Dispatch<React.SetStateAction<string[]>>]; color?: string; /** where the picture goes: its own admin switches */ use?: Use; /** the words go into the picture itself (Hush photos, ads): nothing moves, no theme */ still?: boolean; list: Layer[]; onChange: (l: Layer[]) => void; max: number; teenPublic: boolean; onError: (m: string) => void }) {
  const [text, setText] = useState(''); const [at, setAt] = useState(-1); const l = list[at] as Layer | undefined;
  // Lock (app-only, owner-agreed 8 Dec): a locked layer can't be moved, resized, recoloured or removed while this editor is open. It isn't saved or sent.
  // keyed to the layer's stable id (layerDoc `id`), so a lock never jumps to another layer after a removal or reorder
  const idOf = (x?: Layer) => (x as { id?: string } | undefined)?.id;
  const own = useState<string[]>([]); const [locked, setLocked] = held ?? own; const lid = idOf(l); const isLocked = !!lid && locked.includes(lid);
  // list order is the draw order (later is on top); each change is one undo step through onChange
  const move = (i: number, j: number) => { if (j < 0 || j >= list.length || i === j) return; const xs = [...list]; const [m] = xs.splice(i, 1); xs.splice(j, 0, m); onChange(xs); setAt(j); };
  const dup = (i: number) => { if (list.length >= max) return onError(`Up to ${max} items`); const { id: _drop, ...copy } = list[i] as Layer & { id?: string }; onChange([...list.slice(0, i + 1), copy as Layer, ...list.slice(i + 1)]); setAt(i + 1); };   // the copy gets a new id from layerDoc
  const toggleLock = () => { if (!lid) return; setLocked(ls => (ls.includes(lid) ? ls.filter(i => i !== lid) : [...ls, lid])); };
  const add = (n: Layer) => { const no = problem(list, n, { max, teenPublic }); if (no) return onError(no); onChange([...list, n]); setAt(list.length); setText(''); };
  const set = (p: Partial<Layer>) => { if (isLocked) return; onChange(list.map((x, i) => (i === at ? { ...x, ...p } : x))); };
  const styles = useTextStyles(use), photoInks = usePhotoInks(), inks: string[] = [...COLORS, ...photoInks.filter(x => !(COLORS as readonly string[]).includes(x))];      // the colours of the person's own photo after ours (photoColours, OFF)
  const theme = themeOf(list); const pick = (t: ThemeKey | null) => { if (t && !theme && list.length >= max) return onError(`Up to ${max} items`); onChange(withTheme(list, t)); setAt(-1); };
  const row = { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 } as const;
  return (
    <View style={{ marginTop: S.md }}>
      <Text style={[T.tiny, { marginBottom: 6 }]}>{$t("app.components.LayerEditor.text_and_stickers", "TEXT AND STICKERS")}</Text>
      <Field label={$t("app.components.LayerEditor.text_on_the_photo", "Text on the photo")} value={text} onChangeText={setText} maxLength={MAX_TEXT} placeholder={$t("app.components.LayerEditor.write_a_few_words", "Write a few words")} />
      <View style={row}><Btn small kind="ghost" icon="plus" title={$t("app.components.LayerEditor.add_text", "Add text")} onPress={() => add({ kind: 'text', value: text, x: 0.5, y: 0.5, ...(color ? { color } : {}) })} />
        {teenPublic ? null : <Btn small kind="ghost" icon="pin" title={$t("app.components.LayerEditor.add_as_place", "Add as place")} onPress={() => add({ kind: 'text', value: text, x: 0.5, y: 0.85, scale: 0.7, tag: 'place', ...(color ? { color } : {}) })} />}</View>
      <Text style={T.small}>{$t("app.components.LayerEditor.a_place_is_the_town_or_district_you_writ", "A place is the town or district you write here. Your location isn’t read.")}</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator persistentScrollbar contentContainerStyle={{ gap: 8, paddingVertical: vsp(8), paddingRight: 48 }}>
        {ARTS.map(a => <Pressable key={a} onPress={() => add({ kind: 'art', value: a, x: 0.5, y: 0.5 })} accessibilityRole="button" accessibilityLabel={`Add ${a}`} style={{ width: 56, height: 56, borderRadius: 14, backgroundColor: C.night, alignItems: 'center', justifyContent: 'center' }}><CanvasArt art={a} size={40} /></Pressable>)}
      </ScrollView>
      {styles.list ? <MoreStickers list={styles.list} add={add} /> : null}
      {still ? null : <><Text style={T.small}>{$t("app.components.LayerEditor.moving_theme", "Moving theme")}</Text>
      <View style={row}><Chip label={$t("app.components.LayerEditor.none", "None")} active={!theme} onPress={() => pick(null)} />{THEMES.map(t => <Chip key={t} label={THEME_NAME[t]} active={theme === t} onPress={() => pick(t)} />)}</View></>}
      {/* R187 layer list (§11): select, move up/down (later is on top, the export order), duplicate, delete; a locked layer can't move or go */}
      {list.some(x => x.kind !== 'theme') ? <View style={{ marginTop: 6, gap: 4 }}>{list.map((x, i) => x.kind === 'theme' ? null : (
        <View key={(x as { id?: string }).id ?? i} style={{ flexDirection: 'row', alignItems: 'center', gap: 4, flexWrap: 'wrap' }}>
          <Chip label={x.value || x.kind} active={i === at} onPress={() => setAt(i === at ? -1 : i)} />
          <Btn small kind="ghost" title={$t('app.components.LayerEditor.up', 'Up')} disabled={i >= list.length - 1 || locked.includes((x as { id?: string }).id ?? '')} onPress={() => move(i, i + 1)} />
          <Btn small kind="ghost" title={$t('app.components.LayerEditor.down', 'Down')} disabled={i <= 0 || locked.includes((x as { id?: string }).id ?? '')} onPress={() => move(i, i - 1)} />
          <Btn small kind="ghost" title={$t('app.components.LayerEditor.duplicate', 'Duplicate')} disabled={list.length >= max} onPress={() => dup(i)} />
        </View>))}</View> : null}
      {l ? <View>
        <View style={row}>{SIZES.map(([n, s]) => <Chip key={n} label={n} active={(l.scale ?? 1) === s} onPress={() => set({ scale: s })} />)}</View>
        {l.kind === 'text' ? <>
          <View style={row}>{inks.map(c => <Pressable key={c} onPress={() => set({ color: c })} accessibilityRole="button" accessibilityLabel={`Colour ${c}`} accessibilityState={{ selected: (l.color ?? '#FFFFFF') === c }} style={{ width: 44, height: 44, borderRadius: 22, backgroundColor: c, borderWidth: 3, borderColor: (l.color ?? '#FFFFFF') === c ? C.violet : C.line }} />)}</View>
          <View style={row}>{([['left', 'Left'], [null, 'Centre'], ['right', 'Right']] as const).map(([a, n]) => <Chip key={n} label={n} active={(l.align ?? null) === a} onPress={() => set({ align: a })} />)}<Chip label={$t("app.components.LayerEditor.outline", "Outline")} active={!!l.outline} onPress={() => set({ outline: l.outline ? null : true })} /></View>
          {styles.list && l.tag !== 'place' ? <TextStylePanel key={lid ?? at} l={l} list={styles.list} use={use} set={set} reload={styles.reload} onError={onError} /> : null}</> : null}
        {l.kind === 'icon' ? <><View style={row}>{inks.map(c => <Pressable key={c} onPress={() => set({ color: c })} accessibilityRole="button" accessibilityLabel={`Colour ${c}`} accessibilityState={{ selected: (l.color ?? '#FFFFFF') === c }} style={{ width: 44, height: 44, borderRadius: 22, backgroundColor: c, borderWidth: 3, borderColor: (l.color ?? '#FFFFFF') === c ? C.violet : C.line }} />)}</View><Shades key={lid ?? at} l={l} set={set} /></> : null}
        {still ? null : <View style={row}><Chip label={$t("app.components.LayerEditor.still", "Still")} active={!l.anim} onPress={() => set({ anim: null })} />{ANIMS.filter(a => a !== 'type' || l.kind === 'text').map(a => <Chip key={a} label={ANIM_NAME[a]} active={l.anim === a} onPress={() => set({ anim: a })} />)}</View>}
        <Text style={[T.small, { marginTop: 8 }]}>{$t('app.components.LayerEditor.place_it', 'Place it (or drag it on the photo)')}</Text><View style={[row, { width: 160 }]}>{SPOTS.map((p, i) => <Pressable key={i} onPress={() => set(p)} accessibilityRole="button" accessibilityLabel={`Place it ${SPOT_NAME[i]}`} accessibilityState={{ selected: l.x === p.x && l.y === p.y }} style={{ width: 44, height: 44, borderRadius: 10, backgroundColor: l.x === p.x && l.y === p.y ? C.violet : C.violetSoft }}><View style={{ position: 'absolute', width: 10, height: 10, borderRadius: 5, left: p.x * 44 - 5, top: p.y * 44 - 5, backgroundColor: l.x === p.x && l.y === p.y ? '#FFFFFF' : C.violet }} /></Pressable>)}</View>
        {lid ? <Btn small kind="ghost" icon="pin" title={isLocked ? $t('app.components.LayerEditor.unlock', 'Unlock') : $t('app.components.LayerEditor.lock', 'Lock')} style={{ marginTop: 8 }} onPress={toggleLock} /> : null}
        <Btn small kind="ghost" icon="trash" disabled={isLocked} title={$t("app.components.LayerEditor.remove", "Remove")} style={{ marginTop: 8 }} onPress={() => { if (isLocked) return; onChange(list.filter((_, i) => i !== at)); setAt(-1); }} />
      </View> : null}
    </View>
  );
}
