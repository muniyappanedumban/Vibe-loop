// My lunch week (server own_raji.py; ownWeek, OFF): five lunches with a limit. It asks in the morning. Yes opens the app; the person orders and pays there.
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Field, Header, LoadState, Screen, Section, ToggleRow, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { same, scope } from '../lib/accountScope';
import { call, online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { inr } from '../lib/locale';
import { openOwnById } from '../lib/ownApps';
import { usePulled } from '../lib/usePulled';
import { toPaise } from '../shop/storeRules';
import { C, S, T } from '../theme/tokens';

const K = 'app.screens.LunchWeek.'; const WORK = ['mon', 'tue', 'wed', 'thu', 'fri'] as const; type Day = (typeof WORK)[number];
type Lunch = { what: string; price: number | null; skip: boolean };
type Week = { days: Record<Day | 'sat' | 'sun', Lunch>; limit: number | null; ask: boolean; askAt: string; lunchAt: string; sum: number; today: string; said: 'yes' | 'skip' | null; app: { id: string; name: string } | null };
const name = (d: Day) => ({ mon: $t(K + 'mon', 'Monday'), tue: $t(K + 'tue', 'Tuesday'), wed: $t(K + 'wed', 'Wednesday'), thu: $t(K + 'thu', 'Thursday'), fri: $t(K + 'fri', 'Friday') })[d];

export function LunchWeek() {
  const on = useSwitch('ownWeek'), title = $t(K + 'title', 'My lunch week'), { toast, show } = useToast(); const [w, setW] = useState<Week | null>(null), [err, setErr] = useState<string | null>(null), [busy, setBusy] = useState(false), [p, setP] = useState<Record<string, string>>({}), [limit, setLimit] = useState(''), [dirty, setDirty] = useState(false);
  const take = (r: Week) => { setW(r); setP(Object.fromEntries(WORK.map(d => [d, r.days[d].price != null ? String(r.days[d].price! / 100) : '']))); setLimit(r.limit ? String(r.limit / 100) : ''); setDirty(false); };
  const load = useCallback(() => { if (!on || !online()) return; const me = scope(); setErr(null); call<Week>('GET', '/me/lunch-week').then(r => { if (same(me)) take(r); }).catch(e => { if (same(me)) setErr(e.message); }); }, [on]); useEffect(load, [load]); usePulled(load);
  if (!on) return <Screen><Header title={title} /><OffNote text={$t(K + 'off', 'This isn’t available right now.')} of={['ownWeek']} /></Screen>;
  const set = (d: Day, o: Partial<Lunch>) => { setDirty(true); setW(x => (x ? { ...x, days: { ...x.days, [d]: { ...x.days[d], ...o } } } : x)); };
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const cost = (d: Day) => (p[d]?.trim() ? toPaise(p[d]) : null); const sum = w ? WORK.reduce((n, d) => n + (w.days[d].what.trim() && !w.days[d].skip ? cost(d) || 0 : 0), 0) : 0; const most = limit.trim() ? toPaise(limit) : null;
  const save = () => run(async () => { if (!w) return; if (WORK.some(d => cost(d) === undefined) || most === undefined) throw new Error($t(K + 'amount', 'Write an amount, like 90'));
    take(await call<Week>('PUT', '/me/lunch-week', { days: Object.fromEntries(WORK.map(d => [d, { what: w.days[d].what.trim(), price: cost(d) || null, skip: w.days[d].skip }])), limit: most || null, ask: w.ask, askAt: w.askAt, lunchAt: w.lunchAt })); show($t(K + 'saved', 'Saved')); });
  const today = w && (WORK as readonly string[]).includes(w.today) ? w.days[w.today as Day] : null;
  const say = (go: 'yes' | 'skip') => run(async () => { setW(await call<Week>('POST', '/me/lunch-week/today', { do: go })); if (go === 'yes' && w?.app && !(await openOwnById(w.app.id))) show($t(K + 'closed', 'The app can not be opened here right now.'), 'err'); });
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={$t(K + 'sub', 'Monday to Friday')} /><LoadState loading={!w && !err} err={err} onRetry={load} offline={!online()} />
    {w ? <>{today?.what && !today.skip && !dirty ? <Card style={{ marginBottom: S.md }}><Text style={T.h2}>{today.what}</Text><Text style={T.body}>{w.said === 'skip' ? $t(K + 'skipped', 'Not today.') : $t(K + 'today', 'Today at {t}').replace('{t}', w.lunchAt)}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>{w.app ? <Btn small title={$t(K + 'yes', 'Yes, open {app}').replace('{app}', w.app.name)} disabled={busy} onPress={() => say('yes')} /> : null}{w.said !== 'skip' ? <Btn small kind="ghost" title={$t(K + 'no', 'Not today')} disabled={busy} onPress={() => say('skip')} /> : null}</View>
        <Text style={[T.small, { marginTop: S.sm }]}>{w.app ? $t(K + 'note', 'You order and pay in {app}. Nothing is ordered from here.').replace('{app}', w.app.name) : $t(K + 'no_app', 'No food app is open here for you right now.')}</Text></Card> : null}
      {WORK.map(d => <Card key={d} style={{ marginBottom: S.sm }}><ToggleRow label={name(d)} value={!w.days[d].skip} onChange={v => set(d, { skip: !v })} />{!w.days[d].skip ? <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.md }}><View style={{ flex: 2 }}><Field label={$t(K + 'what', 'What')} value={w.days[d].what} onChangeText={what => set(d, { what })} maxLength={80} /></View><View style={{ flex: 1 }}><Field label={$t(K + 'price', 'About')} value={p[d] ?? ''} onChangeText={x => { setDirty(true); setP(v => ({ ...v, [d]: x })); }} keyboardType="decimal-pad" placeholder="₹" maxLength={8} /></View></View> : null}</Card>)}
      <Section title={$t(K + 'week', 'This week')}><Card><Text style={[T.h2, { color: most && sum > most ? C.danger : C.ink, fontVariant: ['tabular-nums'] }]}>{inr(sum)}</Text>{most && sum > most ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{$t(K + 'over', '{n} over your limit').replace('{n}', inr(sum - most))}</Text> : null}
        <Field label={$t(K + 'limit', 'My limit for a week')} value={limit} onChangeText={x => { setDirty(true); setLimit(x); }} keyboardType="decimal-pad" placeholder="₹" maxLength={9} /></Card></Section>
      <Card style={{ marginTop: S.md }}><ToggleRow label={$t(K + 'ask', 'Ask me every morning')} value={w.ask} onChange={ask => { setDirty(true); setW({ ...w, ask }); }} />{w.ask ? <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.md }}><View style={{ flex: 1 }}><Field label={$t(K + 'ask_at', 'Ask at')} value={w.askAt} onChangeText={askAt => { setDirty(true); setW({ ...w, askAt }); }} maxLength={5} placeholder="09:00" /></View><View style={{ flex: 1 }}><Field label={$t(K + 'lunch_at', 'Lunch at')} value={w.lunchAt} onChangeText={lunchAt => { setDirty(true); setW({ ...w, lunchAt }); }} maxLength={5} placeholder="13:00" /></View></View> : null}</Card>
      <Btn style={{ marginTop: S.lg }} title={$t(K + 'save', 'Save')} disabled={busy || !dirty} onPress={save} /></> : null}</Screen>{toast}</View>;
}
