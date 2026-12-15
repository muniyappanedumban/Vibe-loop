// Family Scam Shield (familyShield), Win back customers (bizWinBack) and QR to shop visits (bizQrVisits); all OFF until switched on in Feature Centre.
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

function useDesk<D>(path: string) {
  const [d, setD] = useState<D | null>(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => { api<D>(path).then(setD).catch(e => setMsg((e as Error).message)); }, [path]);
  const send = async (p: string, method: 'PUT' | 'POST', body: object) => { setBusy(true); setMsg(''); try { setD(await api<D>(p, { method, body })); setMsg('Saved.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return { d, msg, busy, send };
}

type Family = { helpLine: string; words: Record<string, string[]>; note: string };
export function FamilyShieldCard() {
  const { Card, Pill } = KIT; const { d, msg, busy, send } = useDesk<Family>('/admin/family-shield'); const [lang, setLang] = useState('en'); const [words, setWords] = useState<string | null>(null); const [line, setLine] = useState<string | null>(null);
  const now = words ?? (d?.words[lang] ?? []).join(', ');
  return <Card title="Family Scam Shield" extra={<Pill tone="gray">switch: familyShield</Pill>}>{d ? <>
    <p className="muted">{d.note}</p>
    <div className="row" style={{ gap: 12, flexWrap: 'wrap' }}>
      <label>Help line number <input className="narrow" inputMode="numeric" value={line ?? d.helpLine} maxLength={12} onChange={e => setLine(e.target.value.replace(/\D/g, ''))} /></label>
      <button type="button" className="btn sm" disabled={busy || (line ?? d.helpLine).length < 3} onClick={() => send('/admin/family-shield', 'PUT', { helpLine: line ?? d.helpLine })}>Save number</button></div>
    <div className="row" style={{ gap: 12, flexWrap: 'wrap', marginTop: 12 }}>
      <label>Language <select value={lang} onChange={e => { setLang(e.target.value); setWords(null); }}>{['en', 'hi', 'ta', 'te', 'kn', 'ml', 'mr', 'bn', 'gu', 'pa', 'or', 'as', 'ur'].map(l => <option key={l} value={l}>{l}</option>)}</select></label>
      <label style={{ flex: 1 }}>Extra warning words, with commas <input style={{ width: '100%' }} value={now} onChange={e => setWords(e.target.value)} /></label>
      <button type="button" className="btn sm" disabled={busy || words === null} onClick={() => send('/admin/family-shield', 'PUT', { words: { ...d.words, [lang]: now.split(',').map(w => w.trim()).filter(Boolean) } }).then(() => setWords(null))}>Save words</button></div></> : null}
    {msg ? <p role="status">{msg}</p> : null}</Card>;
}

type Win = { perMonth: number; waiting: { id: string; shop: { id: string; name: string }; percent: number; days: number; away: number }[]; note: string };
export function WinBackCard() {
  const { Card, Pill } = KIT; const { d, msg, busy, send } = useDesk<Win>('/admin/win-back');
  return <Card title="Win back customers" extra={<Pill tone="gray">switch: bizWinBack</Pill>}>{d ? <>
    <p className="muted">{d.note}</p>
    <label>Most offers one customer gets in 30 days, from all shops together <select value={d.perMonth} disabled={busy} onChange={e => send('/admin/win-back', 'PUT', { perMonth: Number(e.target.value) })}>{[1, 2, 3, 4].map(n => <option key={n} value={n}>{n}</option>)}</select></label>
    <h4>Waiting for review</h4>
    {d.waiting.length ? <table className="tbl"><thead><tr><th>Shop</th><th>Offer</th><th>For</th><th></th></tr></thead><tbody>{d.waiting.map(o => <tr key={o.id}><td>{o.shop.name}</td><td>{o.percent}% off, good for {o.days} days</td><td>Agreed, and not seen for {o.away} days</td>
      <td className="row" style={{ gap: 6 }}><button type="button" className="btn sm" disabled={busy} onClick={() => send(`/admin/win-back/${o.shop.id}/${o.id}`, 'POST', { ok: true })}>Approve and send</button>
        <button type="button" className="btn sm ghost" disabled={busy} onClick={() => send(`/admin/win-back/${o.shop.id}/${o.id}`, 'POST', { ok: false })}>Refuse</button></td></tr>)}</tbody></table> : <p className="muted">Nothing is waiting.</p>}</> : null}
    {msg ? <p role="status">{msg}</p> : null}</Card>;
}

export function ShopVisitsCard() {
  const { Card, Pill, Toggle } = KIT; const { d, msg, busy, send } = useDesk<{ codes: number; oncePerDay: boolean }>('/admin/shop-visits');
  return <Card title="QR to shop visits" extra={<Pill tone="gray">switch: bizQrVisits</Pill>}>{d ? <>
    <p className="muted">The customer says yes before a visit counts. Shops see numbers, never names.</p>
    <table className="tbl"><tbody><tr><td>One count per person a day</td><td><Toggle on={d.oncePerDay} label="one count per person a day" disabled={busy} onClick={() => send('/admin/shop-visits', 'PUT', { oncePerDay: !d.oncePerDay })} /></td></tr>
      <tr><td>Codes per shop</td><td><input className="narrow" type="number" min={1} max={20} aria-label="codes per shop" key={d.codes} defaultValue={d.codes} disabled={busy} onBlur={e => { const n = Number(e.target.value); if (n >= 1 && n <= 20 && n !== d.codes) send('/admin/shop-visits', 'PUT', { codes: n }); }} /></td></tr></tbody></table></> : null}
    {msg ? <p role="status">{msg}</p> : null}</Card>;
}
