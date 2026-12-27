import { DoorTop } from '../components/DoorTop';
import { sayWith } from '../lib/sayWith';
import { vfs, vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { joinWaits } from '../lib/joinMine';
import { refusedByServer } from '../lib/retryId';
import { SignInPromo } from '../components/SignInPromo';
import { liveSheet } from '../theme/liveSheet';
import { noGreen } from '../theme/skylineTheme';   // R190: no green under Skyline
import { authLook, authLayout, authPanel } from '../theme/authLook';
import { isDark } from '../theme/appearance';
import { design } from '../theme/designs';
import { t as $t } from '../lib/config';
import { profileLink } from '../lib/links';
import { birthProblem, toIsoBirth, maskBirth } from '../lib/birthDate';
import { signupRefusal } from '../lib/ageRefusal';
import { Fx, useMotion } from '../lib/motion';
import { Ev } from '../lib/motionEvent';
import React, { useEffect, useRef, useState } from 'react';
import NewSignIn from './NewSignIn';
import PhoneFirst from './PhoneFirst';
import { MadeBy } from '../components/MadeBy';
import { View, Text, StyleSheet, Pressable, TextInput, Platform } from 'react-native';
import { CodeEntry } from '../components/CodeEntry';
import { CodeBox, CodeShake } from '../components/CodeBox';
import { CountryCode } from '../components/CountryCode';
import { keepIdent, showsCode } from '../lib/signIdent';
import { LinearGradient } from 'expo-linear-gradient';
import { C, R, S, T } from '../theme/tokens';
import { Screen, Btn, Field, Card, useToast, Tag, IconBtn } from '../components/UI';
import { Tagline } from '../components/Tagline';
import { Icon } from '../components/Icon';
import { VibeMoji } from '../components/VibeMoji';
import { CinemaLayer, CinemaBob, CinemaTabs } from '../components/SignInCinema';
import { BubbleMoji } from '../chat/BubbleMojiView';
import { useSession, call, MAX_ACCOUNTS } from '../lib/api';
import { passkeysHere } from '../lib/passkeys';
import { passkeyError } from '../lib/passkeyWire';
import { requestOtp, signIn, signInPasskey, register, verifyOtp, verifyMfa, OtpTicket, verifySignup, resendSignupCode, deviceCodeLogin, startDeviceApprove, pollDeviceApprove } from '../lib/sync';
import { QrSignIn } from '../components/QrSignIn';
import { PhoneField, validPhone, digitsOf } from '../components/PhoneField';
import { ChooseAccount } from '../components/ChooseAccount';
import { useStore } from '../store/useStore';
import { useConfig, useLimit, useAccess } from '../lib/config';
import { ApiError } from '../lib/api';
import { useSkyline } from '../theme/skylineHooks';
import { SkyGlassGround } from '../components/SkyGlassGround';

const HANDLE_RE = /^[a-z0-9._]{3,20}$/;
export const handleProblem = (h: string) => {
  const b = h.replace(/^@/, '').toLowerCase();
  if (!b) return 'Choose your @ID';
  if (!HANDLE_RE.test(b)) return '3–20 characters: a–z, 0–9, dot or underscore';
  return null;
};

export function SignInLegacy({ navigation, route }: any) {
  const moOk = useMotion('both.otp_success'); const [unlocked, setUnlocked] = useState(false);
  const sess = useSession(); const adding = !!route?.params?.add;
  const sky = useSkyline('glow'); const [hov, setHov] = useState<string | null>(null); const cinema = useConfig(c => (c.cfg.features as any).signinCinema === true); const [heroHot, setHeroHot] = useState(false); const drift = useMotion('both.signin_floats');   // R190: Skyline look on the full sign-in and sign-up
  const [mfaPin, setMfaPin] = useState(!!route?.params?.handoff?.pin);   // R163: the second step is the two-step PIN, not an authenticator
  // the new sign-in's "Create an account" opens the full sign-up here (tab 'up')
  const [tab, setTab] = useState<'in' | 'up'>(route?.params?.tab === 'up' ? 'up' : 'in'); const hand = route?.params?.handoff as { ident?: string; phoneTicket?: string; mfaTicket?: string; pin?: boolean } | undefined;   // R190: the new sign-in passes its verified step here, so the code is never asked twice
  const [step, setStep] = useState<'id' | 'code' | 'mfa' | 'verify2' | 'device' | 'password' | 'account'>(hand?.phoneTicket ? 'account' : hand?.mfaTicket ? 'mfa' : 'id'); const [phoneTicket, setPhoneTicket] = useState(hand?.phoneTicket ?? ''); const [pw, setPw] = useState(''); const [mfaTicket, setMfaTicket] = useState(hand?.mfaTicket ?? ''); const [mfaCode, setMfaCode] = useState('');
  const [avail, setAvail] = useState<{ h: string; available: boolean; reason: string | null } | null>(null);
  const [ident, setIdent] = useState<string>(route?.params?.handoff?.ident ?? ''); const [handle, setHandle] = useState(''); const [name, setName] = useState(''); const [email, setEmail] = useState(''); const [dob, setDob] = useState(''); const [phone, setPhone] = useState('');
  // EM-17-008: ask the server whether the @ID is free (debounced; format errors are caught locally first)
  useEffect(() => { const h = handle.replace(/^@/, ''); if (!h || handleProblem(handle)) return; const t = setTimeout(() => call<any>('GET', `/handles/check?h=${encodeURIComponent(h)}`).then(r => setAvail({ h: handle, ...r })).catch(() => setAvail(null)), 400); return () => clearTimeout(t); }, [handle]);
  // #137 sign-up verifies both: separate codes, tickets and resend timers for email and SMS
  // device sign-in: code from a signed-in device, or approve there (no SMS/email)
  const pf = useConfig(x => (x.cfg.features as any)?.phoneFirstSignup === true);
  const [dMode, setDMode] = useState<'code' | 'approve' | 'qr'>('code'); const qrOn = useConfig(x => (x.cfg.features as any).qrPair === true); /* owner 12 Dec (e): QR from your phone (OFF) */ const [dHandle, setDHandle] = useState(''); const [dCode, setDCode] = useState(''); const [approve, setApprove] = useState<{ requestId: string; secret: string; until: number; state: string; qr?: string } | null>(null);
  const [two, setTwo] = useState<{ email: any; phone: any } | null>(null); const [eCode, setECode] = useState(''); const [pCode, setPCode] = useState(''); const [done2, setDone2] = useState({ email: false, phone: false }); const [eWait, setEWait] = useState(0); const [pWait, setPWait] = useState(0);
  const [ticket, setTicket] = useState<OtpTicket | null>(null); const [code, setCode] = useState(''); const [busy, setBusy] = useState(false); const [wait, setWait] = useState(0); const [refused, setRefused] = useState<string | null>(null);
  const [url, setUrl] = useState(sess.apiUrl); const [showUrl, setShowUrl] = useState(false); const [ping, setPing] = useState<string | null>(null);
  const { toast, show: say } = useToast(); const [why, setWhy] = useState('');
  // the reason also stays on the page: a toast is gone in a moment and can sit behind the keyboard
  const show = (m: string, k?: 'ok' | 'err') => { setWhy(k === 'err' ? m : ''); say(m, k); };
  useEffect(() => { setWhy(''); }, [step, tab]);
  const whyLine = why && !refused ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{why}</Text> : null;
  useEffect(() => { if (!wait) return; const t = setTimeout(() => setWait(w => w - 1), 1000); return () => clearTimeout(t); }, [wait]);
  useEffect(() => { if (!eWait && !pWait) return; const t = setTimeout(() => { setEWait(w => Math.max(0, w - 1)); setPWait(w => Math.max(0, w - 1)); }, 1000); return () => clearTimeout(t); }, [eWait, pWait]);
  const maxAcc = Math.min(MAX_ACCOUNTS, useLimit('maxAccounts', MAX_ACCOUNTS)); const resendSec = useLimit('otpResendSec', 0); const signupOpen = useAccess()?.signupOpen !== false; const safety = useConfig(s => (s.cfg as any).safety);
  useEffect(() => { if (!signupOpen && tab === 'up') setTab('in'); }, [signupOpen, tab]);
  const full = !adding ? false : sess.accounts.length >= maxAcc;
  const identifier = tab === 'up' ? '@' + handle.replace(/^@/, '').toLowerCase() : ident.trim();

  const send = async () => {
    sess.setApiUrl(url);
    if (tab === 'up') { const hp = handleProblem(handle); if (hp) return show(hp, 'err'); if (name.trim().length < 2) return show($t('app.screens.SignIn.add_your_display_name', 'Add your display name'), 'err'); { const bp = birthProblem(dob); if (bp) return show(bp, 'err'); } if (!/^\S+@\S+\.\S+$/.test(email)) return show($t('app.screens.SignIn.add_an_email_for_codes_recover', 'Add an email for codes & recovery'), 'err'); }
    if (tab === 'up' && !validPhone(phone)) return show($t('app.screens.SignIn.add_your_10_digit_mobile_numbe', 'Add your 10-digit mobile number'), 'err');
    else if (tab === 'in' && ident.trim().length < 3) return show($t('app.screens.SignIn.enter_your_phone_number_email_', 'Enter your phone number, email or @ID'), 'err');
    setBusy(true); setRefused(null);
    try {
      if (tab === 'up') {
        const t = await register(handle, name, email, (dob && toIsoBirth(dob)) || undefined, '+91' + digitsOf(phone));
        if (t.phone && t.email) { setTwo({ email: t.email, phone: t.phone }); setECode(''); setPCode(''); setDone2({ email: false, phone: false }); setEWait(30); setPWait(30); setStep('verify2'); return; }
        setTicket(t); setStep('code'); setCode(''); setWait(Math.max(30, resendSec)); return;
      }
      const t = await requestOtp(ident); setTicket(t); setStep('code'); setCode(''); setWait(Math.max(30, resendSec)); }
    catch (e: any) { if (tab === 'up') { const no = signupRefusal(e); if (no) { setRefused(no); return; } } show(e.message, 'err'); if (e instanceof ApiError && e.status === 429) setWait(Math.max(e.retryAfter ?? 60, resendSec, 1)); } finally { setBusy(false); }
  };
  const verify = async (c = code) => {
    if (c.length !== 6) return;
    setBusy(true);
    try {
      const r = await verifyOtp(identifier, c);
      if ('phoneTicket' in r) { setPhoneTicket(r.phoneTicket); setStep('account'); return; }   // R153: several accounts on this number
      if (r.mfaTicket) { setMfaTicket(r.mfaTicket); setMfaPin((r as any).method === 'pin'); setMfaCode(''); setStep('mfa'); return; }
      if (moOk) { setUnlocked(true); setTimeout(() => goHome(r), 450); } else goHome(r);   // both.otp_success: lock opens, then home
    }
    catch (e: any) { show(e.message, 'err'); if (refusedByServer(e)) setCode(''); } finally { setBusy(false); }
  };
  // #137 sign-up: verify whichever codes are filled; the account becomes active when both email and phone are done
  const verifyBoth = async (ec = eCode, pc = pCode) => {
    const codes: any = {}; if (!done2.email && ec.length === 6) codes.emailCode = ec; if (!done2.phone && pc.length === 6) codes.phoneCode = pc;
    if (!Object.keys(codes).length) return;
    setBusy(true); let in_ = false;
    try {
      const r: any = await verifySignup(email, codes);
      if (r.done === false) { setDone2({ email: r.emailVerified, phone: r.phoneVerified }); show(r.emailVerified && !r.phoneVerified ? $t('app.screens.SignIn.email_ok', 'Email verified — now the SMS code') : $t('app.screens.SignIn.phone_ok', 'Phone verified — now the email code')); return; }
      if (r.mfaTicket) { setMfaTicket(r.mfaTicket); setMfaPin((r as any).method === 'pin'); setStep('mfa'); return; }
      setDone2({ email: true, phone: true }); in_ = true; await goHome(r);      // signed in: the codes are used up, so the button stays off while Home opens (a second tap sent a used code)
    } catch (e: any) { show(e.message, 'err'); } finally { if (!in_) setBusy(false); }
  };
  const resend2 = async (ch: 'email' | 'sms') => {
    try { const t = await resendSignupCode(email, ch); setTwo(x => x ? (ch === 'sms' ? { ...x, phone: t } : { ...x, email: t }) : x); ch === 'sms' ? setPWait(t.resendIn ?? 30) : setEWait(t.resendIn ?? 30); show($t('app.screens.SignIn.new_code_sent', 'New code sent')); }
    catch (e: any) { show(e.message, 'err'); if (e?.retryAfter) ch === 'sms' ? setPWait(e.retryAfter) : setEWait(e.retryAfter); }
  };
  // Only accounts that have a password (there is no way to set one in the app); two-factor is still asked
  const withPassword = async () => {
    if (busy || ident.trim().length < 3 || !pw) return;
    sess.setApiUrl(url); setBusy(true);
    try { const r: any = await signIn(ident.trim(), pw); setPw(''); if (r.mfaTicket) { setMfaTicket(r.mfaTicket); setMfaPin((r as any).method === 'pin'); setMfaCode(''); setStep('mfa'); return; } goHome(r); }
    catch (e: any) { if (refusedByServer(e)) setPw(''); show(e.message, 'err'); } finally { setBusy(false); }
  };
  const passkeyOn = useConfig(s => (s.cfg.features as any).passkeys === true) && passkeysHere();
  const withPasskey = async () => {
    if (busy) return; sess.setApiUrl(url); setBusy(true);
    try { const r: any = await signInPasskey(); if (r.mfaTicket) { setMfaTicket(r.mfaTicket); setMfaPin((r as any).method === 'pin'); setMfaCode(''); setStep('mfa'); return; } goHome(r); }
    catch (e: any) { const m = passkeyError(e); if (m) show(m, 'err'); } finally { setBusy(false); }
  };
  const deviceCode = async () => {
    if (dHandle.trim().length < 2 || dCode.length !== 6) return;
    setBusy(true);
    try { const r = await deviceCodeLogin(dHandle.startsWith('@') ? dHandle : '@' + dHandle, dCode); if (r.mfaTicket) { setMfaTicket(r.mfaTicket); setMfaPin((r as any).method === 'pin'); setStep('mfa'); return; } goHome(r); }
    catch (e: any) { show(e.message, 'err'); if (refusedByServer(e)) setDCode(''); } finally { setBusy(false); }
  };
  const startApprove = async () => {
    if (dHandle.trim().length < 2) return show($t('app.screens.SignIn.enter_your_id', 'Enter your @ID'), 'err');
    setBusy(true);
    try { const a = await startDeviceApprove(dHandle.startsWith('@') ? dHandle : '@' + dHandle); setApprove({ requestId: a.requestId, secret: a.secret, until: Date.now() + a.expiresIn * 1000, state: 'pending' }); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  useEffect(() => {
    if (!approve || approve.state !== 'pending') return;
    const t = setInterval(async () => {
      if (Date.now() > approve.until) { setApprove(a => a && { ...a, state: 'expired' }); return; }
      try { const r: any = await pollDeviceApprove(approve.requestId, approve.secret);
        if (r.user || r.mfaTicket) { clearInterval(t); setApprove(null); if (r.mfaTicket) { setMfaTicket(r.mfaTicket); setMfaPin((r as any).method === 'pin'); setStep('mfa'); } else goHome(r); }
        else if (r.status && r.status !== 'pending') setApprove(a => a && { ...a, state: r.status });
      } catch (e: any) { if (refusedByServer(e)) { setApprove(a => a && { ...a, state: 'error' }); show(e.message, 'err'); } }      // no internet for a moment: ask again in 3 seconds, until the request runs out
    }, 3000);
    return () => clearInterval(t);
  }, [approve?.requestId, approve?.state]);
  const goHome = async (r?: any) => {
    if (await joinWaits(true)) return navigation.reset({ index: 0, routes: [{ name: 'JoinFee' }] });   // joining fee (OFF): only where a switch is on does this ask
    // signed back in during a deletion grace period → show the keep-my-account screen first
    const del = await call<any>('GET', '/me/deletion').catch(() => null);
    const home = { name: useSession.getState().module === 'chat' ? 'ChatMain' : 'Main' };
    // VibeReach U1: a brand-new account goes straight into Get started (interests → people), unless onboarding v2 is off or done
    const ob = !del?.scheduled && tab === 'up' && useConfig.getState().cfg.features.onboardingV2 !== false ? await call<any>('GET', '/onboarding').catch(() => null) : null;
    // #137: members without a verified phone are asked to add one (skippable unless the admin requires it)
    const phoneAsk = r?.needsPhone && !del?.scheduled && tab === 'in' ? [{ name: 'AddPhone', params: { fromLogin: true, required: !!r.requirePhone } }] : [];
    const routes = del?.scheduled ? [home, { name: 'DeleteAccount' }] : ob && !ob.done ? [home, { name: 'GetStarted' }] : [home, ...phoneAsk];
    navigation.reset({ index: routes.length - 1, routes });
  };
  const verify2 = async () => {
    const c = mfaCode.trim(); if (c.replace(/-/g, '').length !== 6 && c.replace(/-/g, '').length !== 16) return show($t('app.screens.SignIn.enter_the_6_digit_code_or_a_re', 'Enter the 6-digit code or a recovery code'), 'err');
    setBusy(true);
    try { await verifyMfa(mfaTicket, c); goHome(); }
    catch (e: any) { show(e.message, 'err'); if (refusedByServer(e)) setMfaCode(''); if (e instanceof ApiError && e.status === 401) setStep('id'); } finally { setBusy(false); }
  };
  const test = async () => { sess.setApiUrl(url); setPing('…'); try { const h = await call<any>('GET', '/health'); setPing(h.ok ? 'Connected' : 'Unhealthy'); } catch (e: any) { setPing(e.message); } };

  const one = !!sky && pf;   // owner 15 Dec: one sign-in design; the banner stays only while phone-first is off
  return (
    <View style={{ flex: 1 }}>
      <Screen background={sky?.glass ? <SkyGlassGround glass={sky.glass} base={sky.c.bg} drift={drift} /> : undefined}>
        <Tagline place="signin" style={{ marginBottom: S.sm }} />
        {sky && tab === 'up' ? <View style={{ flexDirection: 'row', gap: 6, marginBottom: 12 }} accessibilityLabel={`${$t("app.screens.SignIn.step", "Step")} ${step === 'id' ? 1 : step === 'account' ? 3 : 2} ${$t("app.screens.SignIn.of", "of")} 3`}>
          {[0, 1, 2].map(k => <View key={k} style={{ flex: 1, height: 5, borderRadius: 3, backgroundColor: k <= (step === 'id' ? 0 : step === 'account' ? 2 : 1) ? sky.c.accent : sky.c.surface2 }} />)}</View> : null}
        {adding ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginBottom: 12 }}><IconBtn name="back" label={$t("app.screens.SignIn.back", "Back")} onPress={() => navigation.goBack()} /><Text style={T.h3}>{$t("app.screens.SignIn.add_account", "Add account (")}{sess.accounts.length}/{maxAcc})</Text></View> : null}
        {one ? <DoorTop at={step === 'id' ? 0.3 : 0.7} style={{ marginTop: S.md }} /> : null}
        {one ? <View style={{ gap: S.xs, marginTop: S.lg }}>{/* the same plain heading as the first page (PhoneFirst) */}
          {step === 'id' && !adding && !hand ? <Pressable onPress={() => navigation.replace('SignIn')} accessibilityRole="button" style={s.link}><Text style={[T.small, { color: sky!.c.accent, fontWeight: '700' }]}>{$t('app.screens.SignIn.use_number', 'Use your mobile number')}</Text></Pressable> : null}
          <Text style={[s.h, { color: sky!.c.ink, marginTop: 0, fontWeight: '800', letterSpacing: 0 }]} accessibilityRole="header">{step === 'mfa' ? $t('app.screens.SignIn.one_more_step', 'One more step') : step === 'device' ? $t('app.screens.SignIn.use_other_device', 'Use your other device') : step === 'verify2' ? $t('app.screens.SignIn.verify_both', 'Verify email & phone') : step === 'code' ? $t('app.screens.SignIn.check_code', 'Check your code') : tab === 'in' ? $t('app.screens.SignIn.in_with_id', 'Sign in with your @ID') : $t('app.screens.SignIn.claim_id', 'Claim your @ID')}</Text>
          <Text style={[s.p, { color: sky!.c.inkSoft }]}>{step === 'verify2' ? $t('app.screens.SignIn.two_codes', 'Two quick codes and you’re in.') : step === 'id' && tab === 'up' ? $t('app.screens.SignIn.pick_id', 'Pick an @ID. You’ll verify your email and phone.') : $t('app.screens.SignIn.in_with_any', 'Sign in with your phone, email or @ID.')}</Text>
        </View> : <Ev motionKey="both.signin_bg" kind="rise"><Pressable disabled={!cinema} accessible={false} onHoverIn={() => setHeroHot(true)} onHoverOut={() => setHeroHot(false)} style={{ cursor: 'auto' } as any}><LinearGradient colors={(sky ? sky.c.gradient : authLook(design()).hero) as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[s.hero, { borderRadius: authLook(design()).heroRadius }, authLayout(design()).lift ? { paddingBottom: vsp(22) + authLayout(design()).lift } : null, cinema ? { overflow: 'hidden' } : null]}>
          {cinema ? <CinemaLayer hot={heroHot} /> : null}
          {authLook(design()).kicker ? <Text style={{ color: '#fff', fontWeight: '800', letterSpacing: 3, fontSize: vfs(13), marginBottom: authLook(design()).moji ? 12 : 0 }}>{$t("app.screens.SignIn.loopvib", "LOOPVIB")}</Text> : null}{authLook(design()).moji ? <View style={{ flexDirection: 'row', gap: 4, alignSelf: authLook(design()).align === 'center' ? 'center' : 'flex-start' }}>{cinema ? <><CinemaBob i={0} hot={heroHot}><VibeMoji id={7} size={42} /></CinemaBob><CinemaBob i={1} hot={heroHot}><BubbleMoji id={17} size={42} /></CinemaBob><CinemaBob i={2} hot={heroHot}><VibeMoji id={3} size={42} /></CinemaBob><CinemaBob i={3} hot={heroHot}><BubbleMoji id={88} size={42} /></CinemaBob></> : <><VibeMoji id={7} size={42} /><BubbleMoji id={17} size={42} /><VibeMoji id={3} size={42} /><BubbleMoji id={88} size={42} /></>}</View> : null}
          <Ev key={step} motionKey="both.signin_title_rise" kind="rise"><Text style={[s.h, { textAlign: authLook(design()).align }]}>{step === 'mfa' ? $t('app.screens.SignIn.one_more_step', 'One more step') : step === 'device' ? $t('app.screens.SignIn.use_other_device', 'Use your other device') : step === 'verify2' ? $t('app.screens.SignIn.verify_both', 'Verify email & phone') : step === 'code' ? $t('app.screens.SignIn.check_code', 'Check your code') : tab === 'in' ? $t('app.screens.SignIn.in_with_id', 'Sign in with your @ID') : $t('app.screens.SignIn.claim_id', 'Claim your @ID')}</Text></Ev>
          <Text style={[s.p, { textAlign: authLook(design()).align }]}>{step === 'verify2' ? $t('app.screens.SignIn.two_codes', 'Two quick codes and you’re in.') : step === 'id' && tab === 'up' ? $t('app.screens.SignIn.pick_id', 'Pick an @ID. You’ll verify your email and phone.') : $t('app.screens.SignIn.in_with_any', 'Sign in with your phone, email or @ID.')}</Text>
          {cinema && step === 'id' ? <CinemaTabs tab={tab} signupOpen={signupOpen} onTab={setTab} /> : null}
        </LinearGradient></Pressable></Ev>}
        <View style={one ? undefined : authPanel(design(), isDark(), C.surface)}>
        {full ? <Card style={{ marginTop: S.lg }}><Text style={T.h3}>{sayWith($t('app.screens.SignIn.of_x', "{y} of {x} accounts used"), maxAcc, maxAcc)}</Text><Text style={T.small}>{$t("app.screens.SignIn.remove_an_account_from_me_accounts_befor", "Remove an account from Me → Accounts before adding another.")}</Text></Card> : step === 'account' ? <ChooseAccount ticket={phoneTicket} say={show} onEnd={() => { setPhoneTicket(''); setCode(''); setStep('id'); }} onIn={r => { if (r.mfaTicket) { setMfaTicket(r.mfaTicket); setMfaPin((r as any).method === 'pin'); setMfaCode(''); setStep('mfa'); } else goHome(r); }} /> : step === 'mfa' ? (<>
          <Text style={[T.body, { marginTop: S.lg }]}>{$t("app.screens.SignIn.two_factor_is_on_for", "Two-factor is on for")} <Text style={{ fontWeight: '700', color: C.ink }}>{identifier}</Text>. {mfaPin ? $t("app.screens.SignIn.enter_two_step_pin", "Enter your six-digit two-step PIN.") : 'Enter the 6-digit code from your authenticator app, or one of your recovery codes.'}</Text>
          <Field label={$t("app.screens.SignIn.authenticator_or_recovery_code", "Authenticator or recovery code")} value={mfaCode} onChangeText={t => setMfaCode(t.replace(/[^0-9a-fA-F-]/g, '').slice(0, 19))} autoCapitalize="none" autoCorrect={false} autoComplete="one-time-code" returnKeyType="go" onSubmitEditing={() => { if (!busy) verify2(); }} keyboardType="default" placeholder="123456 or abcd-ef12-…" />
          <Btn title={busy ? $t('app.screens.NewSignIn.checking', 'Checking…') : $t('app.screens.SignIn.verify_in', 'Verify & sign in')} icon="lock" disabled={busy} onPress={verify2} style={{ marginTop: S.md }} />
          <Pressable onPress={() => setStep('id')} style={{ marginTop: 14, minHeight: 44, justifyContent: 'center' }} hitSlop={8} accessibilityRole="button"><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.SignIn.start_over", "Start over")}</Text></Pressable>
          <Text style={[T.small, { marginTop: 10 }]}>{$t("app.screens.SignIn.lost_your_phone_and_your_recovery_codes_", "Lost your phone and your recovery codes? Contact support from the help page — staff can reset two-factor after checking it's you.")}</Text>
        </>) : step === 'id' ? (<>
          {cinema ? <View style={{ height: S.lg }} /> : <Ev motionKey="both.signin_tabs_slide" kind="slide" trigger={tab}><View style={{ flexDirection: 'row', gap: 8, marginVertical: S.lg }}>
            {(signupOpen ? (['in', 'up'] as const) : (['in'] as const)).map(m => <Pressable key={m} onPress={() => setTab(m)} onHoverIn={() => setHov(m)} onHoverOut={() => setHov(h => (h === m ? null : h))} style={[s.seg, authLayout(design()).seg, tab === m && s.segOn, sky && hov === m ? { transform: [{ translateY: -2 }], borderColor: sky.c.accent } : null]} accessibilityRole="tab" accessibilityState={{ selected: tab === m }} aria-selected={tab === m}><Text style={{ fontWeight: '700', color: tab === m ? '#fff' : C.ink }}>{m === 'in' ? $t('app.screens.SignIn.sign_in', 'Sign in') : $t('app.screens.SignIn.create_account', 'Create account')}</Text></Pressable>)}
          </View></Ev>}
          <Ev key={tab} motionKey="both.signin_fields_rise" kind="rise">{tab === 'in' ? (
            <View><Field label={$t("app.screens.SignIn.phone_number_email_or_id", "Phone number, email or @ID")} value={ident} onChangeText={v => setIdent(keepIdent(v))} autoCapitalize="none" autoCorrect={false} placeholder="98765 43210" style={showsCode(ident) ? { paddingLeft: 86 } : undefined} autoComplete="username" returnKeyType="send" onSubmitEditing={() => { if (!busy && wait <= 0) send(); }} />{showsCode(ident) ? <View pointerEvents="none" style={{ position: 'absolute', left: 1, bottom: sky ? sky.space.md : S.md }}><CountryCode color={sky ? sky.c.ink : C.ink} /></View> : null}</View>
          ) : (<>
            <Field label={$t("app.screens.SignIn.your_id_public_username", "Your @ID (public username)")} value={handle} onChangeText={t => setHandle(t.replace(/\s/g, '').toLowerCase())} autoCapitalize="none" autoCorrect={false} placeholder="@yourname" />
            <Ev motionKey="glow.r72_profile_creator_handle_available_tick" kind="pop" when={!!handle && avail?.h === handle && avail.available}><Ev motionKey="glow.r72_profile_creator_handle_taken_shake_soft" kind="wobble" when={!!handle && avail?.h === handle && !avail.available}><Text style={[T.small, { marginTop: -6, marginBottom: 10, color: handle && (handleProblem(handle) || avail?.available === false) ? C.danger : C.inkSoft }]} accessibilityLiveRegion="polite">{handle ? handleProblem(handle) ?? (avail?.h === handle ? (avail.available ? `✓ @${handle.replace(/^@/, '')} is free` : avail.reason) : `${profileLink(handle).replace(/^https?:\/\//, '')} — we'll confirm it's free when you sign up`) : 'Your @ID is public. Your sign-in stays private.'}</Text></Ev></Ev>
            <Field label={$t("app.screens.SignIn.display_name", "Display name")} value={name} onChangeText={setName} placeholder={$t("app.screens.SignIn.your_name", "Your name")} />
            <Field label={`${$t('app.screens.SignIn.dob_label', 'Date of birth (DD-MM-YYYY). You must be at least')} ${Math.max(18, safety?.minAge ?? 18)}`} value={dob} onChangeText={t => setDob(maskBirth(t))} keyboardType="number-pad" placeholder="21-08-2004" />
            <Field label={$t("app.screens.SignIn.email_for_codes_recovery_never_shown", "Email (for codes & recovery — never shown)")} value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" placeholder={$t("app.screens.SignIn.you_example_com", "you@example.com")} />
            <PhoneField value={phone} onChange={setPhone} label={$t("app.screens.SignIn.mobile_number_verified_by_sms_never_show", "Mobile number (verified by SMS — never shown)")} />
          </>)}</Ev>
          {refused ? <Ev motionKey="both.signin_error_shake" kind="wobble"><Text style={[T.body, { color: C.danger, marginBottom: S.sm }]} accessibilityLiveRegion="assertive">{refused}</Text></Ev> : null}
          {whyLine}
          <Btn title={busy ? $t('app.screens.NewSignIn.sending', 'Sending…') : wait ? sayWith($t('app.screens.SignIn.again_in', 'Try again in {x}'), `${wait}s`) : tab === 'up' ? $t('app.screens.SignIn.send_codes', 'Send codes') : $t('app.screens.SignIn.send_login', 'Send login code')} icon="send" disabled={busy || wait > 0} onPress={send} />
          {tab === 'in' && passkeyOn ? <Btn kind="ghost" icon="lock" title={$t("app.screens.SignIn.use_a_passkey", "Use a passkey")} disabled={busy} onPress={withPasskey} style={{ marginTop: 10 }} /> : null}
          {tab === 'in' ? <Pressable onPress={() => { setDHandle(ident.trim().startsWith('@') ? ident.trim() : ''); setStep('device'); }} accessibilityRole="button" style={{ marginTop: 12, alignItems: 'center', minHeight: 44, justifyContent: 'center' }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.SignIn.no_sms_or_email_use_my_other_device", "No SMS or email? Use my other device")}</Text></Pressable> : null}
          <Text style={[T.small, { textAlign: 'center', marginTop: 10 }]}>{tab === 'up' ? 'We verify both your email and your phone. Neither is shown on your profile.' : 'We text or email you a 6-digit code — no password.'} {sayWith($t('app.screens.SignIn.up_to_x', "Up to {x} accounts per email."), maxAcc)}</Text>
          {tab === 'in' ? <Pressable onPress={() => { setPw(''); setStep('password'); }} accessibilityRole="button" style={{ marginTop: 4, alignItems: 'center', minHeight: 44, justifyContent: 'center' }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.SignIn.sign_in_with_a_password", "Sign in with a password")}</Text></Pressable> : null}
        </>) : step === 'password' ? (<>
          <Text style={[T.small, { marginTop: S.lg, marginBottom: 8 }]}>{$t("app.screens.SignIn.only_for_accounts_that_already_have_a_pa", "Only for accounts that already have a password.")}</Text>
          <Field label={$t("app.screens.SignIn.email_or_id", "Email or @ID")} value={ident} onChangeText={setIdent} autoCapitalize="none" autoCorrect={false} autoComplete="username" />
          <Field label={$t("app.screens.SignIn.password", "Password")} value={pw} onChangeText={setPw} secureTextEntry autoCapitalize="none" autoCorrect={false} autoComplete="current-password" returnKeyType="go" onSubmitEditing={() => { if (!busy && ident.trim().length >= 3 && pw) withPassword(); }} />
          {whyLine}
          <Btn title={busy ? $t('app.screens.NewSignIn.checking', 'Checking…') : $t('app.screens.SignIn.sign_in', 'Sign in')} icon="lock" disabled={busy || ident.trim().length < 3 || !pw} onPress={withPassword} />
          <Pressable onPress={() => { setPw(''); setStep('id'); }} accessibilityRole="button" style={{ marginTop: 14, minHeight: 44, justifyContent: 'center' }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.SignIn.use_a_code_by_sms_or_email_instead", "Use a code by SMS or email instead")}</Text></Pressable>
        </>) : step === 'device' ? (<>
          <View style={{ flexDirection: 'row', gap: 8, marginVertical: S.lg }}>
            {(qrOn ? ['code', 'approve', 'qr'] as const : ['code', 'approve'] as const).map(m => <Pressable key={m} onPress={() => { setDMode(m); setApprove(null); }} style={[s.seg, authLayout(design()).seg, dMode === m && s.segOn]} accessibilityRole="tab" accessibilityState={{ selected: dMode === m }} aria-selected={dMode === m}><Text style={{ fontWeight: '700', color: dMode === m ? '#fff' : C.ink }}>{m === 'code' ? 'Enter a code' : m === 'qr' ? 'Scan a QR' : 'Approve there'}</Text></Pressable>)}
          </View>
          {dMode !== 'qr' ? <Field label={$t("app.screens.SignIn.your_id", "Your @ID")} value={dHandle} onChangeText={t => setDHandle(t.replace(/\s/g, '').toLowerCase())} autoCapitalize="none" autoCorrect={false} placeholder="@name" /> : null}
          {dMode === 'qr' ? <QrSignIn onIn={r => { if (r.mfaTicket) { setMfaTicket(r.mfaTicket); setMfaPin(r.method === 'pin'); setStep('mfa'); } else goHome(r); }} /> : dMode === 'code' ? (<>
            <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.SignIn.on_a_phone_where_you_re_signed_in_securi", "On a phone where you're signed in: Security → Sign in another device. Type the 6-digit code shown there (it changes every minute).")}</Text>
            <TextInput value={dCode} onChangeText={t => { const c = t.replace(/\D/g, '').slice(0, 6); setDCode(c); }} keyboardType="number-pad" maxLength={6} accessibilityLabel={$t("app.screens.SignIn.code_from_your_other_device", "Code from your other device")} placeholder="••••••" placeholderTextColor={C.inkSoft}
              style={{ height: 56, paddingVertical: 0, borderRadius: 16, borderWidth: 1.5, borderColor: C.line, backgroundColor: C.surface, color: C.ink, fontSize: vfs(24), letterSpacing: 10, textAlign: 'center' }} />
            <Btn title={busy ? $t('app.screens.NewSignIn.checking', 'Checking…') : $t('app.screens.SignIn.sign_in', 'Sign in')} icon="lock" disabled={busy || dCode.length !== 6 || dHandle.length < 2} onPress={deviceCode} style={{ marginTop: S.md }} />
          </>) : !approve ? (<>
            <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.SignIn.we_ll_ask_your_signed_in_phone_to_approv", "We'll ask your signed-in phone to approve this sign-in. Keep this screen open.")}</Text>
            <Btn title={busy ? $t('app.screens.NewSignIn.sending', 'Sending…') : $t('app.screens.SignIn.ask_approve', 'Send approval request')} icon="send" disabled={busy || dHandle.length < 2} onPress={startApprove} />
          </>) : (
            <Card style={{ marginTop: 4 }}>
              <Ev motionKey="both.signin_approve_radar" kind="pop" when={approve.state === 'pending'}><Text style={T.h3}>{approve.state === 'pending' ? $t('app.screens.SignIn.waiting_ok', 'Waiting for approval…') : approve.state === 'denied' ? $t('app.screens.SignIn.denied_there', 'Denied on your other device') : approve.state === 'expired' ? $t('app.screens.SignIn.ask_ran_out', 'Request expired') : $t('app.screens.SignIn.went_wrong', 'Something went wrong')}</Text></Ev>
              <Text style={[T.small, { marginTop: 4 }]}>{approve.state === 'pending' ? `${$t('app.screens.SignIn.open_there', 'Open LoopVib on your signed-in phone and tap Approve.')} ${Math.max(0, Math.round((approve.until - Date.now()) / 1000))}s` : $t('app.screens.SignIn.ask_again', 'You can send a new request.')}</Text>
              {approve.state !== 'pending' ? <Btn small kind="ghost" title={$t("app.screens.SignIn.send_a_new_request", "Send a new request")} style={{ marginTop: 8, alignSelf: 'flex-start' }} onPress={() => { setApprove(null); startApprove(); }} /> : null}
            </Card>)}
          <Pressable onPress={() => { setStep('id'); setApprove(null); }} accessibilityRole="button" style={{ marginTop: 14, minHeight: 44, justifyContent: 'center' }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.SignIn.use_a_code_by_sms_or_email_instead", "Use a code by SMS or email instead")}</Text></Pressable>
        </>) : step === 'verify2' && two ? (<>
          {([['email', 'Email code', two.email, eCode, setECode, eWait] as const, ['sms', 'SMS code', two.phone, pCode, setPCode, pWait] as const]).map(([ch, label, t, val, set, w]) => {
            const ok = ch === 'email' ? done2.email : done2.phone;
            return (
              <Card key={ch} style={{ marginTop: S.md }}>
                <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><Icon name={ch === 'email' ? 'send' : 'chat'} size={18} color={ok ? C.money : C.violet} /><Text style={[T.h3, { flex: 1 }]}>{label}</Text>{ok ? <Ev motionKey="both.signin_tick_draw" kind="stamp"><Tag label={$t("app.screens.SignIn.verified", "VERIFIED")} color={C.money} bg={C.moneySoft} /></Ev> : null}</View>
                <Text style={[T.small, { marginTop: 2 }]}>{$t("app.screens.SignIn.sent_to", "Sent to")} <Text style={{ fontWeight: '700', color: C.ink }}>{t?.to}</Text></Text>
                {!ok ? (<>
                  {t?.demoCode ? <Pressable onPress={() => { set(t.demoCode); verifyBoth(ch === 'email' ? t.demoCode : eCode, ch === 'sms' ? t.demoCode : pCode); }} accessibilityRole="button" style={[s.demo, { marginTop: 8 }]}><Icon name="flag" size={16} color={C.tangerine} /><Text style={[T.small, { flex: 1 }]}>{$t("app.screens.SignIn.demo_mode_code", "Demo mode — code")} <Text style={{ fontWeight: '700', color: C.ink, letterSpacing: 2 }}>{t.demoCode}</Text> · tap to use</Text></Pressable> : null}
                  <TextInput value={val} onChangeText={x => { const c = x.replace(/\D/g, '').slice(0, 6); set(c); if (c.length === 6) verifyBoth(ch === 'email' ? c : eCode, ch === 'sms' ? c : pCode); }} keyboardType="number-pad" maxLength={6}
                    autoComplete={ch === 'sms' && Platform.OS === 'android' ? 'sms-otp' : 'one-time-code'} textContentType="oneTimeCode" accessibilityLabel={label} placeholder="••••••" placeholderTextColor={C.inkSoft}
                    style={{ marginTop: 10, height: 52, paddingVertical: 0, borderRadius: 14, borderWidth: 1.5, borderColor: C.line, backgroundColor: C.surface, color: C.ink, fontSize: vfs(22), letterSpacing: 8, textAlign: 'center' }} />
                  <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginTop: 8 }}>
                    {ch === 'sms' && Platform.OS === 'android' ? <Text style={[T.small, { flex: 1 }]}>{$t("app.screens.SignIn.android_may_fill_this_from_the_sms", "Android may fill this from the SMS.")}</Text> : <View style={{ flex: 1 }} />}
                    <Pressable disabled={w > 0} onPress={() => resend2(ch)} accessibilityRole="button" hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }}><Text style={{ color: w ? C.inkSoft : C.violet, fontWeight: '700' }}>{w ? sayWith($t('app.screens.PhoneFirst.resend_in', 'Resend in {x}'), `${w}s`) : $t('app.screens.SignIn.resend', 'Resend')}</Text></Pressable>
                  </View>
                </>) : null}
              </Card>);
          })}
          {whyLine ? <View style={{ marginTop: S.md }}>{whyLine}</View> : null}
          <Btn title={busy ? $t('app.screens.NewSignIn.checking', 'Checking…') : $t('app.screens.SignIn.verify_create', 'Verify & create account')} icon="lock" disabled={busy || (!done2.email && eCode.length !== 6) || (!done2.phone && pCode.length !== 6)} onPress={() => verifyBoth()} style={{ marginTop: S.lg }} />
          <Text style={[T.small, { marginTop: 10 }]}>{$t("app.screens.SignIn.codes_expire_in_5_minutes_and_lock_after", "Codes expire in 5 minutes and lock after 5 wrong tries. Your account turns on when both are verified.")}</Text>
          <Pressable hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }} onPress={() => setStep('id')} accessibilityRole="button" style={{ marginTop: 12 }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.SignIn.change_details", "Change details")}</Text></Pressable>
        </>) : (<>
          <Ev motionKey="both.signin_send_code" kind="rise"><Text style={[T.body, { marginTop: S.lg }]}>{$t("app.screens.SignIn.enter_the_6_digit_code_sent_to", "Enter the 6-digit code sent to")} <Text style={{ fontWeight: '700', color: C.ink }}>{ticket?.to}</Text>{identifier.trim().startsWith('@') ? <> {$t("app.screens.SignIn.for", "for")} <Text style={{ fontWeight: '700', color: C.ink }}>{identifier}</Text></> : null}.</Text></Ev>
          {ticket?.demoCode ? (
            <View style={s.demo}><Icon name="flag" size={18} color={C.tangerine} /><View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: C.ink }}>{$t("app.screens.SignIn.demo_mode", "Demo mode —")} {ticket.channel === 'sms' ? 'SMS' : 'email'} {$t("app.screens.SignIn.isn_t_connected", "isn't connected")}</Text><Text style={T.small}>{$t("app.screens.SignIn.your_code_is", "Your code is")} <Text style={{ fontWeight: '700', color: C.ink, letterSpacing: 2 }}>{ticket.demoCode}</Text></Text></View>
              <Btn small kind="ink" title={$t("app.screens.SignIn.use", "Use")} onPress={() => { setCode(ticket.demoCode!); verify(ticket.demoCode!); }} /></View>) : null}
          <CodeShake wrong={why}><CodeEntry boxes={s.boxes} value={code} onChangeText={t => { const c = t.replace(/\D/g, '').slice(0, 6); setCode(c); if (c.length === 6) verify(c); }} accessibilityLabel={$t("app.screens.SignIn.code_input", "Code input")}>
            {Array.from({ length: 6 }).map((_, i) => <CodeBox key={i} i={i} digit={code[i]} here={code.length === i} busy={busy} color={sky ? sky.c.accent : C.violet} style={[s.box, authLayout(design()).panel && { flexShrink: 1, marginHorizontal: 2 }, code.length === i && s.boxOn, sky ? skyBox(sky, code.length === i, !!code[i]) : null]}><Text style={s.boxT}>{code[i] ?? ''}</Text></CodeBox>)}
          </CodeEntry></CodeShake>
          {unlocked ? <Fx on={moOk} kind="spin" style={{ alignItems: 'center', marginTop: S.md }}><View accessible accessibilityLabel={$t("app.screens.SignIn.verified_2", "Verified")}><Icon name="check" size={34} color={C.violet} /></View></Fx> : null}
          {whyLine}
          <Btn title={busy ? $t('app.screens.NewSignIn.checking', 'Checking…') : $t('app.screens.SignIn.verify_go', 'Verify & continue')} icon="lock" disabled={busy || code.length !== 6} onPress={() => verify()} style={{ marginTop: S.lg }} />
          <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginTop: 14 }}>
            <Pressable onPress={() => setStep('id')} style={s.link} hitSlop={8} accessibilityRole="button"><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.SignIn.change", "Change")}</Text></Pressable>
            <Pressable disabled={wait > 0} onPress={send} style={s.link} hitSlop={8} accessibilityRole="button" accessibilityState={{ disabled: wait > 0 }}><Ev motionKey="both.r72_shared_resend_code_timer" kind="pop" when={wait <= 0} trigger={wait <= 0}><Text style={{ color: wait ? C.inkSoft : C.violet, fontWeight: '700' }}>{wait ? sayWith($t('app.screens.PhoneFirst.resend_in', 'Resend in {x}'), `${wait}s`) : $t('app.screens.SignIn.resend_code', 'Resend code')}</Text></Ev></Pressable>
          </View>
          {/* 26 Dec: a number without an account gets no code, and the server says the same for every number. So this line stands for everybody and tells nothing about the number. */}
          {tab === 'in' ? <><Text style={[T.small, { marginTop: 10 }]}>{$t('app.screens.SignIn.no_code_no_account', 'No code? We only send one if this number, email or @ID has a LoopVib account. Check it, or create an account.')}</Text>
            {signupOpen ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }} onPress={() => { if (validPhone(identifier)) setPhone(digitsOf(identifier)); setTab('up'); setStep('id'); }} accessibilityRole="button" style={{ marginTop: 10 }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t('app.screens.SignIn.create_account_instead', 'Create an account')}</Text></Pressable> : null}</> : null}
          <Text style={[T.small, { marginTop: 10 }]}>{$t("app.screens.SignIn.codes_expire_in_5_minutes_and_lock_after_2", "Codes expire in 5 minutes and lock after 5 wrong tries.")}</Text>
          <Pressable hitSlop={{ top: 13, bottom: 4, left: 12, right: 12 }} onPress={() => navigation.navigate('AccountRecovery')} accessibilityRole="link" style={{ marginTop: 10 }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.SignIn.lost_access_to_your_email", "Lost access to your email?")}</Text></Pressable>
          <Pressable hitSlop={{ top: 4, bottom: 13, left: 12, right: 12 }} onPress={() => navigation.navigate('ContentHub')} accessibilityRole="link" style={{ marginTop: 10 }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.SignIn.need_help_help_centre", "Need help? Help centre")}</Text></Pressable>
        </>)}
        </View>
        {/* The API server is a developer setting: release builds always talk to the build-time server (no phishing via a swapped URL). */}
        {__DEV__ ? <Pressable onPress={() => setShowUrl(!showUrl)} style={{ marginTop: 18, minHeight: 44, flexDirection: 'row', alignItems: 'center', gap: 6 }} hitSlop={8} accessibilityRole="button" accessibilityState={{ expanded: showUrl }}><Icon name="globe" size={16} color={C.inkSoft} /><Text style={T.small}>{$t("app.screens.SignIn.server", "Server:")} {url}</Text></Pressable> : null}
        {__DEV__ && showUrl ? (
          <Card style={{ marginTop: 10 }}>
            <Field label={$t("app.screens.SignIn.api_server_url", "API server URL")} value={url} onChangeText={setUrl} autoCapitalize="none" />
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}><Btn small kind="ghost" title={$t("app.screens.SignIn.test_connection", "Test connection")} onPress={test} />{ping ? <Tag label={ping.toUpperCase()} color={ping === 'Connected' ? noGreen('#0D795C') : C.danger} bg={ping === 'Connected' ? C.mintSoft : C.dangerSoft} /> : null}</View>
          </Card>) : null}
        <MadeBy style={{ marginTop: 8 }} />
        <SignInPromo />
      </Screen>
      {toast}
    </View>
  );
}
// R190 (owner 12 Dec): Skyline code boxes: the box being typed lifts and glows, filled boxes keep the accent edge.
const skyBox = (sky: NonNullable<ReturnType<typeof useSkyline>>, active: boolean, filled: boolean) => ({
  borderRadius: sky.radius.input, backgroundColor: sky.c.surface, borderColor: active || filled ? sky.c.accent : sky.c.line, borderWidth: active ? 2 : 1,
  transform: [{ translateY: active ? -3 : 0 }], ...(active ? { shadowColor: sky.c.accent, shadowOpacity: 0.35, shadowRadius: 10, shadowOffset: { width: 0, height: 0 } } : null),
});
const s = liveSheet(() => StyleSheet.create({
  hero: { borderRadius: 30, padding: vsp(22), marginTop: 6 }, h: { color: '#fff', fontSize: vfs(28), fontWeight: '700', letterSpacing: -1, marginTop: 14 }, p: { color: 'rgba(255,255,255,0.7)', fontWeight: '600', marginTop: 4 },
  seg: { flex: 1, minHeight: 46, paddingVertical: vsp(4), borderRadius: R.pill, alignItems: 'center', justifyContent: 'center', backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }, segOn: { backgroundColor: C.night, borderColor: C.ink },
  link: { minHeight: 44, justifyContent: 'center' },
  demo: { flexDirection: 'row', alignItems: 'center', gap: 10, padding: vsp(12), borderRadius: 18, backgroundColor: C.warnSoft, borderWidth: 1, borderColor: C.line, marginTop: 14 },
  boxes: { flexDirection: 'row', justifyContent: 'space-between', marginTop: 18 },
  box: { width: 48, height: 58, borderRadius: 16, backgroundColor: C.surface, borderWidth: 1.5, borderColor: C.line, alignItems: 'center', justifyContent: 'center' }, boxOn: { borderColor: C.violet },
  boxT: { fontSize: vfs(24), fontWeight: '700', color: C.ink },
}));

// Owner order (7 Dec): the redesigned sign-in is behind features.newAuthUI (OFF by default). Everything else (sign-up, codes for
// two accounts, MFA, passkeys, device sign-in) stays in the existing screen until the owner says yes to more.
export default function SignIn(props: any) {
  const on = useConfig(c => (c.cfg.features as any)?.newAuthUI === true);   // the flow stays under newAuthUI; Skyline only changes its look
  // adding a second account (route.params.add) stays on the legacy screen: the new screen signs in as a plain sign-in and would replace the session
  // adding an account, or opening sign-up (tab 'up'), stays on the full legacy screen; the new screen only signs in
  // Owner, 12 Dec (features.phoneFirstSignup, OFF): sign-in and sign-up both open on the mobile number. Adding a second account, a hand-over from another step
  // and "Use email, @ID or a passkey instead" (params.other) stay on the screens below.
  const pf = useConfig(c => (c.cfg.features as any)?.phoneFirstSignup === true); const prm = props.route?.params;
  // "Use email, @ID or a passkey instead" (params.other) is the page that takes all three; the new one takes a number or an email only
  const now = pf && !prm?.add && !prm?.other && !prm?.handoff ? 'phone' : !prm?.other && on && !prm?.add && prm?.tab !== 'up' ? 'new' : 'all';
  // the settings may arrive while somebody is already typing: from the first touch the form stays the one they see, so nothing they typed is lost
  const held = useRef<{ prm: any; form: typeof now } | null>(null); const form = held.current && held.current.prm === prm ? held.current.form : now;
  const hold = () => { if (!held.current || held.current.prm !== prm) held.current = { prm, form }; };
  return <View style={{ flex: 1 }} onTouchStart={hold} onPointerDown={hold}>{form === 'phone' ? <PhoneFirst navigation={props.navigation} /> : form === 'new' ? <NewSignIn navigation={props.navigation} /> : <SignInLegacy {...props} />}</View>;
}
