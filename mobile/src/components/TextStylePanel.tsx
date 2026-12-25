// Fonts, styles, shades, blends, spelling, icons and emojis for text on a picture (owner, 13 Dec; features.magicFonts and magicIcons, OFF). Used inside
// LayerEditor, so posts, Blinks, Hush photos and ads share one editor. The server's list decides what is shown.
import { vfs } from '../theme/tokens';
import { Ev } from '../lib/motionEvent';
import React, { useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { call } from '../lib/api';
import { addOwnFont, useTextFont, type StyleList, type Use } from '../lib/textFonts';
import { BLENDS, shadesOf } from '../lib/shades';
import type { Layer, TextStyleKey } from '../lib/layers';
import { emojiShown } from '../lib/layers';
import { C, S, T } from '../theme/tokens';
import { Icon, type IconName } from './Icon';
import { Btn, Chip, Field } from './UI';

const row = { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: S.sm, marginTop: S.sm } as const;

function FontChip({ id, name, on, onPress }: { id: string; name: string; on: boolean; onPress: () => void }) {
  const family = useTextFont(id);
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={`Font ${name}`} accessibilityState={{ selected: on }}
    style={{ minWidth: 92, minHeight: 46, paddingHorizontal: S.md, borderRadius: 14, alignItems: 'center', justifyContent: 'center', backgroundColor: on ? C.violet : C.violetSoft }}>
    <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={{ fontSize: vfs(18), color: on ? '#fff' : C.ink, ...(family ? { fontFamily: family } : { fontWeight: '700' }) }}>{name}</Text></Pressable>;
}
function Dot({ a, b, on, label, onPress }: { a: string; b?: string; on: boolean; label: string; onPress: () => void }) {
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ selected: on }} style={{ width: 44, height: 44, borderRadius: 22, borderWidth: 3, borderColor: on ? C.violet : C.line, overflow: 'hidden', flexDirection: 'row' }}>
    <View style={{ flex: 1, backgroundColor: a }} />{b ? <View style={{ flex: 1, backgroundColor: b }} /> : null}</Pressable>;
}

/** The chosen text: how it looks. */
export function TextStylePanel({ l, list, use, set, reload, onError }: { l: Layer; list: StyleList; use: Use; set: (p: Partial<Layer>) => void; reload: () => void; onError: (m: string) => void }) {
  const fixOn = useSwitch('magicTextFix'); const [busy, setBusy] = useState(false); const [fixed, setFixed] = useState<string | null>(null);
  const [pick, setPick] = useState<{ uri: string; name: string } | null>(null); const [name, setName] = useState('');
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e: any) { onError(e?.message ?? $t('app.components.TextStylePanel.failed', 'That did not work. Try again.')); } finally { setBusy(false); } };
  const fix = () => run(async () => { const r = await call<{ available: boolean; text: string; changed: boolean }>('POST', '/media/magic-edit/fix-text', { text: l.value, use }, 60000);
    if (!r.available) onError($t('app.components.TextStylePanel.no_fix', 'Spelling help isn’t ready right now')); else if (!r.changed) onError($t('app.components.TextStylePanel.no_mistakes', 'No mistakes found')); else setFixed(r.text.slice(0, 40)); });
  const choose = () => run(async () => { const D = require('expo-document-picker'); const r = await D.getDocumentAsync({ type: ['font/ttf', 'font/otf', 'application/x-font-ttf', 'application/x-font-otf', 'application/octet-stream'], copyToCacheDirectory: true });
    const f = r.assets?.[0]; if (r.canceled || !f) return; if (!/\.(ttf|otf)$/i.test(f.name)) throw new Error($t('app.components.TextStylePanel.ttf_only', 'Choose a TTF or OTF font file')); setPick({ uri: f.uri, name: f.name }); setName(f.name.replace(/\.\w+$/, '').slice(0, 40)); });
  const add = () => run(async () => { const f = await addOwnFont(pick!, name.trim()); setPick(null); reload(); set({ font: `own:${f.id}` }); });
  const drop = (id: string) => run(async () => { await call('DELETE', `/text-styles/fonts/${id}`); if (l.font === `own:${id}`) set({ font: null }); reload(); });
  const mine = l.font?.startsWith('own:') ? l.font.slice(4) : null;
  return <View>
    {fixOn ? <View style={row}><Btn small kind="ghost" icon="wand" title={busy ? $t('app.components.TextStylePanel.working', 'Working…') : $t('app.components.TextStylePanel.fix', 'Fix spelling')} disabled={busy} onPress={fix} /></View> : null}
    {fixed ? <View style={{ marginTop: S.sm }}><Text style={T.body}>{l.value} → {fixed}</Text><View style={row}><Btn small title={$t('app.components.TextStylePanel.use_it', 'Use it')} onPress={() => { set({ value: fixed }); setFixed(null); }} /><Btn small kind="ghost" title={$t('app.components.TextStylePanel.keep_mine', 'Keep mine')} onPress={() => setFixed(null)} /></View></View> : null}
    {list.fonts.length ? <><Text style={[T.small, { marginTop: S.md }]}>{$t('app.components.TextStylePanel.font', 'Font')}</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator persistentScrollbar contentContainerStyle={{ gap: S.sm, paddingVertical: S.sm, paddingRight: 48 }}>
        <FontChip id="" name={$t('app.components.TextStylePanel.usual', 'Usual')} on={!l.font} onPress={() => set({ font: null })} />
        {list.fonts.map(f => <FontChip key={f.id} id={f.id} name={f.name} on={l.font === f.id} onPress={() => set({ font: f.id })} />)}
        {list.own.map(f => <FontChip key={f.id} id={`own:${f.id}`} name={f.name} on={mine === f.id} onPress={() => set({ font: `own:${f.id}` })} />)}
      </ScrollView></> : null}
    {list.ownMax ? <View style={row}>{list.own.length < list.ownMax && !pick ? <Btn small kind="ghost" icon="plus" title={$t('app.components.TextStylePanel.add_font', 'Add your own font')} disabled={busy} onPress={choose} /> : null}
      {mine ? <Btn small kind="ghost" icon="trash" title={$t('app.components.TextStylePanel.remove_font', 'Remove this font')} disabled={busy} onPress={() => drop(mine)} /> : null}</View> : null}
    {pick ? <View style={{ marginTop: S.sm }}><Field label={$t('app.components.TextStylePanel.font_name', 'Name of the font')} value={name} onChangeText={setName} maxLength={40} />
      <Text style={T.small}>{$t('app.components.TextStylePanel.font_rights', 'By adding it you say that you may use this font. People who see your post load it too.')}</Text>
      <View style={row}><Btn small title={$t('app.components.TextStylePanel.i_may_use_it', 'I may use it, add')} disabled={busy || !name.trim()} onPress={add} /><Btn small kind="ghost" title={$t('app.components.TextStylePanel.cancel', 'Cancel')} onPress={() => setPick(null)} /></View></View> : null}
    {list.styles.length ? <><Text style={[T.small, { marginTop: S.md }]}>{$t('app.components.TextStylePanel.style', 'Style')}</Text>
      <View style={row}><Chip label={$t('app.components.TextStylePanel.plain', 'Plain')} active={!l.style} onPress={() => set({ style: null })} />{list.styles.map(x => <Chip key={x.id} label={x.name} active={l.style === x.id} onPress={() => set({ style: x.id as TextStyleKey })} />)}</View></> : null}
    <Shades l={l} set={set} />
    {list.blend ? <><Text style={[T.small, { marginTop: S.md }]}>{$t('app.components.TextStylePanel.blend', 'Two-colour blend')}</Text>
      <View style={row}><Chip label={$t('app.components.TextStylePanel.no_blend', 'None')} active={!l.color2} onPress={() => set({ color2: null })} />{BLENDS.map(([a, b], i) => <Dot key={a + b} a={a} b={b} on={l.color === a && l.color2 === b} label={`Blend ${i + 1}`} onPress={() => set({ color: a, color2: b })} />)}</View></> : null}
  </View>;
}
/** Lighter and darker versions of the colour first chosen; picking one keeps the row as it was. */
export function Shades({ l, set }: { l: Layer; set: (p: Partial<Layer>) => void }) {
  const [from, setFrom] = useState(l.color ?? '#FFFFFF'); const list = shadesOf(from); const now = (l.color ?? '#FFFFFF').toUpperCase();
  const shown = list.includes(now) ? list : shadesOf(now);
  return <><Text style={[T.small, { marginTop: S.md }]}>{$t('app.components.TextStylePanel.shade', 'Lighter or darker')}</Text>
    <View style={row}>{shown.map((c, i) => <Dot key={i} a={c} on={now === c} label={`Shade ${i + 1} of 7`} onPress={() => { setFrom(shown[3]); set({ color: c }); }} />)}</View></>;
}
/** Icons and emojis to put on the picture. */
export function MoreStickers({ list, add }: { list: StyleList; add: (l: Layer) => void }) {
  const [last, setLast] = React.useState({ v: '', n: 0 }); const put = (kind: 'icon' | 'emoji', value: string) => { setLast(o => ({ v: value, n: o.n + 1 })); add({ kind, value, x: 0.5, y: 0.5 }); };
  const drop = (v: string, what: React.ReactNode) => <Ev motionKey="glow.sticker_drop" kind="drop" when={last.v === v} trigger={last.v === v && last.n}>{what}</Ev>;
  const box = { width: 56, height: 56, borderRadius: 14, backgroundColor: C.night, alignItems: 'center', justifyContent: 'center' } as const;
  return <>{list.icons.length ? <ScrollView horizontal showsHorizontalScrollIndicator persistentScrollbar contentContainerStyle={{ gap: S.sm, paddingVertical: S.sm, paddingRight: 48 }}>
    {list.icons.map(i => <Pressable key={i} onPress={() => put('icon', i)} accessibilityRole="button" accessibilityLabel={`Add icon ${i}`} style={box}>{drop(i, <Icon name={i as IconName} size={32} color="#FFFFFF" duo={false} />)}</Pressable>)}</ScrollView> : null}
    <ScrollView horizontal showsHorizontalScrollIndicator persistentScrollbar contentContainerStyle={{ gap: S.sm, paddingVertical: S.sm, paddingRight: 48 }}>
      {list.emojis.map(e => <Pressable key={e} onPress={() => put('emoji', e)} accessibilityRole="button" accessibilityLabel={`Add ${e}`} style={box}>{drop(e, <Text style={{ fontSize: vfs(30), color: '#FFFFFF' }}>{emojiShown(e)}</Text>)}</Pressable>)}</ScrollView></>;
}
