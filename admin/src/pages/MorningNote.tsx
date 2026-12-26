/* RAJI's morning note for staff (backend raji_why.py, switch rajiMorning OFF): yesterday in five or six lines, each with the numbers it comes from. Read only. */
import { useState } from 'react';
import { KIT } from '../App';
import { useApi } from '../api';
import { Off } from '../TurnOn';

type From = { what: string; n?: number; paise?: number };
type D = { day: string; lines: { id: string; say: string; from: From[]; page: string }[]; rule: string };
const NAME: Record<string, string> = { in: 'Came in', joining: 'Joining fees', failed: 'Failed', waiting: 'Waiting', odd: 'Unusual', ending: 'Ending soon' };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const num = (f: From) => [f.n === undefined ? null : f.n.toLocaleString('en-IN'), f.paise === undefined ? null : rs(f.paise)].filter(Boolean).join(', ');

export function MorningNote() {
  const { Card, Pill } = KIT; const r = useApi<D>('/admin/rji/morning'); const [open, setOpen] = useState<string | null>(null);
  if (!r.data) return <Card title="Morning note">{r.error ? <Off r={r} /> : <p className="loading">Loading…</p>}</Card>;
  return <Card title="Morning note" extra={<Pill tone="gray">{r.data.day.split('-').reverse().join('-')}</Pill>}>
    {r.data.lines.map(l => <div key={l.id} style={{ padding: '8px 0' }}>
      <b>{NAME[l.id] ?? l.id}</b><div>{l.say}</div>
      <div className="row" style={{ gap: 6, flexWrap: 'wrap', marginTop: 4 }}>
        {l.from.length ? <button className="btn sm ghost" aria-expanded={open === l.id} onClick={() => setOpen(open === l.id ? null : l.id)}>{open === l.id ? 'Hide the numbers' : 'Which numbers?'}</button> : null}
        <a className="btn sm ghost" href={'#' + l.page}>Take me there</a></div>
      {open === l.id ? <table className="tbl"><tbody>{l.from.map(f => <tr key={f.what}><td>{f.what}</td><td><b>{num(f)}</b></td></tr>)}</tbody></table> : null}</div>)}
    <p className="muted">{r.data.rule}</p><button className="btn sm ghost" onClick={r.reload}>Read again</button></Card>;
}
