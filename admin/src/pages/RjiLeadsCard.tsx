// RAJI lead replies (features.rjiLeads, OFF). The daily cap of drafts per person; drafts are never sent from here.
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

export default function RjiLeadsCard() {
  const { Card, Pill } = KIT;
  const [d, setD] = useState<{ settings: { perDay: number }; on: boolean; people: number } | null>(null); const [n, setN] = useState(''); const [msg, setMsg] = useState('');
  const load = useCallback(async () => { try { const r = await api<{ settings: { perDay: number }; on: boolean; people: number }>('/admin/rji/leads'); setD(r); setN(String(r.settings.perDay)); } catch { setD(null); } }, []);
  useEffect(() => { load(); }, [load]);
  if (!d) return null;
  const save = async () => { try { await api('/admin/rji/leads', { method: 'PUT', body: { perDay: Number(n) } }); setMsg('Saved successfully.'); await load(); } catch (e) { setMsg((e as Error).message); } };
  return <Card title="Lead replies">
    <p className="muted">RAJI drafts a form owner's first message to a new lead. The owner sends it from their RAJI inbox; nothing goes out by itself. <Pill tone="gray">{d.on ? 'Switch on' : 'Switch off'}</Pill> <Pill tone="gray">{d.people} people use it</Pill></p>
    <label>Drafts a person gets in a day <input type="number" min={1} max={500} value={n} onChange={e => setN(e.target.value)} /></label>
    <div><button type="button" className="btn sm" disabled={!(Number(n) >= 1 && Number(n) <= 500)} onClick={save}>Save</button> {msg}</div>
  </Card>;
}
