/* R114 port (a Nov build): why the ad did or did not show, from real auctions (GET /business/campaigns/{id}/delivery). features.adsDelivery, OFF. */
import { api, ApiError } from './api';
import { ErrorBox, Stat, useLoad } from './ui';
import { deliveryOn, deliveryRows, type Delivery } from './deliveryModel';

export function DeliveryCard({ id }: { id: string }) {
  const cfg = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').catch(() => null), []);
  return deliveryOn(cfg.data?.features) ? <Card id={id} /> : null;   // off: nothing is asked of the server
}

function Card({ id }: { id: string }) {
  const q = useLoad(() => api<Delivery>(`/business/campaigns/${id}/delivery?days=7`).catch(e => { if (e instanceof ApiError && e.status === 404) return null; throw e; }), [id]);
  if (q.error) return <ErrorBox error={q.error} retry={q.reload} />;
  if (!q.data) return null;
  return <section className="card" aria-labelledby="dl-h"><h2 id="dl-h">Why your ad did or didn’t show (7 days)</h2>
    <div className="stats">{deliveryRows(q.data).map(r => <Stat key={r.label} label={r.label} value={r.value} note={r.note} />)}</div>
    <ul className="small">{q.data.tips.map(t => <li key={t}>{t}</li>)}</ul>
    <p className="muted small">{q.data.note}</p></section>;
}
