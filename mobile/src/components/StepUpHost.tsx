// Step-up prompt (dendo-01 #281): a sensitive request answered 401 {detail:{code:'step_up_required', scope, methods}}
// opens this sheet; the person confirms with password, authenticator code or an emailed code; lib/api retries once
// with the X-Step-Up token. Cancel → the original request fails with the server's message.
import React, { useEffect, useState } from 'react';
import { View, Text, Modal } from 'react-native';
import { create } from 'zustand';
import { C, S, T } from '../theme/tokens';
import { Card, Btn, Chip, Field } from './UI';

type Ask = { scope: string; methods: string[]; resolve: (token: string | null) => void };
export const useStepUp = create<{ ask: Ask | null }>(() => ({ ask: null }));
export const requestStepUp = (scope: string, methods: string[]) => new Promise<string | null>(resolve => { useStepUp.getState().ask?.resolve(null); useStepUp.setState({ ask: { scope, methods, resolve } }); });   // one question at a time: the earlier one is answered "no", never left open

const LABEL: Record<string, string> = { password: 'Password', totp: 'Authenticator', email_code: 'Email code', sms_code: 'SMS code' };

let asked = 0; const ids = new WeakMap<Ask, number>();
const idOf = (a: Ask) => { if (!ids.has(a)) ids.set(a, ++asked); return ids.get(a)!; };
/** One sheet per question: what was typed, chosen or sent for one is never there for the next. */
export function StepUpHost() { const ask = useStepUp(s => s.ask); return ask ? <Sheet key={idOf(ask)} ask={ask} /> : null; }

function Sheet({ ask }: { ask: Ask }) {
  useEffect(() => {   // another account, or signed out: the question is over, answered "no"
    const { useSession } = require('../lib/api'); const who = useSession.getState().activeId;
    return useSession.subscribe((x: any) => { if (x.activeId !== who) done(null); });
  }, []);
  const [how, setHow] = useState<string | null>(null); const [v, setV] = useState('');
  const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null); const [sent, setSent] = useState(false);
  const method = how ?? ask.methods[0] ?? 'password'; const byCode = method === 'email_code' || method === 'sms_code'; const channel = method === 'sms_code' ? 'sms' : 'email';
  const done = (tok: string | null) => { ask.resolve(tok); if (useStepUp.getState().ask === ask) useStepUp.setState({ ask: null }); };   // a newer question is never closed by an older one's answer
  const { call } = require('../lib/api');  // lazy: lib/api imports this file
  const sendCode = () => call('POST', '/me/step-up/code', { scope: ask.scope, channel }).then(() => setSent(true)).catch((e: any) => setErr(e.message));
  const confirm = async () => {
    setBusy(true); setErr(null);
    try {
      const body: any = { scope: ask.scope };
      if (method === 'password') body.password = v; else if (method === 'totp') body.totp = v.trim(); else { body.code = v.trim(); body.channel = channel; }
      const r = await call('POST', '/me/step-up', body); done(r.stepUpToken);
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };
  return (
    <Modal transparent animationType="fade" visible onRequestClose={() => done(null)}>
      <View style={{ flex: 1, backgroundColor: 'rgba(0,0,0,.5)', justifyContent: 'center', padding: S.lg }}>
        <Card>
          <Text style={[T.h3, { marginBottom: 6 }]}>Confirm it's you</Text>
          <Text style={[T.small, { marginBottom: S.md }]}>This action needs a quick check. It lasts a few minutes.</Text>
          {ask.methods.length > 1 ? <View style={{ flexDirection: 'row', gap: 8, marginBottom: 8 }}>{ask.methods.map(m => <Chip key={m} label={LABEL[m] ?? m} active={method === m} onPress={() => { setHow(m); setV(''); setSent(false); setErr(null); }} />)}</View> : null}
          {byCode && !sent ? <Btn small kind="ghost" title={channel === 'sms' ? 'Text me a code' : 'Email me a code'} onPress={sendCode} /> : null}
          {!byCode || sent ? <Field value={v} onChangeText={setV} placeholder={method === 'password' ? 'Password' : '6-digit code'} secureTextEntry={method === 'password'} keyboardType={method === 'password' ? 'default' : 'number-pad'} maxLength={method === 'password' ? 200 : 6} /> : null}
          {err ? <Text style={[T.small, { color: C.danger, marginTop: 6 }]}>{err}</Text> : null}
          <View style={{ flexDirection: 'row', gap: 8, marginTop: S.md }}>
            <Btn small title={busy ? 'Checking…' : 'Confirm'} disabled={busy || !v.trim()} onPress={confirm} />
            <Btn small kind="ghost" title="Cancel" onPress={() => done(null)} />
          </View>
        </Card>
      </View>
    </Modal>
  );
}
