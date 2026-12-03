/* Ads Desk (#73 admin side): verify advertisers, review campaigns and creatives, and see ad revenue at a glance.
   Credit lines go through maker-checker (a 202 shows "Sent for approval" via api()). Sandbox money on staging. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, API_URL } from '../api';

type Adv = { id: string; businessName: string; legalName: string; email: string; category: string; website: string; taxId: string; status: string; reviewNote: string; wallet: number; at: number };
type Cmp = { id: string; name: string; advertiser: string; objective: string; status: string; budget: number; spent: number; impressions: number; clicks: number; ctr: number | null; placements: string[]; targeting: Record<string, unknown>; creative: Record<string, string>; startAt: number; endAt: number; reviewNote: string;
  seen?: string | null; post?: { text: string; media: string | null } | null; assignee?: string | null; firstApproval?: string | null };
type Cr = { id: string; campaign: string; advertiser: string; format: string; title: string; body: string; cta: string; url: string; media: { url: string; kind: string }[]; status?: string; targeting: Record<string, unknown> };
const inr = (p?: number | null) => `₹${((p ?? 0) / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const day = (t?: number) => (t ? new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata',  day: 'numeric', month: 'short' }) : '—');
const sandbox = /staging|localhost|127\.0\.0\.1/.test(API_URL);

export function AdsDesk() {
  const { Card, Pill, Kpi } = KIT;
  const [tab, setTab] = useState<'campaigns' | 'creatives' | 'advertisers'>('campaigns');
  const [cst, setCst] = useState('pending'); const [ast, setAst] = useState('pending');
  const cmps = useApi<Cmp[]>(`/admin/ad-review/queue?view=${cst}`);
  const all = useApi<Cmp[]>('/admin/ad-campaigns');
  const crs = useApi<{ creatives: Cr[] }>(tab === 'creatives' ? '/admin/ad-review/creatives' : null);
  const advs = useApi<Adv[]>(tab === 'advertisers' ? `/admin/advertisers${ast !== 'all' ? `?status=${ast}` : ''}` : null);
  const [note, setNote] = useState<Record<string, string>>({}); const [busy, setBusy] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const run = async (id: string, fn: () => Promise<unknown>, done: string, reload: () => void) => { setBusy(id); setMsg(null); try { await fn(); setMsg(done); reload(); all.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(null); } };
  const totals = (all.data ?? []).reduce((a, c) => ({ spend: a.spend + (c.spent ?? 0), imp: a.imp + (c.impressions ?? 0), clicks: a.clicks + (c.clicks ?? 0), live: a.live + (c.status === 'active' ? 1 : 0), pending: a.pending + (c.status === 'pending' ? 1 : 0) }), { spend: 0, imp: 0, clicks: 0, live: 0, pending: 0 });
  const noteBox = (id: string) => <input aria-label="Note" placeholder="Note (needed to reject)" value={note[id] ?? ''} onChange={e => setNote(n => ({ ...n, [id]: e.target.value }))} style={{ minWidth: 160 }} />;
  const needNote = (id: string) => (note[id] ?? '').trim().length < 3;
  return (
    <div className="grid">
      <Card title="Ads revenue" extra={sandbox ? <Pill tone="amber">SANDBOX · test money</Pill> : null}>
        <div className="kpis">
          <Kpi label="Ad spend (all campaigns)" value={inr(totals.spend)} />
          <Kpi label="Impressions" value={totals.imp.toLocaleString('en-IN')} />
          <Kpi label="Clicks" value={totals.clicks.toLocaleString('en-IN')} sub={totals.imp ? `CTR ${((100 * totals.clicks) / totals.imp).toFixed(2)}%` : undefined} />
          <Kpi label="eCPM" value={totals.imp ? inr((totals.spend * 1000) / totals.imp) : '—'} />
          <Kpi label="Live / waiting" value={`${totals.live} / ${totals.pending}`} />
        </div>
        <p className="muted small">Spend is recognised as revenue when delivered (not at top-up). Monthly invoices: Finance → Refund Desk / invoices run.</p>
      </Card>
      <Card title="Review" extra={<div className="row">{(['campaigns', 'creatives', 'advertisers'] as const).map(t => <button key={t} className={'btn sm ' + (tab === t ? 'prism' : 'ghost')} onClick={() => setTab(t)}>{t}</button>)}</div>}>
        {msg ? <p className="small">{msg}</p> : null}
        {tab === 'campaigns' ? (<>
          <div className="row mt">{['pending', 'active', 'approved', 'paused', 'changes', 'rejected', 'held', 'mine', 'archived', 'all'].map(s => <button key={s} className={'btn sm ' + (cst === s ? 'prism' : 'ghost')} onClick={() => setCst(s)}>{s}</button>)}</div>
          {cmps.error ? <p className="muted">{cmps.error}</p> : !cmps.data?.length ? <p className="muted">Nothing here.</p> : (
            <table className="mt"><thead><tr><th>Campaign</th><th>Creative</th><th>Audience · placements</th><th>Budget</th><th>Delivery</th><th /></tr></thead>
              <tbody>{cmps.data.map(c => (
                <tr key={c.id}>
                  <td><b>{c.name}</b><div className="small muted">{c.advertiser} · {c.objective} · {day(c.startAt)}–{day(c.endAt)}</div><Pill tone={['active', 'approved'].includes(c.status) ? 'green' : c.status === 'pending' ? 'amber' : 'red'}>{c.status}</Pill>{c.assignee ? <div className="small">Assigned to {c.assignee}</div> : null}{c.firstApproval ? <div className="small">First approval: {c.firstApproval}. A second person is needed.</div> : null}</td>
                  <td style={{ maxWidth: 260 }}><b>{c.creative?.title}</b><div className="small">{c.creative?.body}</div>{c.creative?.url ? <div className="small muted">{c.creative.url}</div> : null}{c.post ? <div className="small muted">Post: {c.post.text}</div> : null}</td>
                  <td className="small">{JSON.stringify(c.targeting ?? {})}<br />{(c.placements ?? []).join(', ')}</td>
                  <td>{inr(c.spent)} / {inr(c.budget)}</td>
                  <td className="small">{c.impressions} imp · {c.clicks} clicks{c.ctr != null ? ` · ${(c.ctr * 100).toFixed(2)}%` : ''}</td>
                  <td><div className="row" style={{ gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
                    {c.status === 'pending' ? <>{noteBox(c.id)}
                      <button className="btn sm prism" disabled={busy === c.id} onClick={() => run(c.id, () => api(`/admin/campaigns/${c.id}/review`, { method: 'POST', body: { action: 'approve', note: note[c.id] ?? '', seen: c.seen } }), c.firstApproval ? 'Second approval given' : 'Approval saved', cmps.reload)}>Approve</button>
                      <button className="btn sm ghost" disabled={busy === c.id || needNote(c.id)} onClick={() => run(c.id, () => api(`/admin/campaigns/${c.id}/review`, { method: 'POST', body: { action: 'request_changes', note: note[c.id] } }), 'Changes requested', cmps.reload)}>Request changes</button>
                      <button className="btn sm ghost" disabled={busy === c.id || needNote(c.id)} onClick={() => run(c.id, () => api(`/admin/campaigns/${c.id}/review`, { method: 'POST', body: { action: 'reject', note: note[c.id] } }), 'Rejected', cmps.reload)}>Reject</button></> : null}
                    {['approved', 'active'].includes(c.status) ? <button className="btn sm ghost" disabled={busy === c.id} onClick={() => run(c.id, () => api(`/admin/campaigns/${c.id}/review`, { method: 'POST', body: { action: 'pause' } }), 'Paused', cmps.reload)}>Pause</button> : null}
                    {c.status === 'paused' ? <button className="btn sm prism" disabled={busy === c.id} onClick={() => run(c.id, () => api(`/admin/campaigns/${c.id}/review`, { method: 'POST', body: { action: 'resume' } }), 'Resumed', cmps.reload)}>Resume</button> : null}
                    {['pending', 'approved', 'active'].includes(c.status) ? <>{c.status !== 'pending' ? noteBox(c.id) : null}<button className="btn sm ghost" disabled={busy === c.id || (note[c.id] ?? '').trim().length < 5} onClick={() => run(c.id, () => api(`/admin/campaigns/${c.id}/hold`, { method: 'POST', body: { code: 'other', reason: note[c.id] } }), 'On hold', cmps.reload)}>Hold</button></> : null}
                    {c.assignee ? null : <button className="btn sm ghost" disabled={busy === c.id} onClick={() => run(c.id, () => api(`/admin/campaigns/${c.id}/assign`, { method: 'POST', body: {} }), 'Assigned to you', cmps.reload)}>Take it</button>}
                  </div></td>
                </tr>))}</tbody></table>)}
        </>) : tab === 'creatives' ? (
          crs.error ? <p className="muted">{crs.error}</p> : !crs.data?.creatives.length ? <p className="muted">No creatives waiting.</p> : (
            <table className="mt"><thead><tr><th>Creative</th><th>Media</th><th>Campaign</th><th /></tr></thead>
              <tbody>{crs.data.creatives.map(x => (
                <tr key={x.id}>
                  <td style={{ maxWidth: 280 }}><b>{x.title}</b> <Pill tone="amber">{x.format}</Pill><div className="small">{x.body}</div><div className="small muted">{x.cta} → {x.url}</div></td>
                  <td>{x.media.slice(0, 3).map(m => m.kind === 'image' ? <img key={m.url} src={m.url.startsWith('/') ? API_URL + m.url : m.url} alt="" style={{ width: 64, height: 64, objectFit: 'cover', borderRadius: 8, marginRight: 4 }} /> : <span key={m.url} className="pill">video</span>)}</td>
                  <td className="small">{x.advertiser}<br />{x.campaign}<br />{JSON.stringify(x.targeting ?? {})}</td>
                  <td><div className="row" style={{ gap: 6, alignItems: 'center' }}>{noteBox(x.id)}
                    <button className="btn sm prism" disabled={busy === x.id} onClick={() => run(x.id, () => api(`/admin/ads/creatives/${x.id}/review`, { method: 'POST', body: { action: 'approve', note: note[x.id] ?? '' } }), 'Creative approved', crs.reload)}>Approve</button>
                    <button className="btn sm ghost" disabled={busy === x.id || needNote(x.id)} onClick={() => run(x.id, () => api(`/admin/ads/creatives/${x.id}/review`, { method: 'POST', body: { action: 'reject', note: note[x.id] } }), 'Creative rejected', crs.reload)}>Reject</button></div></td>
                </tr>))}</tbody></table>)
        ) : (<>
          <div className="row mt">{['pending', 'verified', 'rejected', 'suspended', 'all'].map(s => <button key={s} className={'btn sm ' + (ast === s ? 'prism' : 'ghost')} onClick={() => setAst(s)}>{s}</button>)}</div>
          {advs.error ? <p className="muted">{advs.error}</p> : !advs.data?.length ? <p className="muted">Nothing here.</p> : (
            <table className="mt"><thead><tr><th>Business</th><th>Details</th><th>Wallet</th><th>Status</th><th /></tr></thead>
              <tbody>{advs.data.map(a => (
                <tr key={a.id}>
                  <td><b>{a.businessName}</b><div className="small muted">{a.legalName} · {a.category}</div></td>
                  <td className="small">{a.email}<br />{a.website}{a.taxId ? <><br />Tax id {a.taxId}</> : null}</td>
                  <td>{inr(a.wallet)}</td>
                  <td><Pill tone={a.status === 'verified' ? 'green' : a.status === 'pending' ? 'amber' : 'red'}>{a.status}</Pill>{a.reviewNote ? <div className="small muted">{a.reviewNote}</div> : null}</td>
                  <td><div className="row" style={{ gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>{noteBox(a.id)}
                    {a.status !== 'verified' ? <button className="btn sm prism" disabled={busy === a.id} onClick={() => run(a.id, () => api(`/admin/advertisers/${a.id}/verify`, { method: 'POST', body: { status: 'verified', note: note[a.id] ?? '' } }), 'Verified', advs.reload)}>Verify</button> : null}
                    {a.status === 'pending' ? <button className="btn sm ghost" disabled={busy === a.id || needNote(a.id)} onClick={() => run(a.id, () => api(`/admin/advertisers/${a.id}/verify`, { method: 'POST', body: { status: 'rejected', note: note[a.id] } }), 'Rejected', advs.reload)}>Reject</button> : null}
                    {a.status === 'verified' ? <button className="btn sm ghost" disabled={busy === a.id || needNote(a.id)} onClick={() => run(a.id, () => api(`/admin/advertisers/${a.id}/verify`, { method: 'POST', body: { status: 'suspended', note: note[a.id] } }), 'Suspended (live campaigns paused)', advs.reload)}>Suspend</button> : null}
                  </div></td>
                </tr>))}</tbody></table>)}
        </>)}
      </Card>
    </div>
  );
}
