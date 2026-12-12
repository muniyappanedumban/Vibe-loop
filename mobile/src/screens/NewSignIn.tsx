// Redesigned sign-in (owner order, 7 Dec): phone or email, a 6-digit code, then in. Reuses today's sign-in API (requestOtp, verifyOtp).
// Shown only while features.newAuthUI is ON. Sign-up has one engine: the full SignIn sign-up (age, name, @ID, phone and email codes), opened from "Create an account". MFA and passkeys stay in SignIn too.
import React, { useState } from 'react';
import { View, Text, StyleSheet, Pressable, TextInput } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, R, S, T } from '../theme/tokens';
import { authLook, authPanel } from '../theme/authLook';
import { isDark } from '../theme/appearance';
import { design } from '../theme/designs';
import { Ev } from '../lib/motionEvent';
import { Screen, Btn, useToast } from '../components/UI';
import { requestOtp, verifyOtp } from '../lib/sync';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { useSkyline } from '../theme/skylineHooks';
import SkySignIn from './SkySignIn';

export default function NewSignIn({ navigation }: { navigation: any }) {
  const look = authLook(design()); const sky = useSkyline('glow');
  const [ident, setIdent] = useState(''); const [step, setStep] = useState<'id' | 'code'>('id');
  const [code, setCode] = useState(''); const [busy, setBusy] = useState(false); const [note, setNote] = useState<string | null>(null);
  const { toast, show } = useToast(); const inFlight = React.useRef(false);
  // where the code went (masked by the server) and, only when no SMS/email provider is connected, the demo code to show
  const [sent, setSent] = useState<{ to: string; demoCode: string | null; channel: string | null } | null>(null);
  const send = async () => {
    if (ident.trim().length < 3) return show($t('app.screens.NewSignIn.enter_id', 'Enter your phone number or email'), 'err');
    setBusy(true); setNote(null);
    try { const t: any = await requestOtp(ident); setSent({ to: t?.to ?? ident.trim(), demoCode: t?.demoCode ?? null, channel: t?.channel ?? null }); setStep('code'); setCode(''); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const verify = async (c = code) => {
    if (c.length !== 6 || busy || inFlight.current) return;   // auto-submit + button tap must not verify the same code twice
    inFlight.current = true; setBusy(true);
    try {
      const r: any = await verifyOtp(ident, c);
      // R190: several accounts on the number, or a second step: continue in the full sign-in at that step (no second code)
      if (r.phoneTicket || r.mfaTicket) { navigation.replace('SignIn', { handoff: { ident, phoneTicket: r.phoneTicket, mfaTicket: r.mfaTicket, pin: r.method === 'pin' } }); return; }
      // same routing as SignIn.goHome: a deleted-in-grace account gets the keep-my-account screen; a number to confirm gets AddPhone
      const del = await call<any>('GET', '/me/deletion').catch(() => null);
      const home = { name: 'Main' };
      const phoneAsk = r?.needsPhone && !del?.scheduled ? [{ name: 'AddPhone', params: { fromLogin: true, required: !!r.requirePhone } }] : [];
      const routes = del?.scheduled ? [home, { name: 'DeleteAccount' }] : [home, ...phoneAsk];
      navigation.reset({ index: routes.length - 1, routes });
    } catch (e: any) { show(e.message, 'err'); setCode(''); } finally { inFlight.current = false; setBusy(false); }
  };
  const onCode = (v: string) => { const d = v.replace(/\D/g, '').slice(0, 6); setCode(d); if (d.length === 6) verify(d); };
  if (sky) return <SkySignIn sky={sky} step={step} ident={ident} setIdent={setIdent} code={code} onCode={onCode} busy={busy} send={send} verify={() => verify()} sentTo={sent?.to ?? ident} demoCode={sent?.demoCode ?? null} demoSms={sent?.channel === 'sms'}
    back={() => { setStep('id'); setCode(''); }} create={() => navigation.navigate('SignIn', { tab: 'up' })} note={note} toast={toast} />;
  return (
    <Screen>
      {/* Brand block (approved preview): wordmark on a soft navy card; the card stays dark in both themes. */}
      {/* Colours, radius and alignment come from the chosen design (authLook, all 11 designs, light + dark). */}
      <Ev motionKey="both.signin_bg" kind="rise"><LinearGradient colors={look.hero as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[st.brand, { borderRadius: look.heroRadius, alignItems: look.align === 'center' ? 'center' : 'flex-start' }]}>
        <Text style={st.wordmark} accessibilityRole="header">VibeLoop</Text>
        <Text style={[st.wordmarkSub, { color: C.white }]}>HUSH & GLOW</Text>
      </LinearGradient></Ev>
      <View style={[st.hero, { alignItems: look.align === 'center' ? 'center' : 'flex-start' }]}><Text style={st.eyebrow}>{$t('app.screens.NewSignIn.welcome', 'Welcome back')}</Text>
        <Text style={st.h1}>{step === 'id' ? $t('app.screens.NewSignIn.title', 'Sign in to VibeLoop') : $t('app.screens.NewSignIn.enter_code', 'Enter the code')}</Text>
        <Text style={st.sub}>{step === 'id' ? $t('app.screens.NewSignIn.sub', 'We send a 6-digit code. No password needed.') : `${$t('app.screens.NewSignIn.sent_to', 'Sent to')} ${ident}`}</Text></View>
      <View style={authPanel(design(), isDark(), C.surface)}>{step === 'id' ? (<>
        <Text style={st.label}>{$t('app.screens.NewSignIn.id_label', 'Phone number or email')}</Text>
        <TextInput value={ident} onChangeText={setIdent} placeholder="98765 43210 or you@example.com" placeholderTextColor={C.inkSoft} autoCapitalize="none" keyboardType="default" style={st.input} accessibilityLabel={$t('app.screens.NewSignIn.id_label', 'Phone number or email')} />
        <Btn title={busy ? '…' : $t('app.screens.NewSignIn.send', 'Send code')} onPress={send} disabled={busy} />
      </>) : (<>
        <TextInput value={code} onChangeText={v => { const d = v.replace(/\D/g, '').slice(0, 6); setCode(d); if (d.length === 6) verify(d); }} keyboardType="number-pad" maxLength={6} style={st.code} accessibilityLabel={$t('app.screens.NewSignIn.code_label', '6-digit code')} />
        <Btn title={$t('app.screens.NewSignIn.verify', 'Verify')} onPress={() => verify()} disabled={busy || code.length !== 6} />
        <Pressable onPress={() => { setStep('id'); setCode(''); }} accessibilityRole="button" style={st.link}><Text style={st.linkT}>{$t('app.screens.NewSignIn.other', 'Use a different number or email')}</Text></Pressable>
      </>)}
      </View>
      {step === 'id' ? (
        <Pressable onPress={() => navigation.navigate('SignIn', { tab: 'up' })} accessibilityRole="button" style={st.link}>
          <Text style={st.linkT}>{$t('app.screens.NewSignIn.create', 'Create an account')}</Text>
        </Pressable>
      ) : null}
      {note ? <Text style={st.note} accessibilityRole="alert">{note}</Text> : null}
      {toast}
    </Screen>
  );
}

const st = StyleSheet.create({
  brand: { paddingVertical: S.xl, paddingHorizontal: S.xl, marginTop: S.sm },
  wordmark: { color: C.white, fontSize: 30, fontWeight: '800', letterSpacing: -0.5 },
  wordmarkSub: { opacity: 0.78, fontSize: 12, fontWeight: '700', letterSpacing: 3, marginTop: 4 },
  hero: { paddingTop: S.lg, paddingBottom: S.sm },
  eyebrow: { ...T.small, color: C.pink, fontWeight: '800', letterSpacing: 1, textTransform: 'uppercase' } as any,
  h1: { ...T.h1, color: C.ink, marginTop: 6 } as any,
  sub: { ...T.body, color: C.inkSoft, marginTop: 4 } as any,
  label: { ...T.small, color: C.inkSoft, fontWeight: '700', marginTop: S.md, marginBottom: 6 } as any,
  input: { borderWidth: 1, borderColor: C.line, borderRadius: R.md, backgroundColor: C.surface, color: C.ink, padding: 14, fontSize: 16 },
  code: { borderWidth: 1, borderColor: C.violet, borderRadius: R.md, backgroundColor: C.surface, color: C.ink, padding: 14, fontSize: 26, letterSpacing: 10, textAlign: 'center', marginTop: S.md },
  link: { alignItems: 'center', paddingVertical: S.sm },
  linkT: { color: C.violet, fontWeight: '700' },
  note: { color: C.warn, marginTop: S.sm },
});
