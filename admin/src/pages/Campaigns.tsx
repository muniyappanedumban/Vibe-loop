/* ADMIN-7 Notification campaigns (marketing perm). Draft → another marketing staff member approves → sent now or at the
   scheduled time. Segments: countries, states, teens (off by default), creators. Max one campaign per user per day.
   GET/POST /admin/campaigns, /preview, /{id}/approve, /{id}/cancel — all audited server-side. */
import { useState } from 'react';
import { KIT } from '../App';
import { sure } from '../Ask';
import { istToMs } from '../schedules';
import { api, useApi } from '../api';
import { CampaignReport } from './PushReport';

type Camp = { id: string; title: string; body: string; status: string; push: boolean; segment: { countries: string[]; states: string[]; includeTeens: boolean; audience: string };
  sendAt: number | null; createdBy: string; approvedBy: string | null; sentAt: number | null; targeted: number; opened: number; mine: boolean };
const when = (t: number | null) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata',  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—');
const list = (s: string) => s.split(',').map(x => x.trim().toUpperCase()).filter(Boolean);

export function Campaigns() {
  const { Card, Pill } = KIT;
  const rows = useApi<Camp[]>('/admin/campaigns');
  const [f, setF] = useState({ title: '', body: '', route: '', countries: '', states: '', includeTeens: false, creators: false, push: false, sendAt: '' });
  const [msg, setMsg] = useState<string | null>(null); const [open, setOpen] = useState('');
  const seg = () => ({ countries: list(f.countries), states: list(f.states), includeTeens: f.includeTeens, audience: f.creators ? 'creators' : 'all' });
  const go = async (fn: () => Promise<string>) => { try { setMsg(await fn()); rows.reload(); } catch (e) { setMsg((e as Error).message); } };
  return (
    <div className="grid">
      <Card title="New campaign">
        {msg ? <p className="small">{msg}</p> : null}
        <div className="grid">
          <input aria-label="Title" placeholder="Title" value={f.title} onChange={e => setF({ ...f, title: e.target.value })} />
          <textarea aria-label="Message" placeholder="Message" rows={3} value={f.body} onChange={e => setF({ ...f, body: e.target.value })} />
          <div className="row">
            <input aria-label="Countries (IN, AE)" placeholder="Countries (IN, AE)" value={f.countries} onChange={e => setF({ ...f, countries: e.target.value })} />
            <input aria-label="States (TN, KA)" placeholder="States (TN, KA)" value={f.states} onChange={e => setF({ ...f, states: e.target.value })} />
            <input aria-label="Open screen (optional)" placeholder="Open screen (optional)" value={f.route} onChange={e => setF({ ...f, route: e.target.value })} />
            <input type="datetime-local" aria-label="Send at (India time)" title="Send at (India time). Empty: as soon as it is approved" value={f.sendAt} onChange={e => setF({ ...f, sendAt: e.target.value })} />
          </div>
          <div className="row small">
            <label><input type="checkbox" checked={f.push} onChange={e => setF({ ...f, push: e.target.checked })} /> Also send push</label>
            <label><input type="checkbox" checked={f.creators} onChange={e => setF({ ...f, creators: e.target.checked })} /> Creators only</label>
            <label><input type="checkbox" checked={f.includeTeens} onChange={e => setF({ ...f, includeTeens: e.target.checked })} /> Include teens</label>
          </div>
          <div className="row">
            <button className="btn sm ghost" onClick={() => go(async () => { const r = await api<{ audience: number; orMore?: boolean }>('/admin/campaigns/preview', { method: 'POST', body: seg() }); return `Would reach ${r.orMore ? 'at least ' : ''}${r.audience} people`; })}>Preview audience</button>
            <button className="btn sm prism" disabled={f.title.trim().length < 3 || f.body.trim().length < 3} onClick={() => go(async () => {
              await api('/admin/campaigns', { method: 'POST', body: { title: f.title, body: f.body, route: f.route.trim() || null, segment: seg(), push: f.push, sendAt: istToMs(f.sendAt) } });
              return 'Draft saved — another marketing staff member must approve it'; })}>Save draft</button>
          </div>
        </div>
      </Card>
      <Card title="Campaigns">
        {!rows.data ? <p className="muted">{rows.error ?? 'Loading…'}</p> : !rows.data.length ? <p className="muted">No campaigns yet.</p> : (
          <table><thead><tr><th>Campaign</th><th>Segment</th><th>Status</th><th>Reach</th><th /></tr></thead>
            <tbody>{rows.data.map(c => (
              <tr key={c.id}><td><b>{c.title}</b>{c.push ? <Pill tone="amber">push</Pill> : null}<div className="small muted">{c.body}</div><div className="small muted">by {c.createdBy}{c.mine ? ' (you)' : ''}</div></td>
                <td className="small">{[c.segment.countries.join(' '), c.segment.states.join(' '), c.segment.audience === 'creators' ? 'creators' : '', c.segment.includeTeens ? '+teens' : ''].filter(Boolean).join(' · ') || 'everyone'}</td>
                <td><Pill tone={c.status === 'sent' ? 'green' : c.status === 'cancelled' ? 'red' : 'amber'}>{c.status}</Pill><div className="small muted">{c.sentAt ? when(c.sentAt) : c.sendAt ? `at ${when(c.sendAt)}` : ''}{c.approvedBy ? ` · ok ${c.approvedBy}` : ''}</div></td>
                <td>{c.status === 'sent' ? `${c.targeted} · ${c.opened} opened` : c.targeted ? `${c.targeted} so far` : '—'}{c.targeted ? <div><button className="btn sm ghost" aria-expanded={open === c.id} onClick={() => setOpen(open === c.id ? '' : c.id)}>Delivery report</button></div> : null}{open === c.id ? <CampaignReport id={c.id} /> : null}</td>
                <td>{c.status === 'draft' && !c.mine ? <button className="btn sm prism" onClick={async () => await sure(`Approve “${c.title}”? It is sent ${c.sendAt ? `at ${when(c.sendAt)}` : 'now'}${c.push ? ', also as a phone notification' : ''}. A sent message can’t be taken back.`) && go(async () => { await api(`/admin/campaigns/${c.id}/approve`, { method: 'POST' }); return 'Approved'; })}>Approve</button> : null}
                  {['draft', 'scheduled', 'sending'].includes(c.status) ? <button className="btn sm ghost" onClick={async () => await sure(`${c.status === 'sending' ? 'Stop sending' : 'Cancel'} “${c.title}”? It can’t be started again.`) && go(async () => { await api(`/admin/campaigns/${c.id}/cancel`, { method: 'POST' }); return 'Cancelled'; })}>{c.status === 'sending' ? 'Stop sending' : 'Cancel'}</button> : null}</td></tr>))}</tbody></table>)}
      </Card>
    </div>
  );
}
