// Top categories in the search (lib/topCategories.ts). Two places on the same page: before anything is typed (Popular, Trending, New, Top rated, For you, Our picks) and
// above the results, where the ones that fit come first and their neighbours after them. Tapping opens the part the category belongs to.
import React, { useEffect, useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t } from '../lib/config';
import { useSwitch } from '../lib/config';
import { canOpen, tabsOf, under, type Cat, type Fits, type Lists } from '../lib/topCategories';
import { C, S, T } from '../theme/tokens';
import { Card, Chip } from './UI';

const K = 'app.components.TopCategories.';
const TAB: Record<keyof Lists, string> = { popular: 'Popular', trending: 'Trending', new: 'New', top: 'Top rated', you: 'For you', first: 'Our picks' };
const WHY: Record<string, string> = { first: 'Our pick', trending: 'Trending', top: 'Top rated', new: 'New', popular: 'Popular' };

function Tile({ c, open }: { c: Cat; open: (c: Cat) => void }) {
  const sub = under(c, $t(K + 'fit', '{n} fit'), $t(K + 'n', '{n} here')); const why = c.why ? $t(K + 'why_' + c.why, WHY[c.why]) : '';
  return <Pressable accessibilityRole="button" accessibilityLabel={[c.name, sub, why].filter(Boolean).join(', ')} onPress={() => open(c)} style={{ minHeight: 56, minWidth: 124, maxWidth: 220, borderRadius: 14, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface, paddingHorizontal: S.md, paddingVertical: 9, justifyContent: 'center' }}>
    <Text style={[T.h3, { fontSize: 14.5 }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{c.name}</Text><Text style={T.small} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{sub}</Text>{why ? <Text style={[T.small, { color: linkInk(), fontWeight: '700' }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{why}</Text> : null}</Pressable>;
}
const Strip = ({ l, open }: { l: Cat[]; open: (c: Cat) => void }) => <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: 8, paddingRight: S.md }}>{l.map(c => <Tile key={c.id} c={c} open={open} />)}</ScrollView>;

/** Before anything is typed. */
export function TopCategories({ open, look }: { open: (c: Cat) => void; look?: any }) {
  const on = useSwitch('searchCategories'); const [d, setD] = useState<Lists | null>(null); const [at, setAt] = useState<keyof Lists | null>(null);
  useEffect(() => { if (!on || !online()) return; let live = true; call<{ lists: Lists }>('GET', '/search/categories').then(r => { if (live) setD(r.lists); }).catch(() => {}); return () => { live = false; }; }, [on]);
  const tabs = tabsOf(d); if (!on || !tabs.length) return null; const cur = at && tabs.includes(at) ? at : tabs[0];
  return <Card style={look ? look.card : { marginBottom: S.md }}><Text style={look ? look.title : [T.h3, { marginBottom: 6 }]} accessibilityRole="header">{$t(K + 'title', 'Top categories')}</Text>
    {tabs.length > 1 ? <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: 8, marginBottom: S.sm }}>{tabs.map(k => <Chip key={k} label={$t(K + 'tab_' + k, TAB[k])} active={k === cur} onPress={() => setAt(k)} />)}</ScrollView> : null}
    <Strip key={cur} l={canOpen(d![cur])} open={open} /></Card>;
}

/** Above the results. */
export function FitCategories({ d, open, look }: { d?: Fits; open: (c: Cat) => void; look?: any }) {
  const fits = canOpen(d?.fits), near = canOpen(d?.related); if (!fits.length) return null;
  return <Card style={look ? look.card : { marginBottom: S.md }}><Text style={look ? look.title : [T.h3, { marginBottom: 6 }]} accessibilityRole="header">{$t(K + 'title', 'Top categories')}</Text><Strip l={fits} open={open} />
    {near.length ? <View style={{ marginTop: S.md }}><Text style={[T.small, { marginBottom: 6 }]}>{$t(K + 'related', 'Related')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{near.slice(0, 8).map(c => <Chip key={c.id} label={c.name} onPress={() => open(c)} />)}</View></View> : null}</Card>;
}
