/* Websites (§12, owner 28 Nov): one switch per website — user web app, public website, Ads Manager website. A website is shown
   to the public only when it is switched ON and has an address. GET /admin/web-properties, PUT /admin/web-properties/{key}
   {enabled?, url?, reason}. Needs config.read / config.write. Public profile/post pages have their own switches (Website Control). */
import { noted } from '../noted';
import { ask } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { SiteLook } from './SiteLook';

type Prop = { key: string; label: string; enabled: boolean; url: string | null; updatedBy: string | null; at: number | null;
  history: { enabled: boolean; url: string | null; updatedBy: string | null; at: number | null }[] };

const HELP: Record<string, string> = {
  webapp: 'The LoopVib app in a browser (Glow + Hush). Staging today: https://admin-staging.vibeloop.dendoadd.in/app/',
  landing: 'The public marketing website. Staging today: https://www-staging.vibeloop.dendoadd.in/',
  adsPortal: 'Ads Manager for businesses (Glow ads; Hush placements follow Ads switches). Staging today: https://admin-staging.vibeloop.dendoadd.in/ads/',
};

function Row({ p, reload }: { p: Prop; reload: () => void }) {
  const { Pill } = KIT;
  const [url, setUrl] = useState(p.url ?? ''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const save = async (body: { enabled?: boolean; url?: string | null }, what: string) => {
    const reason = await (body.enabled === false ? ask(`Why ${what}? (kept in the audit trail)`) : noted(what));      // closing a website still asks
    if (!reason || reason.trim().length < 5) { setMsg('A reason of at least 5 characters is needed'); return; }
    setBusy(true); setMsg(null);
    try { await api(`/admin/web-properties/${p.key}`, { method: 'PUT', body: { ...body, reason: reason.trim() } }); setMsg('Saved successfully.'); reload(); }
    catch (e: any) { setMsg(e?.message ?? 'Failed'); } finally { setBusy(false); }
  };
  const live = p.enabled && !!p.url; const dirty = (url.trim() || null) !== (p.url ?? null);
  return <tr>
    <td><b>{p.label}</b><br /><small className="muted">{HELP[p.key]}</small></td>
    <td>{live ? <Pill tone="mint">Public</Pill> : p.enabled ? <Pill tone="amber">On, no address</Pill> : <Pill tone="gray">Hidden</Pill>}</td>
    <td><input aria-label={`${p.label} address`} placeholder="https://…" value={url} onChange={e => setUrl(e.target.value)} style={{ width: 300 }} />
      <button className="btn sm ghost" disabled={busy || !dirty} onClick={() => save({ url: url.trim() || null }, `change the ${p.label} address`)}>Save address</button></td>
    <td className="r">
      <label className="row" style={{ gap: 6, justifyContent: 'flex-end' }}>
        <input type="checkbox" role="switch" aria-label={`${p.label} on or off`} checked={p.enabled} disabled={busy || (!p.enabled && !p.url)}
          onChange={() => save({ enabled: !p.enabled }, `switch the ${p.label} ${p.enabled ? 'OFF' : 'ON'}`)} />
        {p.enabled ? 'ON' : 'OFF'}
      </label>
      {!p.url && <small className="muted">Add the address first</small>}
      {msg && <small className="muted"> {msg}</small>}
      {p.updatedBy && <div><small className="muted">Last change {p.updatedBy} · {p.at ? new Date(p.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) : ''}</small></div>}
    </td>
  </tr>;
}

export function WebPropertiesPage() {
  const { Gate, Card } = KIT;
  const r = useApi<Prop[]>('/admin/web-properties');
  return <><Card title="Websites">
    <p className="note">Each website stays hidden from everyone until you switch it <b>ON</b> and give its <b>address</b> (https, a real domain you own).
      Switching OFF hides it at once — visitors get “not found”. Every change needs a reason and is recorded in Change history.
      The admin console itself is never hidden. Public profile and post pages are controlled in Website Control.</p>
    <Gate rs={[r]}>{() => <table><thead><tr><th>Website</th><th>Status</th><th>Address</th><th className="r">Switch</th></tr></thead>
      <tbody>{r.data!.map(p => <Row key={p.key + (p.at ?? '')} p={p} reload={r.reload} />)}</tbody></table>}</Gate>
  </Card><SiteLook /></>;
}
