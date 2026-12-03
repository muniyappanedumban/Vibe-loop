// For accounts finished by phone alone: shows that the email on the account is one's own, with a code by SMS and one by email. Server: own_email.py.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { call, online, saveAccountToken, useSession } from '../lib/api';
import { Btn, Card, Field } from './UI';

type Contact = { email: string; emailVerified: boolean; phone: string | null; phoneVerified: boolean };
type Sent = { phone: string; email: string; needsTotp: boolean; demoCodes?: { phone: string | null; email: string | null } };
const six = (s: string) => s.replace(/\D/g, '').slice(0, 6);

export function OwnEmail() {
  const [c, setC] = useState<Contact | null>(null); const [sent, setSent] = useState<Sent | null>(null); const [done, setDone] = useState(false);
  const [p, setP] = useState(''); const [e, setE] = useState(''); const [totp, setTotp] = useState(''); const [busy, setBusy] = useState(false); const [no, setNo] = useState('');
  useEffect(() => { let live = true; if (online()) call<Contact>('GET', '/me/contact').then(r => { if (live) setC(r); }).catch(() => {}); return () => { live = false; }; }, []);
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); setNo(''); try { await f(); } catch (x: any) { setNo(x?.message ?? $t("app.components.OwnEmail.failed", "That didn't work. Try again.")); } finally { setBusy(false); } };
  const start = () => run(async () => { setSent(await call<Sent>('POST', '/me/email/own/start')); setP(''); setE(''); setTotp(''); });
  const confirm = () => run(async () => {
    const ss = useSession.getState(); const acc = ss.accounts.find(a => a.id === ss.activeId);   // the account that asked: the answer is its new sign-in
    const r = await call<any>('POST', '/me/email/own/confirm', { phoneCode: p, emailCode: e, ...(sent?.needsTotp ? { totp } : {}) });
    if (acc) await saveAccountToken(acc, r.token, r.refreshToken); else useSession.setState({ token: r.token });
    setDone(true);
  });
  if (!c || c.emailVerified || !c.phoneVerified) return null;
  return <Card style={{ marginBottom: S.md }}>
    <Text accessibilityRole="header" style={T.h3}>{$t("app.components.OwnEmail.title", "Confirm your email")}</Text>
    {done ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 6 }]}>{$t("app.components.OwnEmail.done", "Confirmed. You can now sign in with it. Your other devices were signed out.")}</Text> : !sent ? <>
      <Text style={[T.small, { marginVertical: 8 }]}>{c.email}. {$t("app.components.OwnEmail.why", "We send one code to your phone and one to this email. Afterwards you can sign in with it, your other devices are signed out, and payouts pause for 72 hours.")}</Text>
      <Btn disabled={busy} title={$t("app.components.OwnEmail.send", "Send codes")} onPress={start} />
    </> : <>
      <Field label={`${$t("app.components.OwnEmail.code_to", "Code sent to")} ${sent.phone}`} value={p} onChangeText={x => setP(six(x))} keyboardType="number-pad" maxLength={6} />
      <Field label={`${$t("app.components.OwnEmail.code_to", "Code sent to")} ${sent.email}`} value={e} onChangeText={x => setE(six(x))} keyboardType="number-pad" maxLength={6} />
      {sent.needsTotp ? <Field label={$t("app.components.OwnEmail.totp", "Authenticator code")} value={totp} onChangeText={x => setTotp(six(x))} keyboardType="number-pad" maxLength={6} /> : null}
      {sent.demoCodes?.phone || sent.demoCodes?.email ? <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.components.OwnEmail.demo", "Demo codes:")} {sent.demoCodes.phone} · {sent.demoCodes.email}</Text> : null}
      <Btn disabled={busy || p.length !== 6 || e.length !== 6 || (sent.needsTotp && totp.length !== 6)} title={$t("app.components.OwnEmail.confirm", "Confirm")} onPress={confirm} />
      <Btn small kind="ghost" disabled={busy} title={$t("app.components.OwnEmail.again", "Send new codes")} onPress={start} style={{ marginTop: 8, alignSelf: 'flex-start' }} />
    </>}
    {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 8 }]}>{no}</Text> : null}
  </Card>;
}
