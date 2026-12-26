// All of LoopVib (features.allPages, OFF): a ring with the parts of life that are open for this person, the pages of each, and one search over every page.
// It draws the rows of the Me page (screens/MeSections) and the settings search (screens/SettingsFinder); it has no switch and no order of its own; pageWords.ts only names pages that no menu row names.
import React, { useMemo, useState } from 'react';
import { Pressable, Text, useWindowDimensions, View } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';
import { Btn, Card, Field, Header, Row as Line, Screen } from '../components/UI';
import { Icon, type IconName } from '../components/Icon';
import { t as $t, useConfig } from '../lib/config';
import { gamesOn } from '../lib/games';
import { shownName } from '../lib/lexicon';
import { extraShown } from '../lib/sectionSwitches';
import { build, openEntry, search, type SettingEntry } from '../lib/settingsSearch';
import { useSectionsOpen } from '../lib/sectionsOpenStore';
import { tabAlias } from '../lib/tabs';
import { useMeSections } from '../screens/MeSections';
import { ENTRIES } from '../screens/extras/entries';
import { SETTINGS_INDEX } from '../screens/SettingsFinder';
import { S, T, vfs } from '../theme/tokens';
import { areasOf, ringSpot, type AreaKey, type Row } from './pageRules';
import { ALSO, openPages } from './pageWords';

const K = 'app.engines.AllPages.';
const nameOf = (k: AreaKey) => ({ day: $t(K + 'day', 'My Day'), shop: $t(K + 'shop', 'Shop'), go: $t(K + 'go', 'Go'), play: $t(K + 'play', 'Play'), work: $t(K + 'work', 'Work'), make: $t(K + 'make', 'Make'), earn: $t(K + 'earn', 'Earn'), money: $t(K + 'money', 'Money'), biz: $t(K + 'biz', 'Business'), safe: $t(K + 'safe', 'Safe') }[k]);
const lineOf = (k: AreaKey) => ({ day: $t(K + 'day_l', 'Move, eat, rest and learn'), shop: $t(K + 'shop_l', 'Street, food and home help'), go: $t(K + 'go_l', 'Lifts, trips and your town'), play: $t(K + 'play_l', 'Games and small things to make'), work: $t(K + 'work_l', 'Jobs, skills and plans'), make: $t(K + 'make_l', 'Films, photos and ideas'), earn: $t(K + 'earn_l', 'Fans and your numbers'), money: $t(K + 'money_l', 'Your books and bills'), biz: $t(K + 'biz_l', 'Shops, teams and adverts'), safe: $t(K + 'safe_l', 'Help, family and who sees you') }[k]);

export function AllPages({ navigation }: any) {
  const glow = useMeSections('social', navigation), hush = useMeSections('chat', navigation), features = useConfig(x => x.cfg.features), sections = useConfig(x => (x.cfg as any).sections), addons = useConfig(x => (x.cfg as any).addons), screens = useConfig(x => (x.cfg as any).screens);
  const { rows, index } = useMemo(() => { const of = (side: 'glow' | 'hush', list: typeof glow) => list.flatMap(s => s.rows.map(r => ({ ...r, side })));
    const games = gamesOn(features as any) ? [{ route: 'GamesHub', label: 'Games', sub: 'Play here or with a friend', icon: 'trophy', side: 'glow' as const }] : [];
    const all = [...of('glow', glow), ...of('hush', hush), ...games], seen = new Set<string>(), once = all.filter(r => !seen.has(r.route) && seen.add(r.route));
    const entries: SettingEntry[] = once.map(r => ({ id: `page:${r.route}`, t: shownName(r.label), d: r.sub ?? '', route: r.route, side: r.side, words: ALSO[r.route] }));
    const more: SettingEntry[] = ENTRIES.filter(e => !e.needsConv && !seen.has(e.route) && screens?.[e.route] !== false && extraShown(e, addons, features as any)).map(e => ({ id: `page:${e.route}`, t: shownName(e.title), d: e.sub, route: e.route, side: e.module === 'hush' ? 'hush' : 'glow' }));
    const known = new Set([...seen, ...more.map(e => e.route), ...SETTINGS_INDEX.map(e => e.route)]), own: SettingEntry[] = openPages(features as any, known, screens).map(p => ({ id: `page:${p.route}`, t: $t(`${K}n.${p.route}`, p.t), d: $t(`${K}d.${p.route}`, p.d), route: p.route, side: 'glow' }));
    return { rows: once as Row[], index: build([...entries, ...more, ...own, ...SETTINGS_INDEX.filter(e => e.params || e.tab || !seen.has(e.route))]) }; }, [glow.map(s => s.rows.length).join(), hush.map(s => s.rows.length).join(), features, addons, screens]);
  const { areas, rest } = useMemo(() => areasOf(rows), [rows]), [at, setAt] = useState(0), [q, setQ] = useState(''), i = Math.min(at, areas.length - 1), a = areas[i], n = areas.length, size = Math.min(useWindowDimensions().width - S.lg * 2, 340);
  const hits = useMemo(() => (q.trim() ? search(index, q, { side: 'glow', features: features as any, sections, limit: 60 }) : []), [q, index, features, sections]);
  const line = (r: Row) => <Line key={r.route} icon={r.icon as IconName} title={shownName(r.label)} sub={r.sub} onPress={() => navigation.navigate(r.route)} />;
  return <Screen><Header title={$t(K + 'title', 'All of LoopVib')} />
    <Field placeholder={$t(K + 'find', 'Find any page')} accessibilityLabel={$t(K + 'find', 'Find any page')} value={q} onChangeText={setQ} />
    {q.trim() ? <Card>{hits.length ? hits.map(h => <Line key={h.e.id} icon="search" title={h.e.t} sub={h.e.d} onPress={() => openEntry(h.e, navigation, useSectionsOpen.getState().reveal, tabAlias)} />)
      : <><Text style={T.small} accessibilityLiveRegion="polite">{$t(K + 'none', 'No page has this name.')}</Text><Line icon="bulb" title={$t(K + 'help', 'Look in Help')} onPress={() => navigation.navigate('ContentHub')} /></>}</Card>
    : <>{a ? <><View accessibilityRole="radiogroup" accessibilityLabel={$t(K + 'parts', 'Parts of LoopVib')} style={{ width: size, height: size, alignSelf: 'center', marginVertical: S.md }}>
        <Svg width={size} height={size} viewBox="0 0 100 100" pointerEvents="none" style={{ position: 'absolute' }}><Circle cx={50} cy={50} r={41} fill="none" stroke={a.tint} strokeOpacity={0.18} strokeWidth={13} /><Path d="M42.4 27A24 24 0 1 0 71.8 40.2" fill="none" stroke={a.tint} strokeOpacity={0.35} strokeWidth={2.5} strokeLinecap="round" /></Svg>
        {areas.map((x, k) => { const p = ringSpot(k, n), on = k === i; return <Pressable key={x.key} onPress={() => (on ? navigation.navigate(x.home.route) : setAt(k))} accessibilityRole="radio" accessibilityState={{ checked: on }} aria-checked={on} accessibilityLabel={nameOf(x.key)}
          style={{ position: 'absolute', left: (p.x / 100) * size - 25, top: (p.y / 100) * size - 25, width: 50, height: 50, borderRadius: 25, alignItems: 'center', justifyContent: 'center', backgroundColor: x.tint, borderWidth: on ? 4 : 0, borderColor: '#FFB21E' }}><Icon name={x.icon as IconName} size={24} color="#FFFFFF" /></Pressable>; })}
        <Pressable onPress={() => navigation.navigate(a.home.route)} accessibilityRole="button" accessibilityLabel={`${$t(K + 'open', 'Open')} ${shownName(a.home.label)}`} style={{ position: 'absolute', left: size * 0.31, top: size * 0.31, width: size * 0.38, height: size * 0.38, borderRadius: size, backgroundColor: a.tint, alignItems: 'center', justifyContent: 'center', padding: S.sm }}>
          <Icon name={a.icon as IconName} size={28} color="#FFFFFF" /><Text style={{ color: '#FFFFFF', fontSize: vfs(18), fontWeight: '800', textAlign: 'center' }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.6}>{nameOf(a.key)}</Text></Pressable></View>
      <Text style={[T.small, { textAlign: 'center', marginBottom: S.sm }]} accessibilityLiveRegion="polite">{nameOf(a.key)}. {lineOf(a.key)}</Text>
      <Card style={{ marginBottom: S.md }}>{a.rows.map(line)}</Card></> : null}
      {rest.length ? <><Text style={[T.h3, { marginBottom: S.sm }]} accessibilityRole="header">{$t(K + 'more', 'More of LoopVib')}</Text><Card>{rest.map(line)}</Card></> : null}
      {!a && !rest.length ? <Btn title={$t(K + 'settings', 'Settings')} onPress={() => navigation.navigate('SettingsHub')} /> : null}</>}
  </Screen>;
}
