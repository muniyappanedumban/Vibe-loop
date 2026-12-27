// Owner, 12 Dec (features.phoneFirstSignup, OFF): sign-in and sign-up open on the mobile number. One question a step:
// number → SMS code → date of birth → name → (e-mail, while the admin keeps access.emailRequiredAtSignup ON) → the @ID last → "@ID is yours" → Home.
// A number that already has an account is signed in after the code. Nothing of the sign-up engine is replaced: the codes are auth_otp's, the account is /auth/register's.
import { DoorTop } from '../components/DoorTop';
import { sayWith } from '../lib/sayWith';
import { vfs } from '../theme/tokens';
import { SignInPromo } from '../components/SignInPromo';
import React, { useEffect, useRef, useState } from 'react';
import { liveSheet } from '../theme/liveSheet';
import { View, Text, TextInput, Pressable, StyleSheet, ScrollView, KeyboardAvoidingView, Platform, useWindowDimensions } from 'react-native';
import { CodeEntry } from '../components/CodeEntry';
import { CodeBox, CodeShake } from '../components/CodeBox';
import { CountryCode } from '../components/CountryCode';
import { LinearGradient } from 'expo-linear-gradient';
import { mainOf } from '../theme/skyline';
import { C, R, S } from '../theme/tokens';
import { useSkyline } from '../theme/skylineHooks';
import { SkyGlassGround } from '../components/SkyGlassGround';
import { Fx, useMotion } from '../lib/motion';
import { Ev } from '../lib/motionEvent';
import { Icon } from '../components/Icon';
import { useToast } from '../components/UI';
import { t as $t, useConfig } from '../lib/config';
import { birthProblem, maskBirth, toIsoBirth, tooYoung } from '../lib/birthDate';
import { call } from '../lib/api';
import { phoneFirstStart, phoneFirstVerify, registerPhoneFirst, verifySignup, resendSignupCode } from '../lib/sync';
import { goHomeAfterLogin } from '../lib/afterLogin';
import { refusedByServer } from '../lib/retryId';
import { HandlePicker, HandleState, bareHandle, handleFormOk } from '../components/HandlePicker';
import { ShareProfileCard } from '../components/ShareProfileCard';
import { QrSignIn } from '../components/QrSignIn';
import { isDesk } from '../lib/webDesk';

type Step = 'phone' | 'code' | 'dob' | 'name' | 'email' | 'id' | 'emailCode' | 'done';
const digits = (v: string) => v.replace(/\D/g, '').replace(/^(91|0)(?=\d{10}$)/, '').slice(0, 10);
const spaced = (d: string) => (d.length > 5 ? `${d.slice(0, 5)} ${d.slice(5)}` : d);
export const phoneFirstSteps = (emailRequired: boolean): Step[] => ['phone', 'code', 'dob', 'name', ...(emailRequired ? (['email'] as Step[]) : []), 'id'];

export default function PhoneFirst({ navigation }: { navigation: any }) {
  const sky = useSkyline('glow'); const minAge = Math.max(18, useConfig(s => (s.cfg as any).safety?.minAge ?? 18));
  const c = sky?.c ?? { bg: C.bg, surface: C.surface, surface2: C.bg, ink: C.ink, inkSoft: C.inkSoft, line: C.line, accent: C.violet, onAccent: '#fff', gradient: [C.violet, C.pink] as const, danger: C.warn };
  const look = { ink: c.ink, inkSoft: c.inkSoft, line: c.line, surface2: c.surface2, accent: c.accent, danger: c.danger };
  const rise = useMotion('both.signin_fields_rise'), titleM = useMotion('both.signin_title_rise'), press = useMotion('both.signin_button_press'), floats = useMotion('both.signin_floats');
  const { width } = useWindowDimensions(); const qrOn = useConfig(x => (x.cfg.features as any).qrPair === true); const wide = isDesk(Platform.OS, width, true);
  const [step, setStep] = useState<Step>('phone'); const [phone, setPhone] = useState(''); const [code, setCode] = useState(''); const [dob, setDob] = useState(''); const [name, setName] = useState('');
  const [email, setEmail] = useState(''); const [handle, setHandle] = useState(''); const [avail, setAvail] = useState<HandleState>(null); const [emailCode, setEmailCode] = useState('');
  const [proof, setProof] = useState<string | null>(null); const [emailRequired, setEmailRequired] = useState(true);
  const [sent, setSent] = useState<{ to: string; demoCode: string | null } | null>(null); const [wait, setWait] = useState(0);
  const [busy, setBusy] = useState(false); const [down, setDown] = useState(false); const [hover, setHover] = useState<string | null>(null); const [focus, setFocus] = useState(false);
  const { toast, show: say } = useToast(); const [err, setErr] = useState(''); const [prove, setProve] = useState(false);      // the proof of the number ran out (30 minutes) or is used up
  // an error is also written under the field: the toast can sit behind the keyboard (vibeloop9, iOS)
  const show = (m: string, k?: 'ok' | 'err') => { if (k === 'err') setErr(m); say(m, k); };
  useEffect(() => { setErr(''); setProve(false); }, [step, phone, dob, name, email, handle]);
  useEffect(() => { if (code || emailCode) setErr(''); }, [code, emailCode]);      // typing clears the words; emptying the boxes after a wrong code does not
  const inFlight = useRef(false); const me = useRef<{ name: string; handle: string; r: any; addEmail?: boolean; older?: boolean } | null>(null);
  const [shutLine, setShutLine] = useState('');      // 20 Dec: the same line for every number when sign-ups are shut (switch smsTrack; off = 404 = nothing shown)
  useEffect(() => { call<{ open: boolean }>('GET', '/auth/signups').then(r => setShutLine(r.open ? '' : $t('app.screens.PhoneFirst.signups_shut', 'New sign-ups are closed right now. Only existing accounts get a code.'))).catch(() => {}); }, []);
  useEffect(() => { if (wait <= 0) return; const t = setTimeout(() => setWait(w => w - 1), 1000); return () => clearTimeout(t); }, [wait]);
  const full = '+91' + digits(phone); const steps: Step[] = emailRequired ? [...phoneFirstSteps(true), 'emailCode'] : phoneFirstSteps(false); const at = Math.max(0, steps.indexOf(step));   // the e-mail code is its own step: never "6 of 6" twice
  const run = async (f: () => Promise<void>) => { if (busy || inFlight.current) return; inFlight.current = true; setBusy(true); try { await f(); } catch (e: any) { if (e?.retryAfter && (step === 'phone' || step === 'code' || step === 'emailCode')) setWait(e.retryAfter); show(e?.message ?? $t('app.screens.PhoneFirst.failed', 'Something went wrong. Try again.'), 'err'); } finally { inFlight.current = false; setBusy(false); } };

  const sendCode = () => { if (digits(phone).length !== 10) return show($t('app.screens.PhoneFirst.bad_phone', 'Enter your 10-digit mobile number'), 'err');
    return run(async () => { const t = await phoneFirstStart(full); setSent({ to: t.to ?? full, demoCode: t.demoCode ?? null }); setWait(t.resendIn ?? 30); setCode(''); setStep('code'); }); };
  const checkCode = (v = code) => { if (v.length !== 6) return; return run(async () => {
    try {
      const r: any = await phoneFirstVerify(full, v);
      if (r.signup) { setProof(r.phoneProof); setEmailRequired(r.emailRequired); setStep('dob'); return; }
      if (r.phoneTicket || r.mfaTicket) { navigation.replace('SignIn', { other: true, handoff: { ident: full, phoneTicket: r.phoneTicket, mfaTicket: r.mfaTicket, pin: r.method === 'pin' } }); return; }
      await goHomeAfterLogin(navigation, r);
    } catch (e) { if (refusedByServer(e)) setCode(''); throw e; } }); };      // no internet: the code stays, one tap on Verify tries again
  const onCode = (v: string) => { const d = v.replace(/\D/g, '').slice(0, 6); setCode(d); if (d.length === 6) checkCode(d); };
  const afterDob = () => { const p = birthProblem(dob); if (p) return show(p, 'err');
    if (tooYoung(dob, minAge)) return show(`${$t('app.screens.PhoneFirst.h_dob', 'You must be at least')} ${minAge}.`, 'err'); setStep('name'); };
  const afterName = () => { if (name.trim().length < 2) return show($t('app.screens.PhoneFirst.bad_name', 'Add your name'), 'err'); setStep(emailRequired ? 'email' : 'id'); };
  const afterEmail = () => { if (!/^[^@\s]+@[^@\s]+\.[a-z]{2,}$/i.test(email.trim())) return show($t('app.screens.PhoneFirst.bad_email', 'Enter a valid email'), 'err'); setStep('id'); };
  const create = () => { if (!handleFormOk(handle) || !avail?.available || !proof) return; return run(async () => {
    const r: any = await registerPhoneFirst({ handle: bareHandle(handle), name, birthDate: toIsoBirth(dob)!, phone: full, phoneProof: proof, ...(emailRequired ? { email } : {}) }).catch(e => { if (e?.status === 400 && /mobile number again/i.test(String(e.message))) setProve(true); throw e; });
    if (r.user) { me.current = { name: r.user.name ?? name, handle: r.user.handle ?? '@' + bareHandle(handle), r: null, addEmail: !!r.addEmail, older: !!(r as any).olderAccount }; setStep('done'); return; }
    setSent({ to: r.ticket.to ?? email, demoCode: r.ticket.demoCode ?? null }); setWait(r.ticket.resendIn ?? 30); setEmailCode(''); setStep('emailCode'); }); };
  const checkEmailCode = (v = emailCode) => { if (v.length !== 6) return; return run(async () => {
    try { const r: any = await verifySignup(email, { emailCode: v }); if (r.done === false) throw new Error($t('app.screens.PhoneFirst.bad_code', 'Invalid or expired code'));
      if (r.mfaTicket) { navigation.replace('SignIn', { other: true, handoff: { ident: email, mfaTicket: r.mfaTicket } }); return; }
      me.current = { name: r.user?.name ?? name, handle: r.user?.handle ?? '@' + bareHandle(handle), r }; setStep('done');
    } catch (e) { if (refusedByServer(e) || (e as any)?.status === undefined) setEmailCode(''); throw e; } }); };
  const onEmailCode = (v: string) => { const d = v.replace(/\D/g, '').slice(0, 6); setEmailCode(d); if (d.length === 6) checkEmailCode(d); };
  const resend = () => run(async () => { if (step === 'code') { const t = await phoneFirstStart(full); setSent({ to: t.to ?? full, demoCode: t.demoCode ?? null }); setWait(t.resendIn ?? 30); }
    else { const t = await resendSignupCode(email, 'email'); setSent({ to: t.to ?? email, demoCode: t.demoCode ?? null }); setWait(t.resendIn ?? 30); } });
  const back = () => { const order: Step[] = ['phone', 'code', 'dob', 'name', 'email', 'id']; if (step === 'code') return setStep('phone'); if (step === 'emailCode') return setStep('id');
    const i = order.indexOf(step); let p = order[i - 1]; if (p === 'email' && !emailRequired) p = 'name'; if (p === 'code') return;   // the number is proved: no way back into the code
    if (p) setStep(p); };

  const T1: Record<Step, string> = {
    phone: $t('app.screens.PhoneFirst.t_phone', 'Your mobile number'), code: $t('app.screens.PhoneFirst.t_code', 'Enter the code'), dob: $t('app.screens.PhoneFirst.t_dob', 'Your date of birth'),
    name: $t('app.screens.PhoneFirst.t_name', 'Your name'), email: $t('app.screens.PhoneFirst.t_email', 'Your email'), id: $t('app.screens.PhoneFirst.t_id', 'Choose your @ID'),
    emailCode: $t('app.screens.PhoneFirst.t_email_code', 'Check your email'), done: `${me.current?.handle ?? ''} ${$t('app.screens.PhoneFirst.t_done', 'is yours')}` };
  const HINT: Partial<Record<Step, string>> = {
    phone: $t('app.screens.PhoneFirst.h_phone', 'We send a 6-digit code by SMS. Works for new and existing accounts.'),
    code: sayWith($t('app.screens.PhoneFirst.h_code', 'Sent to {x}'), sent?.to ?? full),
    dob: `${$t('app.screens.PhoneFirst.h_dob', 'You must be at least')} ${minAge}. ${$t('app.screens.PhoneFirst.h_dob2', 'Not shown on your profile.')}`,
    name: $t('app.screens.PhoneFirst.h_name', 'This is how friends see you. You can change it later.'),
    email: $t('app.screens.PhoneFirst.h_email', 'For sign-in codes and getting your account back. Never shown.'),
    emailCode: sayWith($t('app.screens.PhoneFirst.h_code', 'Sent to {x}'), sent?.to ?? email),
    done: $t('app.screens.PhoneFirst.h_done2', 'Share it so friends can find you on Glow and Hush.') };
  const CTA: Record<Step, [string, () => any, boolean]> = {
    phone: [$t('app.screens.PhoneFirst.send', 'Send code'), sendCode, digits(phone).length === 10], code: [$t('app.screens.PhoneFirst.verify', 'Verify'), () => checkCode(), code.length === 6],
    dob: [$t('app.screens.PhoneFirst.next', 'Next'), afterDob, dob.length === 10], name: [$t('app.screens.PhoneFirst.next', 'Next'), afterName, name.trim().length >= 2],
    email: [$t('app.screens.PhoneFirst.next', 'Next'), afterEmail, email.trim().length >= 5], id: [emailRequired ? $t('app.screens.PhoneFirst.create', 'Create account') : $t('app.screens.PhoneFirst.go_home', 'Go to Home'), create, !!avail?.available],
    emailCode: [$t('app.screens.PhoneFirst.verify', 'Verify'), () => checkEmailCode(), emailCode.length === 6], done: [$t('app.screens.PhoneFirst.go_home', 'Go to Home'), () => goHomeAfterLogin(navigation, me.current?.r), true] };
  const [cta, go, ready] = CTA[step];
  const field = [st.input, { backgroundColor: c.surface2, color: c.ink, borderColor: focus ? c.accent : c.line, borderWidth: focus ? 2 : 1 }];
  const fp = { onFocus: () => setFocus(true), onBlur: () => setFocus(false), placeholderTextColor: c.inkSoft, keyboardAppearance: (sky && sky.mode !== 'light' ? 'dark' : 'light') as 'dark' | 'light', autoFocus: true };
  const boxes = (val: string, on: (v: string) => void) => (<>
    <CodeShake wrong={err}><CodeEntry key={step} boxes={st.boxes} value={val} onChangeText={on} {...fp} autoFocus={false} accessibilityLabel={$t('app.screens.PhoneFirst.code_label', '6-digit code')}>
      {[0, 1, 2, 3, 4, 5].map(i => { const here = val.length === i && focus; return (
        <CodeBox key={i} i={i} digit={val[i]} here={here} busy={busy} color={c.accent} style={[st.box, { backgroundColor: c.surface2, borderColor: here || val[i] ? c.accent : c.line, borderWidth: here ? 2 : 1, transform: [{ translateY: here ? -3 : 0 }] }]}>
          {val[i] ? <Text style={[st.boxT, { color: c.ink }]}>{val[i]}</Text> : null}</CodeBox>); })}
    </CodeEntry></CodeShake>
    {sent?.demoCode ? <View style={[st.demo, { backgroundColor: c.surface2, borderColor: c.line }]}><Icon name="flag" size={16} color={c.inkSoft} />
      <Text style={[st.small, { color: c.inkSoft, flex: 1 }]}>{$t('app.screens.PhoneFirst.demo', 'Demo mode. Your code is')} <Text style={{ color: c.ink, fontWeight: '800', letterSpacing: 2 }}>{sent.demoCode}</Text></Text>
      <Pressable onPress={() => on(sent.demoCode!)} accessibilityRole="button" style={[st.use, { borderColor: c.accent }]}><Text style={[st.small, { color: c.accent, fontWeight: '700' }]}>{$t('app.screens.PhoneFirst.use', 'Use')}</Text></Pressable></View> : null}
    <Pressable onPress={resend} disabled={wait > 0 || busy} accessibilityRole="button" style={st.link}><Text style={[st.small, { color: wait > 0 ? c.inkSoft : c.accent, fontWeight: '700' }]}>
      {wait > 0 ? sayWith($t('app.screens.PhoneFirst.resend_in', 'Resend in {x}'), `0:${String(wait).padStart(2, '0')}`) : $t('app.screens.PhoneFirst.resend', 'Send a new code')}</Text></Pressable>
    {step === 'code' && sent && wait <= 0 ? <Text style={[st.small, { color: c.inkSoft }]} accessibilityLiveRegion="polite">{$t('app.screens.PhoneFirst.not_arrived', "Didn't get it? Try again, or use email.")}</Text> : null}
  </>);
  return (
    <KeyboardAvoidingView style={[st.fill, { backgroundColor: c.bg }]} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      {sky?.glass ? <SkyGlassGround glass={sky.glass} base={c.bg} drift={floats} /> : null}
      <ScrollView contentContainerStyle={[st.body, wide && st.wide]} keyboardShouldPersistTaps="handled">
        {/* owner 15 Dec: on a computer the QR code comes first, beside the mobile number; phones never change */}
        {wide && qrOn && step === 'phone' ? <View style={{ width: 380 }}><QrSignIn title={$t('app.screens.PhoneFirst.qr_title', 'Sign in with your phone')}
          onIn={r => { if (r.mfaTicket) navigation.replace('SignIn', { other: true, handoff: { mfaTicket: r.mfaTicket, pin: r.method === 'pin' } }); else goHomeAfterLogin(navigation, r); }} /></View> : null}
        <View style={[{ gap: S.lg }, wide && { width: 420 }]}>
        {step !== 'done' && step !== 'phone' ? /* the first page is for sign-in too, so no step count there */ <View style={st.top}>
          {step !== 'dob' ? <Pressable onPress={back} accessibilityRole="button" accessibilityLabel={$t('app.screens.PhoneFirst.back', 'Back')} hitSlop={8} style={[st.backB, { backgroundColor: c.surface2 }]}><Icon name="back" size={18} color={c.ink} /></Pressable> : <View style={st.backB} />}
          <View style={st.dots} accessibilityLabel={`${at + 1} / ${steps.length}`}>{steps.map((k, i) => <Ev key={k} motionKey="both.signin_progress_fill" kind="slide" when={i === at} trigger={at} style={{ flex: 1 }}><View style={[st.dot, { backgroundColor: i <= at ? c.accent : c.line }]} /></Ev>)}</View>
          <Text style={[st.small, { color: c.inkSoft, minWidth: 44, textAlign: 'right' }]}>{sayWith($t('app.screens.PhoneFirst.of', '{y} of {x}'), steps.length, at + 1)}</Text>
        </View> : null}
        <DoorTop at={step === 'done' ? 1 : Math.min(0.95, (at + 0.3) / steps.length)} />
        <Fx on={titleM} kind="rise" trigger={step}><View style={{ gap: S.xs }}>
          {step === 'done' ? <LinearGradient colors={mainOf(c as any).grad as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={st.tick}><Icon name="check" size={28} color="#fff" /></LinearGradient> : null}
          <Text style={[st.h1, { color: c.ink }]} accessibilityRole="header">{T1[step]}</Text>
          {HINT[step] ? <Text style={[st.sub, { color: c.inkSoft }]}>{HINT[step]}</Text> : null}
        </View></Fx>
        <Fx on={rise} kind="rise" trigger={step}><View style={{ gap: S.md }}>
          {step === 'phone' ? <View style={st.phoneRow}><CountryCode color={c.ink} style={[st.cc, { backgroundColor: c.surface2, borderColor: c.line }]} />
            <TextInput value={spaced(digits(phone))} onChangeText={t => setPhone(digits(t))} {...fp} keyboardType="number-pad" maxLength={20 /* a pasted +91 98765 43210 fits */} placeholder="98765 43210" autoComplete="tel" textContentType="telephoneNumber"
              accessibilityLabel={$t('app.screens.PhoneFirst.t_phone', 'Your mobile number')} onSubmitEditing={sendCode} style={[field, { flex: 1, minWidth: 0 }]} /></View> : null}
          {step === 'code' ? boxes(code, onCode) : null}
          {step === 'dob' ? <Ev motionKey="both.signin_date_wheel" kind="drop"><TextInput value={dob} onChangeText={t => setDob(maskBirth(t))} {...fp} keyboardType="number-pad" maxLength={10} placeholder={$t("app.screens.PhoneFirst.dd_mm_yyyy", "DD-MM-YYYY")} accessibilityLabel={$t('app.screens.PhoneFirst.t_dob', 'Your date of birth')} onSubmitEditing={afterDob} style={field} /></Ev> : null}
          {step === 'name' ? <TextInput value={name} onChangeText={setName} {...fp} maxLength={60} autoComplete="name" placeholder={$t('app.screens.PhoneFirst.p_name', 'Your name')} accessibilityLabel={$t('app.screens.PhoneFirst.t_name', 'Your name')} onSubmitEditing={afterName} style={field} /> : null}
          {step === 'email' ? <TextInput value={email} onChangeText={setEmail} {...fp} autoCapitalize="none" keyboardType="email-address" autoComplete="email" maxLength={200} placeholder={$t("app.screens.PhoneFirst.you_example_com", "you@example.com")} accessibilityLabel={$t('app.screens.PhoneFirst.t_email', 'Your email')} onSubmitEditing={afterEmail} style={field} /> : null}
          {step === 'id' ? <Ev motionKey="both.signin_id_card_tilt" kind="fan"><HandlePicker value={handle} onChange={setHandle} onState={setAvail} look={look} autoFocus /></Ev> : null}
          {step === 'emailCode' ? boxes(emailCode, onEmailCode) : null}
          {err && step !== 'done' ? <Text accessibilityRole="alert" style={[st.small, { color: c.danger, marginTop: 6 }]}>{err}</Text> : null}
          {prove ? <Pressable onPress={() => { setCode(''); setWait(0); setStep('phone'); }} accessibilityRole="button" style={st.link}><Text style={[st.small, { color: c.accent, fontWeight: '700' }]}>{$t('app.screens.PhoneFirst.prove', 'Get a new code. Your details stay filled in.')}</Text></Pressable> : null}
          {step === 'done' && me.current ? <ShareProfileCard name={me.current.name} handle={me.current.handle} onForward={() => navigation.reset({ index: 1, routes: [{ name: 'Main' }, { name: 'ShareToChat', params: { type: 'profile', id: me.current!.handle, title: me.current!.name } }] })} onDone={m => show(m)} /> : null}
        </View></Fx>
        <Pressable onPress={go} disabled={busy || !ready} onPressIn={() => setDown(true)} onPressOut={() => setDown(false)} onHoverIn={() => setHover('cta')} onHoverOut={() => setHover(null)} accessibilityRole="button" accessibilityState={{ disabled: busy || !ready }}
          style={{ marginTop: S.sm, opacity: busy ? 0.7 : 1, transform: [{ scale: press && down ? 0.97 : hover === 'cta' && ready ? 1.02 : 1 }] }}>
          {/* vibeloop9 phone check: a switched-off button is a flat quiet pill (not a dimmed gradient), and the label uses the colour made for the gradient */}
          {ready || busy ? <LinearGradient colors={mainOf(c as any).grad as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }} style={st.cta}><Text style={[st.ctaT, { color: mainOf(c as any).ink }]}>{busy ? (step === 'phone' ? $t('app.screens.NewSignIn.sending', 'Sending…') : $t('app.screens.PhoneFirst.wait', 'One moment…')) : cta}</Text></LinearGradient>
            : <View style={[st.cta, { backgroundColor: c.surface2, borderWidth: 1, borderColor: c.line }]}><Text style={[st.ctaT, { color: c.inkSoft }]}>{cta}</Text></View>}</Pressable>
        {step === 'done' && me.current?.older ? <Text style={[st.small, { color: c.inkSoft, marginTop: 10, textAlign: 'center' }]}>{$t('app.screens.PhoneFirst.older', 'This number had an older LoopVib account. If it was yours, ask Support to get it back.')}</Text> : null}
        {step === 'done' && me.current?.addEmail ? <Pressable onPress={() => navigation.reset({ index: 1, routes: [{ name: 'Main' }, { name: 'ChangeEmail' }] })} accessibilityRole="button" style={st.link}>
          <Text style={[st.small, { color: c.accent, fontWeight: '700', textAlign: 'center' }]}>{$t('app.screens.PhoneFirst.add_email', 'Add an email now, so you can get back in if you lose your number')}</Text></Pressable> : null}
        {step === 'phone' && shutLine ? <Text style={[st.small, { color: c.inkSoft }]} accessibilityLiveRegion="polite">{shutLine}</Text> : null}
        {step === 'phone' ? <Pressable onPress={() => navigation.replace('SignIn', { other: true })} accessibilityRole="button" style={st.link}><Text style={[st.small, { color: c.accent, fontWeight: '700' }]}>{$t('app.screens.PhoneFirst.other', 'Use email, @ID or a passkey instead')}</Text></Pressable> : null}
        {step === 'phone' ? <SignInPromo /> : null}
        </View>
      </ScrollView>
      {toast}
    </KeyboardAvoidingView>
  );
}

const st = liveSheet(() => StyleSheet.create({
  fill: { flex: 1 },
  body: { flexGrow: 1, padding: S.xl, paddingTop: S.xl * 2, gap: S.lg, maxWidth: 520, width: '100%', alignSelf: 'center' },
  wide: { flexDirection: 'row', justifyContent: 'center', alignItems: 'center', gap: S.xl * 2, maxWidth: 1080 },
  top: { flexDirection: 'row', alignItems: 'center', gap: S.md },
  backB: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center' },
  dots: { flex: 1, flexDirection: 'row', gap: 5 },
  dot: { height: 4, borderRadius: 4 },
  h1: { fontSize: vfs(28), lineHeight: 36, fontWeight: '800' },
  sub: { fontSize: vfs(15), lineHeight: 22 },
  small: { fontSize: vfs(13), lineHeight: 18 },
  input: { borderRadius: R.md, paddingHorizontal: S.md, minHeight: 52, paddingVertical: 0, fontSize: vfs(18), fontWeight: '600' },
  phoneRow: { flexDirection: 'row', gap: S.sm },
  cc: { minHeight: 52, paddingHorizontal: S.md, borderRadius: R.md, borderWidth: 1 },
  boxes: { flexDirection: 'row', gap: S.sm },
  box: { flex: 1, height: 56, borderRadius: R.md, alignItems: 'center', justifyContent: 'center' },
  boxT: { fontSize: vfs(22), fontWeight: '800' },
  demo: { flexDirection: 'row', alignItems: 'center', gap: S.sm, padding: S.md, borderRadius: R.md, borderWidth: 1 },
  use: { borderWidth: 1, borderRadius: 999, paddingHorizontal: S.md, minHeight: 44, alignItems: 'center', justifyContent: 'center' },
  link: { alignItems: 'center', justifyContent: 'center', minHeight: 44 },
  cta: { minHeight: 54, borderRadius: 999, alignItems: 'center', justifyContent: 'center' },
  ctaT: { fontSize: vfs(16), fontWeight: '800' },
  tick: { width: 56, height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center', marginBottom: S.sm },
}));
