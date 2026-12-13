/* Appeals, audience report, A/B tests and team roles (rules and switches: portalModel.ts). With its switch off, a part asks the server for nothing. */
import { useState, type FormEvent } from 'react';
import { api, num, type Campaign, type Creative } from './api';
import { Empty, Field, FormError, Gate, useAction, useLoad } from './ui';
import { ageRows, appealReady, appealText, armText, canStart, latestAppeal, mayChange, needsWork, portalOn, refusedRows, rolesFor, verdict, type Appeal, type Invalid, type Months, type PORTAL, type Reach, type Test } from './portalModel';
import { ask } from './ask';
import { pageOn } from './roleMenu';
import { useKept } from './kept';

export function usePortal(k: keyof typeof PORTAL): boolean {
  const cfg = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').catch(() => null), []);
  return portalOn(cfg.data?.features, k);
}

export function AppealBox({ kind, id }: { kind: 'campaign' | 'creative'; id: string }) { return usePortal('appeals') ? <AppealForm kind={kind} id={id} /> : null; }
function AppealForm({ kind, id }: { kind: 'campaign' | 'creative'; id: string }) {
  const q = useLoad(() => api<{ appealsOn: boolean; appeals: Appeal[] }>('/me/standing'), [id]); const [reason, setReason] = useState(''); const a = useAction();
  const [kept, sent] = useKept(`appeal.${kind}.${id}`, { reason }, d => setReason(d.reason));
  if (!q.data) return null;
  const last = latestAppeal(q.data.appeals, kind, id);
  const send = (e: FormEvent) => { e.preventDefault(); a.run(async () => { await api('/appeals', { method: 'POST', body: { kind, target: id, reason: reason.trim() } }); sent(); setReason(''); q.reload(); }); };
  return <div className="card"><h3>Think this was a mistake?</h3>{last ? <p role="status">{appealText(last)}</p> : null}
    {last?.status === 'open' || !q.data.appealsOn ? null : <form onSubmit={send}>{kept}
      <Field label="Tell us why it should be allowed" hint="At least 10 letters. A person reads it."><textarea rows={3} maxLength={1000} value={reason} onChange={e => setReason(e.target.value)} required minLength={10} /></Field>
      <FormError err={a.err} /><button className="btn" disabled={a.busy || !appealReady(reason)}>Send appeal</button></form>}</div>;
}

/** Screen 16: everything of yours that was refused or needs changes, with the reviewer's reason. The appeal form is on the ad itself. */
export function PolicyCentre() {
  const cs = useLoad(() => api<Campaign[]>('/business/campaigns'), []);
  const cr = useLoad(async () => {      // vibeloop4: the creative library has its own switch; while it is off this section is left out instead of failing
    const c = await api<{ features?: Record<string, unknown> }>('/app-config').catch(() => null);
    return pageOn(c?.features, 'adworks.creativeLibrary') ? api<Creative[] | { items: Creative[] }>('/business/creatives?limit=60').then(r => Array.isArray(r) ? r : r.items) : null; }, []);
  const list = (rows: { id: string; name: string; status: string; note?: string | null; href: string }[], none: string, nothing = 'The reviewer left no reason.') => rows.length ? <ul>{rows.map(r =>
    <li key={r.id}><a href={r.href}>{r.name}</a>: {r.status === 'rejected' ? 'Rejected' : 'Needs changes'}. {r.note || nothing}</li>)}</ul> : <p className="muted">{none}</p>;
  return <section className="page"><h1>Ad policy</h1>
    <div className="card"><h2>What isn’t allowed</h2><ul>
      <li>Nudity and sexual content are never allowed.</li>
      <li>Betting, gambling and online money games are never allowed.</li>
      <li>Ads for alcohol, dating and high-risk finance are shown to adults only, and our team decides on each one.</li></ul></div>
    <h2>Campaigns to fix</h2><Gate q={cs}>{all => list(needsWork(all).map(c => ({ id: c.id, name: c.name, status: c.status, note: c.reviewNote, href: `#/campaigns/${c.id}` })), 'No campaign needs a change.')}</Gate>
    {cr.data === null && !cr.loading ? null : <><h2>Creatives to fix</h2><Gate q={cr}>{all => list(needsWork(all ?? []).map(c => ({ id: c.id, name: c.title || 'Untitled', status: c.status, note: c.reviewNote, href: c.campaignId ? `#/campaigns/${c.campaignId}` : '#/library' })), 'None of your newest 60 creatives needs a change.', 'The reviewer’s reason is on its campaign page.')}</Gate></>}
    <p>If something was rejected by mistake, open it to appeal.</p></section>;
}

/** Screen 11: what the server refused to count. Behind the audience switch, because exact small counts wait for adNumbersFloor. */
export function NotCharged({ invalid }: { invalid?: Invalid }) {
  const on = usePortal('audience'), rows = refusedRows(invalid);
  return on && rows.length ? <div className="card"><h2>Not counted or charged</h2><ul>{rows.map(([why, n], i) => <li key={i}>{why}: {num(n)}</li>)}</ul></div> : null;
}

export function AudienceReport({ id }: { id: string }) { return usePortal('audience') ? <AudienceCard id={id} /> : null; }
function AudienceCard({ id }: { id: string }) {
  const r = useLoad(() => api<Reach>(`/business/campaigns/${id}/audience`), [id]), m = useLoad(() => api<Months>(`/business/campaigns/${id}/measurement`), [id]);
  return <section className="card" aria-labelledby="au-h"><h2 id="au-h">Who saw your ad</h2>
    <Gate q={r}>{d => <><p>{typeof d.reach === 'number' ? num(d.reach) : d.reach} people</p>
      {ageRows(d).length ? <dl className="dl">{ageRows(d).map(([k, v]) => <div key={k}><dt>Age {k}</dt><dd>{typeof v === 'number' ? num(v) : v}</dd></div>)}</dl> : null}<p className="muted small">{d.note}</p></>}</Gate>
    <Gate q={m}>{d => d.conversionsByMonth.length ? <><h3>People who bought or signed up, by month</h3>
      <dl className="dl">{d.conversionsByMonth.map(x => <div key={x.month}><dt>{x.month}</dt><dd>{typeof x.people === 'number' ? num(x.people) : x.people}</dd></div>)}</dl><p className="muted small">{d.conversionsNote}</p></> : null}</Gate></section>;
}

export function AbTests() {
  const q = useLoad(() => api<{ experiments: Test[] }>('/business/experiments'), []), cs = useLoad(() => api<Campaign[]>('/business/campaigns'), []);
  const [name, setName] = useState(''); const [ids, setIds] = useState<string[]>([]); const a = useAction();
  const called = (id: string) => cs.data?.find(c => c.id === id)?.name ?? id;
  const start = (e: FormEvent) => { e.preventDefault(); a.run(async () => { await api('/business/experiments', { method: 'POST', body: { name: name.trim(), campaignIds: ids, metric: 'click' } }); setName(''); setIds([]); q.reload(); }); };
  const open = (cs.data ?? []).filter(c => ['approved', 'active', 'paused'].includes(c.status));
  return <section data-mscreen="AbTests" className="page narrow"><h1>A/B tests</h1>
    <p className="muted">Compare 2 to 4 of your campaigns. Each person sees only one of them, so the results can be compared fairly.</p>
    <form className="card" onSubmit={start}><h2>Start a test</h2>
      <Field label="Name"><input value={name} onChange={e => setName(e.target.value)} required minLength={2} maxLength={80} /></Field>
      {open.length >= 2 ? <fieldset><legend>Campaigns</legend>{open.map(c => <label key={c.id} className="check"><input type="checkbox" checked={ids.includes(c.id)} disabled={!ids.includes(c.id) && ids.length >= 4}
        onChange={e => setIds(e.target.checked ? [...ids, c.id] : ids.filter(x => x !== c.id))} /> {c.name}</label>)}</fieldset> : <p className="muted">You need two approved campaigns to compare.</p>}
      <FormError err={a.err} /><button className="btn btn--primary" disabled={a.busy || !canStart(name, ids)}>Start test</button></form>
    <Gate q={q}>{d => d.experiments.length ? <>{d.experiments.map(t => <article key={t.id} className="card"><h2>{t.name}</h2><p>{verdict(t, called)}</p>
      <dl className="dl">{t.arms.map(x => <div key={x.campaignId}><dt>{called(x.campaignId)}</dt><dd>{armText(x)}</dd></div>)}</dl>
      {t.status === 'running' ? <button className="btn" disabled={a.busy} onClick={async () => { if (await ask('End this test? It can’t be started again.', 'End test')) a.run(async () => { await api(`/business/experiments/${t.id}/end`, { method: 'POST' }); q.reload(); }); }}>End test</button> : <p className="muted small">Ended</p>}</article>)}</>
      : <Empty title="No tests yet">Start one above.</Empty>}</Gate></section>;
}

export function MemberRole({ mine, m, done }: { mine: string; m: { userId: string; role: string; name: string | null; handle: string | null }; done: () => void }) {
  const a = useAction(); const on = usePortal('teamRoles'); const who = m.name ?? m.handle ?? 'this person';
  if (!on || !mayChange(mine, m.role)) return <>{m.role.replace(/_/g, ' ')}</>;
  return <><select aria-label={`Role of ${who}`} value={m.role} disabled={a.busy} onChange={e => { const role = e.target.value; a.run(async () => { await api(`/org/members/${m.userId}`, { method: 'PUT', body: { role } }); done(); }); }}>
    {rolesFor(mine).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
    <button className="btn btn--link" disabled={a.busy} onClick={async () => { if (await ask(`Remove ${who} from your team?`, 'Remove')) a.run(async () => { await api(`/org/members/${m.userId}`, { method: 'DELETE' }); done(); }); }}>Remove</button><FormError err={a.err} /></>;
}
