// Account email change + recovery request (vlq #127).
//  ChangeEmail (signed in): POST /me/email/change/start → two codes (current + new inbox) [+ authenticator] → /confirm.
//  AccountRecovery (signed out): POST /account-recovery → staff verify identity and set a new email.
import React, { useState } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, useToast } from '../components/UI';
import { call, useSession, saveAccountToken } from '../lib/api';

type Start = { current: string; new: string; expiresIn: number; needsTotp: boolean; demoCodes?: { current: string; new: string } };

export function ChangeEmail({ navigation }: any) {
  const [email, setEmail] = useState(''); const [st, setSt] = useState<Start | null>(null);
  const [cur, setCur] = useState(''); const [nw, setNw] = useState(''); const [totp, setTotp] = useState(''); const [busy, setBusy] = useState(false);
  const { toast, show } = useToast();
  const start = async () => {
    setBusy(true);
    try { setSt(await call<Start>('POST', '/me/email/change/start', { newEmail: email.trim() })); } catch (e: any) { show(e?.message ?? 'Could not start', 'err'); } finally { setBusy(false); }
  };
  const confirm = async () => {
    setBusy(true);
    try {
      const r = await call<{ email: string; token: string }>('POST', '/me/email/change/confirm', { currentCode: cur, newCode: nw, totp: st?.needsTotp ? totp : undefined });
      const ss = useSession.getState(); const acc = ss.accounts.find(a => a.id === ss.activeId); if (acc) await saveAccountToken(acc, r.token, (r as any).refreshToken); else useSession.setState({ token: r.token });
      show(`Email changed to ${r.email}. Other devices were signed out.`); setTimeout(() => navigation.goBack(), 1200);
    } catch (e: any) { show(e?.message ?? 'Could not change the email', 'err'); } finally { setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Sign-in email" sub="Change the email you sign in with" />
      {!st ? (
        <Card>
          <Field label="New email" placeholder="you@example.com" value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" />
          <Text style={[T.small, { marginBottom: 10 }]}>We send one code to your current email and one to the new one. Every other device is signed out after the change, and payouts pause for 72 hours as a safety check.</Text>
          <Btn title={busy ? 'Sending…' : 'Send codes'} disabled={busy || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())} onPress={start} />
        </Card>
      ) : (
        <Card>
          <Field label={`Code sent to ${st.current}`} value={cur} onChangeText={t => setCur(t.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad" maxLength={6} />
          <Field label={`Code sent to ${st.new}`} value={nw} onChangeText={t => setNw(t.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad" maxLength={6} />
          {st.needsTotp ? <Field label="Authenticator code" value={totp} onChangeText={t => setTotp(t.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad" maxLength={6} /> : null}
          {st.demoCodes ? <Text style={[T.small, { marginBottom: 8 }]}>Demo mode — codes: current {st.demoCodes.current} · new {st.demoCodes.new}</Text> : null}
          <Btn title={busy ? 'Checking…' : 'Change email'} disabled={busy || cur.length !== 6 || nw.length !== 6 || (st.needsTotp && totp.length !== 6)} onPress={confirm} />
          <Btn small kind="ghost" title="Start over" onPress={() => { setSt(null); setCur(''); setNw(''); setTotp(''); }} style={{ marginTop: 8, alignSelf: 'flex-start' }} />
        </Card>
      )}
    </Screen>{toast}</View>
  );
}

export function AccountRecovery({ navigation }: any) {
  const [handle, setHandle] = useState(''); const [contact, setContact] = useState(''); const [details, setDetails] = useState('');
  const [done, setDone] = useState<string | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const send = async () => {
    setBusy(true);
    try { const r = await call<{ message: string }>('POST', '/account-recovery', { handle: handle.trim(), contactEmail: contact.trim(), details: details.trim() }); setDone(r.message); }
    catch (e: any) { show(e?.message ?? 'Could not send', 'err'); } finally { setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Recover your account" sub="Lost access to your sign-in email?" />
      {done ? <Card><Text style={{ color: C.ink, fontWeight: '700' }}>Request received</Text><Text style={[T.small, { marginTop: 6 }]}>{done}</Text>
        <Btn small kind="ghost" title="Back to sign in" onPress={() => navigation.goBack()} style={{ marginTop: 10, alignSelf: 'flex-start' }} /></Card> : (
        <Card>
          <Field label="Your @ID" placeholder="@yourname" value={handle} onChangeText={setHandle} autoCapitalize="none" />
          <Field label="An email we can reach you at now" placeholder="you@example.com" value={contact} onChangeText={setContact} autoCapitalize="none" keyboardType="email-address" />
          <Field label="Help us check it's you" placeholder="When you joined, your Loops or Hoods, recent posts…" value={details} onChangeText={setDetails} multiline />
          <Text style={[T.small, { marginBottom: 10 }]}>A person on our team reviews every request. We will never ask for your password or a login code.</Text>
          <Btn title={busy ? 'Sending…' : 'Send request'} disabled={busy || handle.trim().length < 2 || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(contact.trim()) || details.trim().length < 20} onPress={send} />
        </Card>)}
    </Screen>{toast}</View>
  );
}
