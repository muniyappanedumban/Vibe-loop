/* Promotional short links (EM-16-011): /l/{code} to a brand's own https page with click counts. Off until switched on.
   Destinations: the brand's website (and subdomains) or exactly a listed link; shorteners never (no open redirect). Data: /admin/promo-links. */
import { noted } from '../noted';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, API_URL } from '../api';

type Link = { id: string; code: string; path: string; brandId: string; url: string; title: string; active: boolean; clicks: number; uniqueVisitorDays: number; at: number };
type Brand = { id: string; name: string; status: string };

export function PromoLinks() {
  const { Card, Pill } = KIT;
  const q = useApi<{ links: Link[]; enabled: boolean }>('/admin/promo-links');
  const brands = useApi<Brand[] | { brands: Brand[] }>('/admin/brands?status=active');
  const list: Brand[] = Array.isArray(brands.data) ? brands.data : brands.data?.brands ?? [];
  const [f, setF] = useState({ brandId: '', url: '', title: '', utm_campaign: '' }); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<unknown>, ok: string) => { setBusy(true); setMsg(null); try { await fn(); setMsg(ok); q.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  if (q.error) return <Card title="Short links"><p className="small" role="alert">{q.error}</p><button className="btn sm" onClick={q.reload}>Try again</button></Card>;
  return (
    <div className="grid">
      <Card title="Short links" extra={q.data ? <Pill tone={q.data.enabled ? 'green' : 'gray'}>{q.data.enabled ? 'On' : 'Off'}</Pill> : null}>
        <p className="muted small">Links open only the brand's own https pages. No IP addresses are stored; clicks are counted with a daily one-way hash.</p>
        {q.data && <button className="btn sm" disabled={busy} onClick={async () => { const reason = await noted('Reason (kept in the history)') ?? ''; if (reason.trim().length >= 3) run(() => api('/admin/promo-links/settings', { method: 'PUT', body: { enabled: !q.data!.enabled, reason } }), 'Switch updated'); }}>{q.data.enabled ? 'Switch off' : 'Switch on'}</button>}
        <div className="row" style={{ marginTop: 12 }}>
          <select aria-label="Brand" value={f.brandId} onChange={e => setF({ ...f, brandId: e.target.value })}><option value="">Brand…</option>{list.map(b => <option key={b.id} value={b.id}>{b.name}</option>)}</select>
          <input aria-label="Destination https URL" placeholder="https://brand.example/page" value={f.url} onChange={e => setF({ ...f, url: e.target.value })} />
          <input aria-label="Title" placeholder="Title" value={f.title} onChange={e => setF({ ...f, title: e.target.value })} />
          <input aria-label="Campaign tag" placeholder="utm_campaign" value={f.utm_campaign} onChange={e => setF({ ...f, utm_campaign: e.target.value })} />
          <button className="btn sm prism" disabled={busy || !f.brandId || !f.url} onClick={() => run(() => api('/admin/promo-links', { method: 'POST', body: { brandId: f.brandId, url: f.url, title: f.title, utm: f.utm_campaign ? { utm_campaign: f.utm_campaign } : {} } }), 'Link created')}>Create link</button>
        </div>
        {msg && <p className="small" role="status">{msg}</p>}
      </Card>
      <Card title="Links">
        {!q.data ? <p className="muted small" role="status">Loading…</p> : !q.data.links.length ? <p className="muted small">No links yet.</p> :
          <div className="table-wrap"><table><thead><tr><th scope="col">Link</th><th scope="col">Goes to</th><th scope="col">Clicks</th><th scope="col">Unique (per day)</th><th scope="col">Status</th><th scope="col"></th></tr></thead>
            <tbody>{q.data.links.map(l => <tr key={l.id}><td><code>{API_URL}{l.path}</code><div className="muted small">{l.title}</div></td><td className="small">{l.url}</td><td>{l.clicks}</td><td>{l.uniqueVisitorDays}</td>
              <td><Pill tone={l.active ? 'green' : 'gray'}>{l.active ? 'active' : 'off'}</Pill></td>
              <td><button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/promo-links/${l.id}/${l.active ? 'deactivate' : 'activate'}`, { method: 'POST' }), 'Updated')}>{l.active ? 'Deactivate' : 'Activate'}</button></td></tr>)}</tbody></table></div>}
      </Card>
    </div>
  );
}
