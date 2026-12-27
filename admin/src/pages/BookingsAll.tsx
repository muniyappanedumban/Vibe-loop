/* Bookings, food and rides (bookings_all.py; switch bookingDesk, OFF): the way to each desk, numbers from real rows, and every booking in one list. It only reads; each booking is changed at its own desk. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api, downloadCsv, useApi } from '../api';
import { CateringDesk } from './CateringDesk';

type Who = { person: string; name: string } | string | null;
type Row = { kind: string; kindName: string; id: string; number: string; wordName: string; person: Who; store: { id: string; name: string } | null; driver: Who; at: number; begins: number; amount: number | null; place: string | null; zone: string | null };
type Pick = { key: string; name: string };
type List = { rows: Row[]; next: number | null; count: number; kinds: Pick[]; words: Pick[]; zones: Pick[]; canExport: boolean };
type Num = { groups: { name: string; items: { name: string; value: number | null; kind: string; href: string }[] }[]; zones: { zone: string; all: number; done: number; off: number; lost: number }[]; asOf: number; place: string };
type One = Row & { steps: { word: string; at: number }[]; links: { name: string; href: string }[]; payment?: { status: string; amount: number }; back?: { id: string; amount: number; status: string; at: number }[] };
const DESKS: [string, string][] = [['Restaurants and stores', '#/shop?desk=sellers'], ['Orders', '#/shop?desk=orders'], ['Visits', '#/shop?desk=home-visits'], ['Lifts and parcels', '#/shop?desk=lift-now'], ['Drivers', '#/shop?desk=drivers'], ['Vehicles', '#/shop?desk=lift-vehicles'],
  ['Dispatch', '#/shopdispatch'], ['Plans', '#/shop?desk=plans'], ['Lift prices', '#/shop?desk=lift-prices'], ['Zones', '#/zones'], ['Offers', '#/shop?desk=offers'], ['Banners', '#/shop?desk=banner-waiting'], ['Payments collected', '#/shop?desk=collected'], ['Cash to pay back', '#/shop?desk=cash-back'],
  ['Money to stores', '#/shop?desk=to-stores'], ['Reports', '#/shop?desk=reports'], ['Travel', '#/travel'], ['History', '#/shop?desk=history'], ['Catering & Events', '#/bookall?cat=overview']];
const rs = (n: number | null) => n == null ? 'Not set' : `₹${(n / 100).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
const when = (n: number) => new Date(n).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' });
const name = (w: Who) => w == null ? '' : typeof w === 'string' ? w : w.name;
type F = Record<'q' | 'kind' | 'word' | 'from' | 'to' | 'by' | 'state' | 'zone' | 'later' | 'sort' | 'down', string>;
const START: F = { q: '', kind: '', word: '', from: '', to: '', by: 'made', state: '', zone: '', later: '', sort: 'at', down: '1' };
const fromHash = (): F => { const p = new URLSearchParams(location.hash.split('?')[1] ?? ''); return { ...START, ...Object.fromEntries([...p].filter(([k]) => k in START)) } as F; };

export function BookingsAll() {
  const { Card, Gate } = KIT; const [f, setF] = useState<F>(fromHash); const [ask, setAsk] = useState(f.q); const [after, setAfter] = useState(0); const [open, setOpen] = useState<Row | null>(null); const [msg, setMsg] = useState('');
  useEffect(() => { const h = () => { const n = fromHash(); setF(n); setAsk(n.q); setAfter(0); }; addEventListener('hashchange', h); return () => removeEventListener('hashchange', h); }, []);
  const qs = new URLSearchParams(Object.entries(f).filter(([, v]) => v !== '')).toString();
  const n = useApi<Num>('/admin/bookings/numbers'); const l = useApi<List>(`/admin/bookings?${qs}&after=${after}`);
  const o = useApi<One>(open ? `/admin/bookings/one?kind=${open.kind}&id=${encodeURIComponent(open.id)}` : null);
  const set = (k: keyof F, v: string) => { setF(x => ({ ...x, [k]: v })); setAfter(0); };
  const pick = (k: keyof F, label: string, all: [string, string][]) => <label className="small">{label}<br /><select value={f[k]} onChange={e => set(k, e.target.value)}>{all.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></label>;
  const file = async () => { setMsg(''); try { setMsg(await downloadCsv(`/admin/bookings.csv?${qs}`, 'bookings.csv') === 'saved' ? 'Saved.' : 'It is being made. Look under Files.'); } catch (e) { setMsg((e as Error).message); } };
  return <div className="grid">
    <Card title="Bookings, food and rides">
      <p className="small">Look here, change a booking at its own desk. Turning this off hides the list only; nothing stops.</p><SwitchHere k={'bookingDesk'} />
      <nav aria-label="Desks" className="row mt" style={{ flexWrap: 'wrap' }}>{DESKS.map(([t, h]) => <a key={t} className="btn sm ghost" href={h}>{t}</a>)}</nav>
    </Card>
    <Gate rs={[n]}>{() => <>{n.data!.groups.map(g => <Card key={g.name} title={g.name}><dl>{g.items.map(i => <div key={i.name} className="row"><dt className="small"><a href={i.href}>{i.name}</a></dt><dd style={{ marginLeft: 'auto' }}>{i.value == null ? 'None yet' : i.kind === 'money' ? rs(i.value) : i.value.toLocaleString('en-IN')}</dd></div>)}</dl></Card>)}
      <Card title="Zones, last 30 days">{n.data!.zones.length ? <table className="table"><thead><tr><th>Zone</th><th>All</th><th>Completed</th><th>Cancelled</th><th>Not done</th></tr></thead><tbody>{n.data!.zones.map(z => <tr key={z.zone}><td>{z.zone}</td><td>{z.all}</td><td>{z.done}</td><td>{z.off}</td><td>{z.lost}</td></tr>)}</tbody></table> : <p className="small">No bookings in this time.</p>}
        <p className="small">{n.data!.place}, counted {when(n.data!.asOf)}</p></Card></>}</Gate>
    <Gate rs={[l]}>{() => { const d = l.data!; return <Card title={`All bookings (${d.count.toLocaleString('en-IN')})`}>
      <form className="row" style={{ flexWrap: 'wrap', alignItems: 'flex-end' }} onSubmit={e => { e.preventDefault(); set('q', ask.trim()); }}>
        <label className="small">Number, customer, store or driver<br /><input value={ask} maxLength={80} onChange={e => setAsk(e.target.value)} /></label><button className="btn sm">Search</button>
        {pick('kind', 'Kind', [['', 'All'], ...d.kinds.map(k => [k.key, k.name] as [string, string])])}{pick('word', 'State', [['', 'All'], ['open', 'Still open'], ['over', 'Finished'], ...d.words.map(k => [k.key, k.name] as [string, string])])}
        {pick('by', 'Days count by', [['made', 'When it was made'], ['begins', 'When it is for']])}
        <label className="small">From<br /><input type="date" value={f.from} onChange={e => set('from', e.target.value)} /></label><label className="small">To<br /><input type="date" value={f.to} onChange={e => set('to', e.target.value)} /></label>
        <label className="small">State code (TN)<br /><input size={4} maxLength={2} value={f.state} onChange={e => { const v = e.target.value.toUpperCase().replace(/[^A-Z]/g, ''); set('state', v); }} /></label>
        {d.zones.length ? pick('zone', 'Zone', [['', 'All'], ...d.zones.map(k => [k.key, k.name] as [string, string])]) : null}{pick('later', 'Time', [['', 'All'], ['1', 'Booked for later']])}
        {pick('sort', 'Sort by', [['at', 'Made'], ['begins', 'For'], ['amount', 'Price'], ['word', 'State'], ['kind', 'Kind']])}{pick('down', 'Order', [['1', 'High or new first'], ['0', 'Low or old first']])}
        {d.canExport ? <button type="button" className="btn sm ghost" onClick={file}>Download the list</button> : null}
      </form>{msg ? <p className="small" role="status">{msg}</p> : null}
      {d.rows.length ? <div style={{ overflowX: 'auto' }}><table className="table"><thead><tr><th>Number</th><th>Kind</th><th>State</th><th>Customer</th><th>Store</th><th>Driver</th><th>Made</th><th>For</th><th>Price</th><th>Place</th></tr></thead><tbody>
        {d.rows.map(r => <tr key={r.kind + r.id}><td><button className="btn sm ghost" aria-label={`Open ${r.kindName} ${r.number}`} onClick={() => setOpen(r)}>{r.number}</button></td><td>{r.kindName}</td><td>{r.wordName}</td><td>{name(r.person)}</td><td>{r.store?.name}</td><td>{name(r.driver)}</td><td>{when(r.at)}</td><td>{when(r.begins)}</td><td>{rs(r.amount)}</td><td>{[r.zone, r.place].filter(Boolean).join(', ')}</td></tr>)}
      </tbody></table></div> : <p className="small">No bookings fit.</p>}
      <div className="row mt">{after ? <button className="btn sm ghost" onClick={() => setAfter(Math.max(0, after - 50))}>Before</button> : null}{d.next != null ? <button className="btn sm ghost" onClick={() => setAfter(d.next!)}>More</button> : null}</div>
    </Card>; }}</Gate>
    <TellPeople key={qs} qs={qs} />
    <CateringDesk />
    {open ? <Gate rs={[o]}>{() => { const x = o.data!; return <Card title={`${x.kindName} ${x.number}`}>
      <p>{x.wordName}{x.payment ? `. Payment: ${x.payment.status}, ${rs(x.payment.amount)}` : ''}</p>{x.back?.map(b => <p key={b.id} className="small">Money back {rs(b.amount)}: {b.status}, {when(b.at)}</p>)}
      <ol className="small">{x.steps.map((s, i) => <li key={i}>{s.word}, {when(s.at)}</li>)}</ol>
      <div className="row">{x.links.map(k => <a key={k.href} className="btn sm" href={k.href}>{k.name}</a>)}<button className="btn sm ghost" onClick={() => setOpen(null)}>Close</button></div>
    </Card>; }}</Gate> : null}
  </div>;
}

/** A message to everybody with a booking of this list that is still open (booking_notices.py; bookingNotices, OFF): a store is closed, a road is shut. Each person gets it once. */
function TellPeople({ qs }: { qs: string }) {
  const { Card } = KIT; const [n, setN] = useState<number | null>(null); const [key, setKey] = useState(''); const [title, setTitle] = useState(''); const [body, setBody] = useState(''); const [reason, setReason] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); setMsg(''); try { await f(); } catch (e) { setMsg((e as Error).message); setN(null); } finally { setBusy(false); } };
  const look = () => run(async () => { const r = await api<{ people: number; most: number }>(`/admin/bookings/tell?${qs}`); setKey(`t_${crypto.randomUUID()}`); if (r.people > r.most) { setMsg(`${r.people} people are too many for one message. Choose a place, a store or a day first.`); return; } setN(r.people); });
  const send = () => run(async () => { const r = await api<{ told: number; already: boolean }>(`/admin/bookings/tell?${qs}`, { method: 'POST', body: { key, title: title.trim(), body: body.trim(), reason: reason.trim(), people: n } }); setMsg(r.already ? 'This message was sent already.' : `${r.told} people were told.`); setN(null); setTitle(''); setBody(''); setReason(''); });
  return <Card title="Tell people with a booking"><p className="small">For example when a store is closed or a road is shut. It goes to everybody in the list above whose booking is still open, once for each person, in the app and on the phone.</p><SwitchHere k="bookingNotices" />
    <div style={{ display: 'grid', gap: 8 }}><label className="small">Title <input value={title} maxLength={100} onChange={e => setTitle(e.target.value)} /></label><label className="small">Text <textarea value={body} maxLength={300} rows={3} onChange={e => setBody(e.target.value)} /></label>
      <label className="small">Reason, for our history <input value={reason} maxLength={300} onChange={e => setReason(e.target.value)} /></label>
      <div className="row"><button className="btn sm ghost" disabled={busy} onClick={look}>How many people?</button>{n != null ? <button className="btn sm" disabled={busy || !n || title.trim().length < 3 || body.trim().length < 3 || reason.trim().length < 3} onClick={send}>{n ? `Tell ${n} ${n === 1 ? 'person' : 'people'}` : 'Nobody has such a booking'}</button> : null}</div>
      {msg ? <p className="small" role="status">{msg}</p> : null}</div></Card>;
}
