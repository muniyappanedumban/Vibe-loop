// Joining fee (owner 17 Dec, REST_23 Z, switches joinFee / joinSecond, OFF): the step between sign-up and home, paid once for an account.
// The server decides everything: lib/api opens this page at a 403 join_fee, and it leaves only when GET /me/join says the account is open.
// Coming back from the payment page proves nothing, so the page asks the server again. Help, my data, deleting the account and leaving work
// before paying too; the server keeps the list of what stays free.
import { PayRing } from '../components/MoneyTop';
import { FirstLine } from '../components/Glyph';
import { linkInk } from '../lib/linkInk';
import { vfs, vsp } from '../theme/tokens';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Animated, AppState, Linking, Pressable, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Field, Header, LoadState, Row, Screen, Section, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { VerifyCard } from '../components/VerifyCard';
import { BirthDateCard } from '../components/BirthDateCard';
import { StateDropdown } from '../components/StateDropdown';
import { RupeeSpinner, Shake, Stamp } from '../lib/motionKit';
import { useMotion } from '../lib/motion';
import { DUR } from '../theme/motionTokens';
import { call, useGate, useSession } from '../lib/api';
import { signOut } from '../lib/sync';
import { t as $t, useConfig } from '../lib/config';
import { PayMethods } from './Money2';
import { DirectFor } from '../components/DirectPay';
import { inr, joinStep, placeReady, textsDone, timeLeft, type Join, type JoinStep, type JoinText } from '../lib/joinFee';
import { joinMine, keepJoinMine, readJoin } from '../lib/joinMine';
import { paySay, payTitle, phaseOf } from '../lib/paySay';
const K = 'app.screens.JoinFee.';

const CHECK_MS = 5000, CHECKS = 24;      // every 5 seconds, 2 minutes at most; after that when the person comes back or taps
const BITS = [[-96, -84], [-52, -120], [8, -132], [66, -110], [104, -62], [112, 6], [-116, -14], [-92, 58], [84, 66], [34, 96], [-38, 92]];

/** The small pieces that fly out once around the tick; nothing at all with Reduce Motion or with the place switched off. */
function Burst() {
  const on = useMotion('both.payment_confirmed'); const v = useRef(new Animated.Value(0)).current;
  useEffect(() => { if (on) Animated.timing(v, { toValue: 1, duration: DUR.longer, useNativeDriver: true }).start(); }, [on]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return null; const paint = [C.violet, C.warn, C.danger, C.ink];
  return <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ position: 'absolute', left: '50%', top: 52 }}>
    {BITS.map(([x, y], i) => <Animated.View key={i} style={{ position: 'absolute', width: 9, height: 9, borderRadius: 2, backgroundColor: paint[i % paint.length], opacity: v.interpolate({ inputRange: [0, 0.6, 1], outputRange: [1, 1, 0] }),
      transform: [{ translateX: v.interpolate({ inputRange: [0, 1], outputRange: [0, x] }) }, { translateY: v.interpolate({ inputRange: [0, 1], outputRange: [0, y] }) }, { rotate: v.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '240deg'] }) }] }} />)}
  </View>;
}
function Line({ name, value, strong }: { name: string; value: string; strong?: boolean }) {
  return <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: 12, paddingVertical: vsp(6) }}><Text style={[T.body, { flexShrink: 1 }]}>{name}</Text><Text style={[T.body, { fontWeight: strong ? '800' : '600', textAlign: 'right', flexShrink: 1 }]}>{value}</Text></View>;
}
function Point({ words }: { words: string }) {
  return <View style={{ flexDirection: 'row', gap: 10, alignItems: 'flex-start', paddingVertical: vsp(5) }}><FirstLine of={T.body.fontSize}><Icon name="check" size={18} color={C.violet} /></FirstLine><Text style={[T.body, { flex: 1 }]}>{words}</Text></View>;
}

export function JoinFee({ navigation }: any) {
  const { toast, show } = useToast(); const api = useSession(s => s.apiUrl);
  const [j, setJ] = useState<Join | null>(null); const [mine, setMine] = useState<string | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [again, setAgain] = useState(false); const [placed, setPlaced] = useState(false); const [st, setSt] = useState<string | null>(null); const [city, setCity] = useState(''); const [pin, setPin] = useState(''); const [district, setDistrict] = useState('');
  const [ticked, setTicked] = useState<Record<string, boolean>>({}); const [code, setCode] = useState(''); const [cut, setCut] = useState<{ code: string; amount: number; was: number } | null>(null);
  const [now, setNow] = useState(Date.now()); const tries = useRef(0); const asked = useRef(0);

  const load = useCallback(async () => { const no = ++asked.current;
    try { const r = await readJoin(), m = await joinMine(); if (no !== asked.current) return null; setMine(m); setJ(r); setErr(null); return r; }
    catch (e: any) { if (no === asked.current) setErr(e?.message ?? ''); return null; } }, []);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  const step: JoinStep | null = j ? joinStep(j, mine, again, placed) : null;

  const leave = useCallback(async () => {
    await keepJoinMine(null); useGate.setState({ kind: null, message: '' });
    const home = { name: useSession.getState().module === 'chat' ? 'ChatMain' : 'Main' };
    const ob = useConfig.getState().cfg.features.onboardingV2 !== false ? await call<any>('GET', '/onboarding').catch(() => null) : null;      // as after any sign-up
    const routes = ob && !ob.done ? [home, { name: 'GetStarted' }] : [home]; navigation.reset({ index: routes.length - 1, routes });
  }, [navigation]);
  useEffect(() => { if (step === 'home') void leave(); else if (step === 'stopped') navigation.reset({ index: 0, routes: [{ name: 'AccountStanding' }] }); else if (step === 'done') useGate.setState({ kind: null, message: '' }); }, [step]);  // eslint-disable-line react-hooks/exhaustive-deps

  // while the bank is asked: the server every few seconds, at once when the app comes back, and the clock of the open payment page
  useEffect(() => {
    if (step !== 'waiting' && step !== 'check') return; tries.current = 0;
    const sub = AppState.addEventListener('change', s => { if (s === 'active') { tries.current = 0; void load(); } });
    const ask = step === 'waiting' ? setInterval(() => { if (tries.current++ < CHECKS) void load(); }, CHECK_MS) : null;
    const tick = step === 'waiting' ? setInterval(() => setNow(Date.now()), 1000) : null;
    return () => { sub.remove(); if (ask) clearInterval(ask); if (tick) clearInterval(tick); };
  }, [step, load]);

  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e: any) { show(e?.message ?? $t(K + 'went_wrong', 'That didn’t work. Try again.'), 'err'); } finally { setBusy(false); } };
  const must = j?.need === 'place' ? j.placeFields : undefined, placeOk = placeReady(must, { state: st, district, city, pin }); const open = (f: string, words: string) => ((must as string[] | undefined)?.includes(f) ? words : `${words} ${$t(K + 'optional', '(you may leave it empty)')}`);
  const sayPlace = () => run(async () => { if (!placeOk) return; setJ(await call<Join>('PUT', '/me/join/place', { ...(st ? { state: st } : {}), ...(district.trim() ? { district: district.trim() } : {}), ...(city.trim() ? { city: city.trim() } : {}), ...(/^\d{6}$/.test(pin) ? { pin } : {}) })); setPlaced(true); });
  const useCode = () => run(async () => { const c = code.trim(); const r = await call<{ amount: number; was: number }>('POST', '/me/join/coupon', { code: c }); setCut({ code: c, ...r }); });
  const key = (t: JoinText) => `${t.slug}@${t.version}`;
  const openText = (t: JoinText) => Linking.openURL(`${api.replace(/\/+$/, '')}/_site/legal/${encodeURIComponent(t.slug)}`).catch(() => show($t(K + 'no_page', 'The page could not be opened'), 'err'));
  const amount = cut?.amount ?? j?.fee?.amount ?? 0;
  const openPage = (url: string) => Linking.openURL(url).catch(() => show($t(K + 'no_page', 'The page could not be opened'), 'err'));
  const pay = () => run(async () => {
    try {
      for (const t of j?.texts ?? []) if (!t.accepted) await call('POST', `/legal/policies/${encodeURIComponent(t.slug)}/accept`, { version: t.version });
      const r = await call<{ orderId: string; payUrl: string }>('POST', '/me/join/pay', { amount, ...(cut ? { coupon: cut.code } : {}) });
      await keepJoinMine(r.orderId); setMine(r.orderId); setAgain(false); if (r.payUrl) void openPage(r.payUrl);
    } catch (e: any) {
      if (e?.status !== 409) throw e;      // the price, the words or the state changed meanwhile: say why and show what counts now
      setCut(null); show(e.message, 'err');
    }
    await load();
  });
  const out = async () => { await signOut(); navigation.reset({ index: 0, routes: [{ name: useSession.getState().activeId ? 'Main' : 'SignIn' }] }); };
  const help = (subject: string) => navigation.navigate('ContactSupport', { subject });

  if (!j || !step || step === 'home' || step === 'stopped') return <Screen><Header title={$t(K + 'title', 'Join LoopVib')} back={false} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const ph = phaseOf({ status: j.pay?.status === 'created' || j.pay?.status === 'unknown' ? 'pending' : j.pay?.status, phase: j.pay?.phase, canRetry: !!j.pay?.payUrl }), say = paySay({ id: j.pay?.orderId ?? '', amount, phase: ph }, $t, inr);      // the words of the payment page, here too
  const second = j.kind === 'second', name = second ? $t(K + 'fee_second', 'Verification for another account') : $t(K + 'fee_join', 'Verification amount');
  const at = ['birth', 'id', 'parent', 'place', 'check'].includes(step) ? 1 : 2;

  if (step === 'done') { const who = useSession.getState().accounts.find(a => a.id === useSession.getState().activeId)?.name?.trim().split(/\s+/)[0];
    return <Screen>
      <View accessibilityLiveRegion="polite" style={{ alignItems: 'center', paddingTop: vsp(44), gap: 8 }}>
        <Burst />
        <Stamp motionKey="both.payment_confirmed"><View style={{ width: 108, height: 108, borderRadius: 54, backgroundColor: C.violet, alignItems: 'center', justifyContent: 'center' }}><Icon name="check" size={56} color={C.surface} /></View></Stamp>
        <Text accessibilityRole="header" style={[T.h1, { textAlign: 'center', marginTop: S.md }]}>{$t(K + 'open_title', 'Your account is open')}{who ? `, ${who}` : ''}</Text>
        <Text style={[T.body, { textAlign: 'center' }]}>{second ? $t(K + 'open_second', 'Your second account is open.') : $t(K + 'open', 'The payment is confirmed. The bill is in your Hush chats.')}</Text>
      </View>
      <View style={{ marginTop: S.lg }}><VerifyCard kind={second ? 'second' : 'join'} amount={j.paid!.amount} paid={{ amount: j.paid!.amount, at: j.paid!.at }} onReceipt={() => navigation.navigate('MyReceipts')} /></View>
      <Card style={{ marginTop: S.sm }}><Line name={$t(K + 'number', 'Payment number')} value={j.paid!.orderId} /></Card>
      <Btn title={$t(K + 'home', 'Go to home')} onPress={() => { void leave(); }} style={{ marginTop: S.lg }} />
      <Btn kind="ghost" title={$t(K + 'bill', 'See the bill')} onPress={() => navigation.navigate('MyReceipts')} style={{ marginTop: S.sm }} />
    </Screen>; }

  const left = timeLeft(j.pay?.until, now);
  return <View style={{ flex: 1 }}><Screen onRefresh={async () => { await load(); }}>
    <Header back={false} title={second ? $t(K + 'title_second', 'Another account') : $t(K + 'title', 'Join LoopVib')} sub={$t(K + 'sub', 'One more step, then you are in')} />
    <View accessibilityLabel={`${$t(K + 'step', 'Step')} ${at} / 2`} accessible style={{ flexDirection: 'row', gap: 6, marginBottom: S.md }}>{[1, 2].map(i => <View key={i} style={{ flex: 1, height: 5, borderRadius: 3, backgroundColor: i <= at ? C.violet : C.line }} />)}</View>

    {step === 'birth' ? <><Text style={T.body}>{$t(K + 'birth', 'First your date of birth. If you are under 18, other rules count.')}</Text><BirthDateCard show={show} saved={() => { void load(); }} /></> : null}
    {step === 'id' ? <Card><Text style={T.h3}>{$t(K + 'id_title', 'First one ID proof')}</Text><Text style={[T.body, { marginVertical: S.sm }]}>{$t(K + 'id_sub', 'Your ID is checked before anything is paid.')}</Text><Btn title={$t(K + 'id_go', 'Add my ID proof')} onPress={() => navigation.navigate('IdCheck')} /></Card> : null}
    {step === 'parent' ? <Card><Text style={T.h3}>{$t(K + 'parent_title', 'A parent has to say yes first')}</Text><Text style={[T.body, { marginVertical: S.sm }]}>{$t(K + 'parent_sub', 'You are under 18. Nothing is paid before a parent or guardian agrees.')}</Text><Btn title={$t(K + 'parent_go', 'Ask a parent')} onPress={() => navigation.navigate('GuardianConsent')} /></Card> : null}
    {step === 'check' ? <Card><Text style={T.h3}>{$t(K + 'check_title', 'We are checking your place')}</Text><Text style={[T.body, { marginVertical: S.sm }]}>{$t(K + 'check_sub', 'Our team looks at it because the price depends on it. Nothing can be paid until then. You can close the app.')}</Text><Btn kind="ghost" title={$t(K + 'look_again', 'Check again')} disabled={busy} onPress={() => run(async () => { await load(); })} /></Card> : null}

    {step === 'place' ? <Card>
      <Text style={T.h3}>{$t(K + 'place_title', 'Where do you live?')}</Text>
      <Text style={[T.body, { marginTop: 6 }]}>{$t(K + 'place_sub', 'The price can be different in your area. You can say it once.')}</Text>
      <StateDropdown value={st} onChange={setSt} disabled={busy} />
      {must?.includes('district') ? <Field label={$t(K + 'district', 'District')} value={district} onChangeText={setDistrict} maxLength={60} /> : null}
      <Field label={open('city', $t(K + 'city', 'City or town'))} value={city} onChangeText={setCity} maxLength={60} />
      <Field label={open('pin', $t(K + 'pin', 'PIN code'))} value={pin} onChangeText={x => setPin(x.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad" maxLength={6} />
      <Btn title={$t(K + 'go_on', 'Continue')} disabled={!placeOk || busy} onPress={sayPlace} />
      {j.need === 'place' ? null : <Btn kind="ghost" title={$t(K + 'skip_place', 'Go on without it')} disabled={busy} onPress={() => setPlaced(true)} style={{ marginTop: S.sm }} />}
    </Card> : null}

    {step === 'pay' && !j.fee ? <LoadState err={$t(K + 'no_price', 'The price could not be read. Try again.')} onRetry={load} /> : null}
    {step === 'pay' && j.fee ? <>
      {second ? <Text style={[T.body, { marginBottom: S.md }]}>{$t(K + 'second_note', 'Your first account stays as it is. This one is extra, and you change between them without signing in again.')}</Text> : null}
      <VerifyCard kind={second ? 'second' : 'join'} amount={amount} />
      <Card style={{ marginTop: S.md }}>
        <Text style={[T.body, { marginBottom: S.sm }]}>{$t(K + 'once', 'One time for this account. Never again for it.')}</Text>
        {cut ? <Line name={$t(K + 'before', 'Before the code')} value={inr(cut.was)} /> : null}
        {j.fee.gst != null && !cut ? <><Line name={$t(K + 'price', 'Price')} value={inr(j.fee.amount - j.fee.gst)} /><Line name={`GST ${j.fee.gstPercent ?? ''}%`} value={inr(j.fee.gst)} /></> : null}
        {j.fee.gst != null && cut ? <Text style={T.small}>{$t(K + 'gst_inside', 'GST is inside this price.')}</Text> : null}
        {j.fee.place ? <Line name={$t(K + 'place', 'Place')} value={j.fee.place} /> : null}
      </Card>
      <Card style={{ marginTop: S.md }}>
        <Row icon="shield" title={$t(K + 'why_title', 'What it is for')} sub={$t(K + 'why', 'It confirms a real person opens this account, and keeps fake accounts out.')} />
        <Row icon="lock" title={$t(K + 'not_title', 'What it is not')} sub={$t(K + 'not', 'Not a plan and not a price for any tool. Plans stay separate.')} />
        <Row icon="cash" title={$t(K + 'wrong_title', 'If something goes wrong')} sub={$t(K + 'wrong', 'If the payment fails or your account was already open, the full amount goes back.')} />
      </Card>
      <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'done_rule', 'You see “Done” only after the payment is confirmed. The bill comes to your Hush chats.')}</Text>
      {j.coupons ? <Card style={{ marginTop: S.md }}>{cut ? <><Text style={T.body}>{cut.code}: {$t(K + 'code_on', 'the code is used')}</Text><Btn small kind="ghost" title={$t(K + 'code_off', 'Take the code off')} onPress={() => { setCut(null); setCode(''); }} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /></>
        : <><Field label={$t(K + 'code', 'Code, if you have one')} value={code} onChangeText={setCode} autoCapitalize="characters" autoCorrect={false} maxLength={40} /><Btn small kind="ghost" title={$t(K + 'code_use', 'Use the code')} disabled={busy || code.trim().length < 2} onPress={useCode} style={{ alignSelf: 'flex-start' }} /></>}</Card> : null}
      {j.refund ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'refund_title', 'If you want it back')}</Text><Text style={T.body}>{$t(K + 'refund_days', 'Days to ask for it')}: {j.refund.days}. {$t(K + 'refund_part', 'You get back')}: {j.refund.percent}%.{j.refund.reasons ? ` ${j.refund.reasons}` : ''}</Text></Card> : null}
      {(j.texts ?? []).length ? <View style={{ marginTop: S.md }}>{j.texts!.map(t => { const on = t.accepted || !!ticked[key(t)];
        return <View key={key(t)} style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>
          <Pressable disabled={t.accepted} onPress={() => setTicked(x => ({ ...x, [key(t)]: !x[key(t)] }))} accessibilityRole="checkbox" accessibilityState={{ checked: on, disabled: t.accepted }} aria-checked={on} accessibilityLabel={`${$t(K + 'agree', 'I have read and agree to')}: ${t.title}`} style={{ width: 44, minHeight: 48, justifyContent: 'center' }}>
            <View style={{ width: 24, height: 24, borderRadius: 7, borderWidth: 2, borderColor: on ? C.violet : C.inkSoft, backgroundColor: on ? C.violet : 'transparent', alignItems: 'center', justifyContent: 'center' }}>{on ? <Icon name="check" size={16} color={C.surface} /> : null}</View></Pressable>
          <Pressable onPress={() => { void openText(t); }} accessibilityRole="link" style={{ flex: 1, minHeight: 48, justifyContent: 'center' }}><Text style={T.body}>{$t(K + 'agree', 'I have read and agree to')} <Text style={{ color: linkInk(), fontWeight: '700' }}>{t.title}</Text></Text></Pressable></View>; })}</View> : null}
      <View style={{ marginTop: S.md }}><PayMethods /></View>
      <Btn title={`${$t(K + 'pay', 'Pay')} ${inr(amount)}`} disabled={busy || !textsDone(j.texts, ticked)} onPress={pay} style={{ marginTop: S.md }} />
      {!textsDone(j.texts, ticked) ? <Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'tick_first', 'Tick the texts above first.')}</Text> : null}
    </> : null}

    {step === 'waiting' ? <><Card style={{ alignItems: 'center', gap: 10, paddingVertical: vsp(24) }}>
        <PayRing phase={ph} /><RupeeSpinner motionKey="both.paying" />
        <View accessibilityLiveRegion="polite" style={{ alignItems: 'center', gap: 6 }}><Text style={[T.h2, { textAlign: 'center' }]}>{payTitle(ph, $t)}</Text>
          <Text style={[T.body, { textAlign: 'center' }]}>{say}</Text></View>
        {j.pay?.testMode ? <Text style={[T.small, { color: C.warn }]}>{$t(K + 'test', 'Test mode. No real money moves.')}</Text> : null}
        {left && ph !== 'late' ? <Text style={[T.body, { fontWeight: '700', fontVariant: ['tabular-nums'], textAlign: 'center' }]}>{left === '0:00' ? $t(K + 'time_over', 'The payment page is closed. If you paid, we still find it or it comes back to you.') : `${$t(K + 'time_left', 'The payment page stays open for')} ${left}`}</Text> : null}
      </Card>
      <Card style={{ marginTop: S.md }}><Point words={$t(K + 'opens', 'Your account opens by itself as soon as the payment is confirmed.')} /><Point words={$t(K + 'can_close', 'You can close the app. Nothing is lost.')} /><Point words={$t(K + 'not_twice', 'You can’t be charged twice for this.')} /></Card>
      {j.pay && !j.pay.payUrl && (ph === 'unpaid' || ph === 'utr_refused' || !j.pay.phase) ? <DirectFor key={ph} orderId={j.pay.orderId} said onDone={() => { void load(); }} show={show} /> : null}
      {j.pay?.payUrl && left !== '0:00' ? <Btn title={$t(K + 'page_again', 'Open the payment page again')} onPress={() => { void openPage(j.pay!.payUrl); }} style={{ marginTop: S.md }} /> : null}
      {ph === 'late' ? <Btn title={$t(K + 'again', 'Try again')} onPress={() => setAgain(true)} style={{ marginTop: S.md }} /> : null}
      <Btn kind="ghost" title={$t(K + 'look_again', 'Check again')} disabled={busy} onPress={() => run(async () => { tries.current = 0; await load(); })} style={{ marginTop: S.sm }} /></> : null}

    {step === 'failed' ? <><Shake motionKey="both.payment_failed" trigger={j.pay?.orderId}><Card style={{ gap: 6 }}>
        <View accessibilityLiveRegion="polite"><Text style={T.h2}>{payTitle(ph, $t)}</Text>
          <Text style={[T.body, { marginTop: 6 }]}>{say}</Text></View></Card></Shake>
      <Btn title={$t(K + 'again', 'Try again')} onPress={() => setAgain(true)} style={{ marginTop: S.md }} /></> : null}

    <Section title={$t(K + 'help', 'Need something first?')}><Card>
      <Row icon="chat" title={$t(K + 'h_money', 'Money was taken, but my account isn’t open')} onPress={() => help($t(K + 'h_money', 'Money was taken, but my account isn’t open'))} />
      <Row icon="cash" title={$t(K + 'h_back', 'I want my money back')} onPress={() => navigation.navigate('RefundRequests')} />
      <Row icon="chat" title={$t(K + 'h_cant', 'I can’t pay')} onPress={() => help($t(K + 'h_cant', 'I can’t pay'))} />
      <Row icon="user" title={$t(K + 'h_phone', 'Change my phone number')} onPress={() => navigation.navigate('AddPhone')} />
      <Row icon="shield" title={$t(K + 'h_danger', 'I am in danger')} onPress={() => navigation.navigate('HelpNow')} />
      <Row icon="shield" title={$t(K + 'h_safe', 'Safe Arrival')} onPress={() => navigation.navigate('SafeArrival')} />
      <Row icon="lock" title={$t(K + 'h_data', 'Get my data')} onPress={() => navigation.navigate('MyData')} />
      <Row icon="trash" title={$t(K + 'h_delete', 'Delete my account')} onPress={() => navigation.navigate('DeleteAccount')} />
    </Card></Section>
    <Btn kind="ghost" title={$t(K + 'sign_out', 'Sign out')} onPress={() => { void out(); }} style={{ marginTop: S.sm }} />
  </Screen>{toast}</View>;
}
