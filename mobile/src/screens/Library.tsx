import { vfs, vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { saveText } from '../lib/savePng';
import { svgFace } from '../theme/skylineFonts';
import { noGreen, skyHero, onSpark, skyTint } from '../theme/skylineTheme';
import { liveSheet } from '../theme/liveSheet';
import { t as $t } from '../lib/config';
import { useSectionOn } from '../lib/useSection';
import React, { useState } from 'react';
import { View, Text, StyleSheet, Pressable } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Circle, Line, Text as SText, Path } from 'react-native-svg';
import { C, PRISM, R, S, T } from '../theme/tokens';
import { Screen, Header, Card, Chip, Tag, Thumb, Section, Field, Row, SyntheticTag, Btn, useToast, IconBtn } from '../components/UI';
import { Icon } from '../components/Icon';
import { useStore } from '../store/useStore';
import { topicsOf } from '../lib/brainMap';
import { BrainNodes } from '../components/BrainNodes';
import { realDna } from '../lib/brainNodes';
import { loopScore } from '../lib/score';
import { ago } from '../lib/util';
import { Mo } from '../lib/motionKit';
import { ServerMemory } from './GlowCreator';

export function Library({ navigation }: any) {
  const memoryOn = useSectionOn('Memory');
  const st = useStore();
  const [q, setQ] = useState('');
  const [k, setK] = useState<'all' | 'video' | 'audio' | 'image' | 'script'>('all');
  const [open, setOpen] = useState<string | null>(null);
  const list = st.assets.filter(a => (k === 'all' || a.kind === k) && a.title.toLowerCase().includes(q.toLowerCase()));
  return (
    <Screen>
      <Header title={$t("app.screens.Library.asset_locker", "Asset Locker")} sub={`${st.assets.length} assets · every version kept`} right={<IconBtn name="graph" label={$t("app.screens.Library.memory_graph", "Memory Graph")} onPress={() => navigation.navigate('Memory')} />} />
      <Pressable accessibilityRole="button" onPress={memoryOn ? () => navigation.navigate('Memory') : undefined} disabled={!memoryOn}>
        <LinearGradient colors={skyHero(PRISM as any)} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={s.mem}>
          <View style={{ flex: 1 }}>
            <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(18) }}>{$t("app.screens.Library.your_brain_map", "Your Brain Map")}</Text>
            <Text style={{ color: 'rgba(255,255,255,0.85)', fontWeight: '600', marginTop: 4 }}>{st.insights.length} {$t("app.screens.Library.insights", "insights ·")} {st.loops.length} {$t("app.screens.Library.loops_learned_from", "Loops learned from")}</Text>
          </View>
          <View style={s.memIcon}><Icon name="graph" color={onSpark(C.ink)} /></View>
        </LinearGradient>
      </Pressable>
      <Field placeholder={$t("app.screens.Library.search_assets", "Search assets")} value={q} onChangeText={setQ} />
      <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}>{(['all', 'video', 'audio', 'image', 'script'] as const).map(x => <Chip key={x} label={x[0].toUpperCase() + x.slice(1)} active={k === x} onPress={() => setK(x)} />)}</View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 12, marginTop: S.lg }}>
        {list.map(a => (
          <Pressable accessibilityRole="button" key={a.id} style={{ width: '48%' }} onPress={() => setOpen(open === a.id ? null : a.id)}>
            <Thumb hue={a.hue} w="100%" h={150} label={a.title}>
              <View style={s.kind}><Icon name={a.kind === 'video' ? 'film' : a.kind === 'audio' ? 'mic' : a.kind === 'image' ? 'eye' : 'text'} size={14} color="#fff" /><Text style={{ color: '#fff', fontSize: vfs(11), fontWeight: '700' }}>v{a.versions.length}</Text></View>
              {a.coreIdentity ? <View style={s.core}><Icon name="star" size={13} color={onSpark(C.ink)} /></View> : null}
            </Thumb>
            {a.synthetic ? <View style={{ marginTop: 6 }}><SyntheticTag /></View> : null}
          </Pressable>
        ))}
      </View>
      {open ? (() => { const a = st.assets.find(x => x.id === open)!; return (
        <Card style={{ marginTop: S.lg }}>
          <Text style={T.h3}>{a.title}</Text>
          <Text style={T.small}>{$t("app.screens.Library.version_history_originals_never_modified", "Version history (originals never modified)")}</Text>
          {[...a.versions].reverse().map(v => <Row key={v.v} icon="layers" title={`v${v.v} · ${v.note}`} sub={ago(v.at)} />)}
          <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}>
            <Btn small kind={a.coreIdentity ? 'lime' : 'ghost'} icon="star" title={a.coreIdentity ? 'Core identity' : 'Mark core identity'} onPress={() => st.toggleCore(a.id)} style={{ flex: 1 }} />
          </View>
        </Card>); })() : null}
    </Screen>
  );
}

export function Memory({ navigation }: any) {
  const st = useStore();
  const [edit, setEdit] = useState<string | null>(null);
  const [txt, setTxt] = useState('');
  const { toast, show } = useToast();
  const scored = st.loops.map(l => ({ l, sc: loopScore(l) })).filter(x => x.sc !== null);
  const topics = topicsOf(st.loops); const colors = [C.violet, noGreen('#14B88D'), C.pink, C.tangerine, C.inkSoft];
  const nodes = [{ x: 150, y: 110, r: 34, label: 'You', c: C.ink }, ...topics.map((t, i) => ({ ...t, c: colors[i] }))];
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.Library.brain_map", "Brain Map")} sub={$t("app.screens.Library.what_works_uniquely_for_you", "What works — uniquely for you")} />
        {topics.length ? <LinearGradient colors={skyHero(['#22389F', '#0E1838'])} style={{ borderRadius: 28, padding: vsp(8) }}>
          <Mo motionKey="glow.r72_loops_lifereel_memory_nodes_connect"><Svg width="100%" height={250} viewBox="0 0 300 250">
            {nodes.slice(1).map((n, i) => <Line key={i} x1={150} y1={110} x2={n.x} y2={n.y} stroke="rgba(255,255,255,0.18)" strokeWidth={2} />)}
            {nodes.map(n => (<React.Fragment key={n.label}>
              <Circle cx={n.x} cy={n.y} r={n.r + 6} fill={n.c} opacity={0.25} />
              <Circle cx={n.x} cy={n.y} r={n.r} fill={n.label === 'You' ? C.lime : n.c} />
              <SText x={n.x} y={n.y + 4} fontSize={n.label === 'You' ? 13 : 9} fontWeight="800" fontFamily={svgFace()} fill={n.label === 'You' ? onSpark(C.ink) : '#fff'} textAnchor="middle">{n.label}</SText>
            </React.Fragment>))}
          </Svg></Mo>
        </LinearGradient> : (
          <Card><Text style={T.h3}>{$t("app.screens.Library.your_map_starts_with_a_loop", "Your map starts with a Loop")}</Text><Text style={T.small}>{$t("app.screens.Library.make_a_loop_and_its_topic_shows_here", "Make a Loop and its topic shows here.")}</Text></Card>)}
        <BrainNodes loops={scored} navigation={navigation} />
        <ServerMemory />
        {scored.length ? <Section title={$t("app.screens.Library.loop_score_trend", "Loop Score trend")}>
          <Card>
            <Svg width="100%" height={90} viewBox="0 0 300 90">
              <Path d={scored.map((x, i) => `${i ? 'L' : 'M'}${20 + i * (260 / Math.max(1, scored.length - 1))} ${80 - (x.sc! / 100) * 70}`).join(' ')} stroke={C.violet} strokeWidth={3} fill="none" strokeLinecap="round" />
              {scored.map((x, i) => <Circle key={i} cx={20 + i * (260 / Math.max(1, scored.length - 1))} cy={80 - (x.sc! / 100) * 70} r={5} fill={C.pink} />)}
            </Svg>
            <Text style={T.small}>{scored.length} {$t("app.screens.Library.scored_loops_confidence", "scored Loops · confidence:")} {scored.length < 5 ? 'low (few data points)' : 'medium'}</Text>
          </Card>
        </Section> : null}
        {st.insights.length ? <Section title={$t("app.screens.Library.insights_you_can_correct", "Insights you can correct")}>
          {st.insights.map(i => (
            <Card key={i.id} style={{ marginBottom: 10 }}>
              {edit === i.id ? (<>
                <Field value={txt} onChangeText={setTxt} multiline />
                <Btn small title={$t("app.screens.Library.save_correction", "Save correction")} onPress={() => { st.correctInsight(i.id, txt); setEdit(null); show('Insight corrected'); }} />
              </>) : (<>
                <Text style={[T.body, { lineHeight: 20 }]}>{i.text}</Text>
                <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 8 }}>
                  <Text style={[T.small, { flex: 1 }]}>{$t("app.screens.Library.source", "Source:")} {i.source}</Text>
                  {i.corrected ? <Tag label={$t("app.screens.Library.corrected_by_you", "CORRECTED BY YOU")} color={noGreen('#0D795C')} bg={C.mintSoft} /> : null}
                  <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" onPress={() => { setEdit(i.id); setTxt(i.text); }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.Library.edit", "Edit")}</Text></Pressable>
                </View>
              </>)}
            </Card>
          ))}
        </Section> : null}
        {st.loops.some(l => realDna(l.dna)) ? <Section title={$t("app.screens.Library.content_dna", "Content DNA")}>
          {st.loops.filter(l => realDna(l.dna)).slice(0, 3).map(l => (
            <Card key={l.id} style={{ marginBottom: 10 }}>
              <Text style={T.h3} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{l.title}</Text>
              <View style={{ flexDirection: 'row', gap: 6, marginTop: 8, flexWrap: 'wrap' }}>
                <Tag label={l.dna.mood.toUpperCase()} /><Tag label={`ENERGY ${l.dna.energy}`} color={C.pink} bg={C.pinkSoft} /><Tag label={`DEPTH ${l.dna.depth}`} color={noGreen('#0D795C')} bg={C.mintSoft} /><Tag label={`PACE ${l.dna.pace}`} color={C.tangerine} bg={skyTint('#FFEEDF')} />
              </View>
            </Card>
          ))}
        </Section> : null}
        <Btn kind="ghost" icon="download" title={$t("app.screens.Library.export_graph_backup_json", "Save a backup of your Brain Map")} style={{ marginTop: S.lg }} onPress={() => {
          const data = JSON.stringify({ insights: st.insights, neverIdeas: st.neverIdeas, loops: st.loops.map(l => ({ id: l.id, title: l.title, dna: realDna(l.dna) ? l.dna : undefined, score: loopScore(l) })) }, null, 2);
          saveText(data, 'loopvib-memory', 'json').then(ok => { if (ok) show('Backup saved'); }).catch(() => show('Could not save the file', 'err'));
        }} />
      </Screen>
      {toast}
    </View>
  );
}
const s = liveSheet(() => StyleSheet.create({
  mem: { flexDirection: 'row', alignItems: 'center', borderRadius: 26, padding: vsp(18), marginBottom: S.lg },
  memIcon: { width: 48, height: 48, borderRadius: 16, backgroundColor: C.lime, alignItems: 'center', justifyContent: 'center' },
  kind: { position: 'absolute', top: 10, left: 10, flexDirection: 'row', alignItems: 'center', gap: 4, backgroundColor: 'rgba(18,15,36,0.5)', borderRadius: 999, paddingHorizontal: vsp(8), paddingVertical: vsp(4) },
  core: { position: 'absolute', top: 10, right: 10, width: 24, height: 24, borderRadius: 12, backgroundColor: C.lime, alignItems: 'center', justifyContent: 'center' },
}));
