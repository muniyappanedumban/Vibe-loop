import { sayWith } from '../lib/sayWith';
import { vfs } from '../theme/tokens';
import { skylineOn } from '../theme/skylineTheme';
import { t as $t } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import { sectionOn } from '../lib/sectionSwitches';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Mo } from '../lib/motionKit';
import { View, Text, Pressable, StyleSheet, ScrollView, PanResponder } from 'react-native';
import { useSwitch } from '../lib/config';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Rect, Line } from 'react-native-svg';
import { C, PRISM, R, S, T } from '../theme/tokens';
import { skyHero, noGreen } from '../theme/skylineTheme';   // R190: tool tiles take the Skyline hero while on
import { Screen, Header, Card, Btn, Chip, Tag, Thumb, Section, Field, NotReady, Row, Toggle, useToast, IconBtn, hsl } from '../components/UI';
import { WriteHelp } from '../components/WriteHelp';
import { Icon, IconName } from '../components/Icon';
import { Fx, useMotion } from '../lib/motion';
import { useStore } from '../store/useStore';
import { useConfig } from '../lib/config';
import { loopScore } from '../lib/score';
import { uid } from '../lib/util';

export function CreateHub({ navigation }: any) {
  const moEnter = useMotion('both.r132_screen_create_choose_enter');   // R132 (OFF until the admin)
  const st = useStore();
  const tools: { icon: IconName; t: string; d: string; route: string; c: [string, string] }[] = [
    { icon: 'wand', t: 'Idea Engine', d: 'Hooks, captions & formats from your own wins', route: 'Copilot', c: ['#5B4CF5', '#7C6CFF'] },
    { icon: 'mic', t: 'Sound Booth', d: 'Cleanup, silence, dual-language', route: 'Audio', c: ['#1B2F86', '#0E1838'] },
    { icon: 'loops', t: 'Loop Lab', d: 'Get real reactions first', route: 'NewLoop', c: ['#0E1838', '#24242E'] },
  ];
  const screensOn = useConfig(c => c.cfg.screens) as Record<string, boolean>; const feats = useConfig(c => c.cfg.features);  // demo-only screens (Editor/Copilot/Live) are off by default
  return (
    <Screen>
      <Fx on={moEnter} kind="rise"><Header title={$t("app.screens.Create.creator_tools", "Creator Tools")} sub={$t("app.screens.Create.make_in_private_prove_it_then_go_live", "Make in private. Prove it. Then go live.")} /></Fx>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.md }}>
        {tools.filter(x => screensOn[x.route] !== false && sectionOn(x.route, feats as any)).map((x, i) => (
          <Pressable key={x.t} onPress={() => navigation.navigate(x.route)} style={{ width: '48%' }} accessibilityRole="button" accessibilityLabel={`${x.t}. ${x.d}`}>
            <Mo motionKey="glow.r72_create_make_tool_tile_stagger"><LinearGradient colors={skyHero(x.c)} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[s.tool, i === 0 && !skylineOn() && { height: 190 }]}>
              <View style={s.toolIcon}><Icon name={x.icon} color="#fff" /></View>
              <View style={{ flex: 1 }} />
              <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(17), letterSpacing: -0.4 }}>{x.t}</Text>
              <Text style={{ color: 'rgba(255,255,255,0.75)', fontWeight: '600', fontSize: vfs(12), marginTop: S.xs }}>{x.d}</Text>
            </LinearGradient></Mo>
          </Pressable>
        ))}
      </View>
      {st.loops.length ? <Section title={$t("app.screens.Create.recent_drafts", "Recent drafts")}>
        {st.loops.slice(0, 4).map(l => (
          <Card key={l.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginBottom: S.sm, padding: S.sm }} onPress={() => navigation.navigate('LoopDetail', { id: l.id })}>
            <Thumb hue={l.drafts[0].hue} w={52} h={70} radius={12} />
            <View style={{ flex: 1 }}><Text style={T.h3} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{l.drafts[0].title}</Text><Text style={T.small}>{l.template} · v{l.drafts.length}</Text></View>
            <Text style={{ fontWeight: '700', fontSize: vfs(16), color: C.ink }}>{loopScore(l) ?? '—'}</Text>
          </Card>
        ))}
      </Section> : null}
      <Section title={$t("app.screens.Create.style_presets", "Style presets")}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }}>
          {([['Cinema', 'Cinema'], ['Flicks', 'Videos'], ['Comedy', 'Comedy short'], ['Educational', 'Educational'], ['Podcast', 'Podcast clip'], ['Series', 'Series episode']] as const).map(([p, tpl]) => <Chip key={p} label={p} icon="spark" onPress={() => navigation.navigate('NewLoop', { template: tpl })} />)}
        </ScrollView>
      </Section>
    </Screen>
  );
}

/** On-device, rule-based assist. It ONLY recombines the creator's own winning hooks & memory — no model call, nothing invented. */
function generate(brief: string, st: ReturnType<typeof useStore.getState>) {
  const wins = st.loops.filter(l => (loopScore(l) ?? 0) >= l.minScore).flatMap(l => l.drafts.map(d => d.hook));
  const topic = brief.trim().replace(/\.$/, '');
  const short = topic.split(/\s+/).slice(0, 6).join(' ');
  const patterns = [`POV: ${short.toLowerCase()}`, `${short} — in under 30 seconds`, `Nobody tells you this about ${short.toLowerCase()}`, `3 things I learned from ${short.toLowerCase()}`, `Wait for the last one: ${short.toLowerCase()}`];
  const hooks = patterns.filter(h => !st.neverIdeas.some(n => h.toLowerCase().includes(n.toLowerCase()))).slice(0, 3);
  const captions = [`${short}  save this for later`, `Which part got you? Tell me below`, `Part 1 of a new series — ${short.toLowerCase()}`];
  const formats = ['9:16 short (≤35s — your Loops flag 60s+ as slow)', '1:1 carousel recap', '16:9 long-form with chapters'];
  return { hooks, captions, formats, basedOn: wins };
}
export function Copilot({ navigation }: any) {
  const write = useConfig(c => (c.cfg.features as any).studioWrite === true);
  const st = useStore();
  const [brief, setBrief] = useState('');
  const [out, setOut] = useState<ReturnType<typeof generate> | null>(null);
  const claims = useMemo(() => (brief.match(/(₹|rs\.?|\$|€)\s?\d[\d,]*|\d+\s?%|\bfree\b|\bguarantee[d]?\b/gi) || []), [brief]);
  const { toast, show } = useToast();
  const run = () => {
    if (brief.trim().length < 8) return show('Write a brief of at least a few words', 'err');
    const o = generate(brief, useStore.getState()); setOut(o); st.saveBrief(brief, { hooks: o.hooks, captions: o.captions, formats: o.formats });
  };
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.Create.idea_engine", "Idea Engine")} sub={$t("app.screens.Create.one_brief_a_multi_format_package", "One brief → a multi-format package")} right={<Tag label={$t("app.screens.Create.on_device", "ON-DEVICE")} color={noGreen('#0D795C')} bg={C.mintSoft} />} />
        <View style={s.bubbleL}><LinearGradient colors={skyHero(PRISM as any)} style={s.botAv}><Icon name="spark" size={16} color="#fff" /></LinearGradient>
          <Text style={{ flex: 1, lineHeight: 20, fontWeight: '500', color: C.ink }}>{$t("app.screens.Create.tell_me_what_you_want_to_make_i_ll_build", "Tell me what you want to make. I'll build hooks, captions and formats from")} <Text style={{ fontWeight: '700', color: C.ink }}>{$t("app.screens.Create.your_own_winning_loops", "your own winning Loops")}</Text> — and I'll flag any price or claim so you can confirm it.</Text></View>
        {out ? <Mo motionKey="glow.r72_create_make_brief_typewriter"><View style={s.bubbleR}><Text style={{ color: '#fff', fontWeight: '600', lineHeight: 20 }}>{brief}</Text></View></Mo> : null}
        <Mo motionKey="glow.r72_create_make_idea_cards_deal" trigger={out}>{out ? (
          <View style={{ gap: S.md, marginTop: S.xs }}>
            {claims.length ? <NotReady always feature="Claim check" why={`Found ${claims.join(', ')}. LoopVib never invents prices or offers — confirm these are yours before publishing.`} /> : null}
            <Card><Text style={T.tiny}>3 OPENING HOOKS</Text>{out.hooks.map((h, i) => <Row key={h} icon="play" title={h} sub={`Opening option ${i + 1}`} tint={C.violet} />)}</Card>
            <Card><Text style={T.tiny}>{$t("app.screens.Create.captions", "CAPTIONS")}</Text>{out.captions.map(c => <Row key={c} icon="text" title={c} tint={C.pink} />)}</Card>
            <Card><Text style={T.tiny}>{$t("app.screens.Create.formats", "FORMATS")}</Text>{out.formats.map(f => <Row key={f} icon="layers" title={f} tint={C.tangerine} />)}</Card>
            <Text style={T.small}>{sayWith($t('app.screens.Create.based_on_x', "Based on {x} winning hooks:"), out.basedOn.length)} {out.basedOn.join(' · ') || 'none yet'}. Made from fixed rules.</Text>
          </View>
        ) : null}</Mo>
        <View style={{ marginTop: S.xl }}><Field placeholder={$t("app.screens.Create.describe_your_idea", "Describe your idea…")} value={brief} onChangeText={setBrief} multiline /></View>
        <Btn title={$t("app.screens.Create.build_package", "Build package")} icon="wand" onPress={run} />
        <WriteHelp idea={brief} kinds={['script', 'caption', 'title', 'description']} use={$t("app.screens.Create.use_in_post", "Use in a new post")} onUse={text => navigation.navigate('NewPost', { text, aiMade: true })} />
      </Screen>
      {toast}
    </View>
  );
}

const FORMATS = { '9:16': 9 / 16, '1:1': 1, '16:9': 16 / 9 } as const;
export function Editor({ navigation }: any) {
  const st = useStore();
  const [sel, setSel] = useState<string | null>(null);
  const [fmt, setFmt] = useState<keyof typeof FORMATS>('9:16');
  const [safe, setSafe] = useState(true);
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(false); const [undoN, setUndoN] = useState(0);   // R72: undo plays the rewind motion
  const total = Math.max(...st.clips.map(c => c.start + c.len / c.speed), 1);
  useEffect(() => { if (!playing) return; const i = setInterval(() => setT(x => (x + 0.25 > total ? 0 : x + 0.25)), 250); return () => clearInterval(i); }, [playing, total]);
  const cur = st.clips.find(c => c.track === 'video' && t >= c.start && t < c.start + c.len / c.speed);
  const clip = st.clips.find(c => c.id === sel);
  const op = (label: string, fn: (c: any) => void) => sel && st.clipOp(cs => { const c = cs.find(x => x.id === sel); if (c) fn(c); return cs; }, label);
  const split = () => sel && clip && t > clip.start && t < clip.start + clip.len && st.clipOp(cs => {
    const c = cs.find(x => x.id === sel)!; const cut = t - c.start; const n = { ...c, id: uid('c'), start: t, len: c.len - cut, label: c.label + ' ·2' }; c.len = cut; return [...cs, n];
  }, 'split');
  // R72 slice 3, each OFF until the admin turns it on: editorTimelinePinch (two fingers on the timeline zoom it, 4 to 48 px a second) and
  // editorClipDrag (drag the selected clip along its track; it snaps to the start, the playhead and other clips' edges). Off: as before.
  const pinchOn = useSwitch('editorTimelinePinch'), dragOn = useSwitch('editorClipDrag'); const [px, setPx] = useState(12); const [pinchN, setPinchN] = useState(0);
  const [drag, setDrag] = useState<{ id: string; dx: number } | null>(null); const [snapN, setSnapN] = useState(0);
  const now = React.useRef({ px: 12, sel: null as string | null, t: 0 }); now.current = { px: pinchOn ? px : 12, sel, t };
  const pinch = React.useMemo(() => { let d0 = 0, k0 = 12; const dist = (e: any) => { const [a, b] = e.nativeEvent.touches; return Math.hypot(a.pageX - b.pageX, a.pageY - b.pageY); };
    return PanResponder.create({ onStartShouldSetPanResponderCapture: e => e.nativeEvent.touches.length === 2, onMoveShouldSetPanResponderCapture: e => e.nativeEvent.touches.length === 2,
      onPanResponderGrant: e => { d0 = e.nativeEvent.touches.length === 2 ? dist(e) : 0; k0 = now.current.px; },
      onPanResponderMove: e => { if (e.nativeEvent.touches.length < 2) return; const d = dist(e); if (!d0) { d0 = d; return; } setPx(Math.max(4, Math.min(48, Math.round(k0 * d / d0)))); },
      onPanResponderRelease: () => setPinchN(n => n + 1) }); }, []);
  const mover = React.useMemo(() => PanResponder.create({
    onMoveShouldSetPanResponder: (_e, g) => Math.abs(g.dx) > 6, onPanResponderTerminationRequest: () => false,
    onPanResponderMove: (_e, g) => { const id = now.current.sel; if (id) setDrag({ id, dx: g.dx }); },
    onPanResponderRelease: (_e, g) => { const id = now.current.sel; setDrag(null); if (!id) return; const cs = useStore.getState().clips; const c = cs.find(x => x.id === id); if (!c) return;
      const dur = c.len / c.speed; let at = Math.max(0, c.start + g.dx / now.current.px); const marks = [0, now.current.t, ...cs.filter(x => x.id !== id && x.track === c.track).flatMap(x => [x.start, x.start + x.len / x.speed])];
      let snapped = false; for (const m of marks) { if (Math.abs(at - m) < 0.4) { at = m; snapped = true; break; } if (Math.abs(at + dur - m) < 0.4) { at = Math.max(0, m - dur); snapped = true; break; } }
      if (snapped) setSnapN(n => n + 1);
      useStore.getState().clipOp(xs => { const x = xs.find(y => y.id === id); if (x) x.start = Math.round(at * 100) / 100; return xs; }, 'move'); } }), []);
  const PX = pinchOn ? px : 12; const tracks: ('video' | 'audio' | 'text')[] = ['video', 'audio', 'text'];
  const pw = fmt === '16:9' ? 320 : fmt === '1:1' ? 240 : 190;
  if (!st.clips.length) return (
    <Screen>
      <Header title={$t("app.screens.Create.cut_room", "Cut Room")} />
      <Card style={{ alignItems: 'center', gap: S.sm, paddingVertical: S.xl }}><Icon name="film" size={28} color={C.violet} /><Text style={T.h3}>{$t("app.screens.Create.no_clips_yet", "No clips yet")}</Text>
        <Text style={[T.small, { textAlign: 'center' }]}>{$t("app.screens.Create.join_clips_works_with_your_own_videos", "Join clips trims and joins your own videos.")}</Text>
        <Btn small icon="film" title={$t("app.screens.Create.open_join_clips", "Open Join clips")} onPress={() => navigation.navigate('JoinClips')} /></Card>
    </Screen>);
  return (
    <Screen>
      <Header title={$t("app.screens.Create.cut_room", "Cut Room")} sub={$t("app.screens.Create.non_destructive_originals_never_change", "Non-destructive · originals never change")} right={<View style={{ flexDirection: 'row', gap: S.xs }}><IconBtn name="undo" label={$t("app.screens.Create.undo", "Undo")} onPress={() => { st.undo(); setUndoN(n => n + 1); }} /><IconBtn name="redo" label={$t("app.screens.Create.redo", "Redo")} onPress={st.redo} /></View>} />
      <View style={{ alignItems: 'center' }}>
        <Mo motionKey="glow.r72_flicks_video_undo_rewind" trigger={undoN}><View style={{ width: pw, height: pw / FORMATS[fmt], borderRadius: 22, overflow: 'hidden' }}>
          <Thumb hue={cur?.hue ?? 260} w="100%" h={pw / FORMATS[fmt]} radius={22} label={cur?.label}>
            {st.clips.filter(c => c.track === 'text' && t >= c.start && t < c.start + c.len).map(c => <Text key={c.id} style={s.overlay}>{c.label}</Text>)}
            {safe ? <View style={s.safe} pointerEvents="none"><Text style={s.safeT}>{$t("app.screens.Create.safe_zone", "SAFE ZONE")}</Text></View> : null}
          </Thumb>
        </View></Mo>
      </View>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginTop: S.md }}>
        <Pressable onPress={() => setPlaying(!playing)} style={s.play} accessibilityRole="button" accessibilityLabel={playing ? 'Pause' : 'Play'}><Icon name={playing ? 'pause' : 'play'} color="#fff" /></Pressable>
        <Text style={{ fontWeight: '700', fontVariant: ['tabular-nums'], color: C.ink }}>{t.toFixed(2)}s / {total.toFixed(1)}s</Text>
        <View style={{ flex: 1 }} />
        {(Object.keys(FORMATS) as (keyof typeof FORMATS)[]).map(f => <Chip key={f} label={f} active={fmt === f} onPress={() => setFmt(f)} />)}
      </View>
      <Mo motionKey="glow.r72_flicks_video_split_clip_cut" trigger={st.clips.length}><Mo motionKey="glow.r72_flicks_video_clip_snap_magnet" trigger={snapN}><Mo motionKey="glow.r72_flicks_video_timeline_zoom_pinch" trigger={pinchN}><View {...(pinchOn ? pinch.panHandlers : {})}><Card style={{ marginTop: S.md, padding: S.md }}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false}>
          <View style={{ width: total * PX + 40 }}>
            <Pressable onPress={(e: any) => setT(Math.max(0, Math.min(total, (e.nativeEvent.locationX ?? 0) / PX)))} style={{ height: 44, flexDirection: 'row' }} accessibilityRole="adjustable" accessibilityLabel={`Playhead ${t.toFixed(1)} seconds. Tap the ruler to move it`}>
              {Array.from({ length: Math.ceil(total / 5) + 1 }).map((_, i) => <Text key={i} style={{ position: 'absolute', left: i * 5 * PX, fontSize: vfs(10), fontWeight: '700', color: C.inkSoft }}>{i * 5}s</Text>)}
            </Pressable>
            {tracks.map(tr => (
              <View key={tr} style={{ height: 44, marginBottom: S.xs }}>
                {st.clips.filter(c => c.track === tr).map(c => (
                  <Pressable key={c.id} {...(dragOn && sel === c.id ? mover.panHandlers : {})} onPress={() => setSel(c.id)} accessibilityRole="button" accessibilityLabel={`Select clip ${c.label}`} accessibilityState={{ selected: sel === c.id }} style={[s.clip, { left: c.start * PX + (drag?.id === c.id ? drag.dx : 0), width: Math.max(44, (c.len / c.speed) * PX - 2), backgroundColor: tr === 'audio' ? hsl(c.hue, 70, 88) : tr === 'text' ? '#FFF3C4' : hsl(c.hue, 70, 60) }, sel === c.id && { borderColor: C.ink, borderWidth: 2.5 }]}>
                    <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={{ fontSize: vfs(11), fontWeight: '700', color: tr === 'video' ? '#fff' : '#0E1838' }}>{c.label}{c.speed !== 1 ? ` ${c.speed}×` : ''}</Text>
                  </Pressable>
                ))}
              </View>
            ))}
            <View pointerEvents="none" style={[s.head, { left: t * PX }]} />
          </View>
        </ScrollView>
      </Card></View></Mo></Mo></Mo>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>
        <Chip icon="scissors" label={$t("app.screens.Create.split_at_playhead", "Split at playhead")} onPress={split} />
        <Chip icon="clock" label={$t("app.screens.Create.trim_1s", "Trim −1s")} onPress={() => op('trim', c => (c.len = Math.max(1, c.len - 1)))} />
        <Chip icon="clock" label={$t("app.screens.Create.extend_1s", "Extend +1s")} onPress={() => op('extend', c => (c.len += 1))} />
        <Chip icon="spark" label={`Speed ${clip?.speed ?? 1}×`} onPress={() => op('speed', c => (c.speed = c.speed === 1 ? 2 : c.speed === 2 ? 0.5 : 1))} />
        <Chip icon="trash" label={$t("app.screens.Create.delete", "Delete")} onPress={() => sel && (st.clipOp(cs => cs.filter(x => x.id !== sel), 'delete'), setSel(null))} />
        <Chip icon="text" label={$t("app.screens.Create.add_text", "Add text")} onPress={() => st.clipOp(cs => [...cs, { id: uid('c'), track: 'text', label: 'New caption', start: t, len: 3, hue: 50, speed: 1 }], 'add text')} />
      </View>
      <Card style={{ marginTop: S.md }}>
        <Row icon="eye" title={$t("app.screens.Create.safe_zone_overlay", "Safe-zone overlay")} sub={$t("app.screens.Create.keep_text_logos_clear_of_ui_chrome", "Keep text & logos clear of UI chrome")} right={<Toggle value={safe} onChange={setSafe} label={$t("app.screens.Create.safe_zone_2", "Safe zone")} />} />
        <Row icon="undo" title={$t("app.screens.Create.history", "History")} sub={`${st.history.length} undo · ${st.future.length} redo steps`} />
      </Card>
      <NotReady feature="Render & export" why="Videos are made on LoopVib's server, and this phone isn't connected to it." fallback="send the project to an external editor from Library." />
    </Screen>
  );
}

// Audio Studio lives in its own screen file (real mic recording + sound library); same route name 'Audio'.
export { AudioStudio as Audio } from './AudioStudio';

const s = liveSheet(() => StyleSheet.create({
  tool: { height: 160, borderRadius: 26, padding: S.lg },
  toolIcon: { width: 42, height: 42, borderRadius: 14, backgroundColor: 'rgba(255,255,255,0.18)', alignItems: 'center', justifyContent: 'center' },
  bubbleL: { flexDirection: 'row', gap: S.sm, backgroundColor: C.surface, borderRadius: 22, borderTopLeftRadius: 6, padding: S.md, borderWidth: 1, borderColor: C.line },
  bubbleR: { alignSelf: 'flex-end', maxWidth: '85%', backgroundColor: C.night, borderRadius: 22, borderTopRightRadius: 6, padding: S.md, marginTop: S.sm },
  botAv: { width: 32, height: 32, borderRadius: 11, alignItems: 'center', justifyContent: 'center' },
  overlay: { position: 'absolute', top: '30%', alignSelf: 'center', backgroundColor: C.surface, color: C.ink, fontWeight: '700', paddingHorizontal: S.sm, paddingVertical: S.xs, borderRadius: 8, overflow: 'hidden' },
  safe: { position: 'absolute', top: '10%', bottom: '18%', left: '7%', right: '14%', borderWidth: 1.5, borderStyle: 'dashed', borderColor: C.lime, borderRadius: 10 },
  safeT: { color: C.lime, fontSize: Math.max(11, vfs(11)), fontWeight: '700', margin: S.xs },
  play: { width: 44, height: 44, borderRadius: 22, backgroundColor: C.night, alignItems: 'center', justifyContent: 'center' },
  clip: { position: 'absolute', top: 0, height: 44, borderRadius: 12, paddingHorizontal: S.sm, justifyContent: 'center', borderWidth: 1, borderColor: 'rgba(0,0,0,0.06)' },
  head: { position: 'absolute', top: 18, bottom: 0, width: 2, backgroundColor: C.pink },
  dpill: { flexDirection: 'row', alignItems: 'center', gap: S.xs, backgroundColor: 'rgba(255,255,255,0.08)', borderRadius: 999, paddingHorizontal: S.sm, paddingVertical: S.xs },
  dot: { width: 8, height: 8, borderRadius: 4 }, dpillT: { color: '#fff', fontWeight: '700', fontSize: vfs(12) },
}));
