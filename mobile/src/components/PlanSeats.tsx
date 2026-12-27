// Plans with team seats: the owner gives them to people and takes them back. Shown only when the admin gave the plan seats. Server: plan_extras.py.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { C, T } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { Btn, Field, Row, Section } from './UI';
import { NextPeople } from './MorePeople';
import type { SeatsMine } from '../lib/planSeats';

type Seats = { seats: number; used: number; members: { id: string; handle: string | null }[]; more?: SeatsMine };
export function PlanSeats() {
  const [d, setD] = useState<Seats | null>(null); const [who, setWho] = useState(''); const [busy, setBusy] = useState(false); const [no, setNo] = useState(''); const [sure, setSure] = useState<string | null>(null);
  useEffect(() => { let live = true; if (online()) call<Seats>('GET', '/me/subscription/seats').then(r => { if (live) setD(r); }).catch(() => {}); return () => { live = false; }; }, []);   // refused = this plan has none
  const run = async (f: () => Promise<Seats>) => { if (busy) return; const mine = scope(); setBusy(true); setNo('');
    try { const r = await f(); if (same(mine)) { setD(r); setSure(null); setWho(''); } } catch (e: any) { if (same(mine)) setNo(e?.message ?? $t("app.components.PlanSeats.failed", "That didn't work. Try again.")); } finally { setBusy(false); } };
  const add = () => run(async () => { const u = await call<{ id: string }>('GET', `/users/lookup?handle=${encodeURIComponent(who.trim())}`); return call<Seats>('POST', '/me/subscription/seats', { userId: u.id }); });
  if (!d) return null;
  return <Section title={$t("app.components.PlanSeats.title", "People on my plan")}>
    {d.seats ? <Text style={T.small}>{d.used} / {d.seats} {$t("app.components.PlanSeats.used", "seats used. They get what your plan includes, and don't see what you pay.")}</Text> : null}
    {d.members.map(m => <Row key={m.id} title={m.handle ?? $t("app.components.PlanSeats.gone", "Deleted account")}
      right={<Btn small kind={sure === m.id ? 'danger' : 'ghost'} disabled={busy} title={sure === m.id ? $t("app.components.PlanSeats.sure", "Yes, take it back") : $t("app.components.PlanSeats.remove", "Remove")}
        onPress={() => (sure === m.id ? run(() => call('DELETE', `/me/subscription/seats/${encodeURIComponent(m.id)}`)) : setSure(m.id))} />} />)}
    {d.used < d.seats ? <><Field label={$t("app.components.PlanSeats.id", "Their @ID")} placeholder="@name" value={who} onChangeText={setWho} autoCapitalize="none" autoCorrect={false} maxLength={40} />
      <Btn small disabled={busy || who.trim().replace('@', '').length < 2} title={$t("app.components.PlanSeats.give", "Give a seat")} onPress={add} /></> : null}
    {d.more?.most ? <NextPeople mine={d.more} busy={busy} save={n => run(() => call<Seats>('PUT', '/me/subscription/seats/next', { extra: n }))} /> : null}
    {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 8 }]}>{no}</Text> : null}
  </Section>;
}
