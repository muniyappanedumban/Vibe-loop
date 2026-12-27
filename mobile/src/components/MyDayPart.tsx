// One part of My Day: shows it only when the server says it is on and allowed for this person (GET /me/myday), else says what is missing.
// Health data stays on this phone (myDayStore); the only thing the server hears is "one use" of a part that has a price.
import { payShownNow } from '../lib/payShown';
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Card, Header, LoadState, Screen, useToast } from './UI';
import { BirthDateCard } from './BirthDateCard';
import { MyDayPlan, type DayPlan } from './PlanLong';
import { call, useSession } from '../lib/api';
import { t as $t } from '../lib/config';
import { useGet } from '../lib/useGet';
import { dayOf, daysUpTo, MY_DAY_KEPT, onMyDay, readMyDay, type MyDayEntry } from '../lib/myDayStore';

const K = 'app.components.MyDayPart.';
export type MyDayInfo = { parts: Record<string, { on: boolean; allowed: boolean; why: string | null; usesLeft: number | null; price?: number }>; notDoctor: string; adult: boolean; plan?: DayPlan; tradition?: 'thirukanitha' | 'vakya' };
/** `free`: taking away or switching off one's own things is never counted and never refused, also when the free uses or the plan are over. */
export type Act = (run: () => Promise<unknown>, done?: string, free?: boolean) => Promise<boolean>;
const WHY: Record<string, () => string> = {
  age: () => $t(K + 'age', 'This part has an age limit.'), plan: () => (payShownNow('myday') ? $t(K + 'plan', 'This part is in the My Day plan.') : $t(K + 'off', 'This isn’t available right now.')), uses: () => $t(K + 'uses', 'Today’s free uses are used up. They start again tomorrow.') };

export function MyDayPart({ part, title, children }: { part: string; title: string; children: (act: Act, busy: boolean, info: MyDayInfo) => React.ReactNode }) {
  const g = useGet<MyDayInfo>('/me/myday'); const [busy, setBusy] = useState(false); const going = useRef(false), counted = useRef(''); const { toast, show } = useToast(); const p = g.d?.parts[part];
  // A part with a price: the first thing saved on a day while the screen is open counts as one use. A part already opened stays usable until it is closed.
  const shut = p && !p.allowed && (p.why === 'plan' || p.why === 'uses') ? WHY[p.why]() : null;      // own notes stay readable; nothing new is saved
  const act: Act = async (run, done, free) => {
    if (going.current) return false; if (shut && !free && counted.current !== dayOf()) { show(shut, 'err'); return false; } going.current = true; setBusy(true);
    try { if (!free && p?.usesLeft != null && counted.current !== dayOf()) { await call('POST', `/myday/use/${part}`); counted.current = dayOf(); } await run(); if (done) show(done); return true; }
    catch (e: any) { show(e?.status === 402 ? WHY.uses() : e?.status ? e.message : $t(K + 'not_saved', 'This phone couldn’t save it. Try again.'), 'err'); return false; } finally { going.current = false; setBusy(false); }
  };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={title} sub={$t(K + 'private', 'Your notes stay on this phone')} />
    {g.err && !g.d ? <LoadState err={g.err} onRetry={g.load} /> : !g.d ? <LoadState loading /> : !p?.on || (!p.allowed && !shut) ? <><LoadState empty={(WHY[p?.on ? p.why ?? '' : ''] ?? (() => $t(K + 'off', 'This isn’t available right now.')))()} />{p?.on && p.why === 'age' ? <BirthDateCard show={show} saved={g.load} /> : null}</> : <>
      {MY_DAY_KEPT ? null : <Card style={{ marginBottom: S.md }}><Text style={T.body}>{$t(K + 'web', 'In a browser your notes are gone when you close the page. Use the app to keep them.')}</Text></Card>}
      {shut ? <><Card style={{ marginBottom: S.md }}><Text style={T.body}>{shut}</Text></Card><MyDayPlan plan={g.d.plan} adult={g.d.adult} part={part} price={p.why === 'uses' ? p.price : 0} saved={g.load} show={show} /></> : null}
      {children(act, busy, g.d)}<Text style={[T.small, { marginTop: S.md }]}>{g.d.notDoctor}</Text>
      {p.usesLeft != null ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'counted', 'This part has a limit, so LoopVib counts how often you use it each day. It never sees what you write or tap.')}</Text> : null}</>}
  </Screen>{toast}</View>;
}

/** The last seven days (or `n`), oldest first; follows every save. `failed`: this phone couldn't read them, so nothing may be written over them. */
export function useMyWeek(last: string, n = 7): { days: string[]; week: MyDayEntry[][]; ready: boolean; failed: boolean } {
  const uid = useSession(s => s.activeId); const [s, set] = useState<{ week: MyDayEntry[][]; ready: boolean; failed: boolean }>({ week: [], ready: false, failed: false }); const days = daysUpTo(last, n);
  useEffect(() => {
    let on = true; set({ week: [], ready: false, failed: false });
    const go = () => { if (uid) Promise.all(daysUpTo(last, n).map(d => readMyDay(d))).then(week => on && set({ week, ready: true, failed: false }), () => on && set(x => ({ ...x, ready: true, failed: true }))); };
    go(); const off = onMyDay((u, n) => { if (u === uid && (n === null || n.startsWith('d:'))) go(); }); return () => { on = false; off(); };
  }, [uid, last, n]);
  return { days, ...s };
}
export const NotRead = () => <LoadState err={$t(K + 'not_read', 'This phone couldn’t read your notes. Unlock the phone, then open this again.')} />;
