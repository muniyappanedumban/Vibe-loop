/* Owner decision 5: seller KYC rules and shipping options for chat orders (shop_shipping.py; switch shopShipping in the feature centre). */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type S = { kycRequired: boolean; kycKinds: string[]; couriers: string[]; addressChangeUntil: 'new' | 'accepted'; kinds: string[] };
const NAME: Record<string, string> = { pan: 'PAN', gstin: 'GSTIN', udyam: 'Udyam', business_reg: 'Business registration' };

export function ShopDelivery() {
  const { Card, Gate, Toggle } = KIT; const r = useApi<S>('/admin/shop-shipping/settings'); const [e, setE] = useState<Partial<S> & { courierText?: string }>({});
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  return <div className="grid"><Gate rs={[r]}>{() => {
    const g = r.data!; const x = { ...g, ...e }; const courierText = e.courierText ?? g.couriers.join('\n');
    const bad = x.kycRequired && !x.kycKinds.length;
    const save = async () => { setBusy(true); setMsg('');
      try { await api('/admin/shop-shipping/settings', { method: 'PUT', body: { kycRequired: x.kycRequired, kycKinds: x.kycKinds, addressChangeUntil: x.addressChangeUntil, couriers: courierText.split('\n').map(s => s.trim()).filter(Boolean) } });
        setE({}); setMsg('Saved successfully.'); r.reload(); } catch (err) { setMsg((err as Error).message); } finally { setBusy(false); } };
    return <Card title="Shop delivery">
      <p className="small">Delivery of physical goods ordered in a chat. Turn it on or off with the switch "Shop delivery" (shopShipping) in the feature centre.</p>
      <div className="row mt"><Toggle on={x.kycRequired} onClick={() => setE({ ...e, kycRequired: !x.kycRequired })} label="Seller KYC" /><span className="small">A shop ships only after one of these proofs is accepted in Trust</span></div>
      <div className="row mt">{g.kinds.map(k => <label key={k} className="row"><input type="checkbox" checked={x.kycKinds.includes(k)} disabled={!x.kycRequired}
        onChange={() => setE({ ...e, kycKinds: x.kycKinds.includes(k) ? x.kycKinds.filter(y => y !== k) : [...x.kycKinds, k] })} /><span className="small">{NAME[k] ?? k}</span></label>)}</div>
      <div className="fgrid mt">
        <label><small>Couriers shops may choose (one per line; empty = any)</small><textarea rows={5} value={courierText} onChange={ev => setE({ ...e, courierText: ev.target.value })} /></label>
        <label><small>Buyer can change the address until the order is</small><select value={x.addressChangeUntil} onChange={ev => setE({ ...e, addressChangeUntil: ev.target.value as S['addressChangeUntil'] })}><option value="new">new</option><option value="accepted">accepted</option></select></label></div>
      <div className="row mt"><button className="btn sm" disabled={busy || bad || !Object.keys(e).length} onClick={save}>Save</button></div>
      {bad ? <p className="small">Pick at least one proof, or turn seller KYC off.</p> : null}
      {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
  }}</Gate></div>;
}
