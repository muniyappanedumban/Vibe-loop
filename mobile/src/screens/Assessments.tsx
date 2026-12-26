// The Assessment Centre (R78, features.assessments, OFF): choose a test, answer it within its time, see the results. The server scores; answers are never sent here.
import { t as $t, shownLang, useConfig } from '../lib/config';
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Header, LoadState, Row, Screen, Toggle, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useGet } from '../lib/useGet';
import { dateTime } from '../lib/locale';
import { same, scope } from '../lib/accountScope';

type Level = { level: number; open: boolean; best: number | null; nextAt: number | null };
type Result = { id: string; area: string; level: number; score: number | null; questions: number; shown: boolean; finishedAt: number | null; expiresAt: number };
type Test = Result & { leftMs: number; ends?: number; items: { id: string; question: string; options: string[]; pick?: number | null }[] };
const AREA = (a: string) => ({ knowledge: $t("app.screens.Assessments.knowledge", "General knowledge"), logic: $t("app.screens.Assessments.logic", "Logic"), language: $t("app.screens.Assessments.language", "Language"), job: $t("app.screens.Assessments.job", "Job skills") } as Record<string, string>)[a] ?? a;
export const testName = (x: { area: string; level: number }) => $t("app.screens.Assessments.name", "{area}, level {n}").replace('{area}', AREA(x.area)).replace('{n}', String(x.level));
/** The time left is the server's: a phone's clock can be wrong. Called when the answer arrives. */
const timed = (t: Test): Test => ({ ...t, ends: Date.now() + t.leftMs });
const left = (ms: number) => `${Math.floor(ms / 60_000)}:${String(Math.floor(ms / 1000) % 60).padStart(2, '0')}`;

export function Assessments({ navigation }: any) {
  const { d, err, load } = useGet<{ areas: { area: string; levels: Level[] }[]; questions: number; minutes: number; current: Test | null }>('/assessments'); const mine = useGet<{ items: Result[] }>('/me/assessments');
  const jobs = useConfig(s => s.cfg.features.jobs === true || (s.cfg as any).addons?.glow?.jobs !== false);   // only with jobs (ours, or Jobs under Vibe Work) is there an employer to show a result to
  const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const [test, setTest] = useState<Test | null>(null);
  const reload = useCallback(() => { load(); mine.load(); }, [load, mine.load]);
  const start = async (area: string, level: number) => { if (busy) return; setBusy(true); const who = scope(); try { const r = await call<Test>('POST', '/assessments/start', { area, level, lang: shownLang(useConfig.getState().cfg) }); if (same(who)) setTest(timed(r)); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const shown = async (r: Result, v: boolean) => { if (busy) return; setBusy(true); try { await call('PUT', `/me/assessments/${r.id}/shown`, { shown: v }); await mine.load(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const open = useMemo(() => d?.current ? timed(d.current) : null, [d]);
  const account = scope().account; useEffect(() => setTest(null), [account]);
  if (test) return <Take key={test.id} test={test} done={() => { setTest(null); reload(); }} />;
  return <View style={{ flex: 1 }}><Screen onRefresh={reload}>
    <Header title={$t("app.screens.Assessments.title", "Assessment Centre")} sub={d ? $t("app.screens.Assessments.sub", "{q} questions in {m} minutes").replace('{q}', String(d.questions)).replace('{m}', String(d.minutes)) : undefined} />
    <LoadState loading={!d && !err} err={err} onRetry={reload} />
    {open ? <Card style={{ marginBottom: S.md }}><Row title={testName(open)} sub={$t("app.screens.Assessments.unfinished", "Not finished yet")} /><Btn small title={$t("app.screens.Assessments.go_on", "Continue the test")} onPress={() => setTest(open)} /></Card> : null}
    {(d?.areas ?? []).map(a => <Card key={a.area} style={{ marginBottom: 8 }}>
      <Text style={[T.h3, { marginBottom: 8 }]}>{AREA(a.area)}</Text>
      {a.levels.some(l => l.open) ? a.levels.filter(l => l.open).map(l => <Row key={l.level} title={$t("app.screens.Assessments.level", "Level {n}").replace('{n}', String(l.level))}
        sub={[l.best !== null ? $t("app.screens.Assessments.best", "Best: {n}%").replace('{n}', String(l.best)) : '', l.nextAt ? $t("app.screens.Assessments.again", "Again from {when}").replace('{when}', dateTime(l.nextAt)) : ''].filter(Boolean).join(' · ') || undefined}
        right={<Btn small kind="ghost" title={$t("app.screens.Assessments.start", "Start")} disabled={busy || !!l.nextAt || !!open} onPress={() => start(a.area, l.level)} />} />)
        : <Text style={T.small}>{$t("app.screens.Assessments.none", "No tests here yet.")}</Text>}
    </Card>)}
    {d && !mine.d && mine.err ? <LoadState err={mine.err} onRetry={mine.load} /> : null}
    {mine.d?.items.length ? <><Text style={[T.h3, { marginVertical: 8 }]}>{$t("app.screens.Assessments.results", "My results")}</Text>
      <Text style={[T.small, { marginBottom: 8 }]}>{!jobs ? $t("app.screens.Assessments.only_you", "Only you see these. It’s an automatic test, not a verification.") : $t("app.screens.Assessments.who_sees", "Switch a result on to show it to employers when you apply for a job. It’s an automatic test, not a verification.")}</Text>
      {mine.d.items.map(r => <Card key={r.id} style={{ marginBottom: 8 }}><Row title={`${testName(r)}: ${r.score}%`} sub={r.finishedAt ? dateTime(r.finishedAt) : undefined} right={!jobs ? undefined : <Toggle label={$t("app.screens.Assessments.show", "Show to employers")} value={r.shown} onChange={v => { shown(r, v); }} />} /></Card>)}</> : null}
  </Screen>{toast}</View>;
}

function Take({ test, done }: { test: Test; done: () => void }) {
  const { toast, show } = useToast(); const [pick, setPick] = useState<Record<string, number>>(() => Object.fromEntries(test.items.filter(i => i.pick != null).map(i => [i.id, i.pick as number])));
  const [now, setNow] = useState(Date.now()); const [res, setRes] = useState<Result | null>(null); const [busy, setBusy] = useState(false); const [sure, setSure] = useState(false); const ended = useRef(false);
  const queue = useRef<Promise<unknown>>(Promise.resolve());      // answers go one after the other: the last choice is the one that stays
  const unsaved = useRef(new Map<string, number>()); const ends = test.ends ?? 0;
  const send = useCallback((id: string, n: number) => call('POST', `/assessments/${test.id}/answer`, { itemId: id, pick: n }).then(() => { if (unsaved.current.get(id) === n) unsaved.current.delete(id); }), [test.id]);
  const flush = useCallback(async () => { await queue.current; for (const [id, n] of [...unsaved.current]) try { await send(id, n); } catch { /* the caller counts what is left */ } }, [send]);
  const warned = useRef(false);
  const leave = async () => {
    setBusy(true); try { await flush(); } finally { setBusy(false); }
    if (unsaved.current.size && Date.now() < ends && !warned.current) { warned.current = true; show($t("app.screens.Assessments.leave_unsaved", "Some answers aren’t saved. If you go back now, they are lost."), 'err'); return; }
    done();
  };
  const finish = useCallback(async () => { setBusy(true); try {
    await flush();
    if (unsaved.current.size && Date.now() < ends) { show($t("app.screens.Assessments.unsaved", "Some answers aren’t saved yet. Check your connection and try again."), 'err'); return; }
    setRes(await call<Result>('POST', `/assessments/${test.id}/finish`)); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } }, [test.id, show, flush, ends]);
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);
  useEffect(() => { if (!res && now >= ends && !ended.current) { ended.current = true; finish(); } }, [now, res, ends, finish]);
  const choose = (id: string, n: number) => {
    setPick(p => ({ ...p, [id]: n })); unsaved.current.set(id, n);
    queue.current = queue.current.then(() => send(id, n)).catch(e => show(e.message, 'err'));      // it stays chosen and is sent again before the test is scored
  };
  if (res) return <Screen><Header title={testName(res)} back={false} /><Card><Text style={T.h2}>{`${res.score}%`}</Text><Text style={[T.small, { marginVertical: S.md }]}>{$t("app.screens.Assessments.label", "Scored by an automatic test, not a verification")}</Text><Btn title={$t("app.screens.Assessments.done", "Done")} onPress={done} /></Card></Screen>;
  const n = Object.keys(pick).length, over = now >= ends;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={testName(test)} sub={over ? $t("app.screens.Assessments.over", "Time is up") : $t("app.screens.Assessments.left", "{t} left").replace('{t}', left(ends - now))} back={false} />
    {test.items.map((i, k) => <Card key={i.id} style={{ marginBottom: 8 }}>
      <Text style={[T.body, { marginBottom: 8 }]}>{`${k + 1}. ${i.question}`}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{i.options.map((o, x) => <Chip key={x} label={o} active={pick[i.id] === x} onPress={() => { if (!over && !busy) choose(i.id, x); }} />)}</View>
    </Card>)}
    {sure && n < test.items.length ? <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.Assessments.sure", "{n} questions have no answer. Finish anyway?").replace('{n}', String(test.items.length - n))}</Text> : null}
    <Btn title={sure && n < test.items.length ? $t("app.screens.Assessments.yes", "Yes, finish") : $t("app.screens.Assessments.finish", "Finish")} disabled={busy} onPress={() => { if (n < test.items.length && !sure && !over) setSure(true); else finish(); }} />
    <Btn kind="ghost" title={$t("app.screens.Assessments.later", "Go back. The time keeps running.")} disabled={busy} onPress={leave} style={{ marginTop: 8 }} />
  </Screen>{toast}</View>;
}

export const AssessmentsRow = ({ on, navigation }: { on: boolean; navigation: any }) => on ? <Row icon="check" title={$t("app.screens.Assessments.title", "Assessment Centre")} sub={$t("app.screens.Assessments.row_sub", "Tests of knowledge, logic, language and job skills")} onPress={() => navigation.navigate('Assessments')} /> : null;
