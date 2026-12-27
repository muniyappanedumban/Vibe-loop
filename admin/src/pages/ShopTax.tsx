/* The shop's part of the tax rules: GST that LoopVib pays itself (platformGst) and GST by the price of one piece (gstPriceSteps). Saved with the tax rules of TaxDesk. */
import type { Pays, StepRow } from '../shopTaxModel';

const RATES = [0, 500, 1200, 1800, 2800, 4000];
function Rate({ name, value, set }: { name: string; value: number | null | string; set: (v: string) => void }) {
  return <select aria-label={name} value={value ?? ''} onChange={e => set(e.target.value)}><option value="">Not set</option>{RATES.map(r => <option key={r} value={r}>{r / 100}%</option>)}</select>;
}

export function PlatformPays({ p, set, kinds }: { p: Pays; set: (p: Pays) => void; kinds: { id: string; name: string }[] }) {
  const num = (v: string) => (v === '' ? null : Number(v));
  return <fieldset className="mt"><legend>GST that LoopVib pays itself</legend>
    <p className="small">For new orders only. The store’s money then comes without this GST, the bill says who pays it, and the GST report shows it on its own line. Your accountant has to confirm what it counts for.</p>
    <div className="row"><label><input type="checkbox" checked={p.food.on} onChange={e => set({ ...p, food: { ...p.food, on: e.target.checked } })} /> LoopVib pays the GST on food</label><Rate name="GST rate on food" value={p.food.bps} set={v => set({ ...p, food: { ...p.food, bps: num(v) } })} /></div>
    <div className="row" role="group" aria-label="Kinds of store that the food rule counts for">{kinds.map(k => <label key={k.id} className="small"><input type="checkbox" checked={p.food.kinds.includes(k.id)}
      onChange={e => set({ ...p, food: { ...p.food, kinds: e.target.checked ? [...p.food.kinds, k.id] : p.food.kinds.filter(x => x !== k.id) } })} /> {k.name}</label>)}</div>
    <p className="small">It counts for everything these stores sell in LoopVib, with the packing.</p>
    <div className="row"><label><input type="checkbox" checked={p.delivery.on} onChange={e => set({ ...p, delivery: { ...p.delivery, on: e.target.checked } })} /> LoopVib pays the GST on what its delivery people bring</label><Rate name="GST rate on delivery" value={p.delivery.bps} set={v => set({ ...p, delivery: { ...p.delivery, bps: num(v) } })} /></div></fieldset>;
}

export function PriceSteps({ rows, set, kinds }: { rows: StepRow[]; set: (r: StepRow[]) => void; kinds: { id: string; name: string; under?: string | null }[] }) {
  const put = (n: number, x: Partial<StepRow>) => set(rows.map((r, i) => (i === n ? { ...r, ...x } : r))); const name = (id?: string | null) => kinds.find(k => k.id === id)?.name;
  return <fieldset className="mt"><legend>GST by the price of one piece</legend>
    <p className="small">The rule of a kind also counts for the kinds under it. Without a rule the product’s own rate counts. The price is what the buyer pays for one piece, with GST and after the discount. Ask your accountant to confirm this point too.</p>
    {rows.map((r, n) => <div className="row" key={n}><select aria-label="Kind of product" value={r.kind} onChange={e => put(n, { kind: e.target.value })}><option value="">Choose a kind</option>{kinds.map(k => <option key={k.id} value={k.id}>{name(k.under) ? `${name(k.under)}: ${k.name}` : k.name}</option>)}</select>
      <label className="small">Up to ₹<input className="input" inputMode="decimal" style={{ width: 100 }} value={r.upTo} onChange={e => put(n, { upTo: e.target.value.replace(/[^0-9.]/g, '') })} /></label><Rate name="GST rate up to this price" value={r.bps} set={bps => put(n, { bps })} />
      <span className="small">above it</span><Rate name="GST rate above this price" value={r.above} set={above => put(n, { above })} /><button className="btn sm ghost" onClick={() => set(rows.filter((_, i) => i !== n))}>Take away</button></div>)}
    <button className="btn sm ghost" onClick={() => set([...rows, { kind: '', upTo: '', bps: '', above: '' }])}>Add a price rule</button></fieldset>;
}
