// Vibe Reach owner spec (28 Nov) §05/§12 screens that reuse existing APIs — no new backend:
//   Create hub (ad campaign / promote a post / app-install / lead form), Audiences (#313 saved audiences),
//   OneForm lead forms + inbox (#269 /lead-forms: builder, web link placement, responses triage, CSV export).
import { formName } from './optional';
import { useState } from 'react';
import { api, download, rupees, when, type Advertiser } from './api';
import { Empty, Field, FormError, Gate, useAction, useLoad } from './ui';
import { go } from './router';

import { formState } from './formState';
import { inviteResult, type InviteCounts, type InviteSent } from './formInvites';

export function CreateHub({ adv, forms }: { adv: Advertiser; forms: boolean }) {
  const tiles: [string, string, string][] = [
    ['/campaigns/new', 'Ad campaign', 'Sponsored post or profile on Glow feed, Explore, Flicks or Blinks. Quick or advanced setup.'],
    ['/compose', 'Post to Glow', 'An ordinary (organic) post from your business — no payment.'],
    ['/installs', 'App install campaign', 'Send people to your app store page; installs are reported only when verified.'],
    ...(forms ? [['/forms', 'Lead form', 'A consented enquiry form you can place in posts, groups, a web link or a QR code.'] as [string, string, string]] : []),
  ];
  return (
    <section data-mscreen="CreateHub" className="page">
      <h1>Create</h1>
      {adv.status !== 'verified' && <div className="notice">You can prepare drafts now. Paying and submitting wait until VibeLoop verifies your business.</div>}
      <div className="cards">{tiles.map(([to, t, d]) => <button key={to} className="card" style={{ textAlign: 'left' }} onClick={() => go(to)}><h2 style={{ marginTop: 0 }}>{t}</h2><p className="muted small">{d}</p></button>)}</div>
    </section>
  );
}

type Aud = { id: string; name: string; targeting: Record<string, unknown> };
export function Audiences() {
  const q = useLoad(() => api<Aud[]>('/business/audiences'), []);
  const a = useAction();
  return (
    <section data-mscreen="Audiences" className="page">
      <div className="page__head"><h1>Audiences</h1><button className="btn btn--primary" onClick={() => go('/campaigns/new')}>Build one in a campaign</button></div>
      <p className="muted">Saved targeting you can reuse. Based only on what people chose (interests, region, language) — never messages, health or other sensitive data, and never people under 18 for restricted categories.</p>
      <Gate q={q}>{rows => rows.length ? <div className="table-wrap"><table><thead><tr><th scope="col">Name</th><th scope="col">Targeting</th><th scope="col" /></tr></thead>
          <tbody>{rows.map(r => <tr key={r.id}><td>{r.name}</td><td className="small"><code>{JSON.stringify(r.targeting)}</code></td>
            <td><button className="btn btn--link" disabled={a.busy} onClick={() => { if (window.confirm(`Delete audience “${r.name}”?`)) a.run(async () => { await api(`/business/audiences/${r.id}`, { method: 'DELETE' }); q.reload(); }); }}>Delete</button></td></tr>)}</tbody></table></div>
          : <Empty title="No saved audiences">In the campaign wizard, set targeting and choose “Save as audience”.</Empty>}</Gate>
      <FormError err={a.err} />
    </section>
  );
}

// ---------------- OneForm lead forms (#269) ----------------
type Form = { join?: { kind: 'group' | 'town'; refId: string } | null; id: string; name: string; purpose: string; template: string; version: number; fields: string[]; status: string; responses?: number; expiresAt?: number | null; targetCount?: number | null; refused?: string | null };
type Resp = { id: string; version: number; source?: { kind: string } | string | null; answers: Record<string, string>; status: string; at: number; billing?: { billed: boolean; amount: number; reason: string } };
const TEMPLATES = ['custom', 'local_service', 'event_rsvp', 'community_interest', 'feedback', 'hiring', 'client_vendor', 'business_meeting', 'app_promotion'];
const STD = ['name', 'phone', 'email', 'city', 'state', 'pin'];

export function LeadForms() {
  const q = useLoad(() => api<Form[]>('/lead-forms'), []);
  const [open, setOpen] = useState<string | null>(null); const [creating, setCreating] = useState(false);
  if (q.error?.status === 403) return <section data-mscreen="LeadForms" className="page narrow"><h1>Lead forms</h1><Empty title="Lead forms are switched off">VibeLoop hasn't turned lead forms on for your account yet.</Empty></section>;
  return (
    <section data-mscreen="LeadForms" className="page">
      <div className="page__head"><h1>Lead forms</h1><button className="btn btn--primary" onClick={() => setCreating(!creating)}>{creating ? 'Close' : 'New form'}</button></div>
      <p className="muted">One form, placed anywhere — each person answers once, sees who gets their details and why, and gets a receipt. You only receive what they chose to share. No data is ever sold.</p>
      {creating && <FormBuilder done={() => { setCreating(false); q.reload(); }} />}
      <Gate q={q}>{forms => forms.length ? <div className="table-wrap"><table><thead><tr><th scope="col">Form</th><th scope="col">Status</th><th scope="col">Responses</th><th scope="col" /></tr></thead>
          <tbody>{forms.map(f => <tr key={f.id}><td><b>{f.name}</b><div className="muted small">{f.purpose} · v{f.version}</div></td><td>{(() => { const st = formState(f, Date.now()); return <><span className={`pill pill--${st.tone}`}>{st.label}</span>{st.why ? <div className="muted small">{st.why}</div> : null}</>; })()}</td><td>{f.responses ?? 0}</td>
            <td><button className="btn btn--link" onClick={() => setOpen(open === f.id ? null : f.id)}>{open === f.id ? 'Hide' : 'Open'}</button></td></tr>)}</tbody></table></div>
          : <Empty title="No forms yet">Create one to collect consented enquiries.</Empty>}</Gate>
      {open && <FormInbox key={open} id={open} />}
      {open && q.data?.find(f => f.id === open)?.join && <FormInvites key={`i${open}`} id={open} />}
    </section>
  );
}

function FormBuilder({ done }: { done: () => void }) {
  const [f, setF] = useState({ name: '', purpose: '', template: 'local_service', fields: ['name', 'phone'] as string[], consent: '', retentionDays: 90 });
  const a = useAction(); const hoods = useLoad(() => api<{ id: string; name: string }[]>('/towns?mine=true'), []); const [hood, setHood] = useState('');
  return (
    <form data-mscreen="FormBuilder" className="card" onSubmit={e => { e.preventDefault(); a.run(async () => { await api('/lead-forms', { method: 'POST', body: { ...f, join: hood ? { kind: 'town', refId: hood } : null, name: f.name.trim().length >= 2 ? f.name.trim() : formName(f.purpose) } }); done(); }); }}>
      <div className="grid2">
        <Field label="Form name" hint="Optional. Left empty, it's named after the purpose."><input value={f.name} onChange={e => setF({ ...f, name: e.target.value })} maxLength={80} /></Field>
        <Field label="Template"><select value={f.template} onChange={e => setF({ ...f, template: e.target.value })}>{TEMPLATES.map(t => <option key={t} value={t}>{t.replace(/_/g, ' ')}</option>)}</select></Field>
      </div>
      <Field label="Why you're asking (shown to people) *"><input value={f.purpose} onChange={e => setF({ ...f, purpose: e.target.value })} required minLength={5} maxLength={300} /></Field>
      <fieldset className="field"><legend className="field__label">Details to ask for (ask only what you need)</legend>
        {STD.map(x => <label key={x} className="check"><input type="checkbox" checked={f.fields.includes(x)} onChange={e => setF({ ...f, fields: e.target.checked ? [...f.fields, x] : f.fields.filter(y => y !== x) })} /> {x}</label>)}</fieldset>
      <Field label="Consent text *" hint="Name your business, the purpose and how long you keep answers."><textarea value={f.consent} onChange={e => setF({ ...f, consent: e.target.value })} required minLength={10} maxLength={500} rows={2} /></Field>
      <Field label="Keep answers for (days)"><input type="number" min={7} max={365} value={f.retentionDays} onChange={e => setF({ ...f, retentionDays: Number(e.target.value) || 90 })} /></Field>
      {!!hoods.data?.length && <Field label="Hood people can join" hint="Optional. People choose to join themselves. Later you can invite those who agreed to be contacted."><select value={hood} onChange={e => setHood(e.target.value)}><option value="">None</option>{hoods.data.map(h => <option key={h.id} value={h.id}>{h.name}</option>)}</select></Field>}
      <FormError err={a.err} /><button className="btn btn--primary" disabled={a.busy || !f.fields.length}>{a.busy ? 'Saving…' : 'Create form'}</button>
    </form>
  );
}

function FormInbox({ id }: { id: string }) {
  const q = useLoad(() => api<Resp[] | { responses: Resp[] }>(`/lead-forms/${id}/responses`).then(r => Array.isArray(r) ? r : r.responses ?? []), [id]);
  const a = useAction(); const [link, setLink] = useState<string | null>(null);
  const triage = (rid: string, status: string) => a.run(async () => { await api(`/lead-forms/${id}/responses/${rid}`, { method: 'PATCH', body: { status } }); q.reload(); });
  return (
    <div data-mscreen="FormInbox" className="card">
      <div className="row"><h2 style={{ margin: 0 }}>Responses</h2><span className="grow" />
        <button className="btn" disabled={a.busy} onClick={() => a.run(async () => { const p = await api<{ link: string }>(`/lead-forms/${id}/placements`, { method: 'POST', body: { kind: 'web' } }); setLink(p.link); })}>Get web link</button>
        <button className="btn" onClick={() => download(`/lead-forms/${id}/export.csv`, `lead-form-${id}.csv`).catch(() => undefined)}>Export CSV</button>
        <button className="btn btn--link" disabled={a.busy} onClick={() => { if (window.confirm('Close this form? People can no longer answer.')) a.run(async () => { await api(`/lead-forms/${id}/close`, { method: 'POST' }); }); }}>Close form</button></div>
      {link && <p className="small">Share this link: <code>{link}</code> (works without the app)</p>}
      <FormError err={a.err} />
      <Gate q={q}>{rs => rs.length ? <div className="table-wrap"><table><thead><tr><th scope="col">Received (IST)</th><th scope="col">Answers</th><th scope="col">Status</th><th scope="col">Charged</th></tr></thead>
        <tbody>{rs.map(r => <tr key={r.id}><td>{when(r.at)}</td><td>{Object.entries(r.answers).map(([k, v]) => <div key={k}><span className="muted">{k}:</span> {v}</div>)}</td>
          <td><select value={r.status} onChange={e => triage(r.id, e.target.value)} aria-label="Status">{['new', 'contacted', 'qualified', 'converted', 'invalid'].map(s => <option key={s} value={s}>{s}</option>)}</select></td><td>{r.billing ? (r.billing.billed ? <><b>{rupees(r.billing.amount)}</b><br /><span className="muted small">{r.billing.reason}</span></> : <span className="muted small">Not charged · {r.billing.reason}</span>) : '—'}</td></tr>)}</tbody></table></div>
        : <Empty title="No responses yet" />}</Gate>
    </div>
  );
}

/** Invite the people who answered to the form's group or Hood. Nobody is added unless they accept in the app. */
function FormInvites({ id }: { id: string }) {
  const q = useLoad(() => api<InviteCounts>(`/lead-forms/${id}/invites`), [id]); const a = useAction(); const [msg, setMsg] = useState('');
  return (
    <div data-mscreen="FormInvites" className="card">
      <h2 style={{ marginTop: 0 }}>Invitations</h2>
      <p className="muted small">Invites people who answered, use VibeLoop and agreed to be contacted. They join only if they accept. An invitation lasts 7 days.</p>
      <Gate q={q}>{c => <><p>{c.pending} waiting · {c.accepted} joined · {c.declined} declined · {c.expired} expired · {c.revoked} cancelled{c.failed ? ` · ${c.failed} couldn’t join` : ''}</p>
        <div className="row"><button className="btn btn--primary" disabled={a.busy} onClick={() => a.run(async () => { setMsg(''); setMsg(inviteResult(await api<InviteSent>(`/lead-forms/${id}/invites`, { method: 'POST', body: { all: true } }))); q.reload(); })}>Invite everyone who agreed</button>
          {c.pending > 0 && <button className="btn btn--link" disabled={a.busy} onClick={() => { if (window.confirm('Cancel all waiting invitations?')) a.run(async () => { setMsg(''); await api(`/lead-forms/${id}/invites`, { method: 'DELETE' }); q.reload(); }); }}>Cancel waiting invitations</button>}</div></>}</Gate>
      {msg && <p className="small" role="status">{msg}</p>}<FormError err={a.err} />
    </div>
  );
}
