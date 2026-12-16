// Three small checks that had a server part and no screen (register rows N19, N20, R175b):
// close a day's money books (finance_close.py), check the action history was not changed (audit_chain.py), end a pause on password sign-in (ato.py).
// Each card follows its own switch: while that switch is off the server answers "not available" and the card says so.
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ask } from '../Ask';
import { StaffGoogleCard } from './StaffGoogle';
import { rupeesOf } from '../myDay';

type Day = { day: string; closed: boolean; closedBy?: string | null; exceptions: number };
type DayFull = { day: string; closed: boolean; closedBy?: string | null; note?: string | null; figures: Record<string, number>; exceptions: { kind: string; id: string; detail: string }[]; changedSinceClose: Record<string, number> | null };
type Chain = { on: boolean; anchors: number; checked: number; rowsAnchored: number; notYetAnchored: number; lateRows: number; latestHash: string | null; broken: { fromId: number; toId: number; at: number } | null };
type Lock = { identifier: string; locked: boolean; opensByItselfAfterMinutes: number; wrongPasswordsLastHour: number; networksLastHour: number };
export const offWords = (e: string | null | undefined, name: string) => e && /not available|not found|404/i.test(e) ? `${name} is switched off. Turn it on in the Switch desk to use this card.` : e ?? null;
export const FIGURE_WORDS: Record<string, string> = { gross: 'Paid in', fees: 'Our fees', refunded: 'Refunded', paidOut: 'Paid out' };
const dayWords = (d: string) => new Date(d + 'T00:00:00+05:30').toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' });

function DayClose({ say }: { say: (m: string) => void }) {
  const { Card, Pill } = KIT; const list = useApi<Day[]>('/admin/money/close'); const [open, setOpen] = useState<string | null>(null); const one = useApi<DayFull>(open ? `/admin/money/close/${open}` : null); const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<unknown>, ok: string) => { setBusy(true); try { await fn(); say(ok); list.reload(); one.reload(); } catch (e) { say(`Not done: ${(e as Error).message}`); } finally { setBusy(false); } };
  const close = async (d: DayFull) => { const note = await ask(d.exceptions.length ? `${dayWords(d.day)} has ${d.exceptions.length} thing(s) that do not add up. Write why the day closes anyway (10 letters or more).` : `Close the books for ${dayWords(d.day)}? You may add a note.`);
    if (note === null) return; void run(() => api(`/admin/money/close/${d.day}`, { method: 'POST', body: { note } }), 'The day is closed.'); };
  const reopen = async (d: DayFull) => { const reason = await ask(`Open ${dayWords(d.day)} again? Write why (10 letters or more).`); if (reason === null) return; void run(() => api(`/admin/money/close/${d.day}/reopen`, { method: 'POST', body: { reason } }), 'The day is open again.'); };
  const off = offWords(list.error, 'Closing the day');
  return <Card title="Close the day's money books">
    <p className="muted small">Each day that has ended is checked: what was paid in, our fees, refunds and payouts. Closing a day records the figures; if they change later, this card shows it.</p>
    {off ? <p className="note">{off}</p> : !list.data ? <p className="muted">Loading…</p> : <table><thead><tr><th>Day</th><th>State</th><th>Does not add up</th><th /></tr></thead><tbody>{list.data.map(d => <tr key={d.day}>
      <td>{dayWords(d.day)}</td><td><Pill tone={d.closed ? 'gray' : 'amber'}>{d.closed ? `Closed by ${d.closedBy ?? 'staff'}` : 'Open'}</Pill></td><td>{d.exceptions || 'Nothing'}</td>
      <td><button className="btn sm ghost" onClick={() => setOpen(open === d.day ? null : d.day)}>{open === d.day ? 'Hide' : 'Look'}</button></td></tr>)}</tbody></table>}
    {open && one.data ? <div className="note"><b>{dayWords(one.data.day)}</b>
      <div className="row" style={{ gap: 16, flexWrap: 'wrap', margin: '6px 0' }}>{Object.keys(FIGURE_WORDS).filter(k => k in one.data!.figures).map(k => <span key={k}>{FIGURE_WORDS[k]}: <b>{rupeesOf(one.data!.figures[k])}</b></span>)}</div>
      {one.data.exceptions.length ? <ul>{one.data.exceptions.slice(0, 20).map(x => <li key={x.kind + x.id}>{x.detail} <span className="muted small">({x.id})</span></li>)}</ul> : <p className="muted small">Everything adds up.</p>}
      {one.data.changedSinceClose ? <p role="alert"><b>Changed since it was closed:</b> {Object.entries(one.data.changedSinceClose).map(([k, v]) => `${FIGURE_WORDS[k] ?? k} ${v > 0 ? '+' : '−'}${rupeesOf(Math.abs(v))}`).join(', ')}</p> : null}
      {one.data.closed ? <button className="btn sm ghost" disabled={busy} onClick={() => void reopen(one.data!)}>Open the day again</button> : <button className="btn sm" disabled={busy} onClick={() => void close(one.data!)}>Close this day</button>}</div> : null}
  </Card>;
}

type Month = { month: string; ended: boolean; closed: boolean; closedBy?: string | null; note?: string | null; figures: Record<string, number>; openDays: string[]; changedSinceClose: Record<string, number> | null };
/** The month before this one, India time. */
export const lastMonth = (now = Date.now()) => { const d = new Date(now + 19_800_000); return new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() - 1, 1)).toISOString().slice(0, 7); };
function MonthClose({ say }: { say: (m: string) => void }) {
  const { Card, Pill } = KIT; const [m, setM] = useState(() => lastMonth()); const q = useApi<Month>(`/admin/money/close-month/${m}`); const [busy, setBusy] = useState(false); const d = q.data;
  const go = async (again: boolean) => { const n = await ask(again ? `Open ${m} again? Write why (10 letters or more).` : d!.openDays.length ? `${d!.openDays.length} day(s) of ${m} are not closed. Write why the month closes anyway (10 letters or more).` : `Close the books for ${m}? You may add a note.`); if (n === null) return;
    setBusy(true); try { await api(`/admin/money/close-month/${m}${again ? '/reopen' : ''}`, { method: 'POST', body: again ? { reason: n } : { note: n } }); say(again ? 'The month is open again.' : 'The month is closed.'); q.reload(); } catch (e) { say(`Not done: ${(e as Error).message}`); } finally { setBusy(false); } };
  return <Card title="Close the month" extra={d ? <Pill tone={d.closed ? 'gray' : 'amber'}>{d.closed ? `Closed by ${d.closedBy ?? 'staff'}` : 'Open'}</Pill> : null}>
    <p className="muted small">The books never take an entry with an old date. A correction is a new entry on the day it is made, so a closed month stays as it was.</p>
    <label className="small">Month <input type="month" value={m} max={lastMonth()} onChange={e => e.target.value && setM(e.target.value)} /></label>
    {q.error ? <p className="note">{offWords(q.error, 'Closing the month')}</p> : !d ? <p className="muted">Loading…</p> : <>
      <div className="row" style={{ gap: 16, flexWrap: 'wrap', margin: '6px 0' }}>{Object.keys(FIGURE_WORDS).map(k => <span key={k}>{FIGURE_WORDS[k]}: <b>{rupeesOf(d.figures[k] ?? 0)}</b></span>)}</div>
      <p className="small">{d.openDays.length ? `${d.openDays.length} day(s) not closed yet.` : 'Every day is closed.'}{d.note ? ` Note: ${d.note}` : ''}</p>
      {d.changedSinceClose ? <p role="alert"><b>Changed since it was closed:</b> {Object.entries(d.changedSinceClose).map(([k, v]) => `${FIGURE_WORDS[k] ?? k} ${v > 0 ? '+' : '−'}${rupeesOf(Math.abs(v))}`).join(', ')}</p> : null}
      <button className={`btn sm${d.closed ? ' ghost' : ''}`} disabled={busy || !d.ended} onClick={() => void go(d.closed)}>{d.closed ? 'Open the month again' : 'Close this month'}</button></>}</Card>;
}

function LogCheck({ say }: { say: (m: string) => void }) {
  const { Card, Pill } = KIT; const c = useApi<Chain>('/admin/audit/chain?full=true'); const [busy, setBusy] = useState(false);
  const seal = async () => { setBusy(true); try { await api('/admin/audit/chain/anchor', { method: 'POST' }); say('Sealed up to now.'); c.reload(); } catch (e) { say(`Not done: ${(e as Error).message}`); } finally { setBusy(false); } };
  const d = c.data;
  return <Card title="Check that the history of admin actions was not changed" extra={d ? <Pill tone={!d.on || !d.anchors ? 'gray' : d.broken ? 'red' : 'mint'}>{!d.on ? 'Switched off' : d.broken ? 'A change was found' : !d.anchors ? 'Nothing sealed yet' : 'No change found'}</Pill> : null}>
    <p className="muted small">The history is sealed in pieces. Each seal depends on the one before it, so a row that was changed or removed afterwards breaks the check.</p>
    {c.error ? <p className="note">{offWords(c.error, 'The history check')}</p> : !d ? <p className="muted">Checking…</p> : <>
      {d.broken ? <p role="alert"><b>Rows {d.broken.fromId} to {d.broken.toId} no longer match their seal</b> (sealed {new Date(d.broken.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}). Tell the owner and security staff now; do not seal again before they have looked.</p> : null}
      <div className="row" style={{ gap: 16, flexWrap: 'wrap' }}><span>Seals checked: <b>{d.checked}</b> of {d.anchors}</span><span>Rows sealed: <b>{d.rowsAnchored}</b></span><span>Rows not sealed yet: <b>{d.notYetAnchored}</b></span>{d.lateRows ? <span>Rows added late: <b>{d.lateRows}</b></span> : null}</div>
      {d.on ? <p><button className="btn sm" disabled={busy || !!d.broken || !d.notYetAnchored} onClick={() => void seal()}>Seal the rows up to now</button> <span className="muted small">Only the owner or security staff can seal.</span></p>
        : <p className="note">The history check is switched off, so new rows are not sealed. Turn it on in the Switch desk.</p>}</>}
  </Card>;
}

function AccountLocks({ say }: { say: (m: string) => void }) {
  const { Card, Pill } = KIT; const [who, setWho] = useState(''); const [asked, setAsked] = useState<string | null>(null); const l = useApi<Lock>(asked ? `/admin/security/account-locks?identifier=${encodeURIComponent(asked)}` : null); const [busy, setBusy] = useState(false);
  const unlock = async () => { const reason = await ask(`End the pause on password sign-in for ${l.data!.identifier}? The person gets a notice. Why? (5 letters or more)`); if (reason === null) return;
    setBusy(true); try { await api('/admin/security/account-locks/unlock', { method: 'POST', body: { identifier: l.data!.identifier, reason } }); say('The pause is ended and the person was told.'); l.reload(); } catch (e) { say(`Not done: ${(e as Error).message}`); } finally { setBusy(false); } };
  return <Card title="Account paused after wrong passwords">
    <p className="muted small">After too many wrong passwords, password sign-in for that account pauses and opens again by itself. Security staff can end the pause early, after a second sign-in step.</p>
    <form className="row" style={{ gap: 8, flexWrap: 'wrap', alignItems: 'flex-end' }} onSubmit={e => { e.preventDefault(); if (who.trim()) setAsked(who.trim()); }}>
      <label>Email, phone or @ID<input value={who} maxLength={200} onChange={e => setWho(e.target.value)} /></label><button className="btn" disabled={!who.trim()}>Look</button></form>
    {l.error ? <p className="note">{offWords(l.error, 'Ending a pause by staff')}</p> : l.data ? <div className="note">
      <b>{l.data.identifier}</b> <Pill tone={l.data.locked ? 'amber' : 'gray'}>{l.data.locked ? 'Paused' : 'Not paused'}</Pill>
      <div className="small">Wrong passwords in the last hour: {l.data.wrongPasswordsLastHour} · from {l.data.networksLastHour} network(s) · a pause opens by itself after {l.data.opensByItselfAfterMinutes} minutes</div>
      {l.data.locked ? <p><button className="btn sm" disabled={busy} onClick={() => void unlock()}>End the pause now</button></p> : null}</div> : null}
  </Card>;
}

export function DailyChecksPage() {
  const [msg, setMsg] = useState<string | null>(null);
  return <>{msg ? <p role="status" className="note"><b>{msg}</b></p> : null}<DayClose say={setMsg} /><MonthClose say={setMsg} /><LogCheck say={setMsg} /><AccountLocks say={setMsg} /><StaffGoogleCard say={setMsg} /></>;
}
