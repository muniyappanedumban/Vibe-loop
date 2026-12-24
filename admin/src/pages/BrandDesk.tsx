/* REST_23 W 51: one section for every brand, made from the pages that are there (backend/app/brand_desk.py, switch brandDesk, OFF). Brands are made and changed in the Promotion centre. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, loadError } from '../api';
import { TurnOn } from '../TurnOn';

type Part = { key: string; name: string; page: string; number: { name: string; value: number | string } | null };
type Brand = { id: string; name: string; logoUrl: string; ownership: string; chosen?: string[]; parts: Part[] };
type Desk = { items: Brand[]; all: { key: string; name: string }[]; canChange: boolean };
const WHOSE: Record<string, string> = { own: 'Ours', partner: 'Partner', external: 'Advertiser' };

export function BrandDesk() {
  const { Card, Pill } = KIT; const [d, setD] = useState<Desk | null>(null); const [msg, setMsg] = useState<string | null>(null); const [off, setOff] = useState<string | null>(null); const [edit, setEdit] = useState<{ id: string; parts: string[] } | null>(null); const [why, setWhy] = useState(''); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setD(await api<Desk>('/admin/brand-desk')); setOff(null); setMsg(null); } catch (e) { setOff((e as { off?: string | null }).off ?? null); setMsg(loadError(e as Error)); } }, []);
  useEffect(() => { load(); }, [load]);
  const save = async () => { if (!edit) return; if (why.trim().length < 5) { setMsg('Write why (5 characters or more)'); return; } setBusy(true); setMsg(null);
    try { await api(`/admin/brand-desk/${encodeURIComponent(edit.id)}`, { method: 'PUT', body: { parts: edit.parts, reason: why.trim() } }); setEdit(null); setWhy(''); await load(); setMsg('Saved successfully.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <div className="grid">
    {off ? <Card title="A section for every brand"><TurnOn k={off} title="A section for every brand" then={load} /></Card> : msg ? <p className="small" role="status">{msg}</p> : null}
    {!d && !msg ? <p className="muted" role="status">Loading…</p> : null}
    {d && !d.items.length ? <Card title="Brands"><p className="muted">No brand yet. Add one in the <a href="#/promocentre">Promotion centre</a>. Each brand then gets a section here with links to its pages (ads, shop, map, offers) and one number from each, and you can choose which parts it shows.</p></Card> : null}
    {d?.items.map(b => <Card key={b.id} title={b.name} extra={<Pill tone={b.ownership === 'own' ? 'violet' : 'gray'}>{WHOSE[b.ownership] ?? b.ownership}</Pill>}>
      {b.parts.length ? <div className="row" style={{ flexWrap: 'wrap' }}>{b.parts.map(p => <a key={p.key} className="btn sm ghost" href={`#/${p.page}?brand=${encodeURIComponent(b.id)}`}>{p.name}{p.number ? ` · ${p.number.name}: ${p.number.value}` : ''}</a>)}</div> : <p className="muted small">No part chosen yet.</p>}
      {d.canChange ? edit?.id === b.id ? <div className="mt"><div className="row small" style={{ flexWrap: 'wrap' }}>{d.all.map(p => <label key={p.key}><input type="checkbox" checked={edit.parts.includes(p.key)} onChange={e => setEdit({ ...edit, parts: e.target.checked ? [...edit.parts, p.key] : edit.parts.filter(x => x !== p.key) })} /> {p.name}</label>)}</div>
        <div className="row mt"><input aria-label="Reason" placeholder="Why (kept in the history)" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} /><button className="btn sm" disabled={busy} onClick={save}>Save</button><button className="btn sm ghost" onClick={() => setEdit(null)}>Cancel</button></div></div>
        : <button className="btn sm ghost mt" onClick={() => setEdit({ id: b.id, parts: b.chosen ?? [] })}>Choose its parts</button> : null}
    </Card>)}
  </div>;
}
