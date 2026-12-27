// Memberships for 3 months or a year, and a membership as a present (features.memberTerms, memberGifts, both OFF; server backend/app/creator_income.py). Used by screens/Memberships.tsx only.
import { t as $t, useConfig } from '../lib/config';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, ToggleRow } from './UI';
import { RefundRule } from './RefundRule';
import { PartsOffer } from './PayParts';
import { call } from '../lib/api';
import { useGet } from '../lib/useGet';
import { payTitle, usePayShown } from '../lib/payShown';
import { checkout } from '../screens/Money2';
import { lengths, MIN, rupees, termsReady, type Tier } from '../lib/members';

const K = 'app.components.MemberExtras.';
type Show = (m: string, k?: 'ok' | 'err') => void;
const useOn = (k: 'memberTerms' | 'memberGifts') => useConfig(s => (s.cfg.features as any)[k] === true);
const row = { flexDirection: 'row', flexWrap: 'wrap', gap: 8 } as const;
const daysName = (d: number) => (d === 90 ? $t(K + 'm3', '3 months') : d === 365 ? $t(K + 'y1', '1 year') : $t(K + 'd30', '30 days'));

/** The creator's prices for a longer time, on the tier's own card. */
export function TierTerms({ tier, show, done }: { tier: Tier; show: Show; done: () => void }) {
  const on = useOn('memberTerms'); const now = (d: number) => { const p = tier.terms?.find(x => x.days === d)?.price; return p ? String(p / 100) : ''; };
  const [open, setOpen] = useState(false); const [m3, setM3] = useState(now(90)); const [y1, setY1] = useState(now(365)); const [busy, setBusy] = useState(false);
  if (!on || !tier.active) return null;
  const r = termsReady(m3, y1, tier.price), said = (tier.terms ?? []).map(x => `${daysName(x.days)} ${rupees(x.price)}`).join(', ');
  const save = async () => { if (!r.ok || busy) return; setBusy(true); try { await call('PUT', `/me/earn/tiers/${encodeURIComponent(tier.id)}/terms`, r.body); show($t(K + 'saved', 'Saved')); setOpen(false); done(); } catch (e: any) { show(e?.message ?? $t(K + 'wrong', 'Something went wrong'), 'err'); } finally { setBusy(false); } };
  return <View style={{ marginTop: 8 }}>{said ? <Text style={T.small}>{said}</Text> : null}
    {!open ? <Btn small kind="ghost" title={$t(K + 'longer', 'Prices for longer')} style={{ marginTop: 8, alignSelf: 'flex-start' }} onPress={() => setOpen(true)} /> : <View style={{ marginTop: 8 }}>
      <Field label={$t(K + 'm3_price', '3 months, in rupees')} placeholder={$t(K + 'empty', 'Empty means not offered')} value={m3} onChangeText={setM3} keyboardType="decimal-pad" maxLength={12} /><Field label={$t(K + 'y1_price', '1 year, in rupees')} placeholder={$t(K + 'empty', 'Empty means not offered')} value={y1} onChangeText={setY1} keyboardType="decimal-pad" maxLength={12} />
      {r.ok ? null : <Text style={[T.small, { marginBottom: 8 }]} accessibilityLiveRegion="polite">{$t(K + 'range', '{time} can cost {a} to {b}, as much as paying each month.').replace('{time}', r.which === 'm3' ? daysName(90) : daysName(365)).replace('{a}', rupees(MIN)).replace('{b}', rupees(r.most))}</Text>}
      <View style={row}><Btn small title={$t(K + 'save', 'Save')} disabled={!r.ok || busy} onPress={save} /><Btn small kind="ghost" title={$t(K + 'back', 'Back')} disabled={busy} onPress={() => { setM3(now(90)); setY1(now(365)); setOpen(false); }} /></View></View>}</View>;
}

/** Join, or give it to somebody. With both switches off it is today's one button. The price on the button is the one that is sent. */
export function JoinOrGive(p: { tier: Tier; creatorId: string; show: Show }) { return usePayShown(['membership', 'gift']) ? <JoinOrGiveShown {...p} /> : null; }      // nothing about paying until the admin opens it
function JoinOrGiveShown({ tier, creatorId, show }: { tier: Tier; creatorId: string; show: Show }) {
  const terms = useOn('memberTerms'), gifts = useOn('memberGifts'); const all = terms ? lengths(tier) : lengths({ price: tier.price }); const [days, setDays] = useState(30); const [give, setGive] = useState(false); const [to, setTo] = useState(''); const [message, setMessage] = useState('');
  const l = all.find(x => x.days === days) ?? all[0], extra = terms || gifts ? { days: l.days, amount: l.price } : {};
  const pick = all.length > 1 ? <View style={[row, { marginTop: 8 }]}>{all.map(x => <Chip key={x.days} label={`${daysName(x.days)} ${rupees(x.price)}`} active={x.days === l.days} onPress={() => setDays(x.days)} />)}</View> : null;
  if (give) return <View style={{ marginTop: 8 }}>{pick}<Field label={$t(K + 'to', 'Their username')} value={to} onChangeText={setTo} autoCapitalize="none" autoCorrect={false} maxLength={60} /><Field label={$t(K + 'msg', 'A few words, if you like')} value={message} onChangeText={setMessage} maxLength={80} />
    <Text style={[T.small, { marginBottom: 8 }]}>{$t(K + 'give_rule', 'You can give it to somebody who follows you. They get it when your payment is confirmed. It isn’t renewed by itself.')}</Text><RefundRule creatorId={creatorId} />
    <View style={row}><Btn small title={$t(K + 'give_for', 'Give it for {sum}').replace('{sum}', rupees(l.price))} disabled={to.trim().replace(/^@/, '').length < 2} onPress={() => checkout('/earn/memberships/gift', { tierId: tier.id, to: to.trim(), message: message.trim(), ...extra }, show)} /><Btn small kind="ghost" title={$t(K + 'back', 'Back')} onPress={() => setGive(false)} /></View></View>;
  return <>{tier.joined ? <Text style={[T.body, { marginTop: 8 }]}>{$t('app.screens.Memberships.you_have_this_one', 'You have this one.')}</Text> : <>{pick}<RefundRule creatorId={creatorId} /><Btn small title={payTitle(rupees(l.price))} style={{ marginTop: 8 }} onPress={() => checkout('/earn/memberships/join', { tierId: tier.id, ...extra }, show)} /><PartsOffer kind="membership" amount={l.price} path="/earn/memberships/join" body={{ tierId: tier.id, ...extra }} show={show} /></>}
    {gifts ? <Btn small kind="ghost" title={$t(K + 'give', 'Give it to somebody')} style={{ marginTop: 8 }} onPress={() => setGive(true)} /> : null}</>;
}

/** Each person decides whether others may give them a membership. */
export function TakeGifts({ show }: { show: Show }) {
  const on = useOn('memberGifts'); const { d, setD } = useGet<{ take: boolean }>(on ? '/me/memberships/gifts' : null); const [busy, setBusy] = useState(false); if (!on || !d) return null;
  const set = async (take: boolean) => { if (busy) return; setBusy(true); try { setD(await call<{ take: boolean }>('PUT', '/me/memberships/gifts', { take })); } catch (e: any) { show(e?.message ?? $t(K + 'wrong', 'Something went wrong'), 'err'); } finally { setBusy(false); } };
  return <Card style={{ marginTop: S.md }}><ToggleRow label={$t(K + 'take', 'People I follow may give me a membership')} value={d.take} onChange={set} /></Card>;
}
