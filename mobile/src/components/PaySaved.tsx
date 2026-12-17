// Saved ways to pay, and "renew my plan by itself" (savedPay, autoRenew: OFF, test mode only). Server: pay_saved.py. The app never asks for a card or UPI number.
import { usePayShown } from '../lib/payShown';
import React, { useCallback, useEffect, useState } from 'react';
import { Text } from 'react-native';
import { confirm } from '../lib/dialog';
import { t as $t, useSwitch } from '../lib/config';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { day } from '../lib/myPlan';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Row, Section, Toggle } from './UI';

type Way = { id: string; kind: 'card' | 'upi'; label: string; at: number };
type Auto = { can: boolean; on: boolean; pay: Way | null; amount: number | null; display: string | null; renewsAt: number | null };
export function PaySaved({ show, onAuto }: { show: (m: string, k?: 'err') => void; /** the plan's own words change when it renews by itself */ onAuto?: (on: boolean) => void }) {
  const shown = usePayShown('subscription'); const savedOn = useSwitch('savedPay'); const autoOn = useSwitch('autoRenew'); const [ways, setWays] = useState<{ items: Way[]; open: boolean } | null>(null); const [auto, setAuto] = useState<Auto | null>(null); const [pick, setPick] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(() => { if (!savedOn || !online()) return; const me = scope(); call<any>('GET', '/me/saved-pay').then(r => { if (same(me)) setWays(r); }).catch(() => {}); if (autoOn) call<Auto>('GET', '/me/subscription/auto-renew').then(r => { if (same(me)) { setAuto(r); onAuto?.(r.on); } }).catch(() => {}); }, [savedOn, autoOn]);
  useEffect(load, [load]); if (!savedOn || !ways || (!shown && !ways.items.length && !auto?.on)) return null;      // closed: only what is saved, and stopping it
  const run = (f: Promise<any>, said: string) => { if (busy) return; setBusy(true); f.then(() => { show(said); load(); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const drop = async (w: Way) => { if (await confirm({ title: $t('app.components.PaySaved.remove_ask', 'Remove {name}?').replace('{name}', w.label), message: $t('app.components.PaySaved.remove_why', 'If your plan renews with it, that stops too.'), ok: $t('app.components.PaySaved.remove', 'Remove') })) run(call('DELETE', `/me/saved-pay/${w.id}`), $t('app.components.PaySaved.removed', 'Removed')); };
  const chosen = auto?.pay?.id ?? pick ?? ways.items[0]?.id;
  const setOn = async (on: boolean) => { if (!on) return run(call('PUT', '/me/subscription/auto-renew', { on: false }), $t('app.components.PaySaved.auto_off', 'Your plan no longer renews by itself'));
    if (!chosen) return show($t('app.components.PaySaved.add_first', 'Add a card or UPI first'), 'err');
    if (await confirm({ title: $t('app.components.PaySaved.auto_ask', 'Renew by itself?'), message: $t('app.components.PaySaved.auto_why', '{price} is taken when your plan ends. We tell you at least 24 hours before. If the price goes up, nothing is taken until you agree.').replace('{price}', auto?.display ?? ''), ok: $t('app.components.PaySaved.agree', 'Agree') })) run(call('PUT', '/me/subscription/auto-renew', { on: true, payId: chosen, amount: auto?.amount }), $t('app.components.PaySaved.auto_on', 'Your plan renews by itself')); };
  return <Section title={$t('app.components.PaySaved.title', 'Saved ways to pay')}><Card>
    {ways.items.map(w => <Row key={w.id} icon="cash" title={w.label} sub={w.kind === 'upi' ? 'UPI' : $t('app.components.PaySaved.card', 'Card')} right={<Btn small kind="ghost" title={$t('app.components.PaySaved.remove', 'Remove')} disabled={busy} onPress={() => drop(w)} />} />)}
    {!ways.items.length ? <Text style={T.small}>{$t('app.components.PaySaved.none', 'Nothing saved. LoopVib never sees your card or UPI number: the payment company keeps it.')}</Text> : null}
    {ways.open && shown ? <><Text style={[T.small, { marginTop: S.sm }]}>{$t('app.components.PaySaved.test', 'Test mode: no real money moves.')}</Text><Btn small kind="ghost" icon="plus" title={$t('app.components.PaySaved.add_upi', 'Add a test UPI')} disabled={busy} onPress={() => run(call('POST', '/me/saved-pay', { kind: 'upi' }), $t('app.components.PaySaved.saved', 'Saved'))} style={{ marginTop: S.sm }} />
      <Btn small kind="ghost" icon="plus" title={$t('app.components.PaySaved.add_card', 'Add a test card')} disabled={busy} onPress={() => run(call('POST', '/me/saved-pay', { kind: 'card' }), $t('app.components.PaySaved.saved', 'Saved'))} style={{ marginTop: S.sm }} /></> : <Text style={[T.small, { marginTop: S.sm }]}>{$t('app.components.PaySaved.not_open', 'You can’t add one yet. Pay as usual.')}</Text>}</Card>
    {autoOn && auto && (auto.on || (auto.can && shown)) ? <Card style={{ marginTop: S.sm }}><Row icon="loops" title={$t('app.components.PaySaved.auto', 'Renew my plan by itself')} sub={auto.on ? $t('app.components.PaySaved.auto_line', '{price} on {day}, from {way}. We tell you at least 24 hours before.').replace('{price}', auto.display ?? '').replace('{day}', auto.renewsAt ? day(auto.renewsAt) : '').replace('{way}', auto.pay?.label ?? '') : $t('app.components.PaySaved.auto_sub', 'You choose. You can stop it any time.')} right={<Toggle value={auto.on} onChange={setOn} label={$t('app.components.PaySaved.auto', 'Renew my plan by itself')} />} />
      {!auto.on && ways.items.length > 1 ? ways.items.map(w => <Chip key={w.id} label={w.label} active={chosen === w.id} onPress={() => setPick(w.id)} />) : null}</Card> : null}</Section>;
}
