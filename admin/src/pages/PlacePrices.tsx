/* Prices by place (owner, 26 Dec): one page for every price LoopVib sets. A rule for a state, zone, district, city, PIN code or person, with dates and tiers; or so much per cent for a whole group.
   GET /admin/prices/by-place (place_prices.py); the rules themselves are the price book's (PriceRules). Ads, leads, the Shop and Lift keep their own place prices: links below. */
import { useState } from 'react';
import { KIT } from '../App';
import { useApi } from '../api';
import { Off } from '../TurnOn';
import { PriceRules } from './PriceParts';

type Item = { code: string; group: string; name: string; price: number; on: boolean; rules: number; here: number; why: string | null; canRule: boolean };
type All = { items: Item[]; groups: { code: string; name: string; rules: number }[]; zones: string[]; place: { state: string; zone: string; district: string; city: string; pin: string } | null; kinds: { kind: string; name: string; where: string | null }[] };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const PAGE: Record<string, string> = { adspricing: 'Ad prices', leads: 'Leads', shop: 'Shop and Lift' };
const NONE = { state: '', district: '', city: '', pin: '' };

export function PlacePrices({ write }: { write: boolean }) {
  const { Card, Pill } = KIT; const [q, setQ] = useState(''), [group, setGroup] = useState(''), [open, setOpen] = useState(''), [form, setForm] = useState(NONE), [place, setPlace] = useState(NONE);
  const r = useApi<All>(`/admin/prices/by-place?${new URLSearchParams(place)}`);
  if (r.error && !r.data) return <Card title="Prices by place"><Off r={r} /></Card>;
  if (!r.data) return <p className="loading">Loading…</p>;
  const d = r.data, word = q.trim().toLowerCase(), names = Object.fromEntries(d.groups.map(g => [g.code.slice(4), g.name])), rows = d.items.filter(i => i.canRule && (!group || (group === 'rules' ? i.rules > 0 : i.group === group)) && `${i.name} ${names[i.group] ?? i.group}`.toLowerCase().includes(word));
  const shown = rows.slice(0, 60), elsewhere = d.kinds.filter(k => k.where && k.where !== 'here'), theirs = d.kinds.filter(k => !k.where);
  const rule = (code: string) => <PriceRules code={code} canWrite={write} onChanged={r.reload} near group={code.startsWith('all:')} book={!code.includes(':') && !code.startsWith('join.')} />;
  return <div className="grid">
    <Card title="Prices by place"><p className="small muted">The usual price counts everywhere, until you add a rule. The nearest rule wins: a person, then a PIN code, a city, a district, a state, a zone, all India. The place is the home place in the person’s profile. A second person approves each rule.</p>
      <form className="row wrap mt" onSubmit={e => { e.preventDefault(); setPlace({ ...form, state: form.state.trim().toUpperCase(), district: form.district.trim(), city: form.city.trim(), pin: form.pin.trim() }); }}>
        <input aria-label="State" placeholder="State, like TN" maxLength={2} value={form.state} onChange={e => setForm({ ...form, state: e.target.value })} style={{ width: 120 }} /><input aria-label="District" placeholder="District" value={form.district} onChange={e => setForm({ ...form, district: e.target.value })} />
        <input aria-label="City" placeholder="City" value={form.city} onChange={e => setForm({ ...form, city: e.target.value })} /><input aria-label="PIN code" placeholder="PIN code" inputMode="numeric" maxLength={6} value={form.pin} onChange={e => setForm({ ...form, pin: e.target.value })} style={{ width: 120 }} />
        <button className="btn sm" disabled={JSON.stringify(form) === JSON.stringify(place)}>See the prices there</button>{d.place ? <button type="button" className="btn sm ghost" onClick={() => { setForm(NONE); setPlace(NONE); }}>Clear</button> : null}</form>
      {r.error ? <p className="small" role="alert">{String((r.error as unknown as Error).message ?? r.error)}</p> : null}
      {d.place ? <p className="small mt">Prices in {[d.place.city, d.place.district !== d.place.city ? d.place.district : '', d.place.state, d.place.zone].filter(Boolean).join(', ')}.</p> : null}</Card>
    <Card title="A whole group at once"><p className="small muted">So much per cent more or less on each price of the group. A rule for one price is stronger.</p><table className="tbl"><thead><tr><th>Group</th><th className="num">Rules</th><th /></tr></thead><tbody>
      {d.groups.map(g => [<tr key={g.code}><td>{g.name}</td><td className="num">{g.rules || '—'}</td><td className="num"><button className="btn sm ghost" aria-expanded={open === g.code} onClick={() => setOpen(open === g.code ? '' : g.code)}>{open === g.code ? 'Close' : 'Rules'}</button></td></tr>, open === g.code ? <tr key={g.code + '+'}><td colSpan={3}>{rule(g.code)}</td></tr> : null])}</tbody></table></Card>
    <Card title="Each price" extra={<div className="row wrap"><select aria-label="Group" value={group} onChange={e => setGroup(e.target.value)}><option value="">All groups</option><option value="rules">With a rule</option>{d.groups.slice(1).map(g => <option key={g.code} value={g.code.slice(4)}>{g.name}</option>)}</select>
      <input aria-label="Find a price" placeholder="Find a price" value={q} onChange={e => setQ(e.target.value)} /></div>}>
      <table className="tbl stack"><thead><tr><th>Price</th><th className="num">Usual</th>{d.place ? <th className="num">There</th> : null}<th className="num">Rules</th><th /></tr></thead><tbody>
        {shown.map(i => [<tr key={i.code}><td>{i.name} {i.on ? null : <Pill tone="gray">not on sale</Pill>}<div className="small muted">{names[i.group] ?? i.group}</div></td><td className="num">{i.price ? rs(i.price) : 'No price yet'}</td>{d.place ? <td className="num"><b>{rs(i.here)}</b>{i.why ? <div className="small muted">{i.why}</div> : null}</td> : null}
          <td className="num">{i.rules || '—'}</td><td className="num"><button className="btn sm ghost" aria-expanded={open === i.code} onClick={() => setOpen(open === i.code ? '' : i.code)}>{open === i.code ? 'Close' : 'Rules'}</button></td></tr>, open === i.code ? <tr key={i.code + '+'}><td colSpan={d.place ? 5 : 4}>{rule(i.code)}</td></tr> : null])}</tbody></table>
      {!rows.length ? <p className="empty">Nothing here.</p> : rows.length > shown.length ? <p className="small muted">{rows.length - shown.length} more. Pick a group or search.</p> : null}</Card>
    <Card title="Set on other pages"><table className="tbl"><tbody>{elsewhere.map(k => <tr key={k.kind}><td>{k.name}</td><td className="num"><a href={`#/${k.where}`}>{PAGE[k.where!] ?? k.where}</a></td></tr>)}</tbody></table>
      <p className="small muted mt">The seller or giver sets the amount: {theirs.map(k => k.name).join(', ')}. LoopVib’s share can differ by place: <a href="#/commission">Commission</a>.</p></Card>
  </div>;
}
