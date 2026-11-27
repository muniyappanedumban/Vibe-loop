import React, { useEffect, useRef, useState } from 'react';
import { MadeBy } from '../components/MadeBy';
import { View, Text, StyleSheet, Pressable, TextInput } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, R, S, T } from '../theme/tokens';
import { Screen, Btn, Field, Card, useToast, Tag, IconBtn } from '../components/UI';
import { Icon } from '../components/Icon';
import { VibeMoji } from '../components/VibeMoji';
import { BubbleMoji } from '../chat/BubbleMojiView';
import { useSession, call, MAX_ACCOUNTS } from '../lib/api';
import { requestOtp, register, verifyOtp, verifyMfa, OtpTicket } from '../lib/sync';
import { useStore } from '../store/useStore';
import { useConfig, useLimit, useAccess } from '../lib/config';
import { ApiError } from '../lib/api';

const HANDLE_RE = /^[a-z0-9._]{3,20}$/;
export const handleProblem = (h: string) => {
  const b = h.replace(/^@/, '').toLowerCase();
  if (!b) return 'Choose your @ID';
  if (!HANDLE_RE.test(b)) return '3–20 characters: a–z, 0–9, dot or underscore';
  return null;
};

export default function SignIn({ navigation, route }: any) {
  const sess = useSession(); const adding = !!route?.params?.add;
  const [tab, setTab] = useState<'in' | 'up'>('in'); const [step, setStep] = useState<'id' | 'code' | 'mfa'>('id'); const [mfaTicket, setMfaTicket] = useState(''); const [mfaCode, setMfaCode] = useState('');
  const [ident, setIdent] = useState(''); const [handle, setHandle] = useState(''); const [name, setName] = useState(''); const [email, setEmail] = useState(''); const [dob, setDob] = useState('');
  const [ticket, setTicket] = useState<OtpTicket | null>(null); const [code, setCode] = useState(''); const [busy, setBusy] = useState(false); const [wait, setWait] = useState(0);
  const [url, setUrl] = useState(sess.apiUrl); const [showUrl, setShowUrl] = useState(false); const [ping, setPing] = useState<string | null>(null);
  const codeRef = useRef<any>(null); const { toast, show } = useToast();
  useEffect(() => { if (!wait) return; const t = setTimeout(() => setWait(w => w - 1), 1000); return () => clearTimeout(t); }, [wait]);
  const maxAcc = Math.min(MAX_ACCOUNTS, useLimit('maxAccounts', MAX_ACCOUNTS)); const resendSec = useLimit('otpResendSec', 0); const signupOpen = useAccess()?.signupOpen !== false; const safety = useConfig(s => (s.cfg as any).safety); const ageGate = safety?.ageGate !== false;
  useEffect(() => { if (!signupOpen && tab === 'up') setTab('in'); }, [signupOpen, tab]);
  const full = !adding ? false : sess.accounts.length >= maxAcc;
  const identifier = tab === 'up' ? '@' + handle.replace(/^@/, '').toLowerCase() : ident.trim();

  const send = async () => {
    sess.setApiUrl(url);
    if (tab === 'up') { const hp = handleProblem(handle); if (hp) return show(hp, 'err'); if (name.trim().length < 2) return show('Add your display name', 'err'); if (ageGate && !/^\d{4}-\d{2}-\d{2}$/.test(dob)) return show('Add your date of birth as YYYY-MM-DD', 'err'); if (!/^\S+@\S+\.\S+$/.test(email)) return show('Add an email for codes & recovery', 'err'); }
    else if (ident.trim().length < 3) return show('Enter your @ID or email', 'err');
    setBusy(true);
    try { const t = tab === 'up' ? await register(handle, name, email, dob || undefined) : await requestOtp(ident); setTicket(t); setStep('code'); setCode(''); setWait(Math.max(30, resendSec)); setTimeout(() => codeRef.current?.focus(), 200); }
    catch (e: any) { show(e.message, 'err'); if (e instanceof ApiError && e.status === 429) setWait(Math.max(e.retryAfter ?? 60, resendSec, 1)); } finally { setBusy(false); }
  };
  const verify = async (c = code) => {
    if (c.length !== 6) return;
    setBusy(true);
    try {
      const r = await verifyOtp(identifier, c);
      if (r.mfaTicket) { setMfaTicket(r.mfaTicket); setMfaCode(''); setStep('mfa'); return; }
      goHome();
    }
    catch (e: any) { show(e.message, 'err'); setCode(''); } finally { setBusy(false); }
  };
  const goHome = async () => {
    // signed back in during a deletion grace period → show the keep-my-account screen first
    const del = await call<any>('GET', '/me/deletion').catch(() => null);
    const home = { name: useSession.getState().module === 'chat' ? 'ChatMain' : 'Main' };
    // VibeReach U1: a brand-new account goes straight into Get started (interests → people), unless onboarding v2 is off or done
    const ob = !del?.scheduled && tab === 'up' && useConfig.getState().cfg.features.onboardingV2 !== false ? await call<any>('GET', '/onboarding').catch(() => null) : null;
    const routes = del?.scheduled ? [home, { name: 'DeleteAccount' }] : ob && !ob.done ? [home, { name: 'GetStarted' }] : [home];
    navigation.reset({ index: routes.length - 1, routes });
  };
  const verify2 = async () => {
    const c = mfaCode.trim(); if (c.replace(/-/g, '').length !== 6 && c.replace(/-/g, '').length !== 16) return show('Enter the 6-digit code or a recovery code', 'err');
    setBusy(true);
    try { await verifyMfa(mfaTicket, c); goHome(); }
    catch (e: any) { show(e.message, 'err'); setMfaCode(''); if (e instanceof ApiError && e.status === 401) setStep('id'); } finally { setBusy(false); }
  };
  const test = async () => { sess.setApiUrl(url); setPing('…'); try { const h = await call<any>('GET', '/health'); setPing(h.ok ? 'Connected' : 'Unhealthy'); } catch (e: any) { setPing(e.message); } };

  return (
    <View style={{ flex: 1 }}>
      <Screen>
        {adding ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginBottom: 12 }}><IconBtn name="back" label="Back" onPress={() => navigation.goBack()} /><Text style={T.h3}>Add account ({sess.accounts.length}/{maxAcc})</Text></View> : null}
        <LinearGradient colors={['#1B2F86', '#0B1F24']} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={s.hero}>
          <View style={{ flexDirection: 'row', gap: 4 }}><VibeMoji id={7} size={42} /><BubbleMoji id={17} size={42} /><VibeMoji id={311} size={42} /><BubbleMoji id={88} size={42} /></View>
          <Text style={s.h}>{step === 'mfa' ? 'One more step' : step === 'code' ? 'Check your code' : tab === 'in' ? 'Sign in with your @ID' : 'Claim your @ID'}</Text>
          <Text style={s.p}>One ID. Every connection. No phone number needed.</Text>
        </LinearGradient>
        {full ? <Card style={{ marginTop: S.lg }}><Text style={T.h3}>{maxAcc} of {maxAcc} accounts used</Text><Text style={T.small}>Remove an account from Me → Accounts before adding another.</Text></Card> : step === 'mfa' ? (<>
          <Text style={[T.body, { marginTop: S.lg }]}>Two-factor is on for <Text style={{ fontWeight: '700' }}>{identifier}</Text>. Enter the 6-digit code from your authenticator app, or one of your recovery codes.</Text>
          <Field label="Authenticator or recovery code" value={mfaCode} onChangeText={t => setMfaCode(t.replace(/[^0-9a-fA-F-]/g, '').slice(0, 19))} autoCapitalize="none" keyboardType="default" placeholder="123456 or abcd-ef12-…" />
          <Btn title={busy ? 'Checking…' : 'Verify & sign in'} icon="lock" disabled={busy} onPress={verify2} style={{ marginTop: S.md }} />
          <Pressable onPress={() => setStep('id')} style={{ marginTop: 14, minHeight: 44, justifyContent: 'center' }} hitSlop={8} accessibilityRole="button"><Text style={{ color: C.violet, fontWeight: '700' }}>Start over</Text></Pressable>
          <Text style={[T.small, { marginTop: 10 }]}>Lost your phone and your recovery codes? Contact support from the help page — staff can reset two-factor after checking it's you.</Text>
        </>) : step === 'id' ? (<>
          <View style={{ flexDirection: 'row', gap: 8, marginVertical: S.lg }}>
            {(signupOpen ? (['in', 'up'] as const) : (['in'] as const)).map(m => <Pressable key={m} onPress={() => setTab(m)} style={[s.seg, tab === m && s.segOn]} accessibilityRole="tab" accessibilityState={{ selected: tab === m }}><Text style={{ fontWeight: '700', color: tab === m ? '#fff' : C.ink }}>{m === 'in' ? 'Sign in' : 'Create account'}</Text></Pressable>)}
          </View>
          {tab === 'in' ? (
            <Field label="@ID or email" value={ident} onChangeText={setIdent} autoCapitalize="none" autoCorrect={false} placeholder="@riya.makes" />
          ) : (<>
            <Field label="Your @ID (public username)" value={handle} onChangeText={t => setHandle(t.replace(/\s/g, '').toLowerCase())} autoCapitalize="none" autoCorrect={false} placeholder="@yourname" />
            <Text style={[T.small, { marginTop: -6, marginBottom: 10, color: handle && handleProblem(handle) ? C.danger : C.inkSoft }]}>{handle ? handleProblem(handle) ?? `✓ dendo.one/@${handle.replace(/^@/, '')} looks good` : 'Your @ID is public. Your sign-in stays private.'}</Text>
            <Field label="Display name" value={name} onChangeText={setName} placeholder="Riya Kapoor" />
            {ageGate ? <Field label={`Date of birth (YYYY-MM-DD) — you must be ${safety?.minAge ?? 13}+`} value={dob} onChangeText={t => setDob(t.replace(/[^0-9-]/g, '').slice(0, 10))} keyboardType="numbers-and-punctuation" placeholder="2004-08-21" /> : null}
            <Field label="Email (for codes & recovery — never shown)" value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" placeholder="you@example.com" />
          </>)}
          <Btn title={busy ? 'Sending…' : wait ? `Try again in ${wait}s` : 'Send login code'} icon="send" disabled={busy || wait > 0} onPress={send} />
          <Text style={[T.small, { textAlign: 'center', marginTop: 10 }]}>We never ask for your phone number. Up to {maxAcc} accounts per email.</Text>
        </>) : (<>
          <Text style={[T.body, { marginTop: S.lg }]}>Enter the 6-digit code sent to <Text style={{ fontWeight: '700' }}>{ticket?.to}</Text> for <Text style={{ fontWeight: '700' }}>{identifier}</Text>.</Text>
          {ticket?.demoCode ? (
            <View style={s.demo}><Icon name="flag" size={18} color={C.tangerine} /><View style={{ flex: 1 }}><Text style={{ fontWeight: '700' }}>Demo mode — email isn't connected</Text><Text style={T.small}>Your code is <Text style={{ fontWeight: '700', color: C.ink, letterSpacing: 2 }}>{ticket.demoCode}</Text></Text></View>
              <Btn small kind="ink" title="Use" onPress={() => { setCode(ticket.demoCode!); verify(ticket.demoCode!); }} /></View>) : null}
          <Pressable onPress={() => codeRef.current?.focus()} style={s.boxes} accessibilityLabel="One-time code">
            {Array.from({ length: 6 }).map((_, i) => <View key={i} style={[s.box, code.length === i && s.boxOn]}><Text style={s.boxT}>{code[i] ?? ''}</Text></View>)}
          </Pressable>
          <TextInput ref={codeRef} value={code} onChangeText={t => { const c = t.replace(/\D/g, '').slice(0, 6); setCode(c); if (c.length === 6) verify(c); }} keyboardType="number-pad" maxLength={6} style={s.hidden} accessibilityLabel="Code input" autoComplete="one-time-code" textContentType="oneTimeCode" placeholder="6-digit code" />
          <Btn title={busy ? 'Checking…' : 'Verify & continue'} icon="lock" disabled={busy || code.length !== 6} onPress={() => verify()} style={{ marginTop: S.lg }} />
          <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginTop: 14 }}>
            <Pressable onPress={() => setStep('id')} style={s.link} hitSlop={8} accessibilityRole="button"><Text style={{ color: C.violet, fontWeight: '700' }}>Change @ID</Text></Pressable>
            <Pressable disabled={wait > 0} onPress={send} style={s.link} hitSlop={8} accessibilityRole="button" accessibilityState={{ disabled: wait > 0 }}><Text style={{ color: wait ? C.inkSoft : C.violet, fontWeight: '700' }}>{wait ? `Resend in ${wait}s` : 'Resend code'}</Text></Pressable>
          </View>
          <Text style={[T.small, { marginTop: 10 }]}>Codes expire in 5 minutes and lock after 5 wrong tries.</Text>
          <Pressable onPress={() => navigation.navigate('AccountRecovery')} accessibilityRole="link" style={{ marginTop: 10 }}><Text style={{ color: C.violet, fontWeight: '700' }}>Lost access to your email?</Text></Pressable>
        </>)}
        {/* The API server is a developer setting: release builds always talk to the build-time server (no phishing via a swapped URL). */}
        {__DEV__ ? <Pressable onPress={() => setShowUrl(!showUrl)} style={{ marginTop: 18, minHeight: 44, flexDirection: 'row', alignItems: 'center', gap: 6 }} hitSlop={8} accessibilityRole="button" accessibilityState={{ expanded: showUrl }}><Icon name="globe" size={16} color={C.inkSoft} /><Text style={T.small}>Server: {url}</Text></Pressable> : null}
        {__DEV__ && showUrl ? (
          <Card style={{ marginTop: 10 }}>
            <Field label="API server URL" value={url} onChangeText={setUrl} autoCapitalize="none" />
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}><Btn small kind="ghost" title="Test connection" onPress={test} />{ping ? <Tag label={ping.toUpperCase()} color={ping === 'Connected' ? '#12A27C' : C.danger} bg={ping === 'Connected' ? C.mintSoft : C.dangerSoft} /> : null}</View>
          </Card>) : null}
      {!adding && useConfig.getState().cfg.features.demoMode !== false ? <Btn kind="ghost" title="Peek offline with demo data" icon="eye" style={{ marginTop: 20 }} onPress={() => { sess.setMode('demo'); sess.setModule('social'); useStore.getState().finishOnboarding('', ''); navigation.reset({ index: 0, routes: [{ name: 'Main' }] }); }} /> : null}
        <MadeBy style={{ marginTop: 8 }} />
      </Screen>
      {toast}
    </View>
  );
}
const s = StyleSheet.create({
  hero: { borderRadius: 30, padding: 22, marginTop: 6 }, h: { color: '#fff', fontSize: 28, fontWeight: '700', letterSpacing: -1, marginTop: 14 }, p: { color: 'rgba(255,255,255,0.7)', fontWeight: '600', marginTop: 4 },
  seg: { flex: 1, height: 46, borderRadius: R.pill, alignItems: 'center', justifyContent: 'center', backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }, segOn: { backgroundColor: C.night, borderColor: C.ink },
  link: { minHeight: 44, justifyContent: 'center' },
  demo: { flexDirection: 'row', alignItems: 'center', gap: 10, padding: 12, borderRadius: 18, backgroundColor: C.warnSoft, borderWidth: 1, borderColor: C.line, marginTop: 14 },
  boxes: { flexDirection: 'row', justifyContent: 'space-between', marginTop: 18 },
  box: { width: 48, height: 58, borderRadius: 16, backgroundColor: C.surface, borderWidth: 1.5, borderColor: C.line, alignItems: 'center', justifyContent: 'center' }, boxOn: { borderColor: C.violet },
  boxT: { fontSize: 24, fontWeight: '700', color: C.ink },
  hidden: { position: 'absolute', opacity: 0.01, height: 1, width: 1 },
});
