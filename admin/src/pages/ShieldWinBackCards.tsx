// Family Scam Shield (familyShield), Win back customers (bizWinBack) and QR to shop visits (bizQrVisits); all OFF until switched on in Feature Centre.
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api } from '../api';
import { codeWord } from '../plainWords';
import { WorkLine, useUrgentFirst } from './WorkMeta';

function useDesk<D>(path: string) {
  const [d, setD] = useState<D | null>(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => { api<D>(path).then(setD).catch(e => setMsg((e as Error).message)); }, [path]);
  const send = async (p: string, method: 'PUT' | 'POST', body: object) => { setBusy(true); setMsg(''); try { setD(await api<D>(p, { method, body })); setMsg('Saved successfully.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return { d, msg, busy, send };
}

type Family = { helpLine: string; words: Record<string, string[]>; note: string };
export function FamilyShieldCard() {
  const { Card } = KIT; const { d, msg, busy, send } = useDesk<Family>('/admin/family-shield'); const [lang, setLang] = useState('en'); const [words, setWords] = useState<string | null>(null); const [line, setLine] = useState<string | null>(null);
  const now = words ?? (d?.words[lang] ?? []).join(', ');
  return <Card title="Family Scam Shield"> <SwitchHere k={'familyShield'} />{d ? <>
    <p className="muted">{d.note}</p>
    <div className="row" style={{ gap: 12, flexWrap: 'wrap' }}>
      <label>Help line number <input className="narrow" inputMode="numeric" value={line ?? d.helpLine} maxLength={12} onChange={e => setLine(e.target.value.replace(/\D/g, ''))} /></label>
      <button type="button" className="btn sm" disabled={busy || (line ?? d.helpLine).length < 3} onClick={() => send('/admin/family-shield', 'PUT', { helpLine: line ?? d.helpLine })}>Save number</button></div>
    <div className="row" style={{ gap: 12, flexWrap: 'wrap', marginTop: 12 }}>
      <label>Language <select value={lang} onChange={e => { setLang(e.target.value); setWords(null); }}>{['en', 'hi', 'ta', 'te', 'kn', 'ml', 'mr', 'bn', 'gu', 'pa', 'or', 'as', 'ur'].map(l => <option key={l} value={l}>{codeWord(l)}</option>)}</select></label>
      <label style={{ flex: 1 }}>Extra warning words, with commas <input style={{ width: '100%' }} value={now} onChange={e => setWords(e.target.value)} /></label>
      <button type="button" className="btn sm" disabled={busy || words === null} onClick={() => send('/admin/family-shield', 'PUT', { words: { ...d.words, [lang]: now.split(',').map(w => w.trim()).filter(Boolean) } }).then(() => setWords(null))}>Save words</button></div></> : null}
    {msg ? <p role="status">{msg}</p> : null}</Card>;
}

type Win = { perMonth: number; waiting: { id: string; shop: { id: string; name: string }; percent: number; days: number; away: number; at?: number }[]; note: string };
export function WinBackCard() {
  const { Card } = KIT; const first = useUrgentFirst('offers'); const { d, msg, busy, send } = useDesk<Win>('/admin/win-back');
  return <Card title="Win back customers"> <SwitchHere k={'bizWinBack'} />{d ? <>
    <p className="muted">{d.note}</p>
    <label>Most offers one customer gets in 30 days, from all shops together <select value={d.perMonth} disabled={busy} onChange={e => send('/admin/win-back', 'PUT', { perMonth: Number(e.target.value) })}>{[1, 2, 3, 4].map(n => <option key={n} value={n}>{codeWord(n)}</option>)}</select></label>
    <h4>Waiting for review</h4>
    {d.waiting.length ? <table className="tbl"><thead><tr><th>Shop</th><th>Offer</th><th>For</th><th></th></tr></thead><tbody>{first(d.waiting, o => `${o.shop.id}:${o.id}`).map(o => <tr key={o.id}><td>{o.shop.name}<WorkLine q="offers" id={`${o.shop.id}:${o.id}`} at={o.at} label={`the offer of ${o.shop.name}`} /></td><td>{o.percent}% off, good for {o.days} days</td><td>Agreed, and not seen for {o.away} days</td>
      <td className="row" style={{ gap: 6 }}><button type="button" className="btn sm" disabled={busy} onClick={() => send(`/admin/win-back/${o.shop.id}/${o.id}`, 'POST', { ok: true })}>Approve and send</button>
        <button type="button" className="btn sm ghost" disabled={busy} onClick={() => send(`/admin/win-back/${o.shop.id}/${o.id}`, 'POST', { ok: false })}>Refuse</button></td></tr>)}</tbody></table> : <p className="muted">Nothing is waiting.</p>}</> : null}
    {msg ? <p role="status">{msg}</p> : null}</Card>;
}

export function ShopVisitsCard() {
  const { Card, Toggle } = KIT; const { d, msg, busy, send } = useDesk<{ codes: number; oncePerDay: boolean }>('/admin/shop-visits');
  return <Card title="QR to shop visits"> <SwitchHere k={'bizQrVisits'} />{d ? <>
    <p className="muted">The customer says yes before a visit counts. Shops see numbers, never names.</p>
    <table className="tbl"><tbody><tr><td>One count per person a day</td><td><Toggle on={d.oncePerDay} label="one count per person a day" disabled={busy} onClick={() => send('/admin/shop-visits', 'PUT', { oncePerDay: !d.oncePerDay })} /></td></tr>
      <tr><td>Codes per shop</td><td><input className="narrow" type="number" min={1} max={20} aria-label="codes per shop" key={d.codes} defaultValue={d.codes} disabled={busy} onBlur={e => { const n = Number(e.target.value); if (n >= 1 && n <= 20 && n !== d.codes) send('/admin/shop-visits', 'PUT', { codes: n }); }} /></td></tr></tbody></table></> : null}
    {msg ? <p role="status">{msg}</p> : null}</Card>;
}

type MsgPlans = { rules: { perWeek: number; perWeekAll: number; quietFrom: number; quietTo: number }; items: { id: string; owner: { id: string; name: string }; name: string; text: string; at: number | null; state: string; waitsFor: 'team' | 'staff' | null; seen: string; askedAt?: number | null }[]; note: string };
/** Message plans of businesses (bizMessagePlan): the rules, and the yes where a business has nobody else. The yes is for exactly the words shown here. */
export function MessagePlansCard() {
  const { Card } = KIT; const first = useUrgentFirst('messageplans'); const { d, msg, busy, send } = useDesk<MsgPlans>('/admin/message-plans'); const [typed, setTyped] = useState<Partial<MsgPlans['rules']>>({}); const [why, setWhy] = useState<Record<string, string>>({});
  const fields: [keyof MsgPlans['rules'], string, number, number][] = [['perWeek', 'Messages a week from one business to one person', 1, 7], ['perWeekAll', 'Messages a week from all businesses to one person', 1, 21], ['quietFrom', 'Quiet from (hour, India)', 0, 23], ['quietTo', 'Quiet until (hour, India)', 0, 23]];
  const now = d ? { ...d.rules, ...typed } : null; const good = !!now && fields.every(([k, , lo, hi]) => Number.isInteger(now[k]) && now[k] >= lo && now[k] <= hi);
  return <Card title="Message plans"> <SwitchHere k={'bizMessagePlan'} />{d && now ? <>
    <p className="muted">{d.note}</p>
    <table className="tbl"><tbody>{fields.map(([k, name, lo, hi]) => <tr key={k}><td><label htmlFor={`mp-${k}`}>{name}</label></td><td><input id={`mp-${k}`} className="narrow" type="number" min={lo} max={hi} value={Number.isNaN(now[k]) ? '' : now[k]} disabled={busy} onChange={e => setTyped({ ...typed, [k]: e.target.value === '' ? NaN : Number(e.target.value) })} /></td></tr>)}</tbody></table>
    <button type="button" className="btn sm" disabled={busy || !good || !Object.keys(typed).length} onClick={() => send('/admin/message-plans', 'PUT', now).then(() => setTyped({}))}>Save the rules</button>
    <h4>Waiting or going out</h4>
    {d.items.length ? <table className="tbl"><thead><tr><th>Business</th><th>Message</th><th>When</th><th>Waits for</th><th></th></tr></thead><tbody>{first(d.items, p => p.waitsFor === 'staff' && `${p.owner.id}:${p.id}`).map(p => { const k = `${p.owner.id}/${p.id}`; const w = (why[k] ?? '').trim(); const go = (what: string) => send(`/admin/message-plans/${k}/${what}`, 'POST', { seen: p.seen, why: w });
      return <tr key={k}><td>{p.owner.name}{p.waitsFor === 'staff' ? <WorkLine q="messageplans" id={`${p.owner.id}:${p.id}`} at={p.askedAt} label={`the message plan of ${p.owner.name}`} /> : null}</td><td style={{ whiteSpace: 'pre-wrap' }}>{p.text}</td><td>{p.at ? new Date(p.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) : 'Right after the yes'}</td><td>{p.waitsFor === 'staff' ? 'You' : p.waitsFor === 'team' ? 'Their team' : p.state === 'yes' ? 'Its time' : 'Going out'}</td>
        <td><input aria-label="Why (needed for No and Stop)" placeholder="Why (for No and Stop)" maxLength={300} value={why[k] ?? ''} onChange={e => setWhy({ ...why, [k]: e.target.value })} /><div className="row" style={{ gap: 6, marginTop: 6 }}>{p.state === 'asked' ? <><button type="button" className="btn sm" disabled={busy} onClick={() => go('yes')}>Yes, send it</button><button type="button" className="btn sm ghost" disabled={busy || w.length < 5} onClick={() => go('no')}>No</button></> : null}
          <button type="button" className="btn sm danger" disabled={busy || w.length < 5} onClick={() => go('stop')}>Stop</button></div></td></tr>; })}</tbody></table> : <p className="muted">Nothing is waiting.</p>}</> : null}
    {msg ? <p role="status">{msg}</p> : null}</Card>;
}
