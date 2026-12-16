// Party, watch together (owner, 15 Dec): its switches and two limits. Every change needs a reason and is recorded. No prices here.
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ask } from '../Ask';
import { reasonOk } from '../simplePlaces';

type Limits = { maxPeople: number; maxParties: number };
const SWITCHES: [string, string, string][] = [
  ['watchParty', 'Watch together', 'The main switch. The rows below need it.'],
  ['partyHost', 'Host tools', 'Only the host plays, pauses, skips and ends, and lines up the next video.'],
  ['partyVoice', 'Talk while watching', 'Voice, or voice and video, with the people in the chat. Needs calls (and group calls for a group).'],
  ['partyJoin', 'Join by code', 'A code or link; the host lets people in, removes, mutes or locks.'],
  ['partyInvite', 'Invites', 'A contact or a mobile number. They must accept, and nobody learns who owns a number.'],
  ['partyTalk', 'Chat in a party', 'People write and reply beside the video. Words are passed on and not kept.'],
  ['partyWindow', 'Small window', 'The party goes on in a small window over other pages. Never for a locked chat.'],
  ['partyRaji', 'RAJI in a party', 'A RAJI button on the party page. Needs RAJI.'],
  ['partyPlan', 'By plan', 'Off: free. On: only plans that include Watch together.'],
  ['videosLayout', 'New Videos layout', 'Even buttons, and RAJI help at the top left.'],
  ['videosSideVolume', 'Volume on the left', 'On Videos the volume stands alone on the left, clear of the other buttons.'],
];
const ROWS: [keyof Limits, string, number, number][] = [['maxPeople', 'Most people in one party', 2, 50], ['maxParties', 'Most parties at the same time', 1, 1000000]];

export function PartyCard() {
  const { Card } = KIT; const q = useApi<{ limits: Limits }>('/admin/party/limits'); const sw = useApi<{ items: { id: string; switchOn: boolean }[] }>('/admin/features/center');
  const [now, setNow] = useState<Limits | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (q.data) setNow(q.data.limits); }, [q.data]);
  const save = async (what: string, run: (reason: string) => Promise<unknown>, after: () => void) => {
    const reason = await ask(`${what}\nWhy? (5 characters or more; kept in the activity record)`);
    if (reason === null) { setMsg('Cancelled: nothing was changed.'); return; }
    if (!reasonOk(reason)) { setMsg('Not saved: write a reason of 5 characters or more.'); return; }
    setBusy(true); try { await run(reason.trim()); setMsg('Saved. People see it within a minute.'); } catch (e) { setMsg(`Not saved: ${(e as Error).message}`); } finally { after(); setBusy(false); }
  };
  const on = (k: string) => sw.data?.items.find(i => i.id === k)?.switchOn === true;
  const was = q.data?.limits; const diff = was && now ? ROWS.filter(([k]) => now[k] !== was[k]).map(([, l]) => l) : [];
  const bad = now ? ROWS.find(([k, , a, b]) => !Number.isInteger(now[k]) || now[k] < a || now[k] > b) : undefined;
  return <Card title="Party: watch together">
    <p className="muted">People watch one video at the same moment. To limit a row to plans, places or one person, open it on the Features page.</p>
    {msg ? <p role="status" className="small">{msg}</p> : null}
    {sw.error ? <p className="muted">{sw.error}</p> : !sw.data ? <p className="muted">Loading…</p> : <table className="tbl"><tbody>{SWITCHES.map(([k, l, d], i) => <tr key={k}><td><b>{l}</b><br /><span className="muted small">{d}{on(k) && i > 0 && i < 9 && !on('watchParty') ? ' Waiting for the main switch.' : ''}</span></td>
      <td><button className={on(k) ? 'btn' : 'btn ghost'} role="switch" aria-checked={on(k)} aria-label={l} disabled={busy} onClick={() => save(`Turn ${on(k) ? 'off' : 'on'}: ${l}.`, reason => api(`/admin/features/center/${k}/switch`, { method: 'PUT', body: { on: !on(k), reason } }), sw.reload)}>{on(k) ? 'On' : 'Off'}</button></td></tr>)}</tbody></table>}
    <h4>Limits</h4>
    {q.error ? <p className="muted">{q.error}</p> : !now || !was ? <p className="muted">Loading…</p> : <>
      <table className="tbl"><tbody>{ROWS.map(([k, l, a, b]) => <tr key={k}><td><label htmlFor={`pt-${k}`}>{l}</label></td><td><input id={`pt-${k}`} type="number" min={a} max={b} value={Number.isNaN(now[k]) ? '' : now[k]} disabled={busy} onChange={e => setNow({ ...now, [k]: e.target.value === '' ? NaN : Number(e.target.value) })} /></td></tr>)}</tbody></table>
      {bad ? <p role="alert">{bad[1]}: a whole number from {bad[2]} to {bad[3]}.</p> : null}
      <div className="row" style={{ gap: 8, marginTop: 12 }}>
        <button className="btn" disabled={busy || !diff.length || !!bad} onClick={() => save(`Change ${diff.join(', ')}.`, reason => api('/admin/party/limits', { method: 'PUT', body: { limits: now, was, reason } }), q.reload)}>{busy ? 'Saving…' : 'Review and save'}</button>
        <button className="btn ghost" disabled={busy || !diff.length} onClick={() => { setNow(was); setMsg(null); }}>Undo changes</button></div></>}
  </Card>;
}
