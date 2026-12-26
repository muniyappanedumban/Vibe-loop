// #86 KYC-UI: creator payout details (GET/PUT /me/kyc). Legal name + PAN + a bank account (with IFSC) or a UPI id.
// The server stores them encrypted and only ever returns masked values; any change goes back to "pending" review.
import { StateRing } from '../components/MoneyTop';
import { stateOf } from '../lib/moneyRing';
import { Ev } from '../lib/motionEvent';
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { useSkyline } from '../theme/skylineHooks';
import { Screen, Header, Card, Btn, Field, Row, Segmented, Tag, LoadError, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';

export type Kyc = { status: 'none' | 'pending' | 'verified' | 'rejected'; required: boolean; legalName?: string; pan?: string; bank?: { account: string; ifsc: string } | null; vpa?: string | null; note?: string; at?: number; reviewedAt?: number | null };
const PAN = /^[A-Z]{5}[0-9]{4}[A-Z]$/; const IFSC = /^[A-Z]{4}0[A-Z0-9]{6}$/; const VPA = /^[\w.\-]{2,256}@[a-zA-Z]{2,64}$/;
export const KYC_LABEL: Record<Kyc['status'], { t: string; tone: string; bg: string }> = {
  none: { t: 'Not added', tone: C.inkSoft, bg: C.track }, pending: { t: 'In review', tone: C.warn, bg: C.warnSoft },
  verified: { t: 'Verified', tone: C.money, bg: C.moneySoft }, rejected: { t: 'Needs a fix', tone: C.danger, bg: C.dangerSoft },
};

/** Small status card for Cashout / Bag Check: tells the creator where their payout details stand. */
export function KycStatusCard({ navigation }: { navigation: any }) {
  const sky = useSkyline('glow');   // Skyline ON: the status pill in sentence case
  const [k, setK] = useState<Kyc | null>(null);
  useEffect(() => { if (online()) call<Kyc>('GET', '/me/kyc').then(setK).catch(() => setK(null)); }, []);
  if (!k) return null;
  const l = KYC_LABEL[k.status];
  return (
    <Card style={{ marginBottom: S.md }} onPress={() => navigation.navigate('PayoutDetails')}>
      <Row icon="shield" title={$t("app.screens.PayoutDetails.payout_details", "Payout details")} sub={k.status === 'verified' ? `${k.bank ? `Bank ${k.bank.account}` : `UPI ${k.vpa}`}` : k.status === 'rejected' ? (k.note || 'Please fix and resubmit') : k.status === 'pending' ? 'Finance is checking your details' : k.required ? $t('app.PayoutDetails.add_them_before_your_first_cas', 'Add them before your first cashout') : $t('app.PayoutDetails.add_where_your_earnings_should', 'Add where your earnings should go')}
        right={<Tag label={sky ? l.t : l.t.toUpperCase()} color={l.tone} bg={l.bg} />} />
    </Card>
  );
}

export function PayoutDetails({ navigation }: any) {
  const sky = useSkyline('glow');   // Skyline ON: the status pill in sentence case
  const { toast, show } = useToast(); const [k, setK] = useState<Kyc | null>(null); const [err, setErr] = useState<string | null>(null);
  const [edit, setEdit] = useState(false); const [busy, setBusy] = useState(false);
  const [name, setName] = useState(''); const [pan, setPan] = useState(''); const [how, setHow] = useState<'bank' | 'upi'>('bank');
  const [acct, setAcct] = useState(''); const [acct2, setAcct2] = useState(''); const [ifsc, setIfsc] = useState(''); const [vpa, setVpa] = useState('');
  const load = () => { setErr(null); call<Kyc>('GET', '/me/kyc').then(r => { setK(r); setEdit(r.status === 'none' || r.status === 'rejected'); if (r.legalName) setName(r.legalName); if (r.vpa && !r.bank) setHow('upi'); }).catch(e => setErr(e.message)); };
  useEffect(() => { if (online()) load(); }, []);
  const problems = [
    name.trim().length < 3 && 'Enter your name exactly as on your PAN',
    !PAN.test(pan.trim().toUpperCase()) && 'PAN looks like ABCDE1234F',
    how === 'bank' && !/^\d{6,20}$/.test(acct) && 'Account number is 6–20 digits',
    how === 'bank' && acct !== acct2 && 'Account numbers don’t match',
    how === 'bank' && !IFSC.test(ifsc.trim().toUpperCase()) && 'IFSC looks like HDFC0001234',
    how === 'upi' && !VPA.test(vpa.trim()) && 'UPI id looks like name@bank',
  ].filter(Boolean) as string[];
  const submit = async () => {
    if (problems.length) return show(problems[0], 'err');
    setBusy(true);
    try {
      const r = await call<Kyc>('PUT', '/me/kyc', { legalName: name.trim(), pan: pan.trim().toUpperCase(), ...(how === 'bank' ? { bankAccount: acct, ifsc: ifsc.trim().toUpperCase() } : { vpa: vpa.trim() }) });
      setK({ ...r, required: k?.required ?? true }); setEdit(false); setPan(''); setAcct(''); setAcct2(''); setVpa('');
      show('Sent for review — we’ll let you know');
    } catch (e: any) { show(e.status === 403 ? 'Payouts are for adults (18+)' : e.message, 'err'); } finally { setBusy(false); }
  };
  if (!online()) return <Screen><Header title={$t("app.screens.PayoutDetails.payout_details", "Payout details")} /><Card><Text style={T.small}>{$t("app.screens.PayoutDetails.sign_in_to_add_payout_details", "Sign in to add payout details.")}</Text></Card></Screen>;
  const l = k ? KYC_LABEL[k.status] : null;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.PayoutDetails.payout_details", "Payout details")} sub={$t("app.screens.PayoutDetails.where_your_earnings_go_kyc", "Where your earnings go · KYC")} />
      {err ? <LoadError msg={err} onRetry={load} /> : !k ? <SkeletonCard media={false} /> : (<>
        <Card>
          {k.status !== 'none' ? <StateRing {...stateOf(k.status)} size={72} /> : null}
          <Row icon="shield" title={l!.t} sub={k.status === 'verified' ? 'Cashouts go to the account below' : k.status === 'pending' ? 'Finance usually checks within 2 working days' : k.status === 'rejected' ? (k.note || 'Please fix the details and send again') : k.required ? $t('app.PayoutDetails.needed_before_your_first_casho', 'Needed before your first cashout') : $t('app.PayoutDetails.optional_for_now', 'Optional for now')}
            right={<Ev motionKey="both.r72_shared_bank_verified_tick" kind="pop" when={k.status === 'verified'} trigger={k.status}><Tag label={sky ? l!.t : l!.t.toUpperCase()} color={l!.tone} bg={l!.bg} /></Ev>} />
          {k.status !== 'none' ? (<>
            <Row icon="user" title={k.legalName ?? ''} sub={`PAN ${k.pan ?? ''}`} />
            {k.bank ? <Row icon="wallet" title={`Bank ${k.bank.account}`} sub={`IFSC ${k.bank.ifsc}`} /> : null}
            {k.vpa ? <Row icon="cash" title={`UPI ${k.vpa}`} sub={$t("app.screens.PayoutDetails.paid_by_upi", "Paid by UPI")} /> : null}
          </>) : null}
          {!edit && k.status !== 'none' ? <Btn small kind="ghost" title={$t("app.screens.PayoutDetails.change_details", "Change details")} icon="wand" style={{ marginTop: 10 }} onPress={() => setEdit(true)} /> : null}
        </Card>
        {edit ? (<>
          <Text style={[T.tiny, { marginTop: S.lg, marginBottom: 8 }]}>{$t("app.screens.PayoutDetails.your_details", "YOUR DETAILS")}</Text>
          <Field label={$t("app.screens.PayoutDetails.legal_name_as_on_pan", "Legal name (as on PAN)")} value={name} onChangeText={setName} autoCapitalize="words" maxLength={120} />
          <Field label={$t("app.screens.PayoutDetails.pan", "PAN")} value={pan} onChangeText={t => setPan(t.toUpperCase())} autoCapitalize="characters" maxLength={10} placeholder={$t("app.screens.PayoutDetails.abcde1234f", "ABCDE1234F")} />
          <Text style={[T.tiny, { marginTop: 6, marginBottom: 8 }]}>{$t("app.screens.PayoutDetails.pay_me_by", "PAY ME BY")}</Text>
          <Segmented options={[{ key: 'bank', label: 'Bank account' }, { key: 'upi', label: 'UPI' }]} value={how} onChange={setHow} style={{ marginBottom: 12 }} />
          {how === 'bank' ? (<>
            <Field label={$t("app.screens.PayoutDetails.account_number", "Account number")} value={acct} onChangeText={t => setAcct(t.replace(/\D/g, ''))} keyboardType="number-pad" maxLength={20} secureTextEntry />
            <Field label={$t("app.screens.PayoutDetails.re_enter_account_number", "Re-enter account number")} value={acct2} onChangeText={t => setAcct2(t.replace(/\D/g, ''))} keyboardType="number-pad" maxLength={20} />
            <Field label={$t("app.screens.PayoutDetails.ifsc", "IFSC")} value={ifsc} onChangeText={t => setIfsc(t.toUpperCase())} autoCapitalize="characters" maxLength={11} placeholder={$t("app.screens.PayoutDetails.hdfc0001234", "HDFC0001234")} />
          </>) : <Field label={$t("app.screens.PayoutDetails.upi_id", "UPI id")} value={vpa} onChangeText={setVpa} autoCapitalize="none" placeholder={$t("app.screens.PayoutDetails.name_bank", "name@bank")} maxLength={320} />}
          {problems.length && (name || pan || acct || vpa) ? <Text style={[T.small, { color: C.danger, marginBottom: 8 }]}>{problems[0]}</Text> : null}
          <Btn title={busy ? $t('app.PayoutDetails.sending', 'Sending…') : $t('app.PayoutDetails.send_for_review', 'Send for review')} icon="check" disabled={busy} onPress={submit} />
          {k.status !== 'none' ? <Btn kind="ghost" small title={$t("app.screens.PayoutDetails.cancel", "Cancel")} style={{ marginTop: 8 }} onPress={() => setEdit(false)} /> : null}
        </>) : null}
        <Text style={[T.small, { marginTop: S.lg }]}>{$t("app.screens.PayoutDetails.your_pan_and_account_are_encrypted_and_o", "Your PAN and account are encrypted and only shown masked — even to our team. Changing them sends them back for review.")}</Text>
      </>)}
    </Screen>{toast}</View>
  );
}
