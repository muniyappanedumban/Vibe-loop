// Hand a paid plan to another person (planTransfer, OFF). Both say yes; no money moves. The server decides who can. Server: plan_give.py.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { date } from '../lib/locale';
import { sayWith } from '../lib/sayWith';
import { isGive, type Give } from '../lib/planGive';
import { Btn, Card, Field } from './UI';

const at = (h: string) => `@${h.replace(/^@/, '')}`;
export function PlanGive({ changed }: { changed: () => unknown }) {
  const [d, setD] = useState<Give | null>(null); const [open, setOpen] = useState(false); const [who, setWho] = useState(''); const [busy, setBusy] = useState(false); const [no, setNo] = useState('');
  useEffect(() => { let live = true; if (online()) call<any>('GET', '/me/subscription/give').then(r => { if (live && isGive(r)) setD(r); }).catch(() => {}); return () => { live = false; }; }, []);
  const run = async (f: () => Promise<any>, all = false) => { if (busy) return; const mine = scope(); setBusy(true); setNo('');
    try { const r = await f(); if (same(mine)) { if (isGive(r)) setD(r); setOpen(false); setWho(''); if (all) await changed(); } } catch (e: any) { if (same(mine)) setNo(e?.message ?? $t('app.components.PlanSeats.failed', "That didn't work. Try again.")); } finally { setBusy(false); } };
  const offer = () => run(async () => { const u = await call<{ id: string }>('GET', `/users/lookup?handle=${encodeURIComponent(who.trim())}`); return call<any>('POST', '/me/subscription/give', { userId: u.id }); });
  if (!d || !(d.got || d.offered || (d.on && d.canGive))) return null;
  return <Card style={{ marginTop: S.md }}>
    {d.got ? <><Text style={T.h3}>{sayWith($t('app.components.PlanGive.got', '{x} hands a plan over to you'), at(d.got.from))}</Text>
      <Text style={[T.body, { marginVertical: 8 }]}>{d.got.planName}. {sayWith($t('app.components.PlanGive.paid_until', 'It is paid until {x}.'), date(d.got.until))} {$t('app.components.PlanGive.nothing_now', 'You pay nothing now. After that you decide yourself whether to renew it, at the price of that day.')}</Text>
      <Btn title={$t('app.components.PlanGive.take', 'Yes, take it over')} disabled={busy} onPress={() => void run(() => call<any>('POST', '/me/subscription/give/answer', { id: d.got!.id, yes: true }), true)} />
      <Btn kind="ghost" title={$t('app.components.PlanGive.no_thanks', 'No, thanks')} disabled={busy} style={{ marginTop: S.sm }} onPress={() => void run(() => call<any>('POST', '/me/subscription/give/answer', { id: d.got!.id, yes: false }))} /></>
    : d.offered ? <><Text style={T.body}>{sayWith($t('app.components.PlanGive.waiting', 'You offered your plan to {x}. It stays yours until they say yes.'), at(d.offered.handle))}</Text>
      <Btn kind="ghost" title={$t('app.components.PlanGive.take_back', 'Take the offer back')} disabled={busy} style={{ marginTop: S.sm }} onPress={() => void run(() => call<any>('DELETE', '/me/subscription/give'))} /></>
    : open ? <><Text style={T.h3}>{$t('app.components.PlanGive.title', 'Hand your plan to somebody')}</Text>
      <Text style={[T.body, { marginVertical: 8 }]}>{$t('app.components.PlanGive.what', 'When they say yes, the plan and its paid days are theirs and yours ends. No money moves and nothing is paid back. People on your plan lose their places.')}</Text>
      <Field label={$t('app.components.PlanSeats.id', 'Their @ID')} placeholder="@name" value={who} onChangeText={setWho} autoCapitalize="none" autoCorrect={false} maxLength={40} />
      <Btn title={$t('app.components.PlanGive.offer', 'Offer my plan')} disabled={busy || who.trim().replace('@', '').length < 2} onPress={() => void offer()} />
      <Btn kind="ghost" title={$t('app.components.PlanPause.no', 'Not now')} style={{ marginTop: S.sm }} onPress={() => { setOpen(false); setNo(''); }} /></>
    : <Btn kind="ghost" title={$t('app.components.PlanGive.title', 'Hand your plan to somebody')} onPress={() => setOpen(true)} />}
    {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 8 }]}>{no}</Text> : null}</Card>;
}
