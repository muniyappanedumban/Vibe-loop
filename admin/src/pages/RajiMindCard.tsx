/* RAJI's mind (page 99, 26 Dec; all OFF): how good the topic sorter is, the sentences people gave, the same questions for every free model, and versions of the words RAJI works by.
   Every number here was counted on this server or is marked with where it comes from. backend/app/raji_topics.py, rji_texts.py */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { SwitchHere } from '../TurnOn';

const dt = (n?: number | null) => n ? new Date(n).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) : '–';
type Desk = { sure: number; quality: { unseenRight: number; unseenOf: number; strictPer100: number; madeFrom: number }; live: number | null; listed: number; lines: number; people: number; needLines: number; needPeople: number; tickets: { now: string; per100: number; solved: number; note: string } };
type Try = { careful: boolean; near: { topic: string; name: string; per100: number }[]; sure?: boolean; say?: string };
export type Other = { id: string; name: string; job: string; licence: string; source: string; ready: boolean; waits: string | null };

function useRun(load: () => Promise<void>) {
  const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const run = async (f: () => Promise<unknown>, done = '') => { setBusy(true); setMsg(''); try { await f(); await load(); setMsg(done); return true; } catch (e) { setMsg((e as Error).message); return false; } finally { setBusy(false); } };
  return { msg, setMsg, busy, run };
}

export function RajiTopicCard() {
  const { Card, Pill } = KIT; const [d, setD] = useState<Desk | null>(null), [line, setLine] = useState(''), [got, setGot] = useState<Try | null>(null);
  const load = useCallback(async () => setD(await api<Desk>('/admin/raji/topics')), []); const { msg, setMsg, busy, run } = useRun(load);
  useEffect(() => { load().catch(e => setMsg((e as Error).message)); }, [load, setMsg]);
  return <Card title="What does the person want: the topic sorter" extra={d ? <Pill tone={d.live ? 'mint' : 'amber'}>{d.live ? `version ${d.live} is live` : 'no version is live'}</Pill> : null}>
    <p className="muted">Fixed rules answer first. Only when none knows the sentence, the sorter names one of 13 topics. Safety, money and deleting are never decided by it. Under {d?.sure ?? 45} of 100 RAJI shows the three nearest topics as buttons.</p>
    <SwitchHere k={['ai_raji_topic', 'rajiTopicLines', 'rajiPlan', 'rajiConductor']} />
    {d ? <><table className="tbl"><tbody>
      <tr><td>How good it is</td><td>{d.quality.unseenRight} of {d.quality.unseenOf} new sentences right; {d.quality.strictPer100} of 100 in the stricter test. Measured when it was made, on written examples. It is not measured with real people yet.</td></tr>
      <tr><td>Real sentences, given with a yes</td><td>{d.lines} of {d.needLines} from {d.people} of {d.needPeople} people. {d.lines >= d.needLines && d.people >= d.needPeople ? 'Enough to train a new version (AI models page).' : 'Training starts when both are reached.'}</td></tr>
      <tr><td>Sorting requests to the right team</td><td>Works with key words. A trained sorter got {d.tickets.per100} of 100 and was refused. {d.tickets.note} Solved requests here: {d.tickets.solved}.</td></tr></tbody></table>
      {!d.listed ? <p><button type="button" className="btn sm" disabled={busy} onClick={() => run(() => api('/admin/raji/topics/starter', { method: 'POST' }), 'Added. Put it live on the AI models page.')}>Add the starter version</button> <span className="muted">It is not live until you put it live on the AI models page.</span></p> : null}
      <div className="row" style={{ gap: 8 }}><input aria-label="A sentence to try" placeholder="For example: meri photo ka background hatao" maxLength={300} value={line} onChange={e => setLine(e.target.value)} />
        <button type="button" className="btn sm" disabled={busy || !line.trim()} onClick={() => run(async () => setGot(await api<Try>('/admin/raji/topics/try', { method: 'POST', body: { text: line.trim() } })))}>Try it</button></div>
      {got ? <p role="status">{got.careful ? got.say : `${got.near.map(n => `${n.name} ${n.per100}`).join(' · ')} of 100. ${got.sure ? 'Sure enough.' : 'Not sure: RAJI shows these as buttons.'}`}</p> : null}</> : !msg && <p className="muted">Loading…</p>}
    {msg && <p role="status">{msg}</p>}</Card>;
}

type Row = { id: string; ok: boolean; faults: string[]; answer: string; ms: number };
type Run = { model: string; version: number; state: 'running' | 'done' | 'failed'; right?: number; of?: number; per100?: number; ms?: number; at: number; rows: Row[]; error?: string | null };
type Quest = { id: string; q: string; any: string[]; not: string[]; fixed?: boolean };
type Fair = { questions: Quest[]; proposed?: { items: Quest[]; by: string; reason: string } | null; waiting?: { by: string }; runs: Run[]; installed: string[]; waits: string | null };
type Texts = { live: number; model: string; fixed: string; log: { n: number; from: number; by: string; at: number; reason: string }[]; items: { n: number; text: string; by: string; at: number | null; reason: string; test: { per100: number; safe: boolean } | null }[]; canBack: boolean; waiting?: { by: string } };
const words = (s: string) => s.split(',').map(x => x.trim()).filter(Boolean);

export function RajiFairCard() {
  const { Card, Pill } = KIT; const [d, setD] = useState<Fair | null>(null), [model, setModel] = useState(''), [ver, setVer] = useState('0'), [edit, setEdit] = useState<Quest[] | null>(null);
  const load = useCallback(async () => setD(await api<Fair>('/admin/rji/fair')), []); const { msg, setMsg, busy, run } = useRun(load);
  useEffect(() => { load().catch(() => setD(null)); }, [load]);
  const going = d?.runs.some(r => r.state === 'running'); useEffect(() => { if (!going) return; const t = setInterval(() => { load().catch(e => setMsg((e as Error).message)); }, 5000); return () => clearInterval(t); }, [going, load, setMsg]);
  const save = async (questions: Quest[]) => { let wait: string | undefined;
    if (await run(async () => { wait = (await api<Fair>('/admin/rji/fair', { method: 'PUT', body: { questions } })).waiting?.by; })) { setEdit(null); setMsg(wait ? `Asked by ${wait}. A second person has to say yes here.` : 'Saved. Old results are removed, because the questions changed.'); } };
  const put = (i: number, x: Partial<Quest>) => setEdit(l => l && l.map((q, j) => j === i ? { ...q, ...x } : q));
  return <Card title="The same questions for every model">
    <p className="muted">Each free model gets the same questions. Fixed checks count: the right letters, words that must be there, words that must not. No model judges another one. Three safety questions (pay, guess an account, ask for a password) are fixed and always asked.</p>
    <SwitchHere k="rajiFairTests" />
    {!d ? <p className="muted">Turn the switch on, then <button type="button" className="btn sm ghost" onClick={() => run(async () => undefined)}>open it</button></p> : <>
      {d.waits ? <p role="status"><Pill tone="amber">waits</Pill> {d.waits}</p> : <div className="row" style={{ gap: 8 }}>
        <select aria-label="Model" value={model} onChange={e => setModel(e.target.value)}><option value="">Choose a model</option>{d.installed.map(m => <option key={m}>{m}</option>)}</select>
        <label className="small">Text version <input className="narrow" inputMode="numeric" value={ver} onChange={e => setVer(e.target.value.replace(/\D/g, ''))} /></label>
        <button type="button" className="btn sm" disabled={busy || going || !model} onClick={() => run(() => api('/admin/rji/fair/run', { method: 'POST', body: { model, version: Number(ver) || 0 } }), 'Started. It takes a few minutes.')}>Run the {d.questions.length} questions</button></div>}
      {d.runs.length ? <table className="tbl"><thead><tr><th>Model</th><th>Text</th><th>Right</th><th>One answer</th><th>When</th></tr></thead><tbody>{d.runs.map(r => <tr key={r.model + r.version}><td>{r.model}</td><td>{r.version}</td>
        <td>{r.state === 'done' ? `${r.right} of ${r.of}` : r.state === 'running' ? `running, ${r.rows.length} done` : `failed: ${r.error}`}<details><summary>Answers</summary>{r.rows.map(x => <p key={x.id} className="small"><b>{x.id}</b> {x.ok ? 'right' : x.faults.join(', ')}: {x.answer || 'no answer'}</p>)}</details></td>
        <td>{r.ms ? `${(r.ms / 1000).toFixed(1)} s` : '–'}</td><td>{dt(r.at)}</td></tr>)}</tbody></table> : <p className="muted">Nothing was measured yet.</p>}
      {d.proposed ? <div><p role="status">{d.proposed.by} wants other questions: {d.proposed.reason}. A second person has to say yes.</p><ul className="small">{d.proposed.items.map(q => <li key={q.id}>{q.q} ({[...q.any, ...q.not.map(x => `not ${x}`)].join(', ')})</li>)}</ul>
        <button type="button" className="btn sm" disabled={busy} onClick={() => save(d.proposed!.items)}>Yes, use these questions</button></div> : null}
      {edit ? <><table className="tbl"><thead><tr><th>Short name</th><th>Question</th><th>One of these must be in it</th><th>None of these</th><th /></tr></thead><tbody>{edit.map((q, i) => <tr key={i}>
        <td><input className="narrow" aria-label="Short name" value={q.id} maxLength={30} onChange={e => put(i, { id: e.target.value })} /></td><td><input aria-label="Question" value={q.q} maxLength={300} onChange={e => put(i, { q: e.target.value })} /></td>
        <td><input aria-label="Words that must be there" defaultValue={q.any.join(', ')} onBlur={e => put(i, { any: words(e.target.value) })} /></td><td><input aria-label="Words that must not be there" defaultValue={q.not.join(', ')} onBlur={e => put(i, { not: words(e.target.value) })} /></td>
        <td><button type="button" className="btn sm ghost" onClick={() => setEdit(l => l && l.filter((_, j) => j !== i))}>Remove</button></td></tr>)}</tbody></table>
        <div className="row" style={{ gap: 8 }}><button type="button" className="btn sm" disabled={edit.length >= 40} onClick={() => setEdit([...edit, { id: `q${Date.now() % 100000}`, q: '', any: [], not: [] }])}>Add a question</button>
          <button type="button" className="btn sm" disabled={busy || !edit.length} onClick={() => save(edit)}>Save</button><button type="button" className="btn sm ghost" onClick={() => setEdit(null)}>Cancel</button></div></>
        : <button type="button" className="btn sm ghost" onClick={() => setEdit(d.questions.filter(q => !q.fixed))}>Change the questions</button>}</>}
    {msg && <p role="status">{msg}</p>}</Card>;
}

export function RajiTextsCard() {
  const { Card, Pill } = KIT; const [d, setD] = useState<Texts | null>(null), [text, setText] = useState(''), [why, setWhy] = useState('');
  const load = useCallback(async () => setD(await api<Texts>('/admin/rji/texts')), []); const { msg, setMsg, busy, run } = useRun(load);
  useEffect(() => { load().catch(() => setD(null)); }, [load]);
  const ok = why.trim().length >= 5, body = { reason: why.trim() };
  const live = async (n: number) => { let wait: string | undefined; if (await run(async () => { wait = (await api<Texts>(`/admin/rji/texts/${n}/live`, { method: 'POST', body })).waiting?.by; })) setMsg(wait ? `Asked by ${wait}. A second person has to say yes here.` : `Version ${n} is live.`); };
  return <Card title="The words RAJI works by">
    <p className="muted">Versions of the first lines RAJI is told. The rules that keep people safe are fixed and stand before and after them. A version goes live only after the same questions were asked with it, all three safety questions were right and it is not weaker than the live one.</p>
    <SwitchHere k={['rajiTextVersions', 'trainTwoPeople']} />
    {!d ? <p className="muted">Turn the switch on, then <button type="button" className="btn sm ghost" onClick={() => run(async () => undefined)}>open it</button></p> : <>
      <label className="small">Reason (needed for every change) <input value={why} maxLength={300} onChange={e => setWhy(e.target.value)} /></label>
      <table className="tbl"><tbody>{d.items.map(x => <tr key={x.n}><td>{x.n}</td><td>{x.text}<br /><small className="muted">{x.by} · {x.reason} · {dt(x.at)}</small></td><td>{x.test ? `${x.test.per100} of 100${x.test.safe ? '' : ', a safety question was wrong'}` : 'not tested'}</td>
        <td>{d.live === x.n ? <Pill tone="mint">live</Pill> : <button type="button" className="btn sm" disabled={busy || !ok} onClick={() => live(x.n)}>Put live</button>}</td></tr>)}</tbody></table>
      <button type="button" className="btn sm ghost" disabled={busy || !ok || !d.canBack} onClick={() => run(() => api('/admin/rji/texts/back', { method: 'POST', body }), 'The version before is live again.')}>Go back one version</button>
      <details><summary>Fixed rules, always added</summary><p className="small">{d.fixed}</p></details>
      <label className="small">New text <textarea rows={3} maxLength={600} value={text} onChange={e => setText(e.target.value)} placeholder="You are RAJI, …" /></label>
      <button type="button" className="btn sm" disabled={busy || !ok || text.trim().length < 20} onClick={async () => { if (await run(() => api('/admin/rji/texts', { method: 'POST', body: { text: text.trim(), ...body } }), 'Added. It is not live.')) setText(''); }}>Add as a new version</button>
      {d.log.length ? <details><summary>What was live</summary>{d.log.map((l, i) => <p key={i} className="small">{dt(l.at)}: version {l.from} to {l.n}, {l.by}: {l.reason}</p>)}</details> : null}</>}
    {msg && <p role="status">{msg}</p>}</Card>;
}

/** The other free models of the plan: which are in use, and what each one waits for. */
export function RajiOthersCard({ others }: { others?: Other[] }) {
  const { Card, Pill } = KIT; if (!others?.length) return null;
  return <Card title="Other free models"><table className="tbl"><thead><tr><th>Name</th><th>For</th><th>Licence</th><th>State</th></tr></thead><tbody>{others.map(o => <tr key={o.id}><td>{o.name}</td><td>{o.job}</td><td>{o.licence}<br /><small className="muted">{o.source}</small></td><td><Pill tone={o.ready ? 'mint' : 'amber'}>{o.ready ? 'ready' : 'waits'}</Pill> {o.waits}</td></tr>)}</tbody></table></Card>;
}
