// Clear sound and picture (owner, 13 Dec): seven switches and the range people choose from. Every change needs a reason and is recorded.
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ask } from '../Ask';
import { reasonOk } from '../simplePlaces';
import { FIELDS, SWITCHES, loud, rangeChanges, rangeError, type Range } from '../clearSound';

export function ClearSound() {
  const { Card } = KIT; const q = useApi<{ range: Range }>('/admin/sound/range'); const sw = useApi<{ items: { key: string; switchOn: boolean }[] }>('/admin/features/center');
  const [now, setNow] = useState<Range | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (q.data) setNow(q.data.range); }, [q.data]);
  const save = async (what: string, run: (reason: string) => Promise<unknown>, after: () => void) => {
    const reason = await ask(`${what}\nWhy? (5 characters or more; kept in the activity record)`);
    if (reason === null) { setMsg('Cancelled: nothing was changed.'); return; }
    if (!reasonOk(reason)) { setMsg('Not saved: write a reason of 5 characters or more.'); return; }
    setBusy(true); try { await run(reason.trim()); setMsg('Saved. People see it within a minute.'); } catch (e) { setMsg(`Not saved: ${(e as Error).message}`); } finally { after(); setBusy(false); }
  };
  const on = (k: string) => sw.data?.items.find(i => i.key === k)?.switchOn === true; const main = on('clearSound');
  const was = q.data?.range; const diff = was && now ? rangeChanges(was, now) : []; const bad = now ? rangeError(now) : null;
  return <Card title="Clear sound and picture">
    <p className="muted">What people can use in calls, while editing and while watching. To limit a row to plans, places or people, open it on the Features page.</p>
    {msg ? <p role="status" className="small">{msg}</p> : null}
    {sw.error ? <p className="muted">{sw.error}</p> : !sw.data ? <p className="muted">Loading…</p> : <table className="tbl"><tbody>{SWITCHES.map(([k, l, d]) => <tr key={k}><td><b>{l}</b><br /><span className="muted small">{d}{k !== 'clearSound' && on(k) && !main ? ' Waiting for the main switch.' : ''}</span></td>
      <td><button className={on(k) ? 'btn' : 'btn ghost'} role="switch" aria-checked={on(k)} aria-label={l} disabled={busy} onClick={() => save(`Turn ${on(k) ? 'off' : 'on'}: ${l}.`, reason => api(`/admin/features/center/${k}/switch`, { method: 'PUT', body: { on: !on(k), reason } }), sw.reload)}>{on(k) ? 'On' : 'Off'}</button></td></tr>)}</tbody></table>}
    <h4>Range</h4>
    {q.error ? <p className="muted">{q.error}</p> : !now || !was ? <p className="muted">Loading…</p> : <>
      <table className="tbl"><tbody>{FIELDS.map(([k, l, lo, hi, step]) => <tr key={k}><td><label htmlFor={`cs-${k}`}>{l}</label></td><td><input id={`cs-${k}`} type="number" min={lo} max={hi} step={step} value={Number.isNaN(now[k]) ? '' : now[k]} disabled={busy} onChange={e => setNow({ ...now, [k]: e.target.value === '' ? NaN : Number(e.target.value) })} /></td></tr>)}</tbody></table>
      <p className="muted small">100% is the normal sound. 200% is twice the signal, the highest a phone can play without spoiling the voice.</p>
      {bad ? <p role="alert">{bad}</p> : loud(now) ? <p role="alert">Above 150% close to the ear can harm hearing. People see a warning.</p> : null}
      <div className="row" style={{ gap: 8, marginTop: 12 }}>
        <button className="btn" disabled={busy || !diff.length || !!bad} onClick={() => save(`Change ${diff.join(', ')}.`, reason => api('/admin/sound/range', { method: 'PUT', body: { range: now, was, reason } }), q.reload)}>{busy ? 'Saving…' : 'Review and save'}</button>
        <button className="btn ghost" disabled={busy || !diff.length} onClick={() => { setNow(was); setMsg(null); }}>Undo changes</button></div></>}
  </Card>;
}
