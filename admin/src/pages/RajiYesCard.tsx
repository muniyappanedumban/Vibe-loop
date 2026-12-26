/* How long a RAJI request waits for a person's yes (backend raji_yes.py, switch rjiYes OFF). A person can choose a shorter time, never a longer one. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';

type D = { on: boolean; hours: number; kinds: { id: string; title: string; feature: string }[] };
export function RajiYesCard() {
  const { Card, Pill } = KIT; const r = useApi<D>('/admin/rji/yes'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  if (!r.data) return <Card title="A clear yes, with a receipt">{r.error ? <Off r={r} /> : <p className="loading">Loading…</p>}</Card>;
  const d = r.data;
  const save = async (hours: number) => { setBusy(true); setMsg(''); try { await api('/admin/rji/yes', { method: 'PUT', body: { hours } }); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="A clear yes, with a receipt" extra={<Pill tone={d.on ? 'mint' : 'gray'}>{d.on ? 'on' : 'off'}</Pill>}>
    <p className="muted">RAJI shows the exact words, the place, the cost and the end time. If any of them changes, it asks again. Staff never see the words.</p>
    <label className="lbl" htmlFor="raji-yes-hours">A request ends after this many hours (1 to 168)</label>
    <input id="raji-yes-hours" key={d.hours} className="narrow" type="number" min={1} max={168} defaultValue={d.hours} disabled={busy} onBlur={e => { const n = Number(e.target.value); if (n !== d.hours && n >= 1 && n <= 168) void save(n); else e.target.value = String(d.hours); }} />
    <p className="small">{d.kinds.length ? `What RAJI may ask for: ${d.kinds.map(k => k.title).join(', ')}.` : 'Replies and comments from rules use this now. Other parts add theirs here.'}</p>
    {msg ? <p className="note" role="status">{msg}</p> : null}</Card>;
}
