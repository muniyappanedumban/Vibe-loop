// Simple LoopVib (owner, 13 Dec): each tool is offered on Home, under Profile > Tools, or not listed. The server checks and records every change.
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ask } from '../Ask';
import { PLACES, changed, choose, placesOf, preview, reasonOk, type Place, type PlaceItem } from '../simplePlaces';

export function SimplePlaces() {
  const { Card, Pill } = KIT; const q = useApi<{ items: PlaceItem[] }>('/admin/simple/places');
  const [now, setNow] = useState<Record<string, Place> | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (q.data) setNow(placesOf(q.data.items)); }, [q.data]);
  if (q.error) return <Card title="Simple app: Home and Tools"><p className="muted">{q.error}</p></Card>;
  if (!q.data || !now) return <Card title="Simple app: Home and Tools"><p className="muted">Loading…</p></Card>;
  const items = q.data.items; const was = placesOf(items); const diff = changed(was, now); const see = preview(items, now);
  const save = async () => {
    const reason = await ask(`Change ${diff.length} ${diff.length === 1 ? 'item' : 'items'}: ${diff.map(k => `${items.find(i => i.id === k)!.name} to ${PLACES.find(p => p[0] === now[k])![1]}`).join(', ')}.\nWhy? (5 characters or more; kept in the activity record)`);
    if (reason === null) { setMsg('Cancelled: nothing was changed.'); return; }
    if (!reasonOk(reason)) { setMsg('Not saved: write a reason of 5 characters or more.'); return; }
    setBusy(true);
    try { await api('/admin/simple/places', { method: 'PUT', body: { places: now, was, reason: reason.trim() } }); setMsg('Saved. People see it within a minute.'); q.reload(); }
    catch (e) { setMsg(`Not saved: ${(e as Error).message}`); q.reload(); }
    finally { setBusy(false); }
  };
  return <>
    <Card title="Simple app: Home and Tools">
      <p className="muted">Where each tool is offered in the simple app. Home holds one item. "Not listed" takes the item off the simple pages only; to stop the feature itself, use its own switch. An item whose switch is off is not offered wherever it is placed.</p>
      {msg ? <p className="muted" role="status">{msg}</p> : null}
      <table><thead><tr><th>Item</th><th>Its switch</th><th>Place</th></tr></thead><tbody>
        {items.map(i => <tr key={i.id}>
          <td><b>{i.name}</b>{now[i.id] !== was[i.id] ? <> <Pill tone="amber">Changed</Pill></> : null}</td>
          <td>{i.needs ? <>{i.needs}: {i.on ? 'on' : 'off'}</> : 'No switch'}</td>
          <td><select aria-label={`Place of ${i.name}`} value={now[i.id]} disabled={busy} onChange={e => setNow(choose(now, i.id, e.target.value as Place))}>
            {PLACES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></td></tr>)}</tbody></table>
      <div className="row" style={{ gap: 8, marginTop: 12 }}>
        <button className="btn" disabled={busy || !diff.length} onClick={save}>{busy ? 'Saving…' : 'Review and save'}</button>
        <button className="btn ghost" disabled={busy || !diff.length} onClick={() => { setNow(was); setMsg(null); }}>Undo changes</button>
      </div>
    </Card>
    <Card title="What a person sees">
      <p><b>Home:</b> {see.home ?? 'No tool on Home'}</p>
      <p><b>Profile &gt; Tools:</b> {see.tools.length ? see.tools.join(', ') : 'No tools listed'}</p>
      <p className="muted">From the choices above and the default switches. A person or place with its own switch setting can differ.</p>
    </Card>
  </>;
}
