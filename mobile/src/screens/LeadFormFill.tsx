import { sayWith } from '../lib/sayWith';
import { usePayShown } from '../lib/payShown';
import { t as $t } from '../lib/config';
import { FixedFooter, FooterHost } from '../components/UI';
// Answer a lead form (HGV2-13 / vlq #347). Opened from a form link or QR: params { code }.
// Shows who receives the answers, why and for how long BEFORE anything is sent. Consent is required; marketing and
// "join their group" are separate boxes, both unticked by default. The server decides everything (adult check, caps,
// billing, join); this screen only shows what it says.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Screen, Header, Card, Btn, Field, ToggleRow, LoadError } from '../components/UI';
import { C, T } from '../theme/tokens';
import { call } from '../lib/api';
import { PaySheet, PayOrder } from '../components/PaySheet';
import { feeLine, footerMode, MyFee, NOT_CONFIRMED, payLabel } from '../lib/applyFee';

type Q = { id: string; label: string; type: 'text' | 'choice' | 'number' | 'yesno'; options: string[]; required: boolean };
type Form = { name: string; purpose: string; recipient?: string; consent: string; retentionDays: number; fields: string[]; questions: Q[];
  join?: { kind: 'group' | 'town'; refId: string } | null; thankYou?: string; applyFeePaise?: number | null; myFee?: MyFee };
const LABEL: Record<string, string> = { name: 'Name', phone: 'Phone (10 digits)', email: 'Email', city: 'City', state: 'State', pin: 'PIN code' };

export function LeadFormFill({ route, navigation }: any) {
  const code: string = route?.params?.code ?? ''; const shown = usePayShown('apply_fee');
  const [f, setF] = useState<Form | null>(null); const [err, setErr] = useState<string | null>(null);
  const [v, setV] = useState<Record<string, string>>({});
  const [consent, setConsent] = useState(false); const [mkt, setMkt] = useState(false); const [join, setJoin] = useState(false);
  const [busy, setBusy] = useState(false); const [done, setDone] = useState<any>(null); const [pay, setPay] = useState<PayOrder | null>(null);
  const load = () => { setErr(null); call<Form>('GET', `/f/${encodeURIComponent(code)}`).then(setF).catch(e => setErr(e?.message ?? 'This form is not available')); };
  useEffect(load, [code]);
  const set = (k: string, x: string) => setV(s => ({ ...s, [k]: x }));
  const send = async () => {
    setBusy(true); setErr(null);
    try { setDone(await call('POST', `/f/${encodeURIComponent(code)}`, { values: v, consent, marketingOptIn: mkt, join })); }
    catch (e: any) { if (e?.status === 402) { setErr(NOT_CONFIRMED); load(); } else setErr(e?.message ?? 'Could not send'); } finally { setBusy(false); }
  };
  const payFee = async () => {
    setBusy(true); setErr(null);
    try { setPay(await call<PayOrder>('POST', `/f/${encodeURIComponent(code)}/fee`, {})); }
    catch (e: any) { setErr(e?.message ?? 'The payment page could not be opened'); load(); } finally { setBusy(false); }
  };
  if (done) {
    const r = done.receipt;
    return <Screen><Header title={$t("app.screens.LeadFormFill.sent", "Sent")} /><Card>
      <Text style={T.h3}>{done.duplicate ? 'You already answered this form' : (done.thankYou || 'Thanks — your answers were sent.')}</Text>
      {r && <Text style={[T.small, { marginTop: 8 }]}>{sayWith($t('app.screens.LeadFormFill.shared_with', "Shared with {x}"), r.recipient)}: {r.shared.join(', ')}. Kept for {r.keptForDays} {$t("app.screens.LeadFormFill.days_marketing", "days. Marketing:")} {r.marketingOptIn ? 'yes' : 'no'}.</Text>}
      {r?.joined && <Text style={[T.small, { marginTop: 6 }]}>{{ joined: 'You joined their group.', already: 'You were already in their group.', full: 'Their group is full, so you were not added.', blocked: 'You were not added to their group.' }[r.joined as string]}</Text>}
      <Btn title={$t("app.screens.LeadFormFill.done", "Done")} onPress={() => navigation.goBack()} style={{ marginTop: 14 }} />
    </Card></Screen>;
  }
  if (!f) return <Screen><Header title={$t("app.screens.LeadFormFill.form", "Form")} />{err ? <LoadError msg={err} onRetry={load} /> : <Text style={T.small}>{$t("app.screens.LeadFormFill.loading", "Loading…")}</Text>}</Screen>;
  return <FooterHost><Screen>
    <Header title={f.name} sub={f.recipient ? `Answers go to ${f.recipient}` : undefined} />
    <Card><Text style={T.small}>{f.purpose}</Text><Text style={[T.small, { marginTop: 6, color: C.inkSoft }]}>{sayWith($t('app.screens.LeadFormFill.kept_for_x', "Kept for {x} days, then deleted."), f.retentionDays)}</Text></Card>
    {f.applyFeePaise && (shown || f.myFee) ? <Card style={{ marginTop: 12 }}><Text style={T.small}>{feeLine(f.applyFeePaise, f.myFee)}</Text></Card> : null}
    {f.fields.map(k => <Field key={k} label={LABEL[k] ?? k} value={v[k] ?? ''} onChangeText={x => set(k, x)} keyboardType={k === 'phone' || k === 'pin' ? 'number-pad' : k === 'email' ? 'email-address' : 'default'} />)}
    {f.questions.map(q => q.type === 'choice' || q.type === 'yesno'
      ? <View key={q.id} style={{ marginTop: 10 }}><Text style={T.small}>{q.label}{q.required ? ' *' : ''}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
            {(q.type === 'yesno' ? ['yes', 'no'] : q.options).map(o => <Btn key={o} small kind={v[q.id] === o ? 'prism' : 'ghost'} title={o} onPress={() => set(q.id, o)} />)}
          </View></View>
      : <Field key={q.id} label={q.label + (q.required ? ' *' : '')} value={v[q.id] ?? ''} onChangeText={x => set(q.id, x)} keyboardType={q.type === 'number' ? 'number-pad' : 'default'} />)}
    <Card style={{ marginTop: 12 }}>
      <ToggleRow value={consent} onChange={setConsent} label={f.consent} />
      <ToggleRow value={mkt} onChange={setMkt} label={$t("app.screens.LeadFormFill.they_may_also_send_me_offers_optional", "They may also send me offers (optional)")} />
      {f.join ? <ToggleRow value={join} onChange={setJoin} label={`Also add me to their ${f.join.kind === 'group' ? 'Hush group' : 'Town'} (optional)`} /> : null}
    </Card>
    {err && <Text style={[T.small, { color: C.danger, marginTop: 8 }]}>{err}</Text>}
  </Screen><FixedFooter>{footerMode(f.applyFeePaise, f.myFee) === 'pay' && shown
    ? <Btn title={busy ? 'Opening…' : payLabel(f.applyFeePaise!)} icon="cash" disabled={busy} onPress={payFee} style={{ flex: 1 }} />
    : <Btn title={busy ? 'Sending…' : 'Send'} disabled={!consent || busy} onPress={send} style={{ flex: 1 }} />}</FixedFooter>
    <PaySheet order={pay} title={`Application fee · ${f.name}`} onClose={() => { setPay(null); load(); }} /></FooterHost>;
}
