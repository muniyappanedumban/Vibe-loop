// The form inside a lead-form ad (features.adLeadForm, OFF). Nothing is filled in for the person and nothing is sent before they tick the box.
import { vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import React, { useState } from 'react';
import { Linking, Text, View } from 'react-native';
import { C, T } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { adFormGap, type AdField, type AdForm } from '../lib/adForm';
import { linkKey } from '../lib/linkKey';
import { Btn, Field, Toggle } from './UI';

/** `shown`: ends when the server knows this person was shown the ad; it takes answers from nobody else. */
export function AdLeadForm({ form, sponsor, shown, onClose }: { form: AdForm; sponsor: string; shown: () => Promise<unknown>; onClose: () => void }) {
  const [v, setV] = useState<Partial<Record<AdField, string>>>({}); const [ok, setOk] = useState(false);
  const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null); const [done, setDone] = useState<string | null>(null);
  const label: Record<AdField, string> = {
    name: $t("app.components.AdLeadForm.name", "Name"), phone: $t("app.components.AdLeadForm.phone", "Phone (10 digits)"),
    email: $t("app.components.AdLeadForm.email", "Email"), city: $t("app.components.AdLeadForm.city", "City") };
  const agree = $t("app.components.AdLeadForm.agree", "Share these details with this business");
  const privacy = () => { Linking.openURL(form.privacyUrl).catch(() => {}); };
  const send = async () => {
    const gap = adFormGap(form.fields, v);
    if (gap) return setErr(`${$t("app.components.AdLeadForm.check", "Please check:")} ${label[gap]}`);
    const mine = scope(); setBusy(true); setErr(null);
    try {
      await shown(); if (!same(mine)) return;      // never sent from another account than the one that filled it in
      const r = await call<{ duplicate?: boolean; thankYou?: string }>('POST', `/ads/creatives/${form.id}/lead`, { fields: v, consent: true, ...(form.toList ? { listSeen: true } : {}) });
      setDone(r.duplicate ? $t("app.components.AdLeadForm.already", "You already sent your details to this business.") : r.thankYou || $t("app.components.AdLeadForm.sent", "Your details were sent."));
    } catch (e: any) { setErr(e?.message ?? $t("app.components.AdLeadForm.not_sent", "Your details could not be sent. Try again.")); } finally { setBusy(false); }
  };
  if (done) return <View style={{ marginTop: 12 }}><Text accessibilityRole="alert" style={T.body}>{done}</Text>
    <Btn small kind="ghost" title={$t("app.components.AdLeadForm.close", "Close")} style={{ marginTop: 10 }} onPress={onClose} /></View>;
  return <View style={{ marginTop: 14 }}>
    {form.fields.map(k => <Field key={k} label={label[k]} value={v[k] ?? ''} maxLength={120} editable={!busy} onChangeText={x => setV(s => ({ ...s, [k]: x }))}
      keyboardType={k === 'phone' ? 'phone-pad' : k === 'email' ? 'email-address' : 'default'} autoCapitalize={k === 'email' ? 'none' : 'words'} />)}
    {form.toList ? <Text style={[T.small, { color: C.ink, marginBottom: 10 }]}>{$t('app.components.AdLeadForm.to_list', 'This business also copies your details to its customer list at another company. They stay there after they are deleted here.')}</Text> : null}
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
      <View style={{ flex: 1 }}><Text style={T.small}>{agree}</Text><Text style={[T.small, { fontWeight: '700', color: C.ink }]} numberOfLines={2}>{sponsor}</Text></View>
      <Toggle value={ok} onChange={setOk} label={agree} />
    </View>
    <Text {...linkKey(privacy)} style={[T.small, { color: linkInk(), paddingVertical: vsp(12) }]} onPress={privacy}>{$t("app.components.AdLeadForm.privacy", "How this business uses your details")}</Text>
    <Text style={[T.small, { marginBottom: 10 }]}>{$t("app.components.AdLeadForm.kept", "Days until your details are deleted here:")} {form.keptDays}</Text>
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: 8 }]}>{err}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
      <Btn small title={busy ? $t("app.components.AdLeadForm.sending", "Sending…") : $t("app.components.AdLeadForm.send", "Send")} disabled={!ok || busy} onPress={send} />
      <Btn small kind="ghost" title={$t("app.components.AdLeadForm.cancel", "Cancel")} disabled={busy} onPress={onClose} />
    </View>
  </View>;
}
