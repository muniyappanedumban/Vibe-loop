// Creator-studio money screens (Go-Live Gate, Bag Check, Cashout) — restored; shown only when admin keeps their screens ON.
import { MoneyTop, useMoneyTop } from '../components/MoneyTop';
import { vfs, vsp } from '../theme/tokens';
import { plainState, plainKind } from '../lib/plainState';
import { skyHero, noGreen } from '../theme/skylineTheme';
import { liveSheet } from '../theme/liveSheet';
import { useSkyline } from '../theme/skylineHooks';   // R190: no green under Skyline
import { t as $t, useFeature, useSwitch } from '../lib/config';
import { Mo } from '../lib/motionKit';
import { FlipIn, Slide, Drop } from '../lib/motionKit';
import React, { useEffect, useState } from 'react';
import { KycStatusCard } from './PayoutDetails';
import { View, Text, StyleSheet, Pressable } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Rect } from 'react-native-svg';
import { C, PRISM, R, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Tag, DemoTag, ScoreRing, Thumb, Avatar, Section, Row, Field, Toggle, NotReady, useToast, IconBtn } from '../components/UI';
import { Icon } from '../components/Icon';
import { useStore, balanceOf } from '../store/useStore';
import { loopScore } from '../lib/score';
import { useSocial, compact } from '../store/useSocial';
import { VibeMoji } from '../components/VibeMoji';
import { ago, money, DAY } from '../lib/util';
import { online, call, useSession } from '../lib/api';
import { SyncEmpty } from '../components/SyncEmpty';
import { mayCashOut, mayPublish } from '../lib/askPerson';
import { thisPhone } from '../lib/thisPhone';
import { switchModule } from '../components/ModuleSwitch';
import { RELEASE_AS, RELEASE_SAYS, releasedAs } from '../lib/release';
import { publishOnline, payoutOnline } from '../lib/sync';
import { heldLines, isKnown, listed, type Held } from '../lib/payoutTax';

/** Hold-to-sign: the explicit human approval step that mints a one-time token. */
function SignButton({ title, onSigned, disabled }: { title: string; onSigned: () => void; disabled?: boolean }) {
  const skyOn = useSwitch('skyline');      // R190: no green under Skyline (money is the module's blue); OFF = today's green
  const [holding, setHolding] = useState(false);
  const off = skyOn && !!disabled, ink = off ? C.inkSoft : holding ? C.ink : '#fff';   // switched off: a quiet flat pill with readable words, as Btn
  return (
    <Pressable disabled={disabled} delayLongPress={900} onPressIn={() => setHolding(true)} onPressOut={() => setHolding(false)} onLongPress={() => { setHolding(false); onSigned(); }} accessibilityRole="button" accessibilityLabel={title} accessibilityState={{ disabled: !!disabled }} style={{ opacity: disabled && !skyOn ? 0.4 : 1 }}>
      <LinearGradient colors={off ? [C.violetSoft, C.violetSoft] : holding ? ([C.money, C.money]) : skyHero(PRISM as any)} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={s.sign}>
        <Icon name="fingerprint" color={ink} size={22} />
        <Text style={{ flexShrink: 1, color: ink, fontWeight: '700', fontSize: vfs(15) }}>{holding ? 'Keep holding…' : title}</Text>
      </LinearGradient>
    </Pressable>
  );
}

export function ReleaseGate({ navigation, route }: any) {
  const skyOn = useSwitch('skyline');      // R190: no green under Skyline (money is the module's blue); OFF = today's green
  const st = useStore();
  const l = st.loops.find(x => x.id === (route?.params?.id ?? 'l1'));
  const [taking, setTaking] = useState(false);   // every hook stands before the return: a Loop may arrive while this is open
  const [checks, setChecks] = useState({ rights: false, music: false, consent: false, synthetic: false });
  const { toast, show } = useToast(); const loopsOn = useFeature('loops');
  const bioPublish = useSwitch('publishBiometric');
  if (!loopsOn) return <Screen><Header title={$t("app.screens.Payouts.release_gate", "Release gate")} /><NotReady always feature={$t("app.screens.Payouts.release_gate", "Release gate")} why={$t("app.screens.Payouts.loops_off", "Loops are turned off right now.")} /></Screen>;   // features.loops (ON, admin)
  if (!l) return <Screen><Header title={$t("app.screens.Payouts.release_gate", "Release gate")} /><SyncEmpty empty={$t("app.screens.Loops.loop_not_found", "Loop not found")} /></Screen>;      // never a blank page
  const sc = loopScore(l); const passes = sc !== null && sc >= l.minScore;
  const synth = l.drafts.some(d => d.synthetic);
  const allChecked = checks.rights && checks.music && checks.consent && (!synth || checks.synthetic);
  const sign = async () => {
    const may = await mayPublish(thisPhone, bioPublish, useStore.getState().settings.biometric !== false); if (!may.ok) return show(may.say!, 'err');   // L1558 (publishBiometric, OFF)
    if (online()) { try { await publishOnline(l.id, RELEASE_AS, checks); show('Released'); } catch (e: any) { show(e.message, 'err'); } return; }
    const tok = st.issueToken('publish', `publish:${l.id}:${RELEASE_AS}`);
    const r = st.publish(l.id, RELEASE_AS, tok.id);
    r.ok ? show('Released') : show(r.reason!, 'err');
  };
  const items: [keyof typeof checks, string][] = [['rights', 'I own or have rights to all footage'], ['music', 'Music & sounds are licensed'], ['consent', 'Everyone shown has consented'], ['synthetic', 'AI-generated parts are labelled']];
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.Payouts.go_live_gate", "Go-Live Gate")} sub={$t("app.screens.Payouts.public_only_after_it_earns_it", "Public only after it earns it")} />
        <Card dark style={{ flexDirection: 'row', alignItems: 'center', gap: 16, backgroundColor: C.night }}>
          <ScoreRing score={sc} dark size={104} target={l.minScore} />
          <View style={{ flex: 1 }}>
            <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(18) }} numberOfLines={2}>{l.title}</Text>
            <View style={{ marginTop: 8 }}>{passes ? <Tag label={`PASSES ${l.minScore}`} color={C.ink} bg={C.lime} /> : <Tag label={`NEEDS ${l.minScore}`} color="#fff" bg={C.danger} />}</View>
            <Text style={{ color: 'rgba(255,255,255,0.6)', marginTop: 8, fontSize: vfs(12), fontWeight: '600' }}>{l.status === 'released' ? $t('app.Payouts.already_released', 'Already released') : $t('app.Payouts.score_from_real_reactions_only', 'Score from real reactions only')}</Text>
          </View>
        </Card>
        <Section title={$t("app.screens.Payouts.visibility", "Visibility")}>
          <Text style={T.body}>{RELEASE_SAYS}</Text>
        </Section>
        <Section title={$t("app.screens.Payouts.rights_checklist", "Rights checklist")}>
          <Card>{items.filter(([k]) => k !== 'synthetic' || synth || true).map(([k, t]) => (
            <Mo key={k} motionKey="glow.r72_loops_lifereel_gate_checks_tick" trigger={checks[k]}><Row icon={checks[k] ? 'check' : 'shield'} tint={checks[k] ? C.money : C.inkSoft} title={t} sub={k === 'synthetic' && !synth ? 'No synthetic media detected in this draft' : undefined} right={<Toggle value={checks[k]} onChange={v => setChecks({ ...checks, [k]: v })} label={t} />} /></Mo>
          ))}</Card>
        </Section>
        <View style={{ marginTop: S.xl }}>
          {l.status === 'released' ? (<>
            <Btn kind="ghost" icon="archive" title={$t("app.screens.Payouts.archive_from_public_keep_private", "Archive from public · keep private")} onPress={() => { st.withdraw(l.id).then(() => show('Withdrawn from public. Private version kept.')).catch((e: any) => show(e?.message || $t('app.ux6.not_saved', 'Not saved. Try again.'), 'err')); }} />
          </>) : (
            <SignButton title={passes ? (allChecked ? $t('app.Payouts.hold_to_sign_release', 'Hold to sign & release') : $t('app.Payouts.complete_the_checklist', 'Complete the checklist')) : 'Score too low to release'} disabled={!passes || !allChecked} onSigned={sign} />
          )}
          <Text style={[T.small, { textAlign: 'center', marginTop: 10 }]}>{$t("app.screens.Payouts.your_approval_is_for_this_loop_only_and", "Your approval is for this Loop only and runs out in 5 minutes.")}</Text>
        </View>
        <Section title={$t("app.screens.Payouts.publish_history", "Publish history")}>
          {st.published.map(p => { const L = st.loops.find(x => x.id === p.loopId); return <Row key={p.tokenId} icon="send" title={`${L?.title ?? p.loopId} · ${releasedAs(p.visibility)}`} sub={`Approved by ${p.approver} · ${ago(p.at)}`} />; })}
        </Section>
        <NotReady feature="External platform posting" why="OAuth connections to other platforms aren't set up yet." fallback="always-available manual export from the Library." />
      </Screen>
      {toast}
    </View>
  );
}

export function Earnings({ navigation }: any) {
  const skyOn = useSwitch('skyline');      // R190: no green under Skyline (money is the module's blue); OFF = today's green
  const st = useStore();
  const gross = st.txns.reduce((a, t) => a + t.gross, 0), fees = st.txns.reduce((a, t) => a + t.fee, 0);
  const days = Array.from({ length: 7 }, (_, i) => st.txns.filter(t => Math.floor((Date.now() - t.at) / DAY) === 6 - i).reduce((a, t) => a + t.gross, 0));
  const mx = Math.max(...days, 1);
  const by = st.txns.reduce<Record<string, number>>((a, t) => ((a[t.kind] = (a[t.kind] || 0) + t.gross - t.fee), a), {});
  return (
    <Screen>
      <Header title={$t("app.screens.Payouts.bag_check", "Bag Check")} sub={$t("app.screens.Payouts.transparent_every_fee_shown", "Transparent — every fee shown")} right={<DemoTag />} />
      <KycStatusCard navigation={navigation} />
      <LinearGradient colors={skyHero(PRISM as any)} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={s.bal}>
        <Text style={{ color: 'rgba(255,255,255,0.85)', fontWeight: '700' }}>{$t("app.screens.Payouts.available_balance", "Available balance")}</Text>
        {st.txns[0]?.kind === 'tip' && Date.now() - st.txns[0].at < 120000 ? <Drop motionKey="glow.tip_received"><Text style={{ color: '#fff', fontWeight: '800' }}>{$t('app.Payouts.props_arrived', 'Props just arrived')}</Text></Drop> : null}
        <FlipIn motionKey="glow.earnings"><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(40), letterSpacing: -1.5 }}>{money(balanceOf(st))}</Text></FlipIn>
        <Text style={{ color: 'rgba(255,255,255,0.85)', fontWeight: '600', marginTop: 4 }}>{$t("app.screens.Payouts.gross", "Gross")} {money(gross)} · platform fee {money(fees)}</Text>
        <Svg width="100%" height={70} viewBox="0 0 280 70" style={{ marginTop: 12 }}>
          {days.map((d, i) => <Rect key={i} x={i * 40 + 6} y={66 - (d / mx) * 60} width={26} height={Math.max(4, (d / mx) * 60)} rx={8} fill={i === 6 ? C.money : 'rgba(255,255,255,0.35)'} />)}
        </Svg>
        <Text style={{ color: 'rgba(255,255,255,0.75)', fontSize: vfs(11), fontWeight: '700' }}>{$t("app.screens.Payouts.last_7_days_actual_transactions_only_no_", "Last 7 days · actual transactions only (no estimates)")}</Text>
      </LinearGradient>
      <Btn title={$t("app.screens.Payouts.request_payout", "Request payout")} icon="cash" kind="ink" style={{ marginTop: S.lg }} onPress={() => navigation.navigate('Payout')} />
      <Section title={$t("app.screens.Payouts.by_stream", "By stream")}>
        <Card>{Object.entries(by).map(([k, v]) => <Row key={k} icon={k === 'tip' ? 'star' : k === 'product' ? 'download' : k === 'ticket' ? 'calendar' : k === 'membership' ? 'user' : 'loops'} title={k.replace('_', ' ').replace(/^./, c => c.toUpperCase())} right={<Text style={{ fontWeight: '700', color: C.ink }}>{money(v)}</Text>} />)}</Card>
      </Section>
      <Section title={$t("app.screens.Payouts.transactions", "Transactions")}>
        {st.txns.map(t => <Row key={t.id} icon="cash" tint={C.money} title={`${t.from} · ${plainKind(t.kind, $t)}`} sub={`${ago(t.at)} · fee ${money(t.fee)}`} right={<Text style={{ fontWeight: '700', color: C.money }}>+{money(t.gross - t.fee)}</Text>} />)}
      </Section>
      <Section title={$t("app.screens.Payouts.payout_requests", "Payout requests")}>
        {st.payouts.length ? st.payouts.map(p => { const t = listed($t, p), note = t ? ` · ${t.note}` : ''; return p.status === 'paid' ? <Slide key={p.id} motionKey="both.payout_sent"><Row icon="send" title={`${t?.sent ?? money(p.amount)} → bank`} sub={`${plainState('paid', $t)} · ${ago(p.at)}${note}`} /></Slide> : <Row key={p.id} icon="send" title={money(p.amount)} sub={`${plainState(p.status, $t)} · ${ago(p.at)}${note}`} />; }) : <Text style={T.small}>{$t("app.screens.Payouts.no_payouts_yet", "No payouts yet.")}</Text>}
      </Section>
    </Screen>
  );
}

type ServerBal = { available: number; minPayout: number; onHold: boolean; canRequestPayout: boolean; payoutTax?: boolean };   // paise
export function Payout({ navigation }: any) {
  const loop = useMoneyTop();
  const st = useStore(); const live = online();
  const sky = useSkyline('glow');   // Skyline: the dark-mode red reads on navy; OFF = C.danger
  // Signed in: the server ledger is the only true balance (demo transactions are never withdrawable). Never show a
  // made-up ₹0 when it can't be reached: say so, and don't offer a request until it loads.
  const [srv, setSrv] = useState<ServerBal | null>(null); const [loadErr, setLoadErr] = useState<string | null>(null); const [tick, setTick] = useState(0);
  useEffect(() => { if (!live) return; let on = true; setLoadErr(null);
    call<ServerBal>('GET', '/me/earnings').then(b => on && setSrv(b)).catch(e => on && setLoadErr(e?.message ?? 'Could not load your balance'));
    return () => { on = false; }; }, [live, tick]);
  const bal = live ? (srv ? srv.available / 100 : 0) : balanceOf(st);
  const minPayout = live ? (srv ? srv.minPayout / 100 : 0) : st.settings.minPayout;
  const [amt, setAmt] = useState('');
  useEffect(() => { if (amt === '' && bal > 0) setAmt(String(Math.floor(bal))); }, [bal]);
  const { toast, show } = useToast();
  const n = Number(amt) || 0;
  // Tax held back (payoutTax, OFF): the server's answer for this very amount, asked for once the typing stops.
  const [held, setHeld] = useState<Held | null>(null); const [heldErr, setHeldErr] = useState('');
  useEffect(() => { setHeldErr(''); if (!live || !srv?.payoutTax || n <= 0) return; let on = true;
    const t = setTimeout(() => call<Held>('GET', `/me/payouts/tax?amount=${n}`).then(h => on && setHeld(h)).catch(e => on && setHeldErr(e?.message || $t('app.payoutTax.failed', "We couldn't work out the tax."))), 400);
    return () => { on = false; clearTimeout(t); }; }, [live, srv?.payoutTax, n, tick]);
  const taxKnown = isKnown(srv?.payoutTax, held, n), told = held && taxKnown ? heldLines($t, held) : null;
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.Payouts.cashout", "Cashout")} sub={$t("app.screens.Payouts.requires_your_signed_approval", "Requires your signed approval")} />
        <KycStatusCard navigation={navigation} />
        {loop && (!live || srv) ? <><MoneyTop who="cash out" label={$t("app.screens.Payouts.amount", "Amount")} amount={money(n)} note={live && !srv ? undefined : `${$t("app.screens.Payouts.available", "Available")} ${money(bal)} · minimum ${money(minPayout)}`} warn={srv?.onHold ? $t('app.screens.Payouts.on_hold', 'Payouts are on hold for your account') : undefined}><></></MoneyTop><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 14 }}>{[500, 1000].map(v => <Chip key={v} label={money(v)} onPress={() => setAmt(String(v))} />)}<Chip label={$t("app.screens.Payouts.max", "Max")} onPress={() => setAmt(String(Math.floor(bal)))} /></View></> :
        <Card style={{ alignItems: 'center', paddingVertical: vsp(26) }}>
          <Text style={T.small}>{$t("app.screens.Payouts.amount", "Amount")}</Text>
          <Mo motionKey="both.r72_shared_payout_slider_amount" trigger={n}><Text style={{ fontSize: vfs(48), fontWeight: '700', letterSpacing: -2, color: C.ink }}>{money(n)}</Text></Mo>
          {live && loadErr ? <View style={{ alignItems: 'center', marginTop: 6 }}><Text style={[T.small, { color: sky ? sky.c.danger : C.danger }]} accessibilityRole="alert">{$t("app.screens.Payouts.couldn_t_load_your_balance", "Couldn't load your balance:")} {loadErr}</Text><Chip label={$t("app.screens.Payouts.retry", "Retry")} onPress={() => setTick(t => t + 1)} /></View>
            : live && !srv ? <Text style={T.small}>{$t("app.screens.Payouts.loading_your_balance", "Loading your balance…")}</Text>
            : <Text style={T.small}>{$t("app.screens.Payouts.available", "Available")} {money(bal)} · minimum {money(minPayout)}{srv?.onHold ? ' · payouts are on hold for your account' : ''}</Text>}
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 14 }}>{[500, 1000].map(v => <Chip key={v} label={money(v)} onPress={() => setAmt(String(v))} />)}<Chip label={$t("app.screens.Payouts.max", "Max")} onPress={() => setAmt(String(Math.floor(bal)))} /></View>
        </Card>}
        <View style={{ marginTop: S.lg }}><Field label={$t("app.screens.Payouts.custom_amount", "Custom amount")} keyboardType="numeric" value={amt} onChangeText={setAmt} /></View>
        {srv?.payoutTax && n > 0 ? <Card style={{ marginBottom: S.md }}>
          {heldErr ? <View style={{ alignItems: 'flex-start', gap: 8 }}><Text style={[T.small, { color: sky ? sky.c.danger : C.danger }]} accessibilityRole="alert">{heldErr}</Text><Chip label={$t('app.payoutTax.again', 'Try again')} onPress={() => setTick(t => t + 1)} /></View>
            : !taxKnown ? <Text style={T.small}>{$t('app.payoutTax.wait', 'Working out the tax…')}</Text>
            : told ? <><Row icon="shield" title={$t('app.payoutTax.held', 'Tax held back (TDS)')} right={<Text style={{ fontWeight: '700', color: C.ink }}>{told.held}</Text>} />
              <Row icon="send" title={$t('app.payoutTax.get', 'You get')} right={<Text style={{ fontWeight: '700', color: C.ink }}>{told.get}</Text>} /><Text style={T.small}>{told.why}</Text></> : null}
        </Card> : null}
        <Card>
          <Row icon="shield" title={$t("app.screens.Payouts.review", "Review")} sub={$t("app.screens.Payouts.admins_approve_payouts_before_release", "Admins approve payouts before release")} />
        </Card>
        <View style={{ marginTop: S.xl }}>
          <SignButton title={$t("app.screens.Payouts.hold_to_sign_request", "Hold to sign request")} disabled={n <= 0 || !taxKnown || !!heldErr || (live && (!srv || !srv.canRequestPayout || n > bal || n < minPayout))} onSigned={async () => {
            const who = useSession.getState().activeId; const may = await mayCashOut(thisPhone, st.settings.biometric !== false); if (!may.ok) return show(may.say!, 'err');
            if (useSession.getState().activeId !== who) return show('The account was changed. Nothing was sent.', 'err');
            if (online()) { try { await payoutOnline(n, held?.on ? held.tax : undefined); show('Payout requested · pending admin review'); setTimeout(() => navigation.navigate('Earnings'), 900); } catch (e: any) { show(e.message, 'err'); setTick(t => t + 1); } return; }
            show('You’re signed out. Sign in to cash out.', 'err');
          }} />
        </View>
        <NotReady feature="Bank transfer" why="The payment rail isn't connected, so approved payouts won't move money yet." featureKey="payouts" />
      </Screen>
      {toast}
    </View>
  );
}

const s = liveSheet(() => StyleSheet.create({
  sign: { height: 60, borderRadius: 999, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 10 },
  prof: { borderRadius: 32, padding: vsp(18), overflow: 'hidden' },
  glow: { position: 'absolute', width: 260, height: 260, borderRadius: 130, backgroundColor: C.pink, opacity: 0.22, left: -80, bottom: -120 },
  cover: { height: 170, paddingTop: vsp(50), paddingHorizontal: vsp(20) },
  mood: { position: 'absolute', right: -6, bottom: -4, backgroundColor: C.bg, borderRadius: 20, padding: vsp(2) },
  hl: { width: 64, height: 64, borderRadius: 32, borderWidth: 2, borderColor: C.line, backgroundColor: C.surface, alignItems: 'center', justifyContent: 'center' },
  gridT: { height: 150, borderRadius: 14, padding: vsp(10), justifyContent: 'center' },
  go: { width: 52, height: 52, borderRadius: 18, backgroundColor: C.lime, alignItems: 'center', justifyContent: 'center' },
  bal: { borderRadius: 30, padding: vsp(20) },
}));
