// For accounts finished by phone alone: shows that the email on the account is one's own, with a code by SMS and one by email. Server: own_email.py.
import { sayWith } from '../lib/sayWith';
import React, { useEffect, useRef, useState } from 'react';
import { Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { call, online } from '../lib/api';
import { Btn, Card, Field } from './UI';

type Contact = { noEmail?: boolean; email: string; emailVerified: boolean; phone: string | null; phoneVerified: boolean };
type Sent = { phone: string; email: string; needsTotp: boolean; demoCodes?: { phone: string | null; email: string | null } };
const six = (s: string) => s.replace(/\D/g, '').slice(0, 6);

export function OwnEmail() {
  const [c, setC] = useState<Contact | null>(null); const [sent, setSent] = useState<Sent | null>(null); const [done, setDone] = useState(false);
  const [p, setP] = useState(''); const [e, setE] = useState(''); const [totp, setTotp] = useState(''); const [busy, setBusy] = useState(false); const going = useRef(false); const [no, setNo] = useState('');
  useEffect(() => { let live = true; if (online()) call<Contact>('GET', '/me/contact').then(r => { if (live) setC(r); }).catch(() => {}); return () => { live = false; }; }, []);
  const run = async (f: () => Promise<void>) => { if (going.current) return; going.current = true; setBusy(true); setNo(''); try { await f(); } catch (x: any) { setNo(x?.message ?? $t("app.components.OwnEmail.failed", "That didn't work. Try again.")); } finally { going.current = false; setBusy(false); } };
  const [mail, setMail] = useState('');   // an account made by its number alone types its address here (owner, 12 Dec)
  const start = () => run(async () => { setSent(await call<Sent>('POST', '/me/email/own/start', c?.noEmail ? { email: mail.trim() } : undefined)); setP(''); setE(''); setTotp(''); });
  const confirm = () => run(async () => {
    await call('POST', '/me/email/own/confirm', { phoneCode: p, emailCode: e, ...(sent?.needsTotp ? { totp } : {}) });   // call() keeps the new session (keepRenewed)
    setDone(true);
  });
  if (!c || c.emailVerified || !c.phoneVerified) return null;
  return <Card style={{ marginBottom: S.md }}>
    <Text accessibilityRole="header" style={T.h3}>{c.noEmail ? $t("app.components.OwnEmail.add_title", "Add your email") : $t("app.components.OwnEmail.title", "Confirm your email")}</Text>
    {done ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 6 }]}>{$t("app.components.OwnEmail.done", "Confirmed. You can now sign in with it. Your other devices were signed out.")}</Text> : !sent ? <>
      {c.noEmail ? <><Text style={[T.small, { marginVertical: 8 }]}>{$t("app.components.OwnEmail.add_why", "Your account has only a mobile number. Add an email so you can get back in if you lose the number. We send one code to your phone and one to the email.")}</Text>
        <Field label={$t("app.components.OwnEmail.add_label", "Email")} value={mail} onChangeText={setMail} autoCapitalize="none" keyboardType="email-address" placeholder={$t("app.components.OwnEmail.you_example_com", "you@example.com")} /></> : null}
      {c.noEmail ? null : <Text style={[T.small, { marginVertical: 8 }]}>{c.email}. {$t("app.components.OwnEmail.why", "We send one code to your phone and one to this email. Afterwards you can sign in with it, your other devices are signed out, and payouts pause for 72 hours.")}</Text>}
      <Btn disabled={busy || (!!c.noEmail && mail.trim().length < 5)} title={$t("app.components.OwnEmail.send", "Send codes")} onPress={start} />
    </> : <>
      <Field label={sayWith($t('app.components.OwnEmail.code_to', "Code sent to {x}"), sent.phone)} value={p} onChangeText={x => setP(six(x))} keyboardType="number-pad" maxLength={6} />
      <Field label={sayWith($t('app.components.OwnEmail.code_to', "Code sent to {x}"), sent.email)} value={e} onChangeText={x => setE(six(x))} keyboardType="number-pad" maxLength={6} />
      {sent.needsTotp ? <Field label={$t("app.components.OwnEmail.totp", "Authenticator code")} value={totp} onChangeText={x => setTotp(six(x))} keyboardType="number-pad" maxLength={6} /> : null}
      {sent.demoCodes?.phone || sent.demoCodes?.email ? <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.components.OwnEmail.demo", "Demo codes:")} {sent.demoCodes.phone} · {sent.demoCodes.email}</Text> : null}
      <Btn disabled={busy || p.length !== 6 || e.length !== 6 || (sent.needsTotp && totp.length !== 6)} title={$t("app.components.OwnEmail.confirm", "Confirm")} onPress={confirm} />
      <Btn small kind="ghost" disabled={busy} title={$t("app.components.OwnEmail.again", "Send new codes")} onPress={start} style={{ marginTop: 8, alignSelf: 'flex-start' }} />
    </>}
    {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 8 }]}>{no}</Text> : null}
  </Card>;
}
