import { lowEdge } from '../lib/lowEdge';
import { vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { t as $t } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import { CC } from '../chat/theme';
import React, { useMemo, useState } from 'react';
import { View, Text, Pressable, FlatList, TextInput, StyleSheet, ScrollView } from 'react-native';
import { ICONKIT, ICON_STYLES, Kit } from '../lib/iconkit';
import { KitIconView } from '../components/KitIcon';
import { Header, Chip } from '../components/UI';
import { C, T } from '../theme/tokens';
import { noGreen } from '../theme/skylineTheme';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Mo } from '../lib/motionKit';

export function IconKitScreen({ route }: any) {
  const ins = useSafeAreaInsets();
  const [kit, setKit] = useState<Kit>(route?.params?.kit === 'hush' ? 'hush' : 'glow'); const [q, setQ] = useState(''); const [style, setStyle] = useState<string>('all'); const [sel, setSel] = useState<number | null>(null);
  const list = useMemo(() => ICONKIT[kit].filter(i => (style === 'all' || ICON_STYLES[i.style] === style) && i.name.toLowerCase().includes(q.toLowerCase())), [kit, q, style]);
  const item = sel ? ICONKIT[kit][sel - 1] : null;
  return (
    <View style={{ flex: 1, backgroundColor: kit === 'glow' ? C.bg : CC.bg }}>
      <FlatList keyboardShouldPersistTaps="handled" data={list} numColumns={6} keyExtractor={i => kit + i.id} initialNumToRender={72} windowSize={5} columnWrapperStyle={{ gap: 8, paddingHorizontal: vsp(18) }} contentContainerStyle={{ gap: 8, paddingBottom: vsp(140), width: '100%', maxWidth: 720, alignSelf: 'center' }}
        ListHeaderComponent={<View style={{ paddingHorizontal: vsp(18), paddingTop: ins.top + 8 }}>
          <Header title={$t("app.screens.IconKitScreen.iconkit", "IconKit")} sub={`1000 original icons per module · ${list.length} shown`} />
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 10 }}><Chip label={$t("app.screens.IconKitScreen.glow_kit", "Glow kit")} active={kit === 'glow'} onPress={() => { setKit('glow'); setSel(null); }} /><Chip label={$t("app.screens.IconKitScreen.hush_kit", "Hush kit")} active={kit === 'hush'} onPress={() => { setKit('hush'); setSel(null); }} /></View>
          <TextInput value={q} onChangeText={setQ} placeholder={$t("app.screens.IconKitScreen.search_icons_e_g_spark_hood_glow", "Search icons (e.g. spark, hood, glow)")} placeholderTextColor={C.inkSoft} style={s.search} />
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6, paddingBottom: vsp(12) }}>{['all', ...ICON_STYLES].map(st => <Chip key={st} label={st[0].toUpperCase() + st.slice(1)} active={style === st} onPress={() => setStyle(st)} />)}</ScrollView>
        </View>}
        renderItem={({ item: i }) => <Pressable accessibilityRole="button" onPress={() => setSel(i.id)} style={[s.cell, sel === i.id && { borderColor: kit === 'glow' ? C.violet : noGreen('#00B39B') }]} accessibilityLabel={i.name}><KitIconView kit={kit} id={i.id} size={28} /></Pressable>} />
      {item ? <View style={[s.sheet, { bottom: lowEdge(24, ins.bottom) }]}><Mo motionKey="both.r72_shared_icon_preview_scale" trigger={item.id} now><KitIconView kit={kit} id={item.id} size={64} /></Mo><View style={{ flex: 1 }}><Text style={T.h3}>{item.name}</Text><Text style={T.small}>#{item.id} · {kit === 'glow' ? 'Glow' : 'Hush'} {$t("app.screens.IconKitScreen.kit", "kit")}</Text></View><Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" onPress={() => setSel(null)}><Text style={{ fontWeight: '700', color: linkInk() }}>{$t("app.screens.IconKitScreen.close", "Close")}</Text></Pressable></View> : null}
    </View>
  );
}
const s = liveSheet(() => StyleSheet.create({
  search: { height: 46, paddingVertical: 0, borderRadius: 14, backgroundColor: C.surface, paddingHorizontal: vsp(14), marginBottom: 10, fontWeight: '600', borderWidth: 1, borderColor: C.line },
  cell: { flex: 1, maxWidth: '16.66%', aspectRatio: 1, alignItems: 'center', justifyContent: 'center', borderRadius: 14, backgroundColor: C.surface, borderWidth: 1.5, borderColor: C.line },
  sheet: { position: 'absolute', left: 12, right: 12, bottom: 24, flexDirection: 'row', alignItems: 'center', gap: 14, backgroundColor: C.surface, borderRadius: 24, padding: vsp(16), borderWidth: 1, borderColor: C.line },
}));
