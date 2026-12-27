// Redesigned sign-in (owner order, 7 Dec): phone or email, a 6-digit code, then in. Reuses today's sign-in API (requestOtp, verifyOtp).
// Shown only while features.newAuthUI is ON. Sign-up has one engine: the full SignIn sign-up (age, name, @ID, phone and email codes), opened from "Create an account". MFA and passkeys stay in SignIn too.
import { DoorTop } from '../components/DoorTop';
import { sayWith } from '../lib/sayWith';
import { vfs, vsp } from '../theme/tokens';
import { SignInPromo } from '../components/SignInPromo';
import React, { useState } from 'react';
import { liveSheet } from '../theme/liveSheet';
import { Platform, View, Text, StyleSheet, Pressable, TextInput } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, R, S, T } from '../theme/tokens';
import { authLook, authPanel } from '../theme/authLook';
import { isDark } from '../theme/appearance';
import { design } from '../theme/designs';
import { Ev } from '../lib/motionEvent';
import { Screen, Btn, useToast } from '../components/UI';
import { requestOtp, verifyOtp } from '../lib/sync';
import { goHomeAfterLogin } from '../lib/afterLogin';
import { refusedByServer } from '../lib/retryId';
import { t as $t } from '../lib/config';
import { CountryCode } from '../components/CountryCode';
import { keepIdent, showsCode } from '../lib/signIdent';
import { useSkyline } from '../theme/skylineHooks';
import SkySignIn from './SkySignIn';

export default function NewSignIn({ navigation }: { navigation: any }) {
  const look = authLook(design()); const sky = useSkyline('glow');
  const [ident, setIdent] = useState(''); const [step, setStep] = useState<'id' | 'code'>('id');
  const [code, setCode] = useState(''); const [busy, setBusy] = useState(false); const [note, setNote] = useState<string | null>(null);
  const { toast, show } = useToast(); const inFlight = React.useRef(false);
  // where the code went (masked by the server) and, only when no SMS/email provider is connected, the demo code to show
  const [sent, setSent] = useState<{ to: string; demoCode: string | null; channel: string | null } | null>(null);
  const [wait, setWait] = useState(0);      // seconds until a new code may be asked for
  React.useEffect(() => { if (wait <= 0) return; const t = setTimeout(() => setWait(w => w - 1), 1000); return () => clearTimeout(t); }, [wait]);
  React.useEffect(() => { setNote(null); }, [ident, step]); React.useEffect(() => { setWait(0); }, [ident]);      // another number has its own wait
  // the words also stay on the page: a toast is gone in a moment and can sit behind the keyboard
  const failed = (e: any) => { setNote(e.message); show(e.message, 'err'); };
  const send = async () => {
    if (busy || wait > 0) return;
    if (ident.trim().length < 3) return show($t('app.screens.NewSignIn.enter_id', 'Enter your phone number or email'), 'err');
    setBusy(true); setNote(null);
    try { const t: any = await requestOtp(ident); setSent({ to: t?.to ?? ident.trim(), demoCode: t?.demoCode ?? null, channel: t?.channel ?? null }); setStep('code'); setCode(''); setWait(t?.resendIn ?? 30); }
    catch (e: any) { failed(e); if (e?.retryAfter) setWait(e.retryAfter); } finally { setBusy(false); }
  };
  const verify = async (c = code) => {
    if (c.length !== 6 || busy || inFlight.current) return;   // auto-submit + button tap must not verify the same code twice
    inFlight.current = true; setBusy(true); setNote(null);
    try {
      const r: any = await verifyOtp(ident, c);
      // R190: several accounts on the number, or a second step: continue in the full sign-in at that step (no second code)
      if (r.phoneTicket || r.mfaTicket) { navigation.replace('SignIn', { handoff: { ident, phoneTicket: r.phoneTicket, mfaTicket: r.mfaTicket, pin: r.method === 'pin' } }); return; }
      // same routing as SignIn.goHome: a deleted-in-grace account gets the keep-my-account screen; a number to confirm gets AddPhone
      await goHomeAfterLogin(navigation, r);
    } catch (e: any) { failed(e); if (refusedByServer(e)) setCode(''); } finally { inFlight.current = false; setBusy(false); }
  };
  const again = wait > 0 ? sayWith($t('app.screens.NewSignIn.again_in', 'New code in {x}'), `${wait}s`) : null;      // null: a new code may be asked for now
  const onCode = (v: string) => { const d = v.replace(/\D/g, '').slice(0, 6); setCode(d); if (d.length === 6) verify(d); };
  if (sky) return <SkySignIn sky={sky} step={step} ident={ident} setIdent={setIdent} code={code} onCode={onCode} busy={busy} send={send} verify={() => verify()} sentTo={sent?.to ?? ident} demoCode={sent?.demoCode ?? null} demoSms={sent?.channel === 'sms'}
    back={() => { setStep('id'); setCode(''); setWait(0); }} create={() => navigation.navigate('SignIn', { tab: 'up' })} note={note} wait={again} toast={toast} />;
  return (
    <Screen>
      {/* Brand block (approved preview): wordmark on a soft navy card; the card stays dark in both themes. */}
      {/* Colours, radius and alignment come from the chosen design (authLook, all 11 designs, light + dark). */}
      <DoorTop at={step === 'id' ? 0.3 : 0.7}><Ev motionKey="both.signin_bg" kind="rise"><LinearGradient colors={look.hero as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[st.brand, { borderRadius: look.heroRadius, alignItems: look.align === 'center' ? 'center' : 'flex-start' }]}>
        <Text style={st.wordmark} accessibilityRole="header">{$t("app.screens.NewSignIn.loopvib", "LoopVib")}</Text>
        <Text style={[st.wordmarkSub, { color: C.white }]}>{$t("app.screens.NewSignIn.hush_glow", "HUSH & GLOW")}</Text>
      </LinearGradient></Ev></DoorTop>
      <View style={[st.hero, { alignItems: look.align === 'center' ? 'center' : 'flex-start' }]}><Text style={st.eyebrow}>{$t('app.screens.NewSignIn.welcome', 'Welcome back')}</Text>
        <Text style={st.h1}>{step === 'id' ? $t('app.screens.NewSignIn.title', 'Sign in to LoopVib') : $t('app.screens.NewSignIn.enter_code', 'Enter the code')}</Text>
        <Text style={st.sub}>{step === 'id' ? $t('app.screens.NewSignIn.sub', 'We send a 6-digit code. No password needed.') : sayWith($t('app.screens.NewSignIn.sent_to', 'Sent to {x}'), ident)}</Text></View>
      <View style={authPanel(design(), isDark(), C.surface)}>{step === 'id' ? (<>
        <Text style={st.label}>{$t('app.screens.NewSignIn.id_label', 'Phone number or email')}</Text>
        <View style={[st.input, { flexDirection: 'row', alignItems: 'center', padding: 0, marginBottom: S.md }]}>{showsCode(ident) ? <CountryCode color={C.ink} style={{ paddingRight: 0 }} /> : null}<TextInput value={ident} onChangeText={v => setIdent(keepIdent(v))} placeholder="98765 43210" placeholderTextColor={C.inkSoft} autoCapitalize="none" autoCorrect={false} autoComplete="username" returnKeyType="send" onSubmitEditing={send} keyboardType="default" style={{ flex: 1, minWidth: 0, color: C.ink, padding: vsp(14), fontSize: vfs(16) }} accessibilityLabel={$t('app.screens.NewSignIn.id_label', 'Phone number or email')} /></View>
        <Btn title={busy ? $t('app.screens.NewSignIn.sending', 'Sending…') : again ?? $t('app.screens.NewSignIn.send', 'Send code')} onPress={send} disabled={busy || wait > 0} />
      </>) : (<>
        <TextInput value={code} onChangeText={v => { const d = v.replace(/\D/g, '').slice(0, 6); setCode(d); if (d.length === 6) verify(d); }} keyboardType="number-pad" maxLength={6} autoFocus autoComplete={Platform.OS === 'android' ? 'sms-otp' : 'one-time-code'} textContentType="oneTimeCode" style={st.code} accessibilityLabel={$t('app.screens.NewSignIn.code_label', '6-digit code')} />
        <Btn title={busy ? $t('app.screens.NewSignIn.checking', 'Checking…') : $t('app.screens.NewSignIn.verify', 'Verify')} onPress={() => verify()} disabled={busy || code.length !== 6} />
        <Pressable onPress={send} disabled={busy || wait > 0} accessibilityRole="button" accessibilityState={{ disabled: busy || wait > 0 }} style={st.link}><Text style={[st.linkT, wait > 0 && { color: C.inkSoft }]}>{again ?? $t('app.screens.NewSignIn.again', 'Send a new code')}</Text></Pressable>
        <Pressable onPress={() => { setStep('id'); setCode(''); setWait(0); }} accessibilityRole="button" style={st.link}><Text style={st.linkT}>{$t('app.screens.NewSignIn.other', 'Use a different number or email')}</Text></Pressable>
      </>)}
      </View>
      {step === 'id' ? (
        <Pressable onPress={() => navigation.navigate('SignIn', { tab: 'up' })} accessibilityRole="button" style={st.link}>
          <Text style={st.linkT}>{$t('app.screens.NewSignIn.create', 'Create an account')}</Text>
        </Pressable>
      ) : null}
      {note ? <Text style={st.note} accessibilityRole="alert">{note}</Text> : null}
      <SignInPromo />
      {toast}
    </Screen>
  );
}

const st = liveSheet(() => StyleSheet.create({
  brand: { paddingVertical: S.xl, paddingHorizontal: S.xl, marginTop: S.sm },
  wordmark: { color: C.white, fontSize: vfs(30), fontWeight: '800', letterSpacing: -0.5 },
  wordmarkSub: { opacity: 0.78, fontSize: vfs(12), fontWeight: '700', letterSpacing: 3, marginTop: 4 },
  hero: { paddingTop: S.lg, paddingBottom: S.sm },
  eyebrow: { ...T.small, color: C.pink, fontWeight: '800', letterSpacing: 1, textTransform: 'uppercase' } as any,
  h1: { ...T.h1, color: C.ink, marginTop: 6 } as any,
  sub: { ...T.body, color: C.inkSoft, marginTop: 4 } as any,
  label: { ...T.small, color: C.inkSoft, fontWeight: '700', marginTop: S.md, marginBottom: 6 } as any,
  input: { borderWidth: 1, borderColor: C.line, borderRadius: R.md, backgroundColor: C.surface, color: C.ink, padding: vsp(14), fontSize: vfs(16) },
  code: { borderWidth: 1, borderColor: C.violet, borderRadius: R.md, backgroundColor: C.surface, color: C.ink, padding: vsp(14), fontSize: vfs(26), letterSpacing: 10, textAlign: 'center', marginTop: S.md },
  link: { alignItems: 'center', justifyContent: 'center', minHeight: 44, paddingVertical: S.sm },
  linkT: { color: C.violet, fontWeight: '700' },
  note: { color: C.warn, marginTop: S.sm },
}));
