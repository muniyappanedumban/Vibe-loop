// The buy button of a plan, with "Have a code?" (features.coupons, OFF). What a code changes is worked out by the server only:
// POST /money/coupon says the price before anything is paid, and /money/subscribe gets the same code.
import { sayWith } from '../lib/sayWith';
import { payTitle } from '../lib/payShown';
import React, { useRef, useState } from 'react';
import { View, Text } from 'react-native';
import { Btn, Card, Field } from './UI';
import { C, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { money } from '../lib/compare';
import { buyStep, type Buy } from '../lib/planCode';

type Offer = { code: string; amount: number; was: number; currency: string; note: string; about?: string };

export function PlanBuy({ planId, price, onBuy }: { planId: string; /** as shown on the card */ price: string; onBuy: (body: Buy) => void }) {
  const on = useConfig(x => (x.cfg.features as any).coupons === true); const [open, setOpen] = useState(false);
  const [code, setCode] = useState(''); const [offer, setOffer] = useState<Offer | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState(''); const now = useRef('');
  const type = (v: string) => { now.current = v; setCode(v); setOffer(null); setErr(''); };   // another code: the old price no longer counts
  const check = async () => {
    const c = code.trim(); if (!c || busy) return; setBusy(true); setErr('');
    try { const r = await call<Omit<Offer, 'code'>>('POST', '/money/coupon', { code: c, planId }); if (now.current.trim() === c) setOffer({ ...r, code: c }); }
    catch (e: any) { if (now.current.trim() === c) setErr(e?.message ?? $t("app.components.PlanBuy.did_not_work", "That didn't work. Try again.")); } finally { setBusy(false); }
  };
  const buy = () => { const b = buyStep(on, planId, code, offer?.code ?? null); if (b === 'check') check(); else onBuy(b); };
  const use = on ? offer : null;
  return <View style={{ marginTop: 12, gap: 8 }}>
    <Btn kind="lime" style={{ borderWidth: 2, borderColor: '#fff' }} title={payTitle(use ? money(use.amount, use.currency) : price)} disabled={busy} onPress={buy} />
    {!on ? null : !open ? <Btn small kind="ghost" title={$t("app.components.PlanBuy.have_a_code", "Have a code?")} onPress={() => setOpen(true)} /> : <Card>
      <Field label={$t("app.components.PlanBuy.code", "Code")} value={code} onChangeText={type} autoCapitalize="characters" autoCorrect={false} maxLength={40} onSubmitEditing={check} />
      <Btn small kind="ghost" title={$t("app.components.PlanBuy.check", "Check the code")} disabled={busy || !code.trim()} onPress={check} />
      {use ? <View accessibilityLiveRegion="polite" style={{ marginTop: 8 }}>
        <Text style={T.h3}>{money(use.amount, use.currency)}  <Text accessibilityLabel={sayWith($t('app.components.PlanBuy.instead_of', "instead of {x}"), money(use.was, use.currency))} style={[T.small, { textDecorationLine: 'line-through' }]}>{money(use.was, use.currency)}</Text></Text>
        {use.about ? <Text style={T.small}>{use.about}</Text> : null}<Text style={T.small}>{use.note}</Text></View> : null}
      {err ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: C.danger, marginTop: 8 }]}>{err} {$t("app.components.PlanBuy.or_without", "Clear the field to buy without a code.")}</Text> : null}
    </Card>}
  </View>;
}
