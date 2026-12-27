// Step-up prompt (server lane #281): a sensitive request answered 401 {detail:{code:'step_up_required', scope, methods}}
// opens this sheet; the person confirms with password, authenticator code or an emailed code; lib/api retries once
// with the X-Step-Up token. Cancel → the original request fails with the server's message.
import { t as $t } from '../lib/config';
import { MoModal } from '../lib/motion';
import React, { useState } from 'react';
import { View, Text, Modal } from 'react-native';
import { create } from 'zustand';
import { C, S, T } from '../theme/tokens';
import { Card, Btn, Chip, Field } from './UI';

type Ask = { scope: string; methods: string[]; resolve: (token: string | null) => void };
export const useStepUp = create<{ ask: Ask | null }>(() => ({ ask: null }));
export const requestStepUp = (scope: string, methods: string[]) => new Promise<string | null>(resolve => useStepUp.setState({ ask: { scope, methods, resolve } }));

const LABEL: Record<string, string> = { password: 'Password', totp: 'Authenticator', email_code: 'Email code', sms_code: 'SMS code' };

export function StepUpHost() {
  const ask = useStepUp(s => s.ask); const [how, setHow] = useState<string | null>(null); const [v, setV] = useState('');
  const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null); const [sent, setSent] = useState(false);
  if (!ask) return null;
  const method = how ?? ask.methods[0] ?? 'password'; const byCode = method === 'email_code' || method === 'sms_code';
  const done = (tok: string | null) => { ask.resolve(tok); if (useStepUp.getState().ask !== ask) return;   /* a second question came while this one was checked: it stays */ useStepUp.setState({ ask: null }); setV(''); setErr(null); setHow(null); setSent(false); };
  const { call } = require('../lib/api');  // lazy: lib/api imports this file
  const sendCode = () => call('POST', '/me/step-up/code', { scope: ask.scope, channel: method === 'sms_code' ? 'sms' : 'email' }).then(() => { if (useStepUp.getState().ask === ask) setSent(true); }).catch((e: any) => setErr(e.message));
  const confirm = async () => {
    setBusy(true); setErr(null);
    try {
      const body: any = { scope: ask.scope };
      if (method === 'password') body.password = v; else if (method === 'totp') body.totp = v.trim(); else { body.code = v.trim(); body.channel = method === 'sms_code' ? 'sms' : 'email'; }
      const r = await call('POST', '/me/step-up', body); done(r.stepUpToken);
    } catch (e: any) { if (useStepUp.getState().ask === ask) setErr(e.message); } finally { setBusy(false); }
  };
  return (
    <MoModal transparent animationType="fade" visible onRequestClose={() => done(null)}>
      <View style={{ flex: 1, backgroundColor: 'rgba(0,0,0,.5)', justifyContent: 'center', padding: S.lg }}>
        <Card>
          <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.components.StepUpHost.confirm_it_s_you", "Confirm it's you")}</Text>
          <Text style={[T.small, { marginBottom: S.md }]}>{$t("app.components.StepUpHost.this_action_needs_a_quick_check_it_lasts", "This action needs a quick check. It lasts a few minutes.")}</Text>
          {ask.methods.length > 1 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>{ask.methods.map(m => <Chip key={m} label={LABEL[m] ?? m} active={method === m} onPress={() => { setHow(m); setV(''); setErr(null); setSent(false); }} />)}</View> : null}
          {byCode && !sent ? <Btn small kind="ghost" title={method === 'sms_code' ? 'Text me a code' : 'Email me a code'} onPress={sendCode} /> : null}
          {!byCode || sent ? <Field value={v} onChangeText={setV} placeholder={method === 'password' ? 'Password' : '6-digit code'} secureTextEntry={method === 'password'} keyboardType={method === 'password' ? 'default' : 'number-pad'} maxLength={method === 'password' ? 200 : 6} /> : null}
          {err ? <Text accessibilityRole="alert" accessibilityLiveRegion="polite" style={[T.small, { color: C.danger, marginTop: 6 }]}>{err}</Text> : null}
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md }}>
            <Btn small title={busy ? 'Checking…' : 'Confirm'} disabled={busy || !v.trim()} onPress={confirm} />
            <Btn small kind="ghost" title={$t("app.components.StepUpHost.cancel", "Cancel")} onPress={() => done(null)} />
          </View>
        </Card>
      </View>
    </MoModal>
  );
}
