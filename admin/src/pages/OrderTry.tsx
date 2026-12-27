// Try a whole order before a fee is published (owner's list 27; switch shopRuleDesk, OFF: the server answers 404 and nothing shows). Everything is worked out on the server; nothing is kept.
import { Off } from '../TurnOn';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Line = { kind: string; name: string; gross: number; tax: number; bps: number; who: 'buyer' | 'store' | 'driver'; isNew: boolean; notSet?: boolean; step?: { from: number } };
type Out = { base: number; lines: Line[]; off: number; freeDelivery?: number; offer: { name: string; code: string | null; store: number; loopvib: number } | null; code: { why: string; text: string } | null; total: number; tax: number; notSet: string[]; outside?: { why: string; amount?: number; metres?: number } | null; free?: boolean;
  paid?: number; back?: number; kept?: number; store?: number; held?: number; driver?: number | null; gstToPay?: number; loopvib?: number; new: { name: string; counts: boolean; before: number } | null; cases: { name: string; ok: boolean | null; text: string }[] };
type Begin = { waiting: { id: string; name: string; said: string }[]; fees: [string, string][]; zones: [string, string][] };
const rs = (n: number | null | undefined) => (n == null ? 'not set' : `₹${(n / 100).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`);
const WHO = { buyer: 'Customer', store: 'Store', driver: 'Driver' } as const;
const WHAT = [['order', 'An order'], ['booking', 'A booking'], ['lift', 'A lift'], ['open', 'Opening']] as const;
const THEN = [['paid', 'Delivered'], ['failed', 'The payment failed'], ['part_back', 'One piece is sent back'], ['all_back', 'All money goes back'], ['cancelled', 'The customer calls it off']] as const;
const STOP: Record<string, string> = { least: 'The order is too small here', most: 'The order is too big here', far: 'It is too far' };

/** The form as the server reads it: rupees to paise, kilometres to metres, empty fields left out. */
export function bodyOf(f: Record<string, string>): Record<string, unknown> {
  const n = (k: string, by = 1) => (f[k]?.trim() ? Math.round(Number(f[k]) * by) : undefined); const t = (k: string) => f[k]?.trim() || undefined;
  const fee = t('newKind') && !t('waiting') ? { side: f.newKind === 'driver_pay' ? 'driver' : 'store', values: { kind: f.newKind, amount: n('newAmount', 100), bps: n('newPercent', 100), gstBps: n('newGst', 100) } } : undefined;
  const all: Record<string, unknown> = { what: t('what') ?? 'order', store: t('store'), state: t('state'), city: t('city'), pin: t('pin'), zone: t('zone'), category: t('category'), account: t('account'), plan: t('plan'), person: t('person'), service: t('service'), vehicle: t('vehicle'), side: t('side'), way: t('way'), then: t('then'),
    amount: n('amount', 100), pieces: n('pieces'), metres: n('km', 1000), grams: n('kg', 1000), minutes: n('minutes'), guests: n('guests'), goodsGstBps: n('goodsGst', 100), tcsBps: n('tcs', 100), tdsBps: n('tds', 100), code: t('code'), hoursAfter: n('hoursAfter'), at: t('at') ? new Date(`${f.at}:00+05:30`).getTime() : undefined, waiting: t('waiting'), draft: fee };
  return Object.fromEntries(Object.entries(all).filter(([, v]) => v !== undefined && !(typeof v === 'number' && Number.isNaN(v))));
}

export function OrderTry() {
  const b = useApi<Begin>('/admin/shop/order-try'); const [f, setF] = useState<Record<string, string>>({ what: 'order', amount: '200', pieces: '2', service: 'standard', then: 'paid' }); const [out, setOut] = useState<Out | null>(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  if (!b.data) return b.error ? <Off r={b} /> : <p className="muted" role="status">Loading…</p>;
  const set = (k: string) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value }); const what = f.what;
  const T = (k: string, name: string, mode?: 'decimal' | 'numeric', type = 'text') => <label className="small" key={k}>{name}<input className="input" type={type} inputMode={mode} value={f[k] ?? ''} onChange={set(k)} /></label>;
  const P = (k: string, name: string, xs: readonly (readonly [string, string])[]) => <label className="small" key={k}>{name}<select className="input" value={f[k] ?? ''} onChange={set(k)}>{xs.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select></label>;
  const go = async () => { if (busy) return; setBusy(true); setMsg(''); try { setOut(await api<Out>('/admin/shop/order-try?ask=true', { method: 'POST', body: bodyOf(f) })); } catch (e: any) { setOut(null); setMsg(e?.message ?? 'Could not do that'); } finally { setBusy(false); } };
  return <KIT.Card title="Try a whole order">
    <p className="small muted">Worked out with today's fees, offers and taxes. Nothing is kept and nobody is charged.</p>
    <div className="row mt">{P('what', 'What', WHAT)}{what === 'open' ? P('side', 'Who begins', [['store', 'A store'], ['driver', 'A delivery person']]) : what === 'lift' ? P('vehicle', 'Vehicle', [['bike', 'Bike'], ['auto', 'Auto'], ['car', 'Car'], ['way', 'On the way'], ['parcel', 'Parcel']]) : what === 'order' ? P('service', 'How it comes', [['standard', 'Standard'], ['quick', 'Quick'], ['courier', 'Courier'], ['collect', 'The customer collects']]) : null}
      {what !== 'open' ? T('amount', 'Amount ₹', 'decimal') : null}{what === 'order' ? T('pieces', 'Pieces', 'numeric') : null}{what === 'booking' ? T('guests', 'Guests', 'numeric') : null}{what !== 'open' && what !== 'booking' ? T('km', 'Kilometres', 'decimal') : null}{what === 'lift' || what === 'booking' ? T('minutes', 'Minutes', 'numeric') : null}{what === 'order' ? T('kg', 'Kilograms', 'decimal') : null}
      {T('at', 'Day and hour (India)', undefined, 'datetime-local')}{T('code', 'Code')}</div>
    <div className="row mt">{T('store', 'Store ID')}{T('state', 'State (TN)')}{T('city', 'District (TN:dharmapuri)')}{T('pin', 'PIN code', 'numeric')}{P('zone', 'Zone', [['', 'None'], ...b.data.zones])}{T('category', 'Kind of store')}{T('account', 'Kind of account')}{T('plan', 'Plan ID')}{T('person', 'Person ID')}</div>
    {what === 'order' ? <div className="row mt">{P('then', 'What happens then', THEN)}{f.then === 'cancelled' ? T('hoursAfter', 'Hours after the order', 'numeric') : null}{T('goodsGst', 'GST on the products %', 'decimal')}{T('tcs', 'TCS % (empty: as set)', 'decimal')}{T('tds', 'TDS % (empty: as set)', 'decimal')}</div> : null}
    <div className="row mt">{b.data.waiting.length ? P('waiting', 'With a fee that waits for a yes', [['', 'None'], ...b.data.waiting.map(w => [w.id, `${w.name}: ${w.said}`] as const)]) : null}{f.waiting ? null : <>{P('newKind', 'With a new fee', [['', 'None'], ...b.data.fees])}{f.newKind ? <>{T('newAmount', 'New: amount ₹', 'decimal')}{T('newPercent', 'New: percent', 'decimal')}{T('newGst', 'New: GST %', 'decimal')}</> : null}</>}
      <button className="btn" disabled={busy} onClick={go}>{busy ? 'Working it out…' : 'Try it'}</button></div>
    <div aria-live="polite">{msg ? <p className="small">{msg}</p> : null}{out ? <Result o={out} /> : null}</div>
  </KIT.Card>;
}

function Result({ o }: { o: Out }) {
  return <>{o.outside ? <p><b>{STOP[o.outside.why] ?? 'Outside the limits'}</b></p> : null}{o.code ? <p className="small">Code: {o.code.text}</p> : null}
    {o.new ? <p className="small">{o.new.name}: {o.new.counts ? `it counts here. Before ₹${(o.new.before / 100).toFixed(2)}, with it ${rs(o.total)}.` : 'it does not count for this order: another fee is closer or it is for other people or places.'}</p> : null}
    <table className="mt"><thead><tr><th>Line</th><th>Who pays</th><th>Amount</th><th>GST in it</th></tr></thead><tbody>
      {o.base ? <tr><td>{o.paid === undefined ? 'Fee before a code' : 'Products'}</td><td>Customer</td><td>{rs(o.base)}</td><td /></tr> : null}
      {o.lines.filter(l => o.paid !== undefined || l.gross || l.notSet).map((l, i) => <tr key={i}><td>{l.name}{l.isNew ? ' (new)' : ''}{l.step ? <span className="small muted"> step from {rs(l.step.from)}</span> : null}</td><td>{WHO[l.who]}</td><td>{l.notSet ? 'no price set' : rs(l.gross)}</td><td>{l.bps ? `${rs(l.tax)} (${l.bps / 100}%)` : ''}</td></tr>)}
      {o.offer ? <tr><td>{o.offer.name}{o.offer.code ? ` (${o.offer.code})` : ''}</td><td>{o.offer.loopvib ? 'LoopVib gives it' : 'The store gives it'}</td><td>-{rs(o.offer.loopvib + o.offer.store)}</td><td /></tr> : null}
      <tr><td><b>To pay</b></td><td /><td><b>{rs(o.total)}</b></td><td>{o.tax ? rs(o.tax) : ''}</td></tr></tbody></table>
    {o.paid !== undefined ? <><h4 className="mt">Who gets what</h4><table><tbody>{([['Paid', o.paid], ['Goes back to the customer', o.back], ['Stays after calling off', o.kept], ['The store', o.store], ['The delivery person', o.driver], ['GST to pay', o.gstToPay], ['TCS and TDS kept back', o.held], ['LoopVib', o.loopvib]] as const).map(([n, v]) => <tr key={n}><td>{n}</td><td>{rs(v)}</td></tr>)}</tbody></table></> : null}
    {o.cases.length ? <><h4 className="mt">Ready questions</h4><table><tbody>{o.cases.map(c => <tr key={c.name}><td>{c.name}</td><td><KIT.Pill tone={c.ok === false ? 'red' : c.ok ? 'mint' : 'gray'}>{c.ok === false ? 'Look at this' : c.ok ? 'Good' : 'Nothing to try'}</KIT.Pill></td><td className="small">{c.text}</td></tr>)}</tbody></table></> : null}</>;
}
