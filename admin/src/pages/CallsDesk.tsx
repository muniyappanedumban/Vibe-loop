/* R132 screen 54: who can start calls, per app, account type and plan. Ordinary config layers, so every change is versioned and can be undone on the config page. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, ApiError } from '../api';
import { GroupCallsNow } from './SmallCards';
import { RoomThemes } from './RoomThemes';
import { ClearSound } from './ClearSound';
import { MediaPlayerCard } from './MediaPlayer';
import { PartyCard } from './PartyCard';
import { was } from '../settingsTag';
import { CallEmojiCard } from './CallEmojiCard';
import { CallSummaryCard } from './CallSummaryCard';
import { CALLS, SCOPES, choiceOf, withChoice, type Choice, type Layer } from '../callSwitches';

type Layers = { layers: Record<string, Layer> };
export function CallsDesk() {
  const { Card } = KIT;
  const [ls, setLs] = useState<Record<string, Layer> | null>(null); const [plans, setPlans] = useState<[string, string][]>([]);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setLs((await api<Layers>('/admin/config/layers')).layers); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); api<{ id: string; name: string }[]>('/admin/money/plans').then(p => setPlans(p.map(x => [`plan:${x.id}`, `Plan: ${x.name}`])),
    e => { if (!(e instanceof ApiError && e.status === 403)) setMsg((e as Error).message); }); }, [load]);   // without the finance permission the plan rows just aren't listed
  const set = async (scope: string, key: string, c: Choice) => { setBusy(true); setMsg(null);
    try {
      const now = (await api<Layers>('/admin/config/layers')).layers[scope]; const next = withChoice(now, key, c);   // read again: another admin's change stays
      if (next) await api(`/admin/config/${encodeURIComponent(scope)}`, { method: 'PUT', body: next }); else if (now) await api(`/admin/config/${encodeURIComponent(scope)}` + was(now), { method: 'DELETE' });
      setMsg('Saved successfully.');
    } catch (e) { setMsg((e as Error).message); } finally { await load(); setBusy(false); } };
  return <div className="grid"><GroupCallsNow /><Card title="Calls: who can start one">
    <p className="muted small">"No rule" follows the main switch. When rules disagree, the app's rule wins over the account type's, and that wins over the plan's. A call that is already on can always be hung up.</p>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {ls ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Part</th>{[...SCOPES, ...plans].map(([s, l]) => <th key={s}>{l}</th>)}</tr></thead><tbody>
      {CALLS.map(([k, n]) => <tr key={k}><td>{n}</td>{[...SCOPES, ...plans].map(([s, l]) => <td key={s}><select aria-label={`${l}: ${n}`} disabled={busy} value={choiceOf(ls[s], k)} onChange={e => set(s, k, e.target.value as Choice)}>
        <option value="same">No rule</option><option value="on">On</option><option value="off">Off</option></select></td>)}</tr>)}</tbody></table></div> : <p className="muted">{msg ? 'This part could not be loaded.' : 'Loading…'}</p>}
    <p className="muted small">To give or stop one part for one person, use <a className="link" href="#/accessdesk">Access &amp; Credits</a>.</p>
  </Card><CallEmojiCard /><CallSummaryCard /><RoomThemes /><ClearSound /><MediaPlayerCard /><PartyCard /></div>;
}
