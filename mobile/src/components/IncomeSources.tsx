// Income by source on the income page (screens/Earn.tsx, features.incomePage, OFF; addresses: .coord/INCOME_API.md, backend/app/income.py). First one total and the list; a tap opens the rest.
// A source that is OFF isn't in the server's list, so it isn't here. An estimate is never added to the total.
import { vfs, vsp } from '../theme/tokens';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { incomeWord } from '../lib/finalLabel';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, LoadState, Row, Section, Tag, ToggleRow } from './UI';
import type { IconName } from './Icon';
import { call } from '../lib/api';
import { useGet } from '../lib/useGet';
import { rupees } from '../lib/earnTools';
import { dayText } from '../ads/readModel';
import { downloadFile } from '../lib/downloadPdf';
import { final, K, move, objection, sorted, sourceName, stateName, steps, today, viewsFit, viewsTyped, type Income, type Line, type Period, type Views } from '../lib/income';

const ICON: Record<string, IconName> = { views: 'play', ads: 'chart', premium: 'star', month: 'user', year: 'user', brand: 'shop', sponsored: 'shop', gifts: 'gift', tips: 'spark', affiliate: 'link', courses: 'book', digital: 'download', referral: 'users', campaign: 'calendar' };
export const useIncome = () => useConfig(s => (s.cfg.features as any).incomePage === true);
const row = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, alignItems: 'center' } as const;
const num = (n: number) => n.toLocaleString('en-IN');
const dayOf = (d: string) => dayText(Date.parse(`${d}T12:00:00+05:30`));
type P = { navigation: any; show: (m: string, k?: 'ok' | 'err') => void };

export function IncomeSources({ navigation, show }: P) {
  const [period, setPeriod] = useState<Period>('month'); const [at, setAt] = useState(today()); const [open, setOpen] = useState(''); const [busy, setBusy] = useState(false);
  const q = `period=${period}&at=${at}`; const { d, err, load } = useGet<Income>(`/me/income?${q}`); const fl = useSwitch('finalLabels');
  const save = async () => { if (busy) return; setBusy(true); try { show(await downloadFile(`/me/income/report.csv?${q}`, `income-${d?.from ?? at}-${d?.to ?? at}.csv`)); } catch (e: any) { show(e?.message ?? $t(K + 'wrong', 'Something went wrong'), 'err'); } finally { setBusy(false); } };
  if (d && !d.on) return null;
  const yes = async (key: string, on: boolean) => { if (busy) return; setBusy(true); try { await call('PUT', `/me/income/sources/${encodeURIComponent(key)}`, { on }); await load(); } catch (e: any) { show(e?.message ?? $t(K + 'wrong', 'Something went wrong'), 'err'); } finally { setBusy(false); } };
  const tap = (k: string) => setOpen(open === k ? '' : k); const next = move(at, period, 1); const list = d ? sorted(d.sources) : [];
  return <Section title={$t(K + 'title', 'Your income')}>
    <View style={row}>{(['day', 'week', 'month', 'year'] as const).map(p => <Chip key={p} label={p === 'day' ? $t(K + 'day', 'Day') : p === 'week' ? $t(K + 'week', 'Week') : p === 'month' ? $t(K + 'month', 'Month') : $t(K + 'year', 'Year')} active={p === period} onPress={() => { setPeriod(p); setAt(today()); }} />)}</View>
    {!d ? <LoadState loading={!err} err={err} onRetry={load} /> : <Card style={{ marginTop: S.sm }}>
      <Text style={T.small}>{d.from === d.to ? dayOf(d.from) : `${dayOf(d.from)} – ${dayOf(d.to)}`}</Text>
      <Text style={{ color: C.ink, fontWeight: '800', fontSize: vfs(32) }} accessibilityLabel={$t(K + 'total_is', 'Income {sum}').replace('{sum}', rupees(final(d.total)))}>{rupees(final(d.total))}</Text>
      {fl && incomeWord(d.closed) ? <Tag label={incomeWord(d.closed) === 'final' ? $t("app.components.IncomeSources.final", "Final") : $t("app.components.IncomeSources.estimated", "Estimated")} color={incomeWord(d.closed) === 'final' ? C.ink : C.violet} /> : null}
      {d.total.estimated ? <Text style={T.small}>{$t(K + 'plus_est', 'Plus about {sum} estimated. It counts only after the check.').replace('{sum}', rupees(d.total.estimated))}</Text> : null}
      <View style={[row, { marginTop: S.sm }]}><Btn small kind="ghost" title={$t(K + 'before', 'Before')} onPress={() => setAt(move(at, period, -1))} /><Btn small kind="ghost" title={$t(K + 'after', 'After')} disabled={next > today()} onPress={() => setAt(next)} /></View>
      {!d.eligible ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'not_yet', 'Views don’t earn for you yet.')} {(d.whyNot ?? []).join(' ')}</Text> : null}
      {list.map(s => <View key={s.key}><Row icon={ICON[s.key] ?? 'cash'} title={sourceName(s, $t)} sub={s.estimated ? $t(K + 'est_sub', 'About {sum} estimated').replace('{sum}', rupees(s.estimated)) : undefined} right={<Text style={{ fontWeight: '700', color: C.ink }}>{rupees(final(s))}</Text>} onPress={() => tap(s.key)} />
        {open === s.key ? <View style={{ paddingBottom: S.md, gap: S.sm }}>{s.how ? <Text style={T.small}>{s.how}</Text> : null}{typeof s.mine === 'boolean' ? <ToggleRow label={$t(K + 'take_part', 'I take part')} value={s.mine} onChange={on => yes(s.key, on)} /> : null}{steps(s, $t).map(x => <Pair key={x.key} a={x.label} b={rupees(x.paise)} />)}<Lines key={q} source={s.key} q={q} navigation={navigation} /></View> : null}</View>)}
      {!list.length ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'none', 'No way to earn is open for you now.')}</Text> : null}
    </Card>}
    {d ? <Card style={{ marginTop: S.sm }}>
      {steps(d.total, $t).length ? <><Row icon="cash" title={$t(K + 'where_money', 'Where the money is now')} onPress={() => tap('#steps')} />{open === '#steps' ? steps(d.total, $t).map(x => <Pair key={x.key} a={x.label} b={rupees(x.paise)} />) : null}</> : null}
      {d.views ? <><Row icon="eye" title={$t(K + 'views_counted', 'Which views counted')} sub={$t(K + 'views_sub', '{a} of {b} views').replace('{a}', num(d.views.counted)).replace('{b}', num(d.views.all))} onPress={() => tap('#views')} />{open === '#views' ? <Why v={d.views} /> : null}</> : null}
      <Row icon="book" title={$t(K + 'rules', 'The rules')} onPress={() => tap('#rules')} />{open === '#rules' ? <Rules /> : null}
      <Row icon="chart" title={$t(K + 'calc', 'What could I earn?')} onPress={() => tap('#calc')} />{open === '#calc' ? <Calculator /> : null}
      <Row icon="download" title={busy ? $t(K + 'saving', 'Making the file…') : $t(K + 'save', 'Download this list')} onPress={save} /></Card> : null}
  </Section>;
}

const Pair = ({ a, b }: { a: string; b: string }) => <View style={{ flexDirection: 'row', gap: 12, paddingVertical: vsp(4) }}><Text style={[T.small, { flex: 1 }]}>{a}</Text><Text style={[T.small, { color: C.ink, fontWeight: '700' }]}>{b}</Text></View>;

/** Every view that didn't count, with the reason in words. */
function Why({ v }: { v: Views }) {
  return <View accessibilityLiveRegion="polite" style={{ paddingBottom: S.sm }}><Pair a={$t(K + 'counted', 'Counted')} b={num(v.counted)} />{v.leftOut.filter(x => x.count).map(x => <Pair key={x.why} a={x.words} b={num(x.count)} />)}
    {viewsFit(v) ? null : <Text style={T.small}>{$t(K + 'still', 'Some views are still being checked.')}</Text>}
    {v.perThousand ? <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'per_k', '{sum} for 1,000 counted views').replace('{sum}', rupees(v.perThousand))}</Text> : null}</View>;
}

function Lines({ source, q, navigation }: { source: string; q: string; navigation: any }) {
  const base = `/me/income/${encodeURIComponent(source)}?${q}`; const { d, setD, err, load } = useGet<{ items: Line[]; next: string | null }>(base); const [open, setOpen] = useState(''); const [busy, setBusy] = useState(false); const [bad, setBad] = useState('');
  if (!d) return <LoadState loading={!err} err={err} onRetry={load} />;
  const more = async () => { setBusy(true); setBad(''); try { const r = await call<{ items: Line[]; next: string | null }>('GET', `${base}&after=${encodeURIComponent(d.next!)}`); const had = new Set(d.items.map(x => x.id)); setD({ items: [...d.items, ...r.items.filter(x => !had.has(x.id))], next: r.next }); } catch (e: any) { setBad(e?.message ?? $t(K + 'wrong', 'Something went wrong')); } finally { setBusy(false); } };
  return <View>{!d.items.length ? <Text style={T.small}>{$t(K + 'no_lines', 'Nothing in these days.')}</Text> : null}
    {d.items.map(l => <View key={l.id}><Row title={l.title} sub={`${dayText(l.at)}, ${stateName(l.state, $t)}`} right={<Text style={{ fontWeight: '700', color: l.net < 0 ? C.danger : C.ink }}>{rupees(l.net)}</Text>} onPress={() => setOpen(open === l.id ? '' : l.id)} />
      {open === l.id ? <View style={{ paddingBottom: S.sm, gap: 4 }}><Pair a={$t(K + 'gross', 'Before fees')} b={rupees(l.gross)} /><Pair a={$t(K + 'fee', 'LoopVib’s fee')} b={rupees(l.fee)} />{l.tax ? <Pair a={$t(K + 'tax', 'Tax')} b={rupees(l.tax)} /> : null}<Pair a={$t(K + 'ref', 'Reference')} b={l.ref} />
        {l.views ? <Why v={l.views} /> : null}
        <View style={row}>{l.postId ? <Btn small kind="ghost" title={$t(K + 'open_post', 'Open the post')} onPress={() => navigation.navigate('PostDetail', { id: l.postId })} /> : null}
          <Btn small kind="ghost" title={$t(K + 'object', 'This isn’t right')} onPress={() => navigation.navigate('ContactSupport', { module: 'glow', ...objection(l, $t) })} /></View></View> : null}</View>)}
    {d.next ? <Btn small kind="ghost" title={$t(K + 'more', 'Show more')} disabled={busy} onPress={more} /> : null}{bad ? <Text style={T.small} accessibilityRole="alert">{bad}</Text> : null}</View>;
}

type RulesOf = { rules: { title: string; words: string }[]; rates: { name: string; perThousand: number; from: number }[]; minPayout: number; payDays: string; changes: { at: number; words: string }[] };
function Rules() {
  const { d, err, load } = useGet<RulesOf>('/me/income/rules'); if (!d) return <LoadState loading={!err} err={err} onRetry={load} />;
  return <View style={{ paddingBottom: S.md, gap: S.sm }}>{d.rules.map(r => <View key={r.title}><Text style={[T.body, { fontWeight: '700' }]}>{r.title}</Text><Text style={T.small}>{r.words}</Text></View>)}
    {d.rates.map(r => <Pair key={r.name + r.from} a={$t(K + 'rate', '{name}, 1,000 counted views').replace('{name}', r.name)} b={rupees(r.perThousand)} />)}
    <Text style={T.small}>{$t(K + 'min_pay', 'You can cash out from {sum}.').replace('{sum}', rupees(d.minPayout))} {d.payDays}</Text>
    {d.changes.length ? <><Text style={[T.body, { fontWeight: '700' }]}>{$t(K + 'changes', 'What changed')}</Text>{d.changes.map(c => <Text key={c.at + c.words} style={T.small}>{dayText(c.at)}: {c.words}</Text>)}</> : null}</View>;
}

/** The server works it out with the rate that counts for this person; with no rate set there is no number. */
function Calculator() {
  const [v, setV] = useState(''); const [out, setOut] = useState<{ n: number; amount: number | null; words?: string } | null>(null); const [busy, setBusy] = useState(false); const [bad, setBad] = useState(''); const n = viewsTyped(v);
  const go = async () => { if (!n) return; setBusy(true); setBad(''); setOut(null); try { setOut({ n, ...await call<{ amount: number | null; words?: string }>('GET', `/me/income/calculator?views=${n}`) }); } catch (e: any) { setBad(e?.message ?? $t(K + 'wrong', 'Something went wrong')); } finally { setBusy(false); } };
  return <View style={{ paddingBottom: S.md }}><Field label={$t(K + 'calc_views', 'Counted views')} value={v} onChangeText={x => { setV(x); setOut(null); }} keyboardType="number-pad" maxLength={11} /><Btn small title={$t(K + 'calc_go', 'Work it out')} disabled={!n || busy} onPress={go} />
    <View accessibilityLiveRegion="polite">{out ? out.amount === null ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'no_rate', 'No amount is set for you yet, so there is no estimate.')}</Text>
      : <><Text style={[T.h3, { marginTop: S.sm }]}>{$t(K + 'about', 'About {sum}').replace('{sum}', rupees(out.amount))}</Text><Text style={T.small}>{$t(K + 'no_promise', 'This is an estimate, not a promise.')} {out.words ?? ''}</Text></> : null}{bad ? <Text style={T.small} accessibilityRole="alert">{bad}</Text> : null}</View></View>;
}
