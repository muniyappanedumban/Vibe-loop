/* Design centre: the first card of Appearance (step 62). Where each part of the look is set, what waits, what is planned, what changed, one press back.
   GET /admin/config/{layer}/history, /admin/config-approvals; back = PUT /admin/config/{layer}, so rights and the second person hold. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { sure } from '../Ask';
import { tagLike } from '../settingsTag';
import { PARTS, backTo, lookChanges, lookOfChange, looksIn, wordsOf, type Change } from '../designCentre';

const day = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

export function DesignCentre({ layer, now, reload }: { layer: string; now: Record<string, unknown>; reload: () => void }) {
  const { Card, Pill } = KIT;
  const h = useApi<Change[]>(`/admin/config/${encodeURIComponent(layer)}/history`); const w = useApi<{ on: boolean; items: { status: string; changes: { path: string[] }[] }[] }>('/admin/config-approvals');
  const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const waits = (w.data?.items ?? []).filter(i => i.status === 'pending' && looksIn(i.changes)).length; const list = lookChanges(h.data ?? []).slice(0, 5);
  const back = async (c: Change) => {
    const next = backTo(now, c); if (!next) return setMsg('The look is already as it was before this change.');
    if (!await sure(`Go back to the look from before ${day(c.at)} (${wordsOf(lookOfChange(c))})? All other settings stay as they are.`)) return;
    setBusy(true); setMsg('');
    try { const r = await api<{ version?: number }>(`/admin/config/${encodeURIComponent(layer)}`, { method: 'PUT', body: tagLike(next, now) }); setMsg(r?.version ? 'The earlier look is back. Phones get it within a minute.' : 'Asked. A second person has to agree first.'); reload(); h.reload(); w.reload(); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return <Card title="Design centre" extra={<a href="#/settingsapprovals"><Pill tone={waits ? 'amber' : 'gray'}>{waits ? `${waits} waiting for a second person` : w.data?.on ? 'a second person agrees' : 'nothing waits'}</Pill></a>}>
    <p className="note">Everything about how LoopVib looks, and the page where it is set.</p>
    {PARTS.map(([group, parts]) => <section key={group} className="mt"><h3 className="small">{group}</h3>
      <div className="sgrid">{parts.map(p => <a key={p.name} className="stile" href={`#/${p.page}`}><div className="grow"><b>{p.name}</b><small>{p.what}</small></div></a>)}</div></section>)}
    <section className="mt"><h3 className="small">Last changes of the look</h3>
      {h.error ? <p className="small" role="alert">{h.error}</p> : !h.data ? <p className="small muted">Loading…</p> : !list.length ? <p className="small muted">Nobody changed the look for this group yet.</p>
        : list.map(c => <div key={c.version} className="row mt"><span className="grow small"><b>{wordsOf(lookOfChange(c))}</b> · {c.by} · {day(c.at)}</span><button className="btn sm ghost" disabled={busy} onClick={() => back(c)}>Go back to before this</button></div>)}
      {msg ? <p className="small" role="status">{msg}</p> : null}</section>
  </Card>;
}
