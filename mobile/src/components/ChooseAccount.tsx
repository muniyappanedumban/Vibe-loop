// R153: the SMS code was right and the number has several accounts. The ones this phone knows open with a tap; any other one is
// named by the person and proved by its email code or authenticator app. Nothing here says which accounts the number has.
import { sayWith } from '../lib/sayWith';
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Field, Row } from './UI';
import { phoneKnown, phoneOpen, phoneAsk, phoneProve, type LoginStep, type PhoneKnown } from '../lib/sync';

export function ChooseAccount({ ticket, onIn, onEnd, say }: { ticket: string; onIn: (r: LoginStep) => void; onEnd: () => void; say: (m: string, kind?: 'err') => void }) {
  const [known, setKnown] = useState<PhoneKnown[] | null>(null); const [account, setAccount] = useState(''); const [code, setCode] = useState('');
  const [sent, setSent] = useState<{ message: string; demoCode?: string } | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { let on = true; phoneKnown(ticket).then(a => on && setKnown(a)).catch(() => on && setKnown([])); return () => { on = false; }; }, [ticket]);
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e: any) { say(e.message, 'err'); } finally { setBusy(false); } };
  const open = (id: string) => run(async () => {
    try { onIn(await phoneOpen(ticket, id)); } catch (e) { setKnown(k => (k ?? []).filter(a => a.id !== id)); throw e; }      // a used key doesn't work twice: prove it below
  });
  const ask = () => run(async () => { setCode(''); setSent(await phoneAsk(ticket, account)); });
  const prove = () => run(async () => { try { onIn(await phoneProve(ticket, account, code)); } catch (e) { setCode(''); throw e; } });
  const named = account.trim().length >= 3;
  return (
    <View style={{ marginTop: S.lg }}>
      <Text style={T.body}>{$t("app.components.ChooseAccount.which_account", "This number has more than one account. Which one do you want to open?")}</Text>
      {known === null ? <ActivityIndicator color={C.violet} style={{ marginVertical: S.md }} /> : known.length ? (
        <Card style={{ marginVertical: S.md }}>{known.map(a => <Row key={a.id} icon="user" title={a.name} sub={a.handle} onPress={() => open(a.id)} />)}</Card>) : null}
      <Text style={[T.h3, { marginTop: S.md, marginBottom: S.sm }]}>{known?.length ? $t("app.components.ChooseAccount.another_account", "Another account") : $t("app.components.ChooseAccount.your_account", "Your account")}</Text>
      <Field label={$t("app.components.ChooseAccount.id_or_email", "@ID or email")} value={account} onChangeText={v => { setAccount(v); setSent(null); setCode(''); }} autoCapitalize="none" autoCorrect={false} placeholder="@yourname" />
      {sent ? (<>
        <Text style={[T.small, { marginBottom: S.sm }]} accessibilityLiveRegion="polite">{sent.message}</Text>
        {sent.demoCode ? <Text style={[T.small, { marginBottom: S.sm }]}>{sayWith($t('app.components.ChooseAccount.demo_code', "Demo mode. Your code is {x}"), sent.demoCode)}</Text> : null}
        <Field label={$t("app.components.ChooseAccount.code", "Code from your email or authenticator app")} value={code} onChangeText={v => setCode(v.replace(/[^0-9a-fA-F-]/g, '').slice(0, 19))} autoCapitalize="none" placeholder="123456" />
        <Btn title={$t("app.components.ChooseAccount.sign_in", "Sign in")} icon="lock" disabled={busy || !named || code.length < 6} onPress={prove} />
        <Btn kind="ghost" title={$t("app.components.ChooseAccount.new_code", "Send a new code")} disabled={busy} style={{ marginTop: S.sm }} onPress={ask} />
      </>) : <Btn title={$t("app.components.ChooseAccount.continue", "Continue")} disabled={busy || !named} onPress={ask} />}
      <Btn kind="ghost" title={$t("app.components.ChooseAccount.start_over", "Start over")} style={{ marginTop: S.md }} onPress={onEnd} />
    </View>
  );
}
