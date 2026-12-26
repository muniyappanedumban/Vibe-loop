// Simple LoopVib (owner, 13 Dec): each tool is offered on Home, under Profile > Tools, or not listed. The server checks and records every change.
import { noted } from '../noted';
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { nameSwitches, switchName } from '../plainWords';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { PLACES, changed, choose, ownChanged, ownProblem, placesOf, preview, reasonOk, type Place, type PlaceItem } from '../simplePlaces';

export function SimplePlaces() {
  const { Card, Pill } = KIT; const q = useApi<{ items: PlaceItem[] }>('/admin/simple/places');
  const [now, setNow] = useState<Record<string, Place> | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (q.data) setNow(placesOf(q.data.items)); }, [q.data]);
  const fc = useApi<{ items: { id: string; name?: string }[] }>('/admin/features/center'); if (fc.data) nameSwitches(fc.data.items);
  if (q.error) return <Card title="Simple app: Home and Tools"><Off r={q} /></Card>;
  if (!q.data || !now) return <Card title="Simple app: Home and Tools"><p className="muted">Loading…</p></Card>;
  const items = q.data.items; const was = placesOf(items); const diff = changed(was, now); const see = preview(items, now);
  const save = async () => {
    const reason = await noted(`Change ${diff.length} ${diff.length === 1 ? 'item' : 'items'}: ${diff.map(k => `${items.find(i => i.id === k)!.name} to ${PLACES.find(p => p[0] === now[k])![1]}`).join(', ')}.\nWhy? (5 characters or more; kept in the activity record)`);
    if (reason === null) { setMsg('Cancelled: nothing was changed.'); return; }
    if (!reasonOk(reason)) { setMsg('Not saved: write a reason of 5 characters or more.'); return; }
    setBusy(true);
    try { await api('/admin/simple/places', { method: 'PUT', body: { places: now, was, reason: reason.trim() } }); setMsg('Saved successfully.'); q.reload(); }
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
          <td>{i.needs ? <><span>{switchName(i.needs)}</span> <Pill tone={i.on ? 'mint' : 'gray'}>{i.on ? 'on' : 'off'}</Pill></> : 'Always on'}</td>
          <td><select aria-label={`Place of ${i.name}`} value={now[i.id]} disabled={busy} onChange={e => setNow(choose(now, i.id, e.target.value as Place))}>
            {PLACES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></td></tr>)}</tbody></table>
      <div className="row" style={{ gap: 8, marginTop: 12 }}>
        <button className="btn" disabled={busy || !diff.length} onClick={save}>{busy ? 'Saving…' : 'Save'}</button>
        <button className="btn ghost" disabled={busy || !diff.length} onClick={() => { setNow(was); setMsg(null); }}>Undo changes</button>
      </div>
    </Card>
    <OwnNames />
    <Card title="What a person sees">
      <p><b>Home:</b> {see.home ?? 'No tool on Home'}</p>
      <p><b>Profile &gt; Tools:</b> {see.tools.length ? see.tools.join(', ') : 'No tools listed'}</p>
      <p className="muted">From the choices above and the default switches. A person or place with its own switch setting can differ.</p>
    </Card>
  </>;
}

type Own = { words: Record<string, string>; mayGoBack: boolean; on: boolean; rows: { id: string; plain: string; name: string }[] };
/** LoopVib names and places (owner 16 Dec): our own words beside the plain ones. The switch is "ownNames"; one person or a place is set on the switches page. */
function OwnNames() {
  const { Card, Pill } = KIT; const q = useApi<Own>('/admin/own-names'); const d = q.data;
  const [words, setWords] = useState<Record<string, string>>({}); const [back, setBack] = useState(true); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (d) { setWords(d.words); setBack(d.mayGoBack); } }, [d]);
  if (!d) return <Card title="Names and places"><p className="muted">{q.error ?? 'Loading…'}</p></Card>;
  const diff = ownChanged(d.words, words); const dirty = diff.length > 0 || back !== d.mayGoBack; const bad = ownProblem(words);
  const save = async () => {
    const what = [...diff.map(i => `${d.words[i]} to ${words[i].trim() || d.rows.find(r => r.id === i)!.name}`), ...(back !== d.mayGoBack ? [back ? 'people may go back to the plain look' : 'people may not go back'] : [])].join(', ');
    const reason = await noted(`Change: ${what}.\nWhy? (5 characters or more; kept in the activity record)`);
    if (reason === null) { setMsg('Cancelled: nothing was changed.'); return; }
    if (!reasonOk(reason)) { setMsg('Not saved: write a reason of 5 characters or more.'); return; }
    setBusy(true);
    try { await api('/admin/own-names', { method: 'PUT', body: { words, mayGoBack: back, was: { words: d.words, mayGoBack: d.mayGoBack }, reason: reason.trim() } }); setMsg('Saved successfully.'); }
    catch (e) { setMsg(`Not saved: ${(e as Error).message}`); }
    finally { setBusy(false); q.reload(); }
  };
  return <Card title="Names and places">
    <p className="muted">LoopVib's own names and its own layout for Home, Watch, Find and Talks. <Pill tone={d.on ? 'green' : 'amber'}>{d.on ? 'On for everyone' : 'Off for everyone'}</Pill> Turn it on for everyone, one place or one person with the switch "LoopVib names and places" on the Switches page. It needs the Skyline look.</p>
    {msg ? <p className="muted" role="status">{msg}</p> : null}
    <table><thead><tr><th>Plain name</th><th>LoopVib name</th></tr></thead><tbody>
      {d.rows.map(r => <tr key={r.id}><td>{r.plain}{words[r.id] !== d.words[r.id] ? <> <Pill tone="amber">Changed</Pill></> : null}</td>
        <td><input aria-label={`LoopVib name for ${r.plain}`} maxLength={18} placeholder={r.name} value={words[r.id] ?? ''} disabled={busy} onChange={e => setWords(w => ({ ...w, [r.id]: e.target.value }))} /></td></tr>)}</tbody></table>
    <p className="muted">18 letters at most. An empty name uses our own list again. People using another language keep the plain name in their language until this word is translated.</p>
    <label className="row" style={{ gap: 8 }}><input type="checkbox" checked={back} disabled={busy} onChange={e => setBack(e.target.checked)} /> People may go back to the plain look in their own settings</label>
    {bad ? <p className="muted" role="alert">{bad}</p> : null}
    <div className="row" style={{ gap: 8, marginTop: 12 }}>
      <button className="btn" disabled={busy || !dirty || !!bad} onClick={save}>{busy ? 'Saving…' : 'Save'}</button>
      <button className="btn ghost" disabled={busy || !dirty} onClick={() => { setWords(d.words); setBack(d.mayGoBack); setMsg(null); }}>Undo changes</button></div>
  </Card>;
}
