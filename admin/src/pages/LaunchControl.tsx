/* Launch control (owner 16 Dec): one simple list of what is ready, and one button for everything that is. GET /admin/launch, PUT /admin/launch/{key},
   POST /admin/launch/on and /undo (config). It extends All switches and Switch desk; money, ads, protection and unlicensed parts are never in the button. */
import { noted } from '../noted';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { ask } from '../Ask';
import { api, downloadCsv, useApi } from '../api';
import { Off } from '../TurnOn';
import { BulkPanel } from './BulkPanel';
import { firstWords, LAUNCH_TABS, LAUNCH_WORD, MARKS, pickLaunch, proofProblem, type LaunchRow } from '../launch';

type Page = { items: LaunchRow[]; counts: Record<string, number>; marks: Record<string, number>; last: { at: number; by: string; reason: string; n: number } | null };
type OnReply = { on?: { id: string; name: string; why?: string }[]; left?: number };
type OffReply = { off?: string[]; left?: string[] };
const day = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const WAITS = 'Sent to a second person. Nothing changes until they approve.';

export function LaunchControl() {
  const { Card, Pill } = KIT;
  const [d, setD] = useState<Page | null>(null); const [tab, setTab] = useState('all'); const [find, setFind] = useState(() => new URLSearchParams(location.hash.split('?')[1] ?? '').get('q') ?? ''); const [more, setMore] = useState(60);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [edit, setEdit] = useState<{ id: string; state: string; words: string; reason: string; mark: string } | null>(null); const [mark, setMark] = useState('all');
  const load = useCallback(async () => { try { setD(await api<Page>('/admin/launch')); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { void load(); }, [load]);
  const [ready, setReady] = useState<{ on: { id: string; name: string; why?: string }[]; left: number } | null>(null);      // UX 50: the list first
  if (!d) return <Card title="Launch control"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  const run = async (f: () => Promise<string | null>) => { setBusy(true); setMsg(null); try { const m = await f(); if (m) setMsg(m); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const allOn = () => run(async () => {
    const c = await api<OnReply>('/admin/launch/on', { method: 'POST', body: { reason: 'Check before turning on', dryRun: true } });
    if (!c.on?.length) return 'Nothing is ready to turn on.'; setReady({ on: c.on, left: c.left ?? 0 }); return null; });
  const sendAll = async (keys: string[]) => { const r = await api<OnReply>('/admin/launch/on', { method: 'POST', body: { reason: await noted(`Launch control: turn on ${keys.length}`), keys } }); return r.on ? { done: r.on.map(x => x.id) } : { waits: WAITS }; };
  const undo = () => run(async () => {
    const reason = (await ask(`Turn off the ${d.last?.n} that were turned on last? Reason (kept in the history)`))?.trim(); if (!reason || reason.length < 5) return 'Write a reason of 5 letters or more. Nothing was changed.';
    const r = await api<OffReply>('/admin/launch/undo', { method: 'POST', body: { reason } });
    return r.off ? `${r.off.length} turned off again.${r.left?.length ? ` ${r.left.length} were changed since, so they stay as they are.` : ''}` : WAITS; });
  const save = () => edit && run(async () => { await api(`/admin/launch/${encodeURIComponent(edit.id)}`, { method: 'PUT', body: { state: edit.state, words: edit.words.trim(), reason: edit.reason.trim(), ...(edit.state === 'ready' && edit.mark ? { mark: edit.mark } : {}) } }); setEdit(null); return 'Saved successfully.'; });
  const list = pickLaunch(d.items, tab, find, mark); const problem = edit ? proofProblem(edit.state, edit.words, edit.reason) : null;
  return <div className="grid"><ThisServer /><Card title="Launch control">
    <p className="muted small">A feature is Ready only when somebody recorded a test. Payments, ads, safety locks and unlicensed parts are never in the button: turn those on alone.</p>
    <div className="row mt"><button className="btn" disabled={busy || !d.counts.ready} onClick={allOn}>Turn on all ready{d.counts.ready ? ` (${d.counts.ready})` : ''}</button>
      <button className="btn ghost" disabled={busy || !d.last} onClick={undo}>Undo the last change</button></div>
    {d.last ? <p className="muted small">Last: {d.last.n} turned on by {d.last.by}, {day(d.last.at)}. {d.last.reason}</p> : null}
    {ready ? <BulkPanel verb="Turn on for everyone:" rows={ready.on.map(x => ({ id: x.id, label: x.name, note: x.why }))} note={`${ready.left} others stay off.`} send={sendAll} onClose={changed => { setReady(null); if (changed) void load(); }} /> : null}
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <div className="row mt" role="group" aria-label="Show">{LAUNCH_TABS.map(([k, w]) => <button key={k} className={`btn sm${tab === k ? '' : ' ghost'}`} aria-pressed={tab === k} onClick={() => { setTab(k); setMore(60); }}>{w} {k === 'all' ? d.items.length : d.counts[k] ?? 0}</button>)}</div>
    <p className="small muted mt">Completion report: a feature counts as done only with a recorded test. {d.items.length - (d.marks.pending ?? 0)} of {d.items.length} have one.</p>
    <div className="row" role="group" aria-label="Completion mark">{[['all', 'Every mark'] as [string, string], ...MARKS].map(([k, w]) => <button key={k} className={`btn sm${mark === k ? '' : ' ghost'}`} aria-pressed={mark === k} onClick={() => { setMark(k); setMore(60); }}>{w}{k === 'all' ? '' : ` ${d.marks[k] ?? 0}`}</button>)}
      <button className="btn sm ghost" disabled={busy} onClick={() => run(async () => { return await downloadCsv('/admin/launch/report.csv', 'completion-report.csv') === 'later' ? 'The file is being made. It comes in a moment.' : null; })}>Download the report</button></div>
    <input className="mt" aria-label="Find a feature" placeholder="Find a feature" value={find} onChange={e => setFind(e.target.value)} />
    <div className="mt">{list.slice(0, more).map(r => { const [w, tone] = LAUNCH_WORD[r.state]; return <div key={r.id} style={{ padding: '10px 0', borderTop: '1px solid var(--line)' }}>
      <div className="row" style={{ justifyContent: 'space-between', gap: 10, flexWrap: 'wrap' }}><div style={{ minWidth: 0, flex: '1 1 240px' }}><strong>{r.name}</strong><div className="small muted">{r.state === 'on' ? r.line : r.why}{r.at && r.by ? ` · ${r.by}, ${day(r.at)}` : ''}</div>{r.built ? <div className="small muted">Builders: {r.built}</div> : null}</div>
        <Pill tone={tone as never}>{w}</Pill>
        <button className="btn sm ghost" disabled={busy} onClick={() => setEdit(edit?.id === r.id ? null : { id: r.id, state: r.proof ? 'ready' : 'needs', words: firstWords(r), reason: '', mark: r.mark === 'pending' ? '' : r.mark })} aria-label={`Record a test: ${r.name}`}>Record</button>
        <a className="btn sm ghost" href="#/switchdesk" aria-label={`Switch desk: ${r.name}`} title={r.id}>Switch</a></div>
      {edit?.id === r.id ? <div className="mt"><select aria-label="State" value={edit.state} onChange={e => setEdit({ ...edit, state: e.target.value })}>
          <option value="ready">Ready: tested</option><option value="needs">Needs something</option><option value="no">Not yet</option><option value="clear">Remove the record</option></select>
        {edit.state !== 'clear' ? <textarea className="mt" aria-label="What was tested, or what is missing" placeholder={edit.state === 'ready' ? 'What was tested, by whom, and the result' : 'What is missing'} maxLength={300} value={edit.words} onChange={e => setEdit({ ...edit, words: e.target.value })} /> : null}
        {edit.state === 'ready' ? <select className="mt" aria-label="Completion mark" value={edit.mark} onChange={e => setEdit({ ...edit, mark: e.target.value })}><option value="">No mark: stays Pending</option>{MARKS.filter(([k]) => k !== 'pending').map(([k, w]) => <option key={k} value={k}>{w}</option>)}</select> : null}
        <input className="mt" aria-label="Reason" placeholder="Reason" maxLength={300} value={edit.reason} onChange={e => setEdit({ ...edit, reason: e.target.value })} />
        <div className="row mt"><button className="btn sm" disabled={busy || !!problem} onClick={save}>Save</button>{problem ? <span className="small muted">{problem}</span> : null}</div></div> : null}
    </div>; })}
      {!list.length ? <p className="muted small">Nothing here.</p> : null}
      {list.length > more ? <button className="btn sm ghost mt" onClick={() => setMore(more + 60)}>Show more ({list.length - more})</button> : null}</div>
  </Card></div>;
}

type Server = { environment: 'live' | 'test'; lines: { key: string; name: string; ok: boolean; attention: boolean; says: string; page: string | null }[] };
/** Which server this is, and what is open or locked on it. GET /admin/launch/server */
function ThisServer() {
  const { Card, Pill } = KIT; const r = useApi<Server>('/admin/launch/server');
  if (r.error) return <Card title="This server"><Off r={r} /></Card>;
  return <Card title="This server" extra={r.data ? <Pill tone={r.data.environment === 'live' ? 'mint' : 'amber'}>{r.data.environment === 'live' ? 'Live' : 'Test'}</Pill> : undefined}>
    {!r.data ? <p className="muted small">Loading…</p> : r.data.lines.map(x => <div key={x.key} className="frow"><div className="grow"><b>{x.name}</b><div className="small muted">{x.says}</div></div>{x.attention ? <Pill tone="amber">Please check</Pill> : null}{x.page ? <a className="btn sm ghost" href={`#/${x.page}`}>Open</a> : null}</div>)}
  </Card>;
}
