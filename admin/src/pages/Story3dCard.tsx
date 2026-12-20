/* 3D story (owner 16 Dec 2026): each design on or off and who it is for, each part, each place, what must be filled in, the limits and the reported invitations.
   GET/PUT /admin/story3d · POST /admin/story3d/reports/{id}. The on/off switches, free ones a day and prices stand with the other makers on this page. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, API_URL, useApi } from '../api';

type Who = 'free' | 'plan' | 'ad';
type Rules = { designs: Record<string, { on: boolean; for: Who }>; parts: Record<string, boolean>; places: Record<string, boolean>; needs: string[]; perDay: number; maxSec: number; inviteDays: number; reports: number };
type Report = { id: string; title: string; line: string; url: string | null; kind: string | null; by: string | null; n: number; hidden: boolean };
type View = { rules: Rules; names: { designs: Record<string, string>; parts: Record<string, string>; places: Record<string, string> }; reports: Report[] };
const NEEDS: [string, string][] = [['line', 'One line'], ['date', 'Day'], ['place', 'Place'], ['photo', 'Photo']];
const NUMS: [('perDay' | 'maxSec' | 'inviteDays' | 'reports'), string, number, number][] = [['perDay', 'Videos a day for each person (0 = none)', 0, 100], ['maxSec', 'Longest video in seconds', 10, 60], ['inviteDays', 'Longest life of an invitation link in days', 1, 365], ['reports', 'Reports until a page is hidden', 1, 100]];

export function Story3dCard() {
  const { Card, Toggle, Gate } = KIT; const r = useApi<View>('/admin/story3d'); const [edit, setEdit] = useState<Rules | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const run = async (f: () => Promise<unknown>, ok: string) => { if (busy) return; setBusy(true); setMsg(''); try { await f(); setMsg(ok); r.reload(); } catch (e) { setMsg(e instanceof Error ? e.message : 'That did not work'); } setBusy(false); };
  return <Gate rs={[r]}>{() => {
    const v = r.data!, c = edit ?? v.rules; const set = (p: Partial<Rules>) => setEdit({ ...c, ...p });
    const list = (k: 'parts' | 'places') => <table><tbody>{Object.entries(v.names[k]).map(([id, n]) => <tr key={id}><td>{n}</td><td style={{ textAlign: 'right' }}><Toggle on={c[k][id]} disabled={busy} label={n} onClick={() => set({ [k]: { ...c[k], [id]: !c[k][id] } })} /></td></tr>)}</tbody></table>;
    const save = () => run(async () => { await api('/admin/story3d', { method: 'PUT', body: { ...c, designs: Object.fromEntries(Object.entries(c.designs).map(([k, d]) => [k, { on: d.on, who: d.for }])) } }); setEdit(null); }, 'Saved successfully.');
    return <><Card title="3D story: designs, parts and places">
      <p className="note">Only the title is always needed. A part that is off is not shown in the app, and the server refuses it.</p>
      <table><tbody>{Object.entries(v.names.designs).map(([id, n]) => <tr key={id}><td>{n}</td><td><select aria-label={`${n}: who it is for`} value={c.designs[id].for} disabled={busy} onChange={e => set({ designs: { ...c.designs, [id]: { ...c.designs[id], for: e.target.value as Who } } })}><option value="free">Free</option><option value="plan">With a plan</option><option value="ad">Free after an ad</option></select></td><td style={{ textAlign: 'right' }}><Toggle on={c.designs[id].on} disabled={busy} label={n} onClick={() => set({ designs: { ...c.designs, [id]: { ...c.designs[id], on: !c.designs[id].on } } })} /></td></tr>)}</tbody></table>
      <p className="note">“With a plan” uses the plans ticked under “3D story: free and paid”.</p>
      <div className="grid g2"><div><b>Parts</b>{list('parts')}</div><div><b>Where it can be used</b>{list('places')}</div></div>
      <div className="row wrap mt"><span>Also needed:</span>{NEEDS.map(([k, n]) => <label key={k} className="row" style={{ gap: 4 }}><input type="checkbox" checked={c.needs.includes(k)} disabled={busy} onChange={e => set({ needs: e.target.checked ? [...c.needs, k] : c.needs.filter(x => x !== k) })} />{n}</label>)}</div>
      {NUMS.map(([k, n, lo, hi]) => <label key={k} className="row mt"><span>{n}</span><input type="number" min={lo} max={hi} style={{ width: 90 }} value={c[k]} disabled={busy} onChange={e => set({ [k]: Math.max(lo, Math.min(hi, Math.floor(Number(e.target.value) || 0))) })} /></label>)}
      <div className="row mt"><button className="btn" disabled={busy || !edit} onClick={save}>Save 3D story rules</button>{msg ? <span className="note" role="status">{msg}</span> : null}</div></Card>
    {v.reports.length ? <Card title="Reported invitations"><table><tbody>{v.reports.map(x => <tr key={x.id}><td><b>{x.title}</b><div className="note">{x.line} {x.by ?? ''} · {x.n} reports{x.hidden ? ' · hidden now' : ''}</div>{x.url ? <a href={x.url.startsWith('/') ? API_URL + x.url : x.url} target="_blank" rel="noreferrer">Open the {x.kind === 'video' ? 'video' : 'picture'}</a> : null}</td>
      <td style={{ textAlign: 'right' }}><button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/story3d/reports/${x.id}`, { method: 'POST', body: { fine: true } }), 'It is shown again')}>It is fine</button> <button className="btn sm" disabled={busy} onClick={() => run(() => api(`/admin/story3d/reports/${x.id}`, { method: 'POST', body: { fine: false } }), 'The invitation is closed')}>Close it</button></td></tr>)}</tbody></table></Card> : null}</>;
  }}</Gate>;
}
