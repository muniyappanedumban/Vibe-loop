/* Prices by place (owner, 26 Dec): one page for every price LoopVib sets. A rule for a state, zone, district, city, PIN code or person, with dates and tiers; or so much per cent for a whole group.
   GET /admin/prices/by-place (place_prices.py); the rules themselves are the price book's (PriceRules). Ads, leads, the Shop and Lift keep their own place prices: links below. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { PriceRules } from './PriceParts';
import { Many, Pick, PickAll, type BulkAct } from './BulkBar';
import { pctRule } from '../bulkPick';
import { FromFile } from './FromFile';
import { dayOf, type Col } from '../tableFile';

type Item = { code: string; group: string; name: string; price: number; on: boolean; rules: number; here: number; why: string | null; canRule: boolean };
type All = { items: Item[]; groups: { code: string; name: string; rules: number }[]; zones: string[]; place: { state: string; zone: string; district: string; city: string; pin: string } | null; kinds: { kind: string; name: string; where: string | null }[] };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const PAGE: Record<string, string> = { adspricing: 'Ad prices', leads: 'Leads', shop: 'Shop and Lift' };
const NONE = { state: '', district: '', city: '', pin: '' };

const COLS: Col[] = [{ key: 'price', name: 'Price', must: true, like: '' }, { key: 'rs', name: 'Rupees there', like: '99', bad: v => (/^\d{1,6}(\.\d{1,2})?$/.test(v) ? null : 'Rupees there is an amount, like 99 or 99.50') }, { key: 'pct', name: 'Per cent', like: '', bad: v => (/^[+-]?\d+$/.test(v) && Number(v) >= -90 && Number(v) <= 200 ? null : 'Per cent is a whole number from -90 to 200') },
  { key: 'state', name: 'State', like: 'TN', bad: v => (/^[A-Za-z]{2}$/.test(v) ? null : 'State is two letters, like TN') }, { key: 'city', name: 'City', like: 'Dharmapuri' }, { key: 'pin', name: 'PIN code', like: '636701', bad: v => (/^[1-9]\d{5}$/.test(v) ? null : 'PIN code has 6 digits') },
  { key: 'from', name: 'First day', like: '2027-01-01', bad: v => (dayOf(v) ? null : 'First day is like 2027-01-31') }, { key: 'to', name: 'Last day', like: '2027-01-31', bad: v => (dayOf(v) ? null : 'Last day is like 2027-01-31') }, { key: 'note', name: 'Why', must: true, like: 'New year price', bad: v => (v.length < 5 || v.length > 200 ? 'Why has 5 to 200 letters' : null) }];
const ist = (d: string, more = 0) => new Date(`${dayOf(d)}T00:00:00+05:30`).getTime() + more;
export function PlacePrices({ write }: { write: boolean }) {
  const { Card, Pill } = KIT; const [q, setQ] = useState(''), [group, setGroup] = useState(''), [open, setOpen] = useState(''), [form, setForm] = useState(NONE), [place, setPlace] = useState(NONE), [pct, setPct] = useState(''), [st, setSt] = useState('');
  const r = useApi<All>(`/admin/prices/by-place?${new URLSearchParams(place)}`);
  if (r.error && !r.data) return <Card title="Prices by place"><Off r={r} /></Card>;
  if (!r.data) return <p className="loading">Loading…</p>;
  const d = r.data, word = q.trim().toLowerCase(), names = Object.fromEntries(d.groups.map(g => [g.code.slice(4), g.name])), rows = d.items.filter(i => i.canRule && (!group || (group === 'rules' ? i.rules > 0 : i.group === group)) && `${i.name} ${names[i.group] ?? i.group}`.toLowerCase().includes(word));
  const mayRule = d.items.filter(i => i.canRule), codeOf = (x: string) => { const w = x.trim().toLowerCase(), hit = mayRule.filter(i => i.code.toLowerCase() === w), named = mayRule.filter(i => i.name.toLowerCase() === w); return hit[0]?.code ?? (named.length === 1 ? named[0].code : undefined); };
  const shown = rows.slice(0, 60), elsewhere = d.kinds.filter(k => k.where && k.where !== 'here'), theirs = d.kinds.filter(k => !k.where);
  const rule = (code: string) => <PriceRules code={code} canWrite={write} onChanged={r.reload} near group={code.startsWith('all:')} book={code.startsWith('seats:') || (!code.includes(':') && !code.startsWith('join.'))} />;
  // One rule on many prices: the same address as one rule, so a second person approves each one and nothing is live before.
  const many = pctRule(pct, st), acts: BulkAct[] = many ? [{ key: 'pct', name: `Ask for ${many.pct > 0 ? '+' : ''}${many.pct}% ${many.states.length ? `in ${many.states.join(', ')}` : 'everywhere'}`, note: 'Nothing is live yet after this: a second person approves each rule. A rule can be taken out again under “Rules”.',
    no: c => (c.startsWith('join.') ? 'The joining fee takes a price, not a per cent' : null), each: (c, why) => api(`/admin/prices/${c}/rules`, { method: 'POST', body: { ...many, note: why.slice(0, 200) } }) }] : [];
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
      <Many ids={shown.map(i => i.code)} may={write} name={c => d.items.find(i => i.code === c)?.name ?? c} acts={acts} done={r.reload} extra={<><input aria-label="Per cent more or less" placeholder="Per cent, like 10 or -5" inputMode="text" maxLength={4} value={pct} onChange={e => setPct(e.target.value)} style={{ width: 170 }} />
        <input aria-label="States for the rule" placeholder="States, like TN, KL. Empty: all India" value={st} onChange={e => setSt(e.target.value)} />{pct && !many ? <span className="small">From -90 to 200, whole numbers. States are two letters.</span> : null}</>}>{p =>
      <table className="tbl stack"><thead><tr><PickAll p={p} /><th>Price</th><th className="num">Usual</th>{d.place ? <th className="num">There</th> : null}<th className="num">Rules</th><th /></tr></thead><tbody>
        {shown.map(i => [<tr key={i.code}><Pick p={p} id={i.code} name={i.name} /><td>{i.name} {i.on ? null : <Pill tone="gray">not on sale</Pill>}<div className="small muted">{names[i.group] ?? i.group}</div></td><td className="num">{i.price ? rs(i.price) : 'No price yet'}</td>{d.place ? <td className="num"><b>{rs(i.here)}</b>{i.why ? <div className="small muted">{i.why}</div> : null}</td> : null}
          <td className="num">{i.rules || '—'}</td><td className="num"><button className="btn sm ghost" aria-expanded={open === i.code} onClick={() => setOpen(open === i.code ? '' : i.code)}>{open === i.code ? 'Close' : 'Rules'}</button></td></tr>, open === i.code ? <tr key={i.code + '+'}><td colSpan={(d.place ? 5 : 4) + (p.on ? 1 : 0)}>{rule(i.code)}</td></tr> : null])}</tbody></table>}</Many>
      {write ? <FromFile what="price rules" verb="Ask for" cols={COLS.map(c => (c.key === 'price' ? { ...c, like: mayRule[0]?.name ?? '', bad: v => (codeOf(v) ? null : `There is no price “${v.slice(0, 60)}”, or two have this name`) } : c))}
        one={v => [codeOf(v.price), v.state, v.city, v.pin, v.from, v.to].join('|')} check={v => (!v.rs === !v.pct ? 'Give rupees or a per cent, one of the two' : v.pct && codeOf(v.price)?.startsWith('join.') ? 'The joining fee takes rupees, not a per cent' : v.from && v.to && ist(v.from) > ist(v.to) ? 'The last day is before the first' : null)}
        name={v => `${v.price}: ${v.rs ? `₹${v.rs}` : `${v.pct}%`} in ${[v.pin, v.city, v.state.toUpperCase()].filter(Boolean).join(', ') || 'all India'}`} note="Nothing is live yet after this: a second person approves each rule."
        send={v => api(`/admin/prices/${codeOf(v.price)}/rules`, { method: 'POST', body: { ...(v.rs ? { price: Math.round(Number(v.rs) * 100) } : { pct: Number(v.pct) }), states: v.state ? [v.state.toUpperCase()] : [], cities: v.city ? [v.city] : [], areas: v.pin ? [v.pin] : [], ...(v.from ? { startAt: ist(v.from) } : {}), ...(v.to ? { endAt: ist(v.to, 86_400_000) } : {}), note: v.note } })} done={r.reload} /> : null}
      {!rows.length ? <p className="empty">Nothing here.</p> : rows.length > shown.length ? <p className="small muted">{rows.length - shown.length} more. Pick a group or search.</p> : null}</Card>
    <Card title="Set on other pages"><table className="tbl"><tbody>{elsewhere.map(k => <tr key={k.kind}><td>{k.name}</td><td className="num"><a href={`#/${k.where}`}>{PAGE[k.where!] ?? k.where}</a></td></tr>)}</tbody></table>
      <p className="small muted mt">The seller or giver sets the amount: {theirs.map(k => k.name).join(', ')}. LoopVib’s share can differ by place: <a href="#/commission">Commission</a>.</p></Card>
  </div>;
}
