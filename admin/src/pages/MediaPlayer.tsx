// The media player everywhere (owner, 15 Dec): its switches and two limits. Every change needs a reason and is recorded.
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ask } from '../Ask';
import { reasonOk } from '../simplePlaces';
import { HEIGHTS, SWITCHES, limitChanges, limitsError, type Limits } from '../mediaPlayer';

export function MediaPlayerCard() {
  const { Card } = KIT; const q = useApi<{ limits: Limits }>('/admin/player/limits'); const sw = useApi<{ items: { id: string; switchOn: boolean }[] }>('/admin/features/center');
  const [now, setNow] = useState<Limits | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (q.data) setNow(q.data.limits); }, [q.data]);
  const save = async (what: string, run: (reason: string) => Promise<unknown>, after: () => void) => {
    const reason = await ask(`${what}\nWhy? (5 characters or more; kept in the activity record)`);
    if (reason === null) { setMsg('Cancelled: nothing was changed.'); return; }
    if (!reasonOk(reason)) { setMsg('Not saved: write a reason of 5 characters or more.'); return; }
    setBusy(true); try { await run(reason.trim()); setMsg('Saved. People see it within a minute.'); } catch (e) { setMsg(`Not saved: ${(e as Error).message}`); } finally { after(); setBusy(false); }
  };
  const on = (k: string) => sw.data?.items.find(i => i.id === k)?.switchOn === true; const main = on('inAppPlayer'), every = on('playerEverywhere');
  const was = q.data?.limits; const diff = was && now ? limitChanges(was, now) : []; const bad = now ? limitsError(now) : null;
  return <Card title="Media player">
    <p className="muted">Videos, movies and sound in the app, in the background and during calls. To limit a row to plans, places or people, open it on the Features page. Bass, volume and noise control are in Clear sound and picture.</p>
    {msg ? <p role="status" className="small">{msg}</p> : null}
    {sw.error ? <p className="muted">{sw.error}</p> : !sw.data ? <p className="muted">Loading…</p> : <table className="tbl"><tbody>{SWITCHES.map(([k, l, d], i) => <tr key={k}><td><b>{l}</b><br /><span className="muted small">{d}{on(k) && ((i > 0 && !main) || (i > 1 && !every)) ? ' Waiting for the switch above.' : ''}</span></td>
      <td><button className={on(k) ? 'btn' : 'btn ghost'} role="switch" aria-checked={on(k)} aria-label={l} disabled={busy} onClick={() => save(`Turn ${on(k) ? 'off' : 'on'}: ${l}.`, reason => api(`/admin/features/center/${k}/switch`, { method: 'PUT', body: { on: !on(k), reason } }), sw.reload)}>{on(k) ? 'On' : 'Off'}</button></td></tr>)}</tbody></table>}
    <h4>Limits</h4>
    {q.error ? <p className="muted">{q.error}</p> : !now || !was ? <p className="muted">Loading…</p> : <>
      <table className="tbl"><tbody>
        <tr><td><label htmlFor="mp-h">Highest picture for videos on LoopVib</label></td><td><select id="mp-h" value={now.maxHeight} disabled={busy} onChange={e => setNow({ ...now, maxHeight: Number(e.target.value) })}>{HEIGHTS.map(h => <option key={h} value={h}>{h}{h >= 720 ? ' HD' : ''}</option>)}</select></td></tr>
        <tr><td><label htmlFor="mp-d">Days a phone remembers where a video was left</label></td><td><input id="mp-d" type="number" min={1} max={365} value={Number.isNaN(now.resumeDays) ? '' : now.resumeDays} disabled={busy} onChange={e => setNow({ ...now, resumeDays: e.target.value === '' ? NaN : Number(e.target.value) })} /></td></tr>
        <tr><td><label htmlFor="mp-s">Videos: seconds before the buttons go</label></td><td><input id="mp-s" type="number" min={1} max={10} value={Number.isNaN(now.hideSec) ? '' : now.hideSec ?? 2} disabled={busy} onChange={e => setNow({ ...now, hideSec: e.target.value === '' ? NaN : Number(e.target.value) })} /></td></tr></tbody></table>
      {bad ? <p role="alert">{bad}</p> : null}
      <div className="row" style={{ gap: 8, marginTop: 12 }}>
        <button className="btn" disabled={busy || !diff.length || !!bad} onClick={() => save(`Change ${diff.join(', ')}.`, reason => api('/admin/player/limits', { method: 'PUT', body: { limits: now, was, reason } }), q.reload)}>{busy ? 'Saving…' : 'Review and save'}</button>
        <button className="btn ghost" disabled={busy || !diff.length} onClick={() => { setNow(was); setMsg(null); }}>Undo changes</button></div></>}
  </Card>;
}
