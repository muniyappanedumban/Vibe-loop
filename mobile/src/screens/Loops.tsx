import { sayWith } from '../lib/sayWith';
import { vfs, vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { hushShown } from '../lib/sides';
import { Mo } from '../lib/motionKit';
import { liveSheet } from '../theme/liveSheet';
import { useSwitch } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import { InviteCard } from './LoopInvite';
import { t as $t, useConfig } from '../lib/config';
import { useFeature } from '../lib/config';
import { Ev } from '../lib/motionEvent';
import { ReleaseNotes } from '../components/LoopRelease';
import { LoopOffers, useLoopExtras } from '../components/LoopOffers';
import React, { useEffect, useState } from 'react';
import { canReact, newestFirst } from '../lib/loopReact';
import { View, Text, Pressable, StyleSheet } from 'react-native';
import { useWindowDimensions } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, R, S, T, INK_ON_LIGHT } from '../theme/tokens';
import { skyHero, noGreen, onSpark, sparkOnHero, skyTint, skylineOn } from '../theme/skylineTheme';   // R190: no green, Skyline hero while on
import { Screen, Header, Card, Btn, Chip, Tag, DemoTag, ScoreRing, Thumb, Avatar, Section, Bar, Field, Toggle, Row, NotReady, useToast, IconBtn, LoadError, LoadState } from '../components/UI';
import { FieldRow } from '../components/FieldRow';
import { Icon } from '../components/Icon';
import { Vibe, VIBE_META, VibeKind } from '../components/Vibe';
import { useStore } from '../store/useStore';
import { loopScore, breakdown, loopHealth, sentiment, counted } from '../lib/score';
import { ago, HOUR } from '../lib/util';
import { call, online, useSession } from '../lib/api';
import { SyncEmpty } from '../components/SyncEmpty';
import { must } from '../lib/sync';
import { isJoined, orderLoops } from '../lib/loopsList';
import { InviteSupporters, LoopSupport } from './CreatorSales';
import { LoopWhyCard } from '../components/VoiceBits';
import { LoopVsPrevious } from '../components/LoopVsPrevious';
import { LoopRulesLink } from './GlowCreator';

const STATUS: Record<string, { label: string; color: string; bg: string }> = {
  testing: { label: 'TESTING', color: C.violet, bg: C.violetSoft }, locked: { label: 'LOCKED', color: C.inkSoft, bg: skyTint('#ECE9F5') },
  released: { label: 'RELEASED', color: noGreen('#0D795C'), bg: C.mintSoft }, archived: { label: 'ARCHIVED', color: C.tangerine, bg: skyTint('#FFEEDF') }, draft: { label: 'DRAFT', color: C.inkSoft, bg: skyTint('#ECE9F5') },
};

export function LoopsScreen({ navigation }: any) {
  const narrow = useWindowDimensions().width < 360; // small phones: slimmer cover + ring so the title keeps room
  const extras = useLoopExtras(); const loops = useStore(s => s.loops); const battlesOn = useConfig(s => (s.cfg as any)?.features?.loopBattles === true); const me = useSession(x => x.activeId);
  const [f, setF] = useState<'all' | 'testing' | 'released' | 'archived'>('all');
  const list = orderLoops(loops, me).filter(l => f === 'all' || l.status === f);
  return (
    <Screen>
      <Header title={$t("app.screens.Loops.loop_lab", "Loop Lab")} sub={$t("app.screens.Loops.private_test_groups_real_people_only", "Private test groups · real people only")} right={<IconBtn name="plus" label={$t("app.screens.Loops.new_loop", "New Loop")} onPress={() => navigation.navigate('NewLoop')} />} />
      <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}>
        {(['all', 'testing', 'released', 'archived'] as const).map(k => <Chip key={k} label={k[0].toUpperCase() + k.slice(1)} active={f === k} onPress={() => setF(k)} />)}
        {online() ? <Chip icon="link" label={$t("app.screens.LoopInvite.have_code", "I have an invite code")} onPress={() => navigation.navigate('JoinLoop')} /> : null}
        {battlesOn ? <Chip icon="bolt" label={$t("app.screens.Loops.loop_battles", "Loop Battles")} onPress={() => navigation.navigate('LoopBattles')} /> : null}
        {extras ? <Chip icon="users" label={$t("app.screens.Loops.open_loops", "Open Loops")} onPress={() => navigation.navigate('OpenLoops')} /> : null}
      </View>
      <View style={{ marginTop: S.lg, gap: 12 }}>
        {list.map(l => {
          const sc = loopScore(l); const b = breakdown(l); const m = STATUS[l.status];
          return (
            <Card key={l.id} onPress={() => navigation.navigate(l.status === 'archived' ? 'Archive' : 'LoopDetail', { id: l.id })} style={{ flexDirection: 'row', gap: 14, padding: vsp(12) }}>
              <Thumb hue={l.drafts[0].hue} w={narrow ? 64 : 86} h={narrow ? 96 : 118} radius={16} />
              <View style={{ flex: 1, paddingVertical: vsp(4) }}>
                <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6 }}><Tag label={m.label} color={m.color} bg={m.bg} />{isJoined(l, me) ? <Tag label={$t('app.screens.Loops.joined', 'JOINED')} color={C.inkSoft} bg={skyTint('#ECE9F5')} /> : null}{l.demo ? <DemoTag /> : null}</View>
                <Text style={[T.h3, { marginTop: 8 }]} numberOfLines={2}>{l.title}</Text>
                <Text style={[T.small, { marginTop: 4 }]}>{l.template} · {l.members.length}/{l.sizeLimit} {$t("app.screens.Loops.members", "members ·")} {l.drafts.length > 1 ? 'A/B' : 'single'}</Text>
                <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 10 }}>
                  <View style={{ flex: 1 }}><Ev motionKey="glow.loop_progress" kind="slide"><Bar pct={(b.total / Math.max(1, l.members.length * l.drafts.length)) * 100} /></Ev></View>
                  <Text style={{ fontWeight: '700', fontSize: vfs(12), color: C.ink }}>{b.total} {$t("app.screens.Loops.reactions", "reactions")}</Text>
                </View>
              </View>
              <ScoreRing score={sc} size={narrow ? 50 : 62} stroke={narrow ? 6 : 7} label="" />
            </Card>
          );
        })}
        {!loops.length ? <SyncEmpty empty={$t("app.screens.Loops.no_loops_here_yet", "No Loops here yet.")} {...nextStep({ route: 'NewLoop', title: $t('app.next.loop', 'Make a Loop') })} /> : !list.length ? <LoadState empty={$t("app.screens.Loops.no_loops_here_yet", "No Loops here yet.")} action={$t('app.next.all', 'Show all')} onAction={() => setF('all')} /> : null}
      </View>
    </Screen>
  );
}

import { festivalOf } from '../theme/festivalLook';
import { BASE_TEMPLATES, loopTemplates } from '../lib/loopSeasonal';
export function NewLoop({ navigation, route }: any) {
  const create = useStore(s => s.createLoop);
  const [title, setTitle] = useState('');
  const seasonOn = useConfig(s => (s.cfg.features as any)?.loopSeasonal === true); const fest = useConfig(s => (s.cfg as any).themeCampaign?.name ?? festivalOf(s.cfg)?.name as string | undefined);
  const festEnd = useConfig(s => (s.cfg as any).themeCampaign?.endAt ?? festivalOf(s.cfg)?.endAt as number | undefined);
  const TEMPLATES = React.useMemo(() => loopTemplates({ loopSeasonal: seasonOn }, fest ? { name: fest, endAt: festEnd } : null), [seasonOn, fest, festEnd]);   // L1610: a festival template while the admin's festival theme is live
  const [tpl, setTpl] = useState(() => (TEMPLATES.includes(route?.params?.template) ? route.params.template : BASE_TEMPLATES[0])   /* the festival one is offered first, never chosen for you */);  // PRD-084: Create → Style presets
  const [size, setSize] = useState(20);
  const [min, setMin] = useState(70);
  const [hook, setHook] = useState('');
  const [paid, setPaid] = useState(false); const paidOn = useFeature('paidLoops');
  const { toast, show } = useToast();
  const go = () => {
    if (title.trim().length < 3) return show('Give your post a title (3+ characters)', 'err');
    const id = create({ title: title.trim(), template: tpl, sizeLimit: size, minScore: min, paidOnly: paid && paidOn, draft: { version: 'A', title: title.trim(), hook: hook.trim() || title.trim(), caption: '', hue: Math.floor(Math.random() * 360), durationSec: 30, synthetic: false } });
    navigation.replace('LoopDetail', { id });
  };
  const Stepper = ({ v, set, lo, hi, step }: any) => (
    <View style={s.stepper}>
      <Pressable hitSlop={{ top: 4, bottom: 4, left: 4, right: 4 }} accessibilityRole="button" onPress={() => set(Math.max(lo, v - step))} style={s.stepBtn} accessibilityLabel={$t("app.screens.Loops.decrease", "Decrease")}><Text style={s.stepTxt}>–</Text></Pressable>
      <Text style={{ fontWeight: '700', fontSize: vfs(22), minWidth: 44, textAlign: 'center', color: C.ink }}>{v}</Text>
      <Pressable hitSlop={{ top: 4, bottom: 4, left: 4, right: 4 }} accessibilityRole="button" onPress={() => set(Math.min(hi, v + step))} style={s.stepBtn} accessibilityLabel={$t("app.screens.Loops.increase", "Increase")}><Text style={s.stepTxt}>+</Text></Pressable>
    </View>
  );
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={route?.params?.first ? 'Your first post' : 'New post'} sub={$t("app.screens.Loops.small_private_honest_feedback", "Small, private, honest feedback")} />
        <LinearGradient colors={[skyTint('#EEE8FF'), skyTint('#FFE6F2')]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={s.tip}>
          <Vibe kind="share" size={36} />
          <Text style={{ flex: 1, fontWeight: '600', color: skylineOn() ? C.ink : INK_ON_LIGHT, lineHeight: 19 }}>{$t("app.screens.Loops.members_react_with", "Members react with")} <Text style={{ fontWeight: '700', color: skylineOn() ? C.ink : INK_ON_LIGHT }}>{$t("app.screens.Loops.vibes", "Vibes")}</Text>. Only the first 24 hours count toward the score.</Text>
        </LinearGradient>
        <Field label={$t("app.screens.Loops.loop_title", "Title")} placeholder={$t("app.screens.Loops.e_g_chai_break_comedy_ep_5", "e.g. Chai-break comedy · Ep 5")} value={title} onChangeText={setTitle} />
        <Field label={$t("app.screens.Loops.opening_hook_version_a", "Opening hook (Version A)")} placeholder={$t("app.screens.Loops.the_first_line_viewers_hear", "The first line viewers hear")} value={hook} onChangeText={setHook} />
        <Text style={[T.tiny, { marginBottom: 8 }]}>{$t("app.screens.Loops.template", "TEMPLATE")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{TEMPLATES.map(t => <Chip key={t} label={t} active={tpl === t} onPress={() => setTpl(t)} />)}</View>
        <View style={{ flexDirection: 'row', gap: 12, marginTop: S.xl }}>
          <Card style={{ flex: 1, alignItems: 'center' }}><Text style={T.tiny}>{$t("app.screens.Loops.loop_size_8_50", "PEOPLE (8–50)")}</Text><Stepper v={size} set={setSize} lo={8} hi={50} step={2} /></Card>
          <Card style={{ flex: 1, alignItems: 'center' }}><Text style={T.tiny}>{$t("app.screens.Loops.min_score", "MIN SCORE")}</Text><Stepper v={min} set={setMin} lo={40} hi={95} step={5} /></Card>
        </View>
        {paidOn ? <Card style={{ marginTop: 12 }}>
          <Row icon="cash" title={$t("app.screens.Loops.paid_only_loop", "Paid members only")} sub={$t("app.screens.Loops.members_pay_to_join_platform_fee_shown_b", "Members pay to join. Platform fee shown before checkout.")} tint={C.pink} right={<Toggle value={paid} onChange={setPaid} label={$t("app.screens.Loops.paid_only_loop", "Paid members only")} />} />
        </Card> : null}
        <Btn title={$t("app.screens.Loops.open_loop", "Start")} icon="loops" onPress={go} style={{ marginTop: S.xl }} />
      </Screen>
      {toast}
    </View>
  );
}

/** features.loopStagePill (OFF): where a Loop is, in order. */
const LOOP_STAGES: [string, string][] = [['testing', 'Testing'], ['released', 'Released'], ['archived', 'Archived']];
export function LoopDetail({ navigation, route }: any) {
  const id = route?.params?.id ?? 'l1';
  const st = useStore();
  const l = st.loops.find(x => x.id === id); const [inviting, setInviting] = useState(false); const me = useSession(x => x.activeId);
  const [ver, setVer] = useState<'A' | 'B' | undefined>(undefined);
  const [note, setNote] = useState('');
  const { toast, show } = useToast(); const extras = useLoopExtras(); const stagesOn = useConfig(c => (c.cfg.features as any).loopStagePill === true);   // OFF
  if (!l || isJoined(l, me)) return online() ? <FanReact navigation={navigation} route={route} /> : <Screen><Header title={$t("app.screens.Loops.loop_not_found", "Loop not found")} /></Screen>;   // a Loop I joined: the member's page, not the maker's
  const sc = loopScore(l, ver); const b = breakdown(l, ver); const h = loopHealth(l); const sen = sentiment(l);
  const left = Math.max(0, l.openedAt + l.windowHours * HOUR - Date.now());
  const recent = newestFirst(l.reactions.filter(r => !ver || r.version === ver));
  const memberName = (mid: string) => l.members.find(m => m.id === mid)?.name ?? 'Member';
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={l.title} sub={`${l.template} · ${l.members.length}/${l.sizeLimit} members`} right={<IconBtn name="link" label={$t("app.screens.Loops.invite_link", "Invite link")} onPress={() => { if (online()) return setInviting(x => !x); const c = st.makeInvite(l.id); show(`One-time invite ${c} · expires in 24h`); }} />} />
        {inviting ? <InviteCard id={l.id} invite={l.invite} onClose={() => setInviting(false)} /> : null}
        <LoopWhyCard lid={l.id} />
        <LoopVsPrevious lid={l.id} />{/* L1617: the creator only (server) */}{/* the server answers only the Loop's creator */}
        {stagesOn ? <Mo motionKey="glow.r72_loops_lifereel_loop_stage_advance" trigger={l.status} style={{ flexDirection: 'row', gap: 6, marginTop: 12, marginBottom: 12 }}>{LOOP_STAGES.map(([k, label]) => <Tag key={k} label={label} color={l.status === k ? C.ink : C.inkSoft} bg={l.status === k ? C.lime : C.track} />)}</Mo> : null}
        <LinearGradient colors={skyHero(['#1B2F86', '#0E1838'])} style={s.dark}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 16 }}>
            <ScoreRing score={sc} dark size={124} target={l.minScore} />
            <View style={{ flex: 1, gap: 8 }}>
              {(['share', 'forme', 'work', 'skip'] as VibeKind[]).map(k => (
                <View key={k} style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
                  <Vibe kind={k} size={22} />
                  <View style={{ flex: 1 }}><Ev motionKey="glow.experiment_result" kind="slide" trigger={b[k]}><Bar pct={b.total ? (b[k] / b.total) * 100 : 0} color={VIBE_META[k].color === '#6B6785' ? '#B9B5CC' : VIBE_META[k].color} bg="rgba(255,255,255,0.1)" h={6} /></Ev></View>
                  <Text style={{ color: '#fff', fontWeight: '700', width: 18, textAlign: 'right' }}>{b[k]}</Text>
                </View>
              ))}
            </View>
          </View>
          <View style={{ flexDirection: 'row', gap: 8, marginTop: 16 }}>
            <View style={s.pill}><Icon name="clock" size={14} color={sparkOnHero(C.lime)} /><Text style={s.pillT}>{left ? `${Math.ceil(left / HOUR)}h left in window` : 'Window closed'}</Text></View>
            <View style={s.pill}><Icon name="star" size={14} color={sparkOnHero(C.lime)} /><Text style={s.pillT}>{$t("app.screens.Loops.health", "Health")} {h ?? '—'}</Text></View>
          </View>
        </LinearGradient>
        <Ev motionKey="glow.release_notes" kind="rise"><ReleaseNotes loopId={l.id} /></Ev>
        {extras && !l.demo ? <Btn kind="ghost" icon="users" title={$t("app.screens.Loops.loop_tools", "Report, questions and members")} style={{ marginTop: S.lg }} onPress={() => navigation.navigate('LoopTools', { id: l.id })} /> : null}
        {!l.demo ? <LoopRulesLink loopId={l.id} mine navigation={navigation} /> : null}

        {l.drafts.length > 1 ? (
          <View style={{ flexDirection: 'row', gap: 10, marginTop: S.lg }}>
            {l.drafts.map(d => {
              const v = loopScore(l, d.version); const on = ver === d.version;
              return (
                <Pressable accessibilityRole="button" key={d.version} onPress={() => setVer(on ? undefined : d.version)} style={{ flex: 1 }}>
                  <Thumb hue={d.hue} w="100%" h={150} label={`${d.version} · ${d.title}`}>
                    <View style={[s.vScore, on && { backgroundColor: C.lime }]}><Text style={{ fontWeight: '700', color: on ? onSpark(INK_ON_LIGHT) : C.ink }}>{v ?? '—'}</Text></View>
                    {on ? <View style={s.sel} /> : null}
                  </Thumb>
                </Pressable>
              );
            })}
          </View>
        ) : (
          <Btn kind="ghost" icon="layers" title={$t("app.screens.Loops.add_version_b_for_side_by_side_test", "Add Version B for side-by-side test")} style={{ marginTop: S.lg }} onPress={() => { st.addVersionB(l.id, { ...l.drafts[0], title: l.drafts[0].title + ' (alt)', hue: (l.drafts[0].hue + 70) % 360 }).then(() => show('Version B added')).catch((e: any) => show(e?.message || $t('app.ux6.not_saved', 'Not saved. Try again.'), 'err')); }} />
        )}

        <Section title={$t("app.screens.Loops.feedback_summary", "Feedback summary")}>
          <Card>
            <Text style={T.small}>{sayWith($t('app.screens.Loops.on_device_keyword_summary_of_x', "On-device keyword summary of {x} counted reactions"), counted(l).length)}</Text>
            <View style={{ flexDirection: 'row', gap: 10, marginTop: 10 }}>
              <View style={[s.sent, { backgroundColor: C.mintSoft }]}><Text style={{ fontWeight: '700', fontSize: vfs(20), color: noGreen('#0D795C') }}>{sen.pos}</Text><Text style={T.small}>{$t("app.screens.Loops.positive_cues", "positive cues")}</Text><Text style={{ fontWeight: '700', marginTop: 4, color: C.ink }}>{sen.posTop.join(', ') || '—'}</Text></View>
              <View style={[s.sent, { backgroundColor: C.dangerSoft }]}><Text style={{ fontWeight: '700', fontSize: vfs(20), color: C.danger }}>{sen.neg}</Text><Text style={T.small}>{$t("app.screens.Loops.concerns", "concerns")}</Text><Text style={{ fontWeight: '700', marginTop: 4, color: C.ink }}>{sen.negTop.join(', ') || '—'}</Text></View>
            </View>
          </Card>
        </Section>

        <Section title={$t("app.screens.Loops.live_reactions", "Live reactions")} action="See the fan view" onAction={() => navigation.navigate('FanReact', { id: l.id })}>
          {recent.slice(0, 6).map(r => {
            const m = l.members.find(x => x.id === r.memberId);
            return (
              <View key={r.id} style={s.react}>
                <Avatar name={r.anonymous ? '?' : memberName(r.memberId)} hue={r.anonymous ? 0 : m?.hue ?? 0} size={38} />
                <View style={{ flex: 1 }}>
                  <Text style={{ fontWeight: '700', color: C.ink }}>{r.anonymous ? 'Anonymous' : memberName(r.memberId)} <Text style={T.small}>· v{r.version}{r.anonymous ? '' : ` · ${ago(r.at)}`}</Text></Text>
                  <Text style={{ color: C.ink, marginTop: 2 }}>{r.text || '—'}</Text>
                </View>
                <Vibe kind={r.kind} size={30} />
              </View>
            );
          })}
          {!recent.length ? <Text style={T.small}>{$t("app.screens.Loops.no_reactions_yet_share_your_invite_link", "No reactions yet. Share your invite link.")}</Text> : null}
        </Section>

        {online() && !l.demo ? <InviteSupporters loopId={l.id} show={show} /> : null}
        <Section title={$t("app.screens.Loops.learning_notes", "Learning notes")}>
          <FieldRow>
            <View style={{ flex: 1 }}><Field placeholder={$t("app.screens.Loops.pin_a_note_to_this_loop", "Pin a note to this Loop")} value={note} onChangeText={setNote} /></View>
            <Btn title={$t("app.screens.Loops.pin", "Pin")} small kind="ink" onPress={() => { if (note.trim()) { st.addNote(l.id, note.trim()); setNote(''); } }} />
          </FieldRow>
          {l.notes.map((n, i) => <Row key={i} icon="bulb" title={n} tint={C.tangerine} />)}
        </Section>

        <Card style={{ marginTop: S.lg }}>
          <Row icon="eye" title={$t("app.screens.Loops.silent_mode", "Silent mode")} sub={$t("app.screens.Loops.pause_reaction_notifications_while_testi", "Pause reaction notifications while testing")} right={<Toggle value={l.silent} onChange={() => st.toggleLoopFlag(l.id, 'silent')} label={$t("app.screens.Loops.silent_mode", "Silent mode")} />} />
          {online() && hushShown() ? <Row icon="send" title={$t("app.screens.Loops.draft_bridge", "Draft Bridge")} sub={$t("app.screens.Loops.send_this_private_draft_to_a_friend_in_h", "Send this private draft to a friend in Hush for feedback")} onPress={() => navigation.navigate('ShareToChat', { type: 'loop', id: l.id, title: l.title })} /> : null}
          <Row icon="copy" title={$t("app.screens.Loops.clone_loop", "Clone Loop")} sub={$t("app.screens.Loops.reuse_settings_for_a_new_experiment", "Reuse settings for a new experiment")} onPress={() => { const nid = st.cloneLoop(l.id); navigation.replace('LoopDetail', { id: nid }); }} />
        </Card>

        <View style={{ flexDirection: 'row', gap: 10, marginTop: S.xl }}>
          <Btn title={$t("app.screens.Loops.archive", "Archive")} kind="ghost" icon="archive" style={{ flex: 1 }} onPress={() => { st.setLoopStatus(l.id, 'archived', `Score ${sc ?? 'n/a'} < ${l.minScore}. ${sen.negTop.length ? 'Concerns: ' + sen.negTop.join(', ') : ''}`); navigation.navigate('Archive'); }} />
          <Btn title={$t("app.screens.Loops.release_gate", "Release gate")} icon="shield" style={{ flex: 1.3 }} onPress={() => navigation.navigate('ReleaseGate', { id: l.id })} />
        </View>
      </Screen>
      {toast}
    </View>
  );
}

export function FanReact({ navigation, route }: any) {
  const id = route?.params?.id ?? '';
  const live = online(); const me = useSession(x => x.activeId); const extras = useLoopExtras();
  const [got, setGot] = useState<any>(null); const [err, setErr] = useState<string | null>(null); const [n, setN] = useState(0); const [busy, setBusy] = useState(false);
  useEffect(() => { let on = true; setGot(null); setErr(null); setKind(null); setText(''); setAnon(false); if (live) call<any>('GET', `/loops/${id}`).then(r => on && setGot(r)).catch(e => on && setErr(e.message)); return () => { on = false; }; }, [id, live, me, n]);
  const l = got;   // a Loop I'm only a member of never goes into my own list
  const [ver, setVer] = useState<'A' | 'B'>('A');
  const [kind, setKind] = useState<VibeKind | null>(null);
  const [text, setText] = useState('');
  const [anon, setAnon] = useState(false);
  const { toast, show } = useToast(); const tallyOn = useConfig(c => (c.cfg.features as any).fanTally === true);   // features.fanTally (OFF): after your own reaction, how this version's reactions add up
  if (!l) return <Screen><Header title={$t("app.screens.Loops.loop", "Loop")} />{err ? <><LoopOffers only={id} onJoin={() => setN(x => x + 1)} /><LoadError msg={err} onRetry={() => setN(n + 1)} /></> : <Text style={T.small}>{live ? 'Loading…' : 'Sign in to see this Loop'}</Text>}</Screen>;
  const may = canReact(l, me, ver);
  const mine = may === 'notMember' ? null : me;   // only for oneself, and only as a member
  const d = l.drafts.find((x: any) => x.version === ver) ?? l.drafts[0];
  const submit = async () => {
    if (!kind) return show('Pick a Vibe first', 'err');
    if (!mine || may !== 'yes' || busy) return;
    const who = me, still = () => useSession.getState().activeId === who;   // the account may change while it runs: what comes back is A's, not B's
    setBusy(true);
    try { const r = await must('POST', `/loops/${l.id}/reactions`, { version: d.version, kind, text, anonymous: anon }); if (!still()) return; setGot(r); } catch (e: any) { if (still()) show(e.message, 'err'); return; } finally { setBusy(false); }
    setKind(null); setText(''); show('Reaction sent');
  };
  return (
    <View style={{ flex: 1, backgroundColor: C.night }}>
      <Screen style={{ backgroundColor: C.night }} background={<View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: C.night }]} />}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginBottom: 14 }}>
          <IconBtn name="back" dark label={$t("app.screens.Loops.back", "Back")} onPress={() => navigation.goBack()} />
          <View style={{ flex: 1 }}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(18) }} numberOfLines={1}>{l.title}</Text><Text style={{ color: 'rgba(255,255,255,0.55)', fontWeight: '600', fontSize: vfs(12) }}>{$t("app.screens.Loops.private_draft_fan_view", "Private draft · fan view")}</Text></View>
        </View>
        <Thumb hue={d.hue} w="100%" h={380} radius={30}>
          <View style={{ position: 'absolute', left: 16, right: 16, bottom: 18 }}>
            <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(22), letterSpacing: -0.5 }}>{d.hook}</Text>
            <Text style={{ color: 'rgba(255,255,255,0.75)', marginTop: 6, fontWeight: '600' }}>{d.caption || d.title} · {d.durationSec}s</Text>
          </View>
          <View style={s.playBtn}><Icon name="play" color="#fff" size={26} /></View>
          {l.drafts.length > 1 ? (
            <View style={s.abSwitch}>{l.drafts.map((x: any) => <Pressable hitSlop={{ top: 7, bottom: 7, left: 4, right: 4 }} accessibilityRole="button" key={x.version} onPress={() => setVer(x.version)} style={[s.abBtn, ver === x.version && { backgroundColor: C.lime }]}><Text style={{ fontWeight: '700', color: ver === x.version ? onSpark(C.ink) : '#fff' }}>{x.version}</Text></Pressable>)}</View>
          ) : null}
        </Thumb>
        {live && mine ? <View style={{ marginTop: 14 }}><LoopSupport loopId={l.id} creatorId={l.ownerId} show={show} /></View> : null}
        <Text style={{ color: '#fff', fontWeight: '700', marginTop: 18, marginBottom: 10 }}>{$t("app.screens.Loops.how_does_this_land", "How does this land?")}</Text>
        <View style={{ flexDirection: 'row', gap: 8 }}>
          {(['share', 'forme', 'work', 'skip'] as VibeKind[]).map(k => (
            <Pressable accessibilityRole="button" key={k} onPress={() => setKind(k)} accessibilityLabel={VIBE_META[k].label} style={[s.vibeBtn, kind === k && { borderColor: C.lime, backgroundColor: 'rgba(200,244,90,0.12)' }]}>
              <Vibe kind={k} size={40} /><Text style={{ color: '#fff', fontSize: vfs(11), fontWeight: '700', textAlign: 'center' }}>{VIBE_META[k].label}</Text>
            </Pressable>
          ))}
        </View>
        {tallyOn && mine && (l.reactions ?? []).some((r: any) => r.version === d.version && (r.mine === true || r.memberId === mine)) ? <Mo motionKey="glow.r72_loops_lifereel_fan_vote_tally" trigger={(l.reactions ?? []).length} style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}>{(['share', 'forme', 'work', 'skip'] as VibeKind[]).map(k => <Text key={k} style={{ flex: 1, color: '#fff', fontSize: vfs(12), textAlign: 'center' }}>{(l.reactions ?? []).filter((r: any) => r.version === d.version && r.kind === k).length}</Text>)}</Mo> : null}
        <Field placeholder={$t("app.screens.Loops.tell_the_creator_why_helps_quality_score", "Tell the creator why (helps quality score)")} value={text} onChangeText={setText} multiline placeholderTextColor="rgba(255,255,255,0.7)" style={{ marginTop: 14, backgroundColor: '#1E1938', borderColor: '#2E2752', color: '#fff' } as any} />
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginBottom: 14 }}>
          <Toggle value={anon} onChange={setAnon} label={$t("app.screens.Loops.anonymous", "Anonymous")} /><Text style={{ color: '#fff', fontWeight: '700' }}>{$t("app.screens.Loops.send_anonymously", "Send anonymously")}</Text>
        </View>
        {extras && mine ? <Btn small kind="ghost" title={$t("app.screens.Loops.member_tools", "My note, questions, leave")} style={{ marginBottom: 14 }} onPress={() => navigation.navigate('LoopTools', { id: l.id })} /> : null}
        {mine === null ? <Text style={{ color: '#fff', fontWeight: '700' }}>{$t("app.screens.Loops.this_is_what_your_members_see_they_react", "This is what your members see. They react in their own app: nobody can react for them.")}</Text> : may !== 'yes' ? <Text style={{ color: '#fff', fontWeight: '700' }}>{may === 'done' ? 'You already reacted to this version.' : 'This Loop is locked: reactions are closed.'}</Text> : <Btn title={busy ? 'Sending…' : 'Send reaction'} icon="send" kind="lime" disabled={busy} onPress={submit} />}
        {mine && may === 'yes' ? <Text style={{ color: 'rgba(255,255,255,0.45)', fontSize: vfs(11), marginTop: 10, textAlign: 'center' }}>{$t("app.screens.Loops.anonymous_your_name_and_picture_aren_t_s", "Anonymous: your name and picture aren’t shown. The creator gets a notice when it arrives, and the creator and members can see when two anonymous reactions are from the same person. In a small Loop they may still guess.")}</Text> : null}
      </Screen>
      {toast}
    </View>
  );
}

export function Archive({ navigation }: any) {
  const st = useStore();
  const arch = st.loops.filter(l => l.status === 'archived');
  // R72 slice 3 (features.flopLessonFlip, OFF = cards as before): the card shows the experiment; a tap turns it to the lesson (why + notes) and back.
  const flipOn = useSwitch('flopLessonFlip'); const [lesson, setLesson] = useState<Record<string, boolean>>({}); const [flips, setFlips] = useState<Record<string, number>>({});
  const flip = (id: string) => { setLesson(x => ({ ...x, [id]: !x[id] })); setFlips(x => ({ ...x, [id]: (x[id] ?? 0) + 1 })); };
  return (
    <Screen>
      <Header title={$t("app.screens.Loops.flop_files", "Flop Files")} sub={$t("app.screens.Loops.every_experiment_that_didn_t_land_and_wh", "Every experiment that didn't land — and why")} />
      <LinearGradient colors={[skyTint('#FFF0E3'), skyTint('#FFE6F2')]} style={s.tip}><Icon name="bulb" color={skylineOn() ? C.ink : C.tangerine} /><Text style={{ flex: 1, fontWeight: '600', color: C.ink }}>{$t("app.screens.Loops.failed_experiments_stay_here_permanently", "Failed experiments stay here permanently. Learnings survive even if you delete the media.")}</Text></LinearGradient>
      {arch.map(l => flipOn && !lesson[l.id] ? (
        <Mo key={l.id} motionKey="glow.r72_loops_lifereel_lesson_card_flip" trigger={flips[l.id] ?? 0}><Card style={{ marginBottom: 12 }} onPress={() => flip(l.id)}>
          <View style={{ flexDirection: 'row', gap: 12 }}><Thumb hue={l.drafts[0].hue} w={70} h={96} radius={14} />
            <View style={{ flex: 1 }}><Tag label={`SCORE ${loopScore(l) ?? '—'}`} color={C.danger} bg={C.dangerSoft} /><Text style={[T.h3, { marginTop: 6 }]}>{l.title}</Text>
              <Text style={[T.small, { marginTop: 6, color: linkInk(), fontWeight: '700' }]}>{$t("app.screens.Loops.tap_for_the_lesson", "Tap for the lesson")}</Text></View></View>
        </Card></Mo>
      ) : (
        <Mo key={l.id} motionKey="glow.r72_loops_lifereel_lesson_card_flip" trigger={flips[l.id] ?? 0}><Card holds style={{ marginBottom: 12 }} onPress={flipOn ? () => flip(l.id) : undefined}>
          <View style={{ flexDirection: 'row', gap: 12 }}>
            <Thumb hue={l.drafts[0].hue} w={70} h={96} radius={14} />
            <View style={{ flex: 1 }}>
              <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6 }}><Tag label={`SCORE ${loopScore(l) ?? '—'}`} color={C.danger} bg={C.dangerSoft} />{l.demo ? <DemoTag /> : null}</View>
              <Text style={[T.h3, { marginTop: 6 }]}>{l.title}</Text>
              <Text style={[T.small, { marginTop: 4, lineHeight: 17 }]}>{l.failReason ?? 'No reason recorded'}</Text>
            </View>
          </View>
          {l.notes.map((n, i) => <Row key={i} icon="flag" title={n} tint={C.danger} />)}
          <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}>
            <Btn small kind="ghost" title={$t("app.screens.Loops.never_suggest_again", "Never suggest again")} icon="close" onPress={() => st.neverAgain(l.title)} style={{ flex: 1 }} />
            <Btn small kind="ink" title={$t("app.screens.Loops.retry_as_clone", "Retry as clone")} icon="copy" onPress={() => { const id = st.cloneLoop(l.id); navigation.navigate('LoopDetail', { id }); }} style={{ flex: 1 }} />
          </View>
        </Card></Mo>
      ))}
      {!arch.length ? <LoadState empty={$t("app.screens.Loops.nothing_archived_yet", "Nothing archived yet.")} /> : null}
      <Section title={$t("app.screens.Loops.never_again_list", "Never-again list")}>
        {st.neverIdeas.map(i => <Row key={i} icon="close" title={i} tint={C.danger} />)}
      </Section>
    </Screen>
  );
}

const s = liveSheet(() => StyleSheet.create({
  tip: { flexDirection: 'row', alignItems: 'center', gap: 12, padding: vsp(14), borderRadius: R.md, marginBottom: S.lg },
  stepper: { flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 10 },
  stepBtn: { width: 36, height: 36, borderRadius: 18, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' },
  stepTxt: { fontSize: vfs(20), fontWeight: '700', color: skylineOn() ? C.ink : C.violet },
  dark: { borderRadius: 30, padding: vsp(18) },
  pill: { flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: 'rgba(255,255,255,0.08)', borderRadius: 999, paddingHorizontal: vsp(12), paddingVertical: vsp(7) },
  pillT: { color: '#fff', fontWeight: '700', fontSize: vfs(12) },
  vScore: { position: 'absolute', top: 10, right: 10, backgroundColor: C.surface, borderRadius: 10, paddingHorizontal: vsp(9), paddingVertical: vsp(4) },
  sel: { ...StyleSheet.absoluteFill as object, borderWidth: 3, borderColor: C.lime, borderRadius: R.md },
  sent: { flex: 1, borderRadius: 18, padding: vsp(12) },
  react: { flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: C.surface, borderRadius: 20, padding: vsp(12), marginBottom: 8, borderWidth: 1, borderColor: C.line },
  playBtn: { position: 'absolute', top: '42%', alignSelf: 'center', width: 64, height: 64, borderRadius: 32, backgroundColor: 'rgba(255,255,255,0.2)', alignItems: 'center', justifyContent: 'center' },
  abSwitch: { position: 'absolute', top: 14, right: 14, flexDirection: 'row', backgroundColor: 'rgba(18,15,36,0.55)', borderRadius: 999, padding: vsp(4), gap: 4 },
  abBtn: { width: 34, height: 30, borderRadius: 15, alignItems: 'center', justifyContent: 'center' },
  vibeBtn: { flex: 1, alignItems: 'center', gap: 6, paddingVertical: vsp(12), borderRadius: 20, borderWidth: 1.5, borderColor: '#2E2752', backgroundColor: '#1A1533' },
}));
