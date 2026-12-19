// The ready-made designs of the Design maker (server switch designLibrary, OFF): kinds, search, twelve at a time. A design is drawn here from
// its data with example words; tapping one opens it in the maker with the person's own words.
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, Text, View, useWindowDimensions } from 'react-native';
import { C, R, S, T } from '../theme/tokens';
import { Btn, Chip, Field } from './UI';
import { DesignSheet } from './DesignSheet';
import { call } from '../lib/api';
import { lookOf } from '../lib/designKinds';
import { LANG_NAMES, LSet, Page, Template, drawTemplate, pagePath } from '../lib/designLibrary';

const K = 'app.screens.DesignMaker.lib_';
const Tile = React.memo(({ item, set, w, onPick }: { item: Template; set: LSet; w: number; onPick: (t: Template, s: LSet) => void }) =>
  <Pressable accessibilityRole="button" accessibilityLabel={`${set.name}: ${item.name}`} onPress={() => onPick(item, set)} style={({ pressed }) => ({ width: w, marginBottom: S.md, opacity: pressed ? 0.8 : 1 })}>
    <View style={{ borderRadius: R.md, overflow: 'hidden', borderWidth: 1, borderColor: C.line, backgroundColor: C.surface }} pointerEvents="none"><DesignSheet ops={drawTemplate(item, set, item.say ?? {}, lookOf(item.look), true)} w={set.w} h={set.h} shown={w - 2} /></View>
    <Text numberOfLines={2} style={[T.small, { marginTop: 4 }]}>{item.name}</Text></Pressable>);

export function TemplatePicker({ onPick }: { onPick: (t: Template, set: LSet) => void }) {
  const [kind, setKind] = useState(''); const [q, setQ] = useState(''); const [start, setStart] = useState(0); const [lang, setLang] = useState(''); const [tries, setTries] = useState(0);
  const [page, setPage] = useState<Page | null>(null); const [bad, setBad] = useState(''); const [busy, setBusy] = useState(true); const { width } = useWindowDimensions(); const nth = useRef(0);
  useEffect(() => { const me = ++nth.current; setBusy(true);      // a slow earlier answer never replaces a newer one
    const go = setTimeout(() => call<Page>('GET', pagePath(kind, q, start, lang)).then(p => { if (me === nth.current) { setPage(p); setBad(''); setBusy(false); } }).catch(e => { if (me === nth.current) { setBad(e?.message ?? 'Not loaded'); setBusy(false); } }), q ? 350 : 0);
    return () => clearTimeout(go); }, [kind, q, start, tries, lang]);
  const to = (f: () => void) => { f(); setStart(0); };
  const room = Math.min(width, 720) - S.lg * 2; const cols = room > 520 ? 3 : 2; const w = Math.floor((room - S.md * (cols - 1)) / cols);
  return <View>
    <Field placeholder={$t(K + 'search', 'Search: wedding, Diwali, tea shop')} accessibilityLabel={$t(K + 'search_label', 'Search designs')} value={q} maxLength={60} onChangeText={(t: string) => to(() => setQ(t))} />
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingBottom: S.sm }}>
      <Chip label={$t(K + 'all', 'All')} active={!kind} onPress={() => to(() => setKind(''))} />
      {Object.entries(page?.sets ?? {}).map(([k, s]) => <Chip key={k} label={$t(`${K}set_${k}`, s.name)} active={kind === k} onPress={() => to(() => setKind(k))} />)}</ScrollView>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingBottom: S.md }}>
      {(page?.ideas ?? []).map(x => <Chip key={x} label={$t(`${K}idea_${x}`, x[0].toUpperCase() + x.slice(1))} active={q.trim().toLowerCase() === x} onPress={() => to(() => setQ(o => (o.trim().toLowerCase() === x ? '' : x)))} />)}</ScrollView>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingBottom: S.sm }}>
      <Chip label={$t(K + 'lang_all', 'Every language')} active={!lang} onPress={() => to(() => setLang(''))} />
      {(page?.langs ?? []).map(x => <Chip key={x} label={LANG_NAMES[x] ?? x} active={lang === x} onPress={() => to(() => setLang(x))} />)}</ScrollView>
    {page?.count ? <Text style={[T.small, { marginBottom: S.sm }]}>{`${page.count.designs} ${$t(K + 'count_designs', 'designs')} · ${page.count.kinds} ${$t(K + 'count_kinds', 'kinds')} · ${page.count.drawings} ${$t(K + 'count_drawings', 'drawings')} · ${page.count.languages} ${$t(K + 'count_langs', 'languages')}`}</Text> : null}
    {bad ? <View style={{ marginBottom: S.md }}><Text style={T.small}>{bad}</Text><Btn small kind="ghost" title={$t(K + 'again', 'Try again')} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={() => setTries(n => n + 1)} /></View> : null}
    {!page && busy ? <ActivityIndicator color={C.violet} /> : null}
    {page && !bad ? <>
      <Text style={[T.small, { color: C.inkSoft, marginBottom: S.sm }]} accessibilityLiveRegion="polite">{page.total ? `${start + 1}–${start + page.items.length} / ${page.total}` : $t(K + 'none', 'Nothing found. Try another word.')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.md, opacity: busy ? 0.5 : 1 }}>{page.items.map(x => page.sets[x.set] ? <Tile key={x.id} item={x} set={page.sets[x.set]} w={w} onPick={onPick} /> : null)}</View>
      <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.sm }}>
        {start > 0 ? <Btn small kind="ghost" title={$t(K + 'back', 'Back')} disabled={busy} onPress={() => setStart(n => Math.max(0, n - 12))} /> : null}
        {page.next != null ? <Btn small title={$t(K + 'more', 'More designs')} disabled={busy} onPress={() => setStart(page.next!)} /> : null}</View></> : null}
  </View>;
}
