/* R143 Price comparison: which shops may send prices, and hiding a product or one shop's offer. The switches are on All switches.
   GET /admin/compare/partners|products|offers, PUT /admin/compare/partners/{id}, PUT …/hidden. Reviews of these products: the Reviews page, "Compared products". */
import { ask, sure } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { PageActions } from '../PageHead';

type Partner = { id: string; name: string; enabled: boolean; hosts: string[] | null; affParam: string | null; affTag: string | null; hasKey: boolean; offers?: number };
type Product = { id: string; title: string; brand: string; category: string; from: string; hidden: boolean };
type Offer = { partner: string; priceMinor: number; url: string; inStock: boolean; sponsored: boolean; hidden: boolean; asOf: number };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN')}`;
const NEW: Partner = { id: '', name: '', enabled: false, hosts: [], affParam: 'tag', affTag: '', hasKey: false };

function Edit({ p, done }: { p: Partner; done: () => void }) {
  const [v, setV] = useState({ ...p, sites: (p.hosts ?? []).join(', ') }); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null); const [key, setKey] = useState<string | null>(null);
  const save = async (rotateKey: boolean) => {
    if (rotateKey && v.hasKey && !await sure('Make a new key? The shop’s old key stops working at once.')) return;
    setBusy(true); setMsg(null);
    try {
      const r = await api<Partner & { key?: string }>(`/admin/compare/partners/${encodeURIComponent(v.id.trim())}`, { method: 'PUT',
        body: { name: v.name.trim(), enabled: v.enabled, hosts: v.sites.split(',').map(x => x.trim()).filter(Boolean), affParam: v.affParam || 'tag', affTag: v.affTag ?? '', rotateKey } });
      setV({ ...v, hasKey: r.hasKey }); if (r.key) setKey(r.key); else done(); setMsg('Saved successfully.');
    } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return <div className="grid" style={{ gap: 10, marginTop: 12 }}>
    {p.id ? <b>{p.id}</b> : <label className="small">Short id (small letters) <input value={v.id} maxLength={20} onChange={e => setV({ ...v, id: e.target.value })} /></label>}
    <label className="small">Name <input value={v.name} maxLength={40} onChange={e => setV({ ...v, name: e.target.value })} /></label>
    <label className="small">Its own websites, with commas between <input value={v.sites} style={{ width: 320 }} placeholder="shop.example.in" onChange={e => setV({ ...v, sites: e.target.value })} /></label>
    <label className="small">Affiliate tag (optional) <input value={v.affTag ?? ''} maxLength={60} onChange={e => setV({ ...v, affTag: e.target.value })} /></label>
    <label className="small">Name of the tag in the link <input value={v.affParam ?? ''} maxLength={20} onChange={e => setV({ ...v, affParam: e.target.value })} /></label>
    <label className="small"><input type="checkbox" checked={v.enabled} onChange={e => setV({ ...v, enabled: e.target.checked })} /> People see this shop’s prices</label>
    <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
      <button className="btn sm" disabled={busy || v.name.trim().length < 2 || !v.id.trim()} onClick={() => save(false)}>Save</button>
      <button className="btn sm ghost" disabled={busy || v.name.trim().length < 2 || !v.id.trim()} onClick={() => save(true)}>{v.hasKey ? 'Save with a new key' : 'Save and make a key'}</button>
      <button className="btn sm ghost" onClick={done}>Close</button></div>
    {key ? <p className="note" role="status">The shop signs its price list with this key. It is shown only now: <code>{key}</code></p> : null}
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </div>;
}

function Offers({ id }: { id: string }) {
  const { Gate, Pill } = KIT; const r = useApi<Offer[]>(`/admin/compare/offers?product=${encodeURIComponent(id)}`);
  return <Gate rs={[r]}>{() => r.data!.length ? <table><thead><tr><th>Shop</th><th>Price</th><th>State</th><th /></tr></thead><tbody>{r.data!.map(o => <tr key={o.partner}>
    <td>{o.partner}<br /><small className="muted">{o.url}</small></td><td className="num">{rs(o.priceMinor)}</td>
    <td>{o.hidden ? <Pill tone="amber">Hidden</Pill> : o.inStock ? <Pill tone="mint">In stock</Pill> : <Pill tone="gray">Out of stock</Pill>} {o.sponsored ? <Pill tone="violet">Sponsored</Pill> : null}</td>
    <td className="r"><Hide path={`/admin/compare/offers/${encodeURIComponent(id)}/${encodeURIComponent(o.partner)}/hidden`} what={`${o.partner}’s price`} hidden={o.hidden} done={r.reload} /></td></tr>)}</tbody></table> : <p className="muted">No shop sells this now.</p>}</Gate>;
}

function Hide({ path, what, hidden, done }: { path: string; what: string; hidden: boolean; done: () => void }) {
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const go = async () => {
    const reason = await ask(`Why ${hidden ? 'show' : 'hide'} ${what}? (kept in Change history)`);
    if (reason === null) return;
    if (reason.trim().length < 5) { setMsg('At least 5 characters'); return; }
    setBusy(true); setMsg(null);
    try { await api(path, { method: 'PUT', body: { hidden: !hidden, reason: reason.trim() } }); done(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return <><button className="btn sm ghost" disabled={busy} aria-label={`${hidden ? 'Show' : 'Hide'} ${what}`} onClick={go}>{hidden ? 'Show' : 'Hide'}</button>{msg ? <small role="status"> {msg}</small> : null}</>;
}

export function PriceComparePage() {
  const { Gate, Card, Pill, Search } = KIT;
  const shops = useApi<Partner[]>('/admin/compare/partners'); const [edit, setEdit] = useState<Partner | null>(null);
  const [q, setQ] = useState(''); const [open, setOpen] = useState<string | null>(null);
  const items = useApi<Product[]>(`/admin/compare/products?q=${encodeURIComponent(q.slice(0, 80))}`);
  return <>
    <Card title="Shops" extra={<PageActions><button className="btn sm" onClick={() => setEdit(NEW)}>Add a shop</button></PageActions>}>
      <Gate rs={[shops]}>{() => shops.data!.length ? <table><thead><tr><th>Shop</th><th>Websites</th><th>Offers</th><th>State</th><th /></tr></thead><tbody>{shops.data!.map(p => <tr key={p.id}>
        <td><b>{p.name}</b></td><td className="small">{(p.hosts ?? []).join(', ')}</td><td className="num">{p.offers ?? 0}</td>
        <td>{p.enabled ? <Pill tone="mint">Shown</Pill> : <Pill tone="gray">Off</Pill>} {p.hasKey ? null : <Pill tone="amber">No key</Pill>}</td>
        <td className="r"><button className="btn sm ghost" onClick={() => setEdit(p)}>Edit</button></td></tr>)}</tbody></table> : <p className="muted">No shops yet.</p>}</Gate>
      {edit ? <Edit key={edit.id} p={edit} done={() => { setEdit(null); shops.reload(); }} /> : null}
    </Card>
    <Card title="Products" extra={<Search v={q} set={setQ} ph="Name, brand or barcode" />}>
      <p className="muted small">The newest 100. Offers are always in order of price: no shop can pay for a place.</p>
      <Gate rs={[items]}>{() => items.data!.length ? <table><thead><tr><th>Product</th><th>From</th><th>State</th><th /></tr></thead><tbody>{items.data!.map(p => <tr key={p.id}>
        <td><button className="linkrow" aria-expanded={open === p.id} onClick={() => setOpen(open === p.id ? null : p.id)}><b>{p.title}</b><small>{[p.brand, p.category].filter(Boolean).join(' · ')}</small></button></td>
        <td>{p.from}</td><td>{p.hidden ? <Pill tone="amber">Hidden</Pill> : <Pill tone="mint">Shown</Pill>}</td>
        <td className="r"><Hide path={`/admin/compare/products/${encodeURIComponent(p.id)}/hidden`} what={p.title} hidden={p.hidden} done={items.reload} /></td></tr>)}</tbody></table> : <p className="muted">Nothing found.</p>}</Gate>
      {open ? <><h3>{items.data?.find(p => p.id === open)?.title ?? 'Offers'}</h3><Offers key={open} id={open} /></> : null}
    </Card>
  </>;
}
