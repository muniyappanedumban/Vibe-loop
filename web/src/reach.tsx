// Vibe Reach owner spec (28 Nov) §05/§12 screens that reuse existing APIs — no new backend:
//   Create hub (ad campaign / promote a post / app-install / lead form), Audiences (#313 saved audiences),
//   OneForm lead forms + inbox (#269 /lead-forms: builder, web link placement, responses triage, CSV export).
import { FormCounts, LeadMore, LeadStep, LeadTools, OpenTasks, type LeadExtras } from './leadTools';
import { formName } from './optional';
import { useState } from 'react';
import { api, API_URL, ApiError, download, fromIstInput, rupees, toIstInput, when, type Advertiser } from './api';
import { CopyButton, Empty, Field, FormError, Gate, useAction, useLoad } from './ui';
import { go } from './router';

import { formState } from './formState';
import { ask } from './ask';
import { useKept } from './kept';
import { countText, entries, sha256, type CList } from './customerListModel';

export function CreateHub({ adv, forms }: { adv: Advertiser; forms: boolean }) {
  const tiles: [string, string, string][] = [
    ['/campaigns/new', 'Ad campaign', 'Sponsored post or profile on Glow feed, Explore, short videos or stories. Quick or advanced setup.'],
    ['/compose', 'Post to Glow', 'An ordinary (organic) post from your business — no payment.'],
    ['/installs', 'App install campaign', 'Send people to your app store page; installs are reported only when verified.'],
    ...(forms ? [['/forms', 'Lead form', 'A consented enquiry form you can place in posts, groups, a web link or a QR code.'] as [string, string, string]] : []),
  ];
  return (
    <section data-mscreen="CreateHub" className="page">
      <h1>Create</h1>
      {adv.status !== 'verified' && <div className="notice">You can prepare drafts now. Paying and submitting wait until LoopVib verifies your business.</div>}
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
            <td><button className="btn btn--link" disabled={a.busy} onClick={async () => { if (await ask(`Delete audience “${r.name}”?`, 'Delete')) a.run(async () => { await api(`/business/audiences/${r.id}`, { method: 'DELETE' }); q.reload(); }); }}>Delete</button></td></tr>)}</tbody></table></div>
          : <Empty title="No saved audiences">In the campaign wizard, set targeting and choose “Save as audience”.</Empty>}</Gate>
      <FormError err={a.err} />
      <CustomerLists />
    </section>
  );
}

/** features.adsCustomerList (OFF): the server answers 404 while it is off and the part stays hidden. Scrambled here; only counts come back. */
function CustomerLists() {
  const q = useLoad(() => api<{ lists: CList[] }>('/business/audience-lists').catch(e => { if (e instanceof ApiError && e.status === 404) return null; throw e; }), []);
  const a = useAction(); const [name, setName] = useState(''); const [text, setText] = useState(''); const [agreed, setAgreed] = useState(false);
  if (q.data === null) return null;
  const got = entries(text);
  return <div className="card" style={{ marginTop: 16 }}>
    <h2>Customer lists</h2>
    <p className="muted">Paste phone numbers or e-mails of customers who agreed to hear from you. They are scrambled in this browser before sending; we keep only the people who match, show you a count and never names, and delete the list on its own.</p>
    <Field label="List name"><input value={name} maxLength={60} onChange={e => setName(e.target.value)} /></Field>
    <Field label="Phones or e-mails, one per line"><textarea rows={5} value={text} onChange={e => setText(e.target.value)} /></Field>
    <p className="small muted">{got.ok.length} ready{got.bad ? `, ${got.bad} skipped (not a phone or e-mail)` : ''}</p>
    <label className="small"><input type="checkbox" checked={agreed} onChange={e => setAgreed(e.target.checked)} /> These customers agreed to hear from my business</label>
    <div><button className="btn btn--primary" disabled={a.busy || !agreed || !name.trim() || !got.ok.length} onClick={() => a.run(async () => {
      const hashes = await Promise.all(got.ok.map(sha256));
      await api('/business/audience-lists', { method: 'POST', body: { name: name.trim(), hashes, consent: true } }); setText(''); setName(''); setAgreed(false); q.reload(); })}>Upload scrambled list</button></div>
    <Gate q={q}>{d => d && d.lists.length ? <div className="table-wrap"><table><thead><tr><th scope="col">Name</th><th scope="col">People</th><th scope="col">Deletes on</th><th scope="col" /></tr></thead>
      <tbody>{d.lists.map(l => <tr key={l.id}><td>{l.name}</td><td>{countText(l)}</td><td>{when(l.deletesAt)}</td>
        <td><button className="btn btn--link" disabled={a.busy} onClick={async () => { if (await ask(`Delete list “${l.name}”?`, 'Delete')) a.run(async () => { await api(`/business/audience-lists/${l.id}`, { method: 'DELETE' }); q.reload(); }); }}>Delete</button></td></tr>)}</tbody></table></div>
      : <Empty title="No customer lists">Upload one above.</Empty>}</Gate>
  </div>;
}

// ---------------- OneForm lead forms (#269) ----------------
type Form = { id: string; name: string; purpose: string; template: string; version: number; fields: string[]; status: string; responses?: number; expiresAt?: number | null; targetCount?: number | null; refused?: string | null; join?: Join | null };
type Join = { kind: 'group' | 'town'; refId: string; title?: string };
type Resp = { id: string; version: number; source?: { kind: string } | string | null; answers: Record<string, string>; status: string; at: number; followUpAt?: number | null; billing?: { billed: boolean; amount: number; reason: string } };
const TEMPLATES = ['custom', 'local_service', 'event_rsvp', 'community_interest', 'feedback', 'hiring', 'client_vendor', 'business_meeting', 'app_promotion'];
const STD = ['name', 'phone', 'email', 'city', 'state', 'pin'];

export function LeadForms({ ideas = false }: { ideas?: boolean }) {
  const q = useLoad(() => api<Form[]>('/lead-forms'), []);
  const [open, setOpen] = useState<string | null>(null); const [creating, setCreating] = useState(false);
  if (q.error?.status === 403) return <section data-mscreen="LeadForms" className="page narrow"><h1>Lead forms</h1><Empty title="Lead forms are switched off">LoopVib hasn't turned lead forms on for your account yet.</Empty></section>;
  return (
    <section data-mscreen="LeadForms" className="page">
      <div className="page__head"><h1>Lead forms</h1><button className="btn btn--primary" onClick={() => setCreating(!creating)}>{creating ? 'Close' : 'New form'}</button></div>
      <p className="muted">One form, placed anywhere — each person answers once, sees who gets their details and why, and gets a receipt. You only receive what they chose to share. No data is ever sold.</p>
      {creating && <FormBuilder canIdeas={ideas} done={() => { setCreating(false); q.reload(); }} />}
      <OpenTasks show={setOpen} />
      <Gate q={q}>{forms => forms.length ? <div className="table-wrap"><table><thead><tr><th scope="col">Form</th><th scope="col">Status</th><th scope="col">Responses</th><th scope="col" /></tr></thead>
          <tbody>{forms.map(f => <tr key={f.id}><td><b>{f.name}</b><div className="muted small">{f.purpose} · v{f.version}</div></td><td>{(() => { const st = formState(f, Date.now()); return <><span className={`pill pill--${st.tone}`}>{st.label}</span>{st.why ? <div className="muted small">{st.why}</div> : null}</>; })()}</td><td>{f.responses ?? 0}</td>
            <td><button className="btn btn--link" onClick={() => setOpen(open === f.id ? null : f.id)}>{open === f.id ? 'Hide' : 'Open'}</button></td></tr>)}</tbody></table></div>
          : <Empty title="No forms yet">Create one to collect consented enquiries.</Empty>}</Gate>
      {open && <FormInbox key={open} id={open} />}
      {open && <FormGroup key={`g${open}`} id={open} join={q.data?.find(f => f.id === open)?.join ?? null} changed={q.reload} />}
    </section>
  );
}

const SKIPPED: Record<string, string> = { already_member: 'already members', blocked: 'can’t be invited', no_account: 'without an account', no_consent: 'didn’t agree to be contacted', duplicate: 'invited before', over_limit: 'over the limit for one go', full: 'no room left' };
/** The group or Hood a form leads to, and invitations to people who answered. Nobody is added without accepting. */
function FormGroup({ id, join, changed }: { id: string; join: Join | null; changed: () => void }) {
  const t = useLoad(() => api<Join[]>('/lead-forms/join-targets'), []); const [done, setDone] = useState<string | null>(null); const a = useAction();
  const n = useLoad(() => api<Record<string, number>>(`/lead-forms/${id}/invites`), [id]);
  const val = (j: Join | null) => j ? `${j.kind}:${j.refId}` : '';
  const set = (v: string) => a.run(async () => { const i = v.indexOf(':'); await api(`/lead-forms/${id}/join`, { method: 'PUT', body: { join: v ? { kind: v.slice(0, i), refId: v.slice(i + 1) } : null } }); setDone(null); changed(); });
  const [off, setOff] = useState(false);   // features.leadChat: the server answers 404 while it is off, and the button goes away
  const makeGroup = () => a.run(async () => {
    try { const r = await api<{ cap: number }>(`/lead-forms/${id}/auto-group`, { method: 'POST' }); setDone(`Group made · up to ${r.cap.toLocaleString('en-IN')} people`); t.reload(); changed(); }
    catch (e) { if (e instanceof ApiError && e.status === 404) { setOff(true); return; } throw e; } });
  const invite = () => a.run(async () => { const r = await api<{ queued: number; skipped: Record<string, number> }>(`/lead-forms/${id}/invites`, { method: 'POST', body: { all: true } });
    setDone([`${r.queued} invited`, ...Object.entries(r.skipped).filter(([, k]) => k).map(([w, k]) => `${k} ${SKIPPED[w] ?? w}`)].join(' · ')); n.reload(); });
  return (
    <div data-mscreen="FormGroup" className="card"><h2>Group</h2>
      <Gate q={t}>{ts => <Field label="People who answer can join" hint={ts.length ? 'Each person chooses. Nobody is added without agreeing.' : 'You don’t run a group yet.'}><select value={val(join)} disabled={a.busy} onChange={e => set(e.target.value)}><option value="">No group</option>
        {join && !ts.some(x => val(x) === val(join)) ? <option value={val(join)}>A group you no longer run</option> : null}{ts.map(x => <option key={val(x)} value={val(x)}>{x.title}</option>)}</select></Field>}</Gate>
      {join || n.data?.pending ? <div className="row">{join ? <button className="btn" disabled={a.busy} onClick={async () => { if (await ask('Invite everybody who answered this form and agreed to be contacted?', 'Invite')) invite(); }}>Invite people who answered</button> : null}
        {n.data?.pending ? <button className="btn btn--link" disabled={a.busy} onClick={() => a.run(async () => { await api(`/lead-forms/${id}/invites`, { method: 'DELETE' }); setDone(null); n.reload(); })}>Take back open invitations</button> : null}
        {n.data ? <span className="muted small">{`${n.data.pending ?? 0} waiting · ${n.data.accepted ?? 0} accepted · ${n.data.declined ?? 0} declined`}</span> : null}</div> : null}
      {!join && !off ? <div className="row"><button className="btn btn--link" disabled={a.busy} onClick={makeGroup}>Make a Hush group for this form</button><span className="muted small">You run it; people who answer join only if they agree.</span></div> : null}
      {done ? <p className="small" role="status">{done}</p> : null}<FormError err={a.err} />
    </div>
  );
}

type FormQ = { id: string; label: string; type: string; options: string[]; required: boolean };
function FormBuilder({ done, canIdeas }: { done: () => void; canIdeas: boolean }) {
  const [f, setF] = useState({ name: '', purpose: '', template: 'local_service', fields: ['name', 'phone'] as string[], consent: '', retentionDays: 90, questions: [] as FormQ[] });
  const [ideas, setIdeas] = useState<FormQ[] | null>(null); const asked = f.questions ?? [];      // a draft kept before this had no questions
  const suggest = () => a.run(async () => setIdeas((await api<{ questions: FormQ[] }>('/rji/lead-forms/ideas', { method: 'POST', body: { template: f.template, purpose: f.purpose } })).questions));
  const [join, setJoin] = useState(''); const a = useAction(); const [kept, sent] = useKept('leadform', f, setF);
  // #347: people who answer may tick a separate box to join one of YOUR Hush groups or Towns (admin caps members per group).
  const places = useLoad(() => api<Join[]>('/lead-forms/join-targets').then(ts => ts.map(x => ({ v: `${x.kind}:${x.refId}`, label: x.title ?? 'Your group' }))).catch(() => []), []);
  return (
    <form data-mscreen="FormBuilder" className="card" onSubmit={e => { e.preventDefault(); a.run(async () => { const i = join.indexOf(':'); const kind = join.slice(0, i), refId = join.slice(i + 1); await api('/lead-forms', { method: 'POST', body: { ...f, name: f.name.trim().length >= 2 ? f.name.trim() : formName(f.purpose), ...(join ? { join: { kind, refId } } : {}) } }); sent(); done(); }); }}>{kept}
      <div className="grid2">
        <Field label="Form name" hint="Optional. Left empty, it's named after the purpose."><input value={f.name} onChange={e => setF({ ...f, name: e.target.value })} maxLength={80} /></Field>
        <Field label="Template"><select value={f.template} onChange={e => setF({ ...f, template: e.target.value })}>{TEMPLATES.map(t => <option key={t} value={t}>{t.replace(/_/g, ' ')}</option>)}</select></Field>
      </div>
      <Field label="Why you're asking (shown to people) *"><input value={f.purpose} onChange={e => setF({ ...f, purpose: e.target.value })} required minLength={5} maxLength={300} /></Field>
      <fieldset className="field"><legend className="field__label">Details to ask for (ask only what you need)</legend>
        {STD.map(x => <label key={x} className="check"><input type="checkbox" checked={f.fields.includes(x)} onChange={e => setF({ ...f, fields: e.target.checked ? [...f.fields, x] : f.fields.filter(y => y !== x) })} /> {x}</label>)}</fieldset>
      {asked.length || canIdeas ? <fieldset className="field"><legend className="field__label">Your own questions (up to 10)</legend>
        {[...asked, ...(ideas ?? []).filter(q => !asked.some(x => x.id === q.id))].map(q => { const on = asked.some(x => x.id === q.id);
          return <label key={q.id} className="check"><input type="checkbox" checked={on} disabled={!on && asked.length >= 10} onChange={() => setF({ ...f, questions: on ? asked.filter(x => x.id !== q.id) : [...asked, q] })} /> {q.label}{q.options.length ? <span className="muted small"> ({q.options.join(', ')})</span> : null}</label>; })}
        {canIdeas ? <button type="button" className="btn" disabled={a.busy} onClick={suggest}>Get ideas from RAJI</button> : null}</fieldset> : null}
      <Field label="Consent text *" hint="Name your business, the purpose and how long you keep answers."><textarea value={f.consent} onChange={e => setF({ ...f, consent: e.target.value })} required minLength={10} maxLength={500} rows={2} /></Field>
      {places.data?.length ? <Field label="Let people join a group (optional)" hint="Shown as a separate unticked box. Only groups and Towns you run. Hush and Glow each have an admin member cap."><select value={join} onChange={e => setJoin(e.target.value)}><option value="">No group</option>{places.data.map(p => <option key={p.v} value={p.v}>{p.label}</option>)}</select></Field> : null}
      <Field label="Keep answers for (days)"><input type="number" min={7} max={365} value={f.retentionDays} onChange={e => setF({ ...f, retentionDays: Number(e.target.value) || 90 })} /></Field>
      <FormError err={a.err} /><button className="btn btn--primary" disabled={a.busy || !(f.fields.length || asked.length)}>{a.busy ? 'Saving…' : 'Create form'}</button>
    </form>
  );
}

function FormInbox({ id }: { id: string }) {
  const [due, setDue] = useState(false);      // L1547: only the follow-ups that are due
  const q = useLoad(() => api<Resp[] | { responses: Resp[] }>(`/lead-forms/${id}/responses${due ? '?due=true' : ''}`).then(r => Array.isArray(r) ? r : r.responses ?? []), [id, due]);
  const more = useLoad(() => api<LeadExtras>(`/lead-forms/${id}/more`).catch(() => null), [id, q.data]); const [tag, setTag] = useState('');      // Growth 06: null while leadMore is off
  const followUp = (rid: string, at: number) => a.run(async () => { await api(`/lead-forms/${id}/responses/${rid}`, { method: 'PATCH', body: { followUpAt: at } }); q.reload(); });
  const a = useAction(); const [link, setLink] = useState<string | null>(null);
  const triage = (rid: string, status: string) => a.run(async () => { await api(`/lead-forms/${id}/responses/${rid}`, { method: 'PATCH', body: { status } }); q.reload(); });
  return (
    <div data-mscreen="FormInbox" className="card">
      <div className="row"><h2 style={{ margin: 0 }}>Responses</h2><label className="small check-line"><input type="checkbox" checked={due} onChange={e => setDue(e.target.checked)} /> Follow-ups due</label>{more.data?.tags.length ? <select aria-label="Tag" value={tag} onChange={e => setTag(e.target.value)}><option value="">All tags</option>{more.data.tags.map(t => <option key={t} value={t}>{t}</option>)}</select> : null}<span className="grow" />
        <button className="btn" disabled={a.busy} onClick={() => a.run(async () => { const [p] = await api<{ code: string; url: string | null }[]>(`/lead-forms/${id}/placements`, { method: 'POST', body: [{ kind: 'web' }] }); setLink(p.url ?? `${API_URL}/_site/form/${p.code}`); })}>Get web link</button>
        <button className="btn" disabled={a.busy} onClick={() => a.run(() => download(`/lead-forms/${id}/export.csv`, `lead-form-${id}.csv`))}>Export CSV</button>
        {(['xlsx', 'pdf'] as const).map(x => <button key={x} className="btn" disabled={a.busy} onClick={() => a.run(() => download(`/lead-forms/${id}/export.${x}`, `lead-form-${id}.${x}`))}>{x === 'xlsx' ? 'Excel' : 'PDF'}</button>)}
        <button className="btn btn--link" disabled={a.busy} onClick={async () => { if (await ask('Close this form? People can no longer answer.', 'Close form')) a.run(async () => { await api(`/lead-forms/${id}/close`, { method: 'POST' }); }); }}>Close form</button></div>
      {link && <p className="small">Share this link: <code>{link}</code> <CopyButton text={link} label="Copy link" /> It says what you ask and why. People answer in the LoopVib app.</p>}
      <FormError err={a.err} />
      <FormCounts id={id} seen={q.data?.length ?? 0} />
      <Gate q={q}>{rs => rs.length ? <div className="table-wrap"><table><thead><tr><th scope="col">Received (IST)</th><th scope="col">Answers</th><th scope="col">Status</th><th scope="col">Follow up (IST)</th><th scope="col">Charged</th></tr></thead>
        <tbody>{rs.filter(r => !tag || more.data?.items[r.id]?.tags.includes(tag)).map(r => <tr key={r.id}><td>{when(r.at)}</td><td>{Object.entries(r.answers).map(([k, v]) => <div key={k}><span className="muted">{k}:</span> {v}</div>)}</td>
          <td style={{ minWidth: 180 }}><LeadStep r={r} busy={a.busy} set={s => triage(r.id, s)} /><LeadTools form={id} r={r} done={q.reload} /><LeadMore form={id} id={r.id} x={more.data?.items[r.id]} done={q.reload} /></td>
          <td><input type="datetime-local" aria-label="Follow up on" value={r.followUpAt ? toIstInput(r.followUpAt) : ''} disabled={a.busy} onChange={e => e.target.value && followUp(r.id, fromIstInput(e.target.value))} />
            {r.followUpAt ? <button className="btn btn--link small" disabled={a.busy} onClick={() => followUp(r.id, 0)}>Clear</button> : null}</td><td>{r.billing ? (r.billing.billed ? <><b>{rupees(r.billing.amount)}</b><br /><span className="muted small">{r.billing.reason}</span></> : <span className="muted small">Not charged · {r.billing.reason}</span>) : '—'}</td></tr>)}</tbody></table></div>
        : <Empty title="No responses yet" />}</Gate>
    </div>
  );
}
