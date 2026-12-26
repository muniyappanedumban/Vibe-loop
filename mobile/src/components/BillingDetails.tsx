// A buyer's business name, GSTIN and address for their next receipts (buyerGstin, OFF). Old receipts never change.
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { t as $t, useSwitch } from '../lib/config';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { cleanGstin, gstinShape } from '../lib/planPause';
import { Btn, Card, Field, LoadState } from './UI';

type Bill = { name: string; gstin: string; address: string }; const NONE: Bill = { name: '', gstin: '', address: '' };
export function BillingDetails() {
  const on = useSwitch('buyerGstin'); const [has, setHas] = useState(false); const [f, setF] = useState<Bill>(NONE); const [open, setOpen] = useState(false); const [busy, setBusy] = useState(false); const [say, setSay] = useState<{ ok: boolean; text: string } | null>(null);
  const take = (d: Bill | null | undefined) => { setHas(!!d); setF(d ?? NONE); };
  const [bad, setBad] = useState<string | null>(null);
  const load = useCallback(() => { let live = true; setBad(null); if (on && online()) call<{ details: Bill | null }>('GET', '/me/billing-details').then(r => { if (live) take(r?.details); }).catch((e: any) => { if (live) setBad(e?.message ?? ''); }); return () => { live = false; }; }, [on]); useEffect(load, [load]);
  const run = async (f2: () => Promise<{ details: Bill | null }>, done: string) => { if (busy) return; const mine = scope(); setBusy(true); setSay(null);
    try { const r = await f2(); if (same(mine)) { take(r.details); setSay({ ok: true, text: done }); setOpen(false); } } catch (e: any) { if (same(mine)) setSay({ ok: false, text: e?.message ?? '' }); } finally { setBusy(false); } };
  if (!on) return null; const g = cleanGstin(f.gstin); const ready = f.name.trim().length > 1 && f.address.trim().length > 4 && gstinShape(g);
  return <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t('app.components.BillingDetails.title', 'GST details for my receipts')}</Text>
    <Text style={[T.small, { marginVertical: 6 }]}>{has && !open ? `${f.name} · ${f.gstin}` : $t('app.components.BillingDetails.help', 'For a business with a GST number. They are used for payments from now on; older receipts stay as they are.')}</Text>
    {bad !== null ? <LoadState err={bad || $t('app.ux6.load_failed', "Couldn't load this. Try again.")} onRetry={load} /> : open ? <><Field label={$t('app.components.BillingDetails.name', 'Business name')} value={f.name} onChangeText={(x: string) => setF({ ...f, name: x })} maxLength={120} />
      <Field label={$t("app.components.BillingDetails.gstin", "GSTIN")} value={f.gstin} autoCapitalize="characters" onChangeText={(x: string) => setF({ ...f, gstin: x })} maxLength={20} />
      <Field label={$t('app.components.BillingDetails.address', 'Address')} value={f.address} onChangeText={(x: string) => setF({ ...f, address: x })} maxLength={300} />
      <Btn title={$t('app.components.BillingDetails.save', 'Save')} disabled={busy || !ready} onPress={() => void run(() => call('PUT', '/me/billing-details', { ...f, gstin: g }), $t('app.components.BillingDetails.saved', 'Saved'))} /></>
      : <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}><Btn small kind="ghost" title={has ? $t('app.components.BillingDetails.change', 'Change') : $t('app.components.BillingDetails.add', 'Add')} onPress={() => setOpen(true)} />
        {has ? <Btn small kind="ghost" title={$t('app.components.BillingDetails.remove', 'Remove')} disabled={busy} onPress={() => void run(() => call('DELETE', '/me/billing-details'), $t('app.components.BillingDetails.removed', 'Removed'))} /> : null}</View>}
    {say ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 8 }, say.ok ? null : { color: C.danger }]}>{say.text}</Text> : null}</Card>;
}
