// What's In — the feature catalog (PRD 200 · Glow×Hush 150 · Gen-Z Drops). Admin can switch this screen off.
import { vfs, vsp } from '../theme/tokens';
import { PAID_ROUTES } from '../lib/sectionSwitches';
import { payRouteShown } from '../lib/payKinds';
import { noGreen } from '../theme/skylineTheme';
import { liveSheet } from '../theme/liveSheet';
import { t as $t, useConfig } from '../lib/config';
import { tabAlias } from '../lib/tabs';
import React, { useMemo, useState } from 'react';
import { View, Text, Pressable, StyleSheet, FlatList, ScrollView, TextInput } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Rect, Path, Circle } from 'react-native-svg';
import { C, PRISM, R, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Tag, DemoTag, Section, Row, Toggle, NotReady, useToast, Field, Bar } from '../components/UI';
import { Icon } from '../components/Icon';
import { VibeMoji } from '../components/VibeMoji';
import { VIBEMOJI, VIBEMOJI_CATEGORIES, REACTIONS } from '../lib/vibemoji';
import { SECTIONS, ALL_FEATURES } from '../data/features';
import { PRD, PRD_GROUPS } from '../data/prd';
import { useSocial, creator, compact } from '../store/useSocial';
import { GENZ } from '../data/genz';
import { useStore } from '../store/useStore';
import { useSession } from '../lib/api';
import { signOut, refresh } from '../lib/sync';
import { Mo } from '../lib/motionKit';

const TABS = ['Home', 'Explore', 'Create', 'Motion', 'Profile'];
// A screen that needs one person, Loop or product opens the list it is picked from.
const FROM_LIST: Record<string, string> = { PageView: 'ContentHub', CreatorProfile: 'Search', ProductView: 'Stash', LoopDetail: 'Loops', ReleaseGate: 'Loops', FanReact: 'Loops', Props: 'Search', Editor: 'JoinClips' };
const HUSH = ['Chats', 'Friends', 'Vibes', 'Towns', 'ChatMe'];
const go = (navigation: any, r0: string) => { const r = FROM_LIST[r0] ?? r0; if (TABS.includes(r)) navigation.navigate('Main', { screen: tabAlias(r) }); else if (HUSH.includes(r)) navigation.navigate('ChatMain', { screen: tabAlias(r) }); else navigation.navigate(r); };
/** R151: only what a person can open. Nothing planned, nothing that belongs to staff, nothing whose screen is switched off. */
const opens = (screens: any) => <F extends { route?: string }>(f: F): f is F & { route: string } => !!f.route && f.route !== 'Admin' && screens?.[f.route] !== false && payRouteShown(PAID_ROUTES[FROM_LIST[f.route] ?? f.route] ?? null);
export function Features({ navigation, route }: any) {
  const screens = useConfig(c => c.cfg.screens); const can = opens(screens); const [q, setQ] = useState('');
  const [tab, setTab] = useState<'prd' | 'social' | 'genz'>(route?.params?.tab === 'social' ? 'social' : route?.params?.tab === 'genz' ? 'genz' : 'prd');
  const [open, setOpen] = useState<string | null>(route?.params?.tab === 'social' ? 'home' : PRD_GROUPS[0]);
  const has = (t: string) => t.toLowerCase().includes(q.trim().toLowerCase());
  type Line = { key: string; name: string; desc?: string; route: string }; type Group = { key: string; title: string; color: string; icon?: any; lines: Line[] };
  const COLORS = ['#6C3BFF', '#FF3D9A', '#FF8A3D', noGreen('#14B88D'), '#2B7BF0', '#C86BFF', '#0E1838'];
  const groups: Group[] = (tab === 'prd' ? PRD_GROUPS.map((g, i) => ({ key: g, title: g, color: COLORS[i], lines: PRD.filter(f => f.group === g).filter(can).map(f => ({ key: 'p' + f.n, name: f.name, route: f.route })) }))
    : tab === 'genz' ? (['Glow', 'Hush', 'Both'] as const).map((m, i) => ({ key: m, title: m === 'Both' ? 'Glow × Hush' : m, color: COLORS[i], lines: GENZ.filter(f => f.module === m).filter(can).map(f => ({ key: 'g' + f.n, name: f.name, desc: f.desc, route: f.route })) }))
    : SECTIONS.map(x => ({ key: x.key, title: x.title, color: x.color, icon: x.icon, lines: x.features.filter(f => !f.same).filter(can).map(f => ({ key: 's' + f.n, name: f.name, desc: f.desc, route: f.route })) })))
    .map(g => ({ ...g, lines: (g.lines as Line[]).filter(l => has(l.name + ' ' + (l.desc ?? ''))) })).filter(g => g.lines.length);
  return (
    <Screen>
      <Header title={$t("app.screens.Catalog.what_s_in", "What's In")} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>
        <Chip label={$t("app.screens.Catalog.for_creators", "For creators")} active={tab === 'prd'} onPress={() => { setTab('prd'); setOpen(PRD_GROUPS[0]); }} />
        <Chip label={$t("app.screens.Catalog.glow_and_hush", "Glow and Hush")} active={tab === 'social'} onPress={() => { setTab('social'); setOpen('home'); }} />
        <Chip label={$t("app.screens.Catalog.small_extras", "Small extras")} active={tab === 'genz'} onPress={() => { setTab('genz'); setOpen('Glow'); }} />
      </View>
      <View style={s.search}><Icon name="search" size={18} color={C.inkSoft} /><TextInput value={q} onChangeText={setQ} placeholder={$t("app.screens.Catalog.find_a_feature", "Find a feature")} accessibilityLabel={$t("app.screens.Catalog.find_a_feature", "Find a feature")} placeholderTextColor={C.inkSoft} style={{ flex: 1, fontWeight: '600', fontSize: vfs(15), color: C.ink }} /></View>
      {groups.map(g => { const isOpen = open === g.key || !!q.trim(); return (
        <Card key={g.key} style={{ marginBottom: 10, padding: vsp(12) }}>
          <Pressable onPress={() => setOpen(isOpen ? null : g.key)} accessibilityRole="button" accessibilityState={{ expanded: isOpen }} style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            <View style={[s.secIcon, { backgroundColor: g.color === '#14B88D' ? noGreen(g.color) : g.color }]}><Icon name={g.icon ?? 'star'} color="#fff" /></View>
            <Text style={[T.h3, { flex: 1 }]}>{g.title}</Text><Icon name={isOpen ? 'close' : 'chevron'} size={18} color={C.inkSoft} />
          </Pressable>
          {isOpen ? <Mo motionKey="both.r72_shared_feature_card_peek" now>{g.lines.map(l => (
            <Pressable key={l.key} onPress={() => go(navigation, l.route)} accessibilityRole="button" style={s.feat}>
              <View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: C.ink }}>{l.name}</Text>{l.desc ? <Text style={T.small}>{l.desc}</Text> : null}</View>
              <Icon name="chevron" size={16} color={C.inkSoft} />
            </Pressable>))}</Mo> : null}
        </Card>); })}
      {!groups.length ? <Text style={[T.small, { textAlign: 'left', marginTop: 20 }]}>{$t("app.screens.Catalog.nothing_found", "Nothing found.")}</Text> : null}
    </Screen>
  );
}


const s = liveSheet(() => StyleSheet.create({
  search: { flexDirection: 'row', alignItems: 'center', gap: 10, height: 50, borderRadius: R.md, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, paddingHorizontal: vsp(16), marginBottom: 12 },
  secIcon: { width: 44, height: 44, borderRadius: 15, alignItems: 'center', justifyContent: 'center' },
  feat: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: vsp(10), borderTopWidth: 1, borderTopColor: C.line, marginTop: 6 },
}));
