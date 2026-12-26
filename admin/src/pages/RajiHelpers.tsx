/* RAJI's 15 helpers for staff (backend raji_helpers.py, switch rajiHelpers OFF). Each has its own right and its own on/off. They count and show; a person decides on the page named.
   Shown on RAJI > Admin desk, and on the Shop page for staff who only look after the shop. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';

type H = { key: string; name: string; about: string; on: boolean; prepares: boolean; checks: number };
type Found = { id: string; say: string; why: string; page: string; n: number | null; more: string };
const said = (e: unknown) => (e instanceof Error ? e.message : 'That did not work. Try again.');

function One({ h }: { h: H }) {
  const r = useApi<{ at: number; items: Found[] }>(`/admin/rji/helpers/${h.key}`);
  const [ask, setAsk] = useState<string | null>(null); const [note, setNote] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  if (!r.data) return r.error ? <p role="alert">{r.error} <button className="btn sm ghost" onClick={r.reload}>Try again</button></p> : <p className="loading">Counting…</p>;
  const send = async (id: string) => { setBusy(true); setMsg('');
    try { await api(`/admin/rji/helpers/${h.key}/prepare`, { method: 'POST', body: { check: id, note: note.trim() } }); setAsk(null); setNote(''); setMsg('It waits on the Approvals page. Another person says yes or no there.'); }
    catch (e) { setMsg(said(e)); } finally { setBusy(false); } };
  return <div>
    {r.data.items.map(x => <div key={x.id} style={{ padding: '8px 0' }}>
      <b>{x.n === null ? 'Not counted' : x.n.toLocaleString('en-IN')}</b> · {x.say}
      <div className="muted">{[x.more, x.why].filter(Boolean).join(' ')}</div>
      <div className="row" style={{ gap: 6, flexWrap: 'wrap', marginTop: 4 }}>
        <a className="btn sm ghost" href={'#' + x.page} aria-label={`Take me there: ${x.say}`}>Take me there</a>
        {h.prepares && x.n ? <button className="btn sm ghost" aria-expanded={ask === x.id} onClick={() => { setAsk(ask === x.id ? null : x.id); setMsg(''); }}>Ask for a yes</button> : null}</div>
      {ask === x.id ? <div className="row" style={{ gap: 6, flexWrap: 'wrap', marginTop: 4 }}>
        <input aria-label="What should be decided?" placeholder="What should be decided? (10 letters or more)" maxLength={200} value={note} onChange={e => setNote(e.target.value)} style={{ flex: 1, minWidth: 220 }} />
        <button className="btn sm" disabled={busy || note.trim().length < 10} onClick={() => send(x.id)}>Send to Approvals</button></div> : null}
    </div>)}
    {msg ? <p role="status">{msg}</p> : null}<button className="btn sm ghost" onClick={r.reload}>Count again</button></div>;
}

export function RajiHelpers({ quiet = false }: { /** on another page: nothing while it is off or not for this person */ quiet?: boolean }) {
  const { Card, Pill } = KIT; const r = useApi<{ items: H[]; maySwitch: boolean; rule: string }>('/admin/rji/helpers');
  const [open, setOpen] = useState<string | null>(null); const [turn, setTurn] = useState<string | null>(null); const [why, setWhy] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  if (quiet && !r.data?.items.some(h => h.on)) return null;
  if (!r.data) return <Card title="RAJI’s helpers">{r.error ? <Off r={r} /> : <p className="loading">Loading…</p>}</Card>;
  const list = quiet ? r.data.items.filter(h => h.on) : r.data.items;
  const flip = async (h: H) => { setBusy(true); setMsg('');
    try { await api(`/admin/rji/helpers/${h.key}`, { method: 'PUT', body: { on: !h.on, reason: why.trim() } }); setTurn(null); setWhy(''); setOpen(null); r.reload(); } catch (e) { setMsg(said(e)); } finally { setBusy(false); } };
  const drafts = async () => { setBusy(true); setMsg('');
    try { const d = await api<{ drafts: string[] }>('/admin/rji/helpers-pages', { method: 'POST' }); setMsg(d.drafts.length ? `${d.drafts.length} help pages are ready as drafts. Read and publish them on the Pages page.` : 'All help pages are there already.'); }
    catch (e) { setMsg(said(e)); } finally { setBusy(false); } };
  return <Card title="RAJI’s helpers" extra={<Pill tone="gray">{`${r.data.items.filter(h => h.on).length} of ${r.data.items.length} on`}</Pill>}>
    {list.length ? null : <p className="muted">Your role has no helper. Ask the owner for the right you need.</p>}
    {list.map(h => <div key={h.key} style={{ padding: '10px 0' }}>
      <div className="row" style={{ gap: 8, flexWrap: 'wrap', alignItems: 'center' }}><div style={{ flex: 1, minWidth: 220 }}><b>{h.name}</b><div className="muted">{h.about}</div></div>
        <Pill tone={h.on ? 'mint' : 'gray'}>{h.on ? 'On' : 'Off'}</Pill>
        {h.on ? <button className="btn sm" aria-expanded={open === h.key} aria-label={`${h.name}: ${open === h.key ? 'close' : 'what it found'}`} onClick={() => setOpen(open === h.key ? null : h.key)}>{open === h.key ? 'Close' : 'What it found'}</button> : null}
        {r.data!.maySwitch && !quiet ? <button className="btn sm ghost" aria-expanded={turn === h.key} aria-label={`Switch ${h.on ? 'off' : 'on'}: ${h.name}`} onClick={() => { setTurn(turn === h.key ? null : h.key); setWhy(''); setMsg(''); }}>{h.on ? 'Switch off' : 'Switch on'}</button> : null}</div>
      {turn === h.key ? <div className="row" style={{ gap: 6, flexWrap: 'wrap', marginTop: 6 }}><input aria-label="Why?" placeholder="Why? (5 letters or more)" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} style={{ flex: 1, minWidth: 220 }} />
        <button className="btn sm" disabled={busy || why.trim().length < 5} onClick={() => flip(h)}>Save</button></div> : null}
      {open === h.key && h.on ? <One h={h} /> : null}</div>)}
    {msg ? <p role="status">{msg}</p> : null}
    {quiet ? null : <button className="btn sm ghost" disabled={busy} onClick={drafts}>Make the help pages as drafts</button>}
    <p className="muted">{r.data.rule}</p></Card>;
}
