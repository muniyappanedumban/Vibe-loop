/* R123 Trust & Seals desk (vibeloop8 server §12): the check queue, the Document centre and the rules. Perm trust_docs, which is in no default
   role: the owner grants it per named person. Nobody acts on their own. Every decision carries the version read (seen): an edit made meanwhile
   gets 409 and the list reloads. Opening an ID picture needs a reason (audited, never in the URL) and a confirm-it's-you step; it downloads, never shows inline.
   Retention changes wait for a second person (202). */
import { PersonBox } from './PersonBox';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, ApiError, postDownload, useApi } from '../api';
import { Off } from '../TurnOn';
import { named, PaperHistory } from '../PaperHistory';
import { TrustRules } from './TrustRules';
import { CheckAgain } from './CheckCards';
import { checkDecision, docDecision, keepProblem, viewProblem, type Check, type Doc } from '../trustDesk';
import { codeWord } from '../plainWords';
import { WorkLine, useUrgentFirst } from './WorkMeta';

const day = (t?: number) => (t ? new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short' }) : '-');
const nFiles = (d: Doc) => (Array.isArray(d.files) ? d.files.length : Number(d.files) || 0);

const PAPERS = ['aadhaar', 'pan', 'passport', 'driving_licence', 'voter_id', 'selfie', 'bank', 'gstin', 'udyam', 'business_reg', 'charity_reg', 'professional_licence', 'regulator_licence', 'mcmc_certificate', 'public_proof', 'shop_proof', 'teaching_paper'];
const SEALS = [['realmark', 'RealMark'], ['maker', 'Maker'], ['inner_circle', 'Inner Circle'], ['trusted_business', 'Trusted Business'], ['seva', 'Seva'], ['pro', 'Pro'], ['teacher', 'Checked by us (teacher)']];
function TakeSeal() {
  const { Card } = KIT; const [v, setV] = useState({ id: '', seal: 'realmark', why: '' }); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const take = async () => { setBusy(true); setMsg(''); try { await api(`/admin/trust/seals/${encodeURIComponent(v.id.trim())}/${v.seal}/revoke`, { method: 'POST', body: { reason: v.why.trim() } }); setV({ ...v, why: '' }); setMsg('Taken away. The person was told why.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Take a seal away"><div className="row"><PersonBox aria-label="Id of the person with the seal" placeholder="Name, @name or ID" maxLength={40} value={v.id} onChange={e => setV({ ...v, id: e.target.value })} />
    <select aria-label="Seal" value={v.seal} onChange={e => setV({ ...v, seal: e.target.value })}>{SEALS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
    <input aria-label="Why the seal is taken away" placeholder="Why (the person sees this)" maxLength={300} value={v.why} onChange={e => setV({ ...v, why: e.target.value })} /><button className="btn sm danger" disabled={busy || !v.id.trim() || v.why.trim().length < 10} onClick={take}>Take away</button></div>
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

type Mark = { userId: string; handle: string; type: string; state: 'on' | 'soon' | 'ended' | 'taken'; from: number; until: number | null; paid: boolean; reason: string | null; checkId?: string | null };
const MARK = { on: ['On', 'mint'], soon: ['Ends soon', 'amber'], ended: ['Ended', 'gray'], taken: ['Taken away', 'coral'] } as const;
const dayYear = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });
function Marks() {
  const { Card, Pill } = KIT; const [show, setShow] = useState('all'), [after, setAfter] = useState('');
  const r = useApi<{ items: Mark[]; next: string | null }>(`/admin/trust/seals?show=${show}${after ? `&after=${encodeURIComponent(after)}` : ''}`);
  return <Card title="Marks people have" extra={<select aria-label="Which marks" value={show} onChange={e => { setAfter(''); setShow(e.target.value); }}><option value="all">All</option><option value="on">On</option><option value="soon">Ends in 30 days</option><option value="ended">Ended, can be renewed</option><option value="taken">Taken away</option></select>}>
    <p className="muted small">A payment is for the check and for more time. It never gives a mark by itself.</p>
    {r.error ? <Off r={r} /> : !r.data ? <p className="muted">Loading…</p> : !r.data.items.length ? <p className="muted">Nobody here.</p> : <table className="tbl stack"><thead><tr><th>Person</th><th>Mark</th><th>Now</th><th>From</th><th>Until</th><th>Paid</th></tr></thead><tbody>
      {r.data.items.map(x => <tr key={`${x.userId}:${x.type}`}><td data-l="Person"><b>{x.handle}</b><div className="small muted mono">{x.userId}</div></td><td data-l="Mark">{SEALS.find(([k]) => k === x.type)?.[1] ?? x.type}</td><td data-l="Now"><Pill tone={MARK[x.state][1]}>{MARK[x.state][0]}</Pill>{x.reason ? <div className="small muted">{x.reason}</div> : null}</td>
        <td data-l="From">{dayYear(x.from)}</td><td data-l="Until">{x.until ? dayYear(x.until) : 'No end'}</td><td data-l="Paid">{x.paid ? 'Yes' : 'No'}{x.checkId && (x.state === 'on' || x.state === 'soon') ? <div><CheckAgain check={x.checkId} then={() => {}} /></div> : null}</td></tr>)}</tbody></table>}
    {r.data?.next ? <button className="btn sm ghost" onClick={() => setAfter(r.data!.next!)}>Next</button> : null}{after ? <button className="btn sm ghost" onClick={() => setAfter('')}>Back to the first</button> : null}</Card>;
}

type Waiting = { docId: string; userId: string; handle: string; kind: string; at: number; checks: { check: string; ok: boolean }[] };
const CHECK_WORDS: Record<string, string> = { photo: 'picture', aadhaar_masked: 'masked Aadhaar', name_matches: 'name', dob_matches: 'date of birth', old_enough: 'age' };

const mustName = async () => { if (!await named()) throw new Error('Not decided: write your name first.'); };
/** Which papers stop the final yes of a check. Everything given for a check is needed unless it says optional here. */
function CheckPapers({ cfg, busy, save }: { cfg: Record<string, unknown>; busy: boolean; save: (v: object) => void }) {
  const now = (cfg.checkPapers ?? {}) as Record<string, Record<string, string>>; const kinds = [...Object.keys((cfg.seals ?? {}) as object), 'payout', 'selling', 'job_post', 'regulated_ad']; const [kind, setKind] = useState(''); const [paper, setPaper] = useState(''); const [lv, setLv] = useState('optional');
  const words = (s: string) => s.replace(/_/g, ' '); const rows = Object.entries(now).flatMap(([k, v]) => Object.entries(v).map(([p, w]) => [k, p, w] as const));
  return <KIT.Card title="Needed and optional papers for a check"><p className="muted small">The final yes waits until every needed paper is accepted. An optional paper never stops it. A paper somebody gives for a check is needed unless you make it optional here.</p>
    {rows.map(([k, p, w]) => <p key={k + p} className="small">{words(k)}: <b>{words(p)}</b> is {w} <button className="btn sm ghost" disabled={busy} onClick={() => save({ [k]: Object.fromEntries(Object.entries(now[k]!).filter(([x]) => x !== p)) })}>Take away</button></p>)}
    <div className="row" style={{ flexWrap: 'wrap' }}><select aria-label="Check" value={kind} onChange={e => setKind(e.target.value)}><option value="">Check</option>{kinds.map(k => <option key={k} value={k}>{words(k)}</option>)}</select>
      <select aria-label="Paper" value={paper} onChange={e => setPaper(e.target.value)}><option value="">Paper</option>{PAPERS.map(p => <option key={p} value={p}>{words(p)}</option>)}</select>
      <select aria-label="Needed or optional" value={lv} onChange={e => setLv(e.target.value)}><option value="optional">Optional</option><option value="needed">Needed</option></select>
      <button className="btn sm" disabled={busy || !kind || !paper} onClick={() => save({ [kind]: { ...now[kind], [paper]: lv } })}>Save</button></div></KIT.Card>;
}

export function TrustDesk() {
  const { Card, Pill } = KIT; const first = useUrgentFirst('trust'), firstUp = useUrgentFirst('idsignups');
  const [q, setQ] = useState<Check[] | null>(null); const [user, setUser] = useState(''); const [docs, setDocs] = useState<Doc[] | null>(null);
  const [why, setWhy] = useState<Record<string, string>>({}); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [rules, setRules] = useState<Record<string, unknown> | null>(null); const [keep, setKeep] = useState<Record<string, string>>({});
  const [ups, setUps] = useState<{ on: boolean; items: Waiting[]; next: string | null } | null>(null);
  const load = useCallback(async () => {
    try { setUps(await api('/admin/trust/signups')); } catch (e) { setUps(null); setMsg((e as Error).message); }
    try { setQ((await api<{ items: Check[] }>('/admin/trust/queue?limit=100')).items); } catch (e) { setQ([]); setMsg((e as Error).message); }
    try { setRules(await api<Record<string, unknown>>('/admin/trust/rules')); } catch { setRules(null); }
  }, []);
  useEffect(() => { load(); }, [load]);
  const findDocs = async (who: string = user, quiet = false) => { if (!quiet) setMsg(null); setDocs(null); try { setDocs(await api<Doc[]>(`/admin/trust/docs?user=${encodeURIComponent(who.trim())}`)); } catch (e) { setDocs([]); setMsg((e as Error).message); } };
  const run = async (f: () => Promise<unknown>, ok: string, after: () => Promise<void>) => { setBusy(true); setMsg(null);
    try { await f(); setMsg(ok); } catch (e) { setMsg(e instanceof ApiError && e.status === 409 ? 'It changed while you were reading it. Reloaded: read it again.' : (e as Error).message); }
    finally { await after(); setBusy(false); } };
  const decideCheck = (k: Check, action: 'approve' | 'refuse' | 'unable') => { const r = checkDecision(k, action, why[k.id] ?? ''); if (r.problem) { setMsg(r.problem); return; }
    run(async () => { await mustName(); return api(`/admin/trust/checks/${encodeURIComponent(k.id)}/decide`, { method: 'POST', body: { ...r.body, ...remark(k.id) } }); }, { approve: 'Check approved', refuse: 'Check refused', unable: 'Marked as unable to check' }[action], load); };
  const decideDoc = (d: Doc, action: 'accept' | 'refuse' | 'reupload', unmaskedAadhaar = false) => { const r = docDecision(d, action, why[d.id] ?? '', { unmaskedAadhaar }); if (r.problem) { setMsg(r.problem); return; }
    run(async () => { await mustName(); return api(`/admin/trust/docs/${encodeURIComponent(d.id)}/decide`, { method: 'POST', body: { ...r.body, ...remark(d.id) } }); }, unmaskedAadhaar ? 'Refused: unmasked Aadhaar. The picture is deleted now.' : { accept: 'Document accepted', refuse: 'Document refused', reupload: 'Asked for a new upload' }[action], async () => { await findDocs(d.userId, true); await load(); }); };
  const view = (d: Doc, n: number) => { const reason = why[`v:${d.id}`] ?? ''; const p = viewProblem(reason); if (p) { setMsg(p); return; }
    run(() => postDownload(`/admin/trust/docs/${encodeURIComponent(d.id)}/file/${n}`, { reason: reason.trim() }, `${d.id}-${n}`), 'Opened (written to the audit log)', async () => {}); };
  const saveKeep = () => { const body: Record<string, number> = {};
    for (const k of ['docFileKeepDays', 'consentKeepDays'] as const) { if (!keep[k]) continue; const v = Number(keep[k]); const p = keepProblem(k, v); if (p) { setMsg(`${k}: ${p}`); return; } body[k] = v; }
    if (!Object.keys(body).length) return;
    run(() => api('/admin/trust/rules', { method: 'PUT', body }), 'Sent: a second person must approve a retention change', load); };
  const remark = (key: string) => why[`r:${key}`]?.trim() ? { remark: why[`r:${key}`]!.trim() } : {};
  const reasonBox = (key: string, ph: string) => <input aria-label={ph} placeholder={ph} maxLength={300} value={why[key] ?? ''} onChange={e => setWhy({ ...why, [key]: e.target.value })} />;
  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Card title={`Checks waiting · ${q?.length ?? '…'}`}>
      <p className="muted small">Oldest first. A refusal or "unable" needs a reason the person sees, and refunds any payment. Your name is never shown to them.</p>
      <table className="tbl stack"><thead><tr><th>Check</th><th>Person</th><th>Documents</th><th>Asked</th><th>Decide</th></tr></thead><tbody>
        {first(q ?? [], k => k.id).map(k => <tr key={`${k.id}:${k.seen}`}><td>{k.kind === 'teacher' ? 'Teacher check' : k.kind}{k.slab ? ` · ${k.slab}` : ''} <span className="muted small">{codeWord(k.scope)}</span>{k.first ? <div className="small muted">{k.first === 'you' ? 'You approved it. Somebody else must too.' : 'Approved once. A second person must approve it.'}</div> : null}<WorkLine q="trust" id={k.id} at={k.at} label={`the check of ${k.userId}`} /></td><td data-l="Person"><code>{k.userId}</code></td>
          <td data-l="Documents">{k.docs.length} <button className="btn sm ghost" onClick={() => { setUser(k.userId); findDocs(k.userId); }}>Open in Document centre</button></td><td data-l="Asked">{day(k.at)}</td>
          <td><span className="row">{reasonBox(k.id, 'Reason (needed to refuse)')}{reasonBox(`r:${k.id}`, 'Note for our team')}
            <button className="btn sm" disabled={busy || k.first === 'you'} onClick={() => decideCheck(k, 'approve')}>Approve</button>
            <button className="btn sm ghost" disabled={busy} onClick={() => decideCheck(k, 'refuse')}>Refuse</button>
            <button className="btn sm ghost" disabled={busy} onClick={() => decideCheck(k, 'unable')}>Unable to check</button></span></td></tr>)}
        {q && !q.length ? <tr><td colSpan={5} className="muted small">Nothing waiting.</td></tr> : null}
      </tbody></table>
    </Card>
    {ups?.on ? <Card title="New accounts waiting for their ID check">
      <p className="muted small">Oldest first. These people can't use LoopVib until one document is accepted. Press Read to open their documents below, then accept or refuse.</p>
      <table className="tbl stack"><thead><tr><th>Person</th><th>Document</th><th>Sent</th><th>Checked by the server</th><th></th></tr></thead><tbody>
        {firstUp(ups.items, w => w.docId).map(w => <tr key={w.docId}><td>@{w.handle.replace(/^@/, '')}<WorkLine q="idsignups" id={w.docId} at={w.at} label={w.handle} /></td><td>{w.kind.replace(/_/g, ' ')}</td><td>{day(w.at)}</td>
          <td><span className="row">{w.checks.map(c => <Pill key={c.check} tone={c.ok ? 'mint' : 'coral'}>{`${CHECK_WORDS[c.check] ?? c.check}: ${c.ok ? 'ok' : 'look closer'}`}</Pill>)}</span></td>
          <td><button className="btn sm" disabled={busy} onClick={() => { setUser(w.userId); findDocs(w.userId); }}>Read</button></td></tr>)}
        {!ups.items.length ? <tr><td colSpan={5} className="muted small">Nobody is waiting.</td></tr> : null}
      </tbody></table>{ups.next ? <p className="muted small">More are waiting. They appear here as you decide these.</p> : null}
    </Card> : null}
    <Marks />
    <TakeSeal />
    <Card title="Document centre">
      <p className="muted small">Masked values only (kind and last 4). Opening a picture needs a reason (10–300 characters) and confirming it's you; it is kept in the history and downloads as a file. An Aadhaar picture showing the full number: use "Unmasked Aadhaar" (refused and deleted now).</p>
      <div className="row"><PersonBox aria-label="Person id" placeholder="Name, @name or ID" value={user} onChange={e => setUser(e.target.value)} /><button className="btn sm" disabled={!user.trim()} onClick={() => findDocs()}>Show documents</button></div>
      {docs ? <table className="tbl stack"><thead><tr><th>Document</th><th>Status</th><th>Pictures</th><th>Decide</th></tr></thead><tbody>
        {docs.map(d => <tr key={`${d.id}:${d.seen}`}><td>{d.kind === 'teaching_paper' ? 'Teaching paper' : d.kind} {d.last4 ? <code>••{d.last4}</code> : null}{d.alsoOn ? <> <Pill tone="coral">{`also on ${d.alsoOn} accounts`}</Pill></> : null}{d.sameFile ? <> <Pill tone="coral">{`same file on ${d.sameFile} more account${d.sameFile > 1 ? 's' : ''}`}</Pill></> : null}</td>
          <td><Pill tone={d.status === 'accepted' ? 'mint' : d.status === 'refused' ? 'coral' : 'amber'}>{d.status}</Pill>{d.reason ? <span className="small muted"> {d.reason}</span> : null}</td>
          <td>{nFiles(d) ? <span className="row">{reasonBox(`v:${d.id}`, 'Why you need to open it')}{Array.from({ length: nFiles(d) }, (_, n) => <button key={n} className="btn sm ghost" disabled={busy} onClick={() => view(d, n)}>Open picture {n + 1}</button>)}</span> : <span className="muted small">deleted (retention)</span>}</td>
          <td><span className="row">{reasonBox(d.id, 'Reason (needed to refuse)')}{reasonBox(`r:${d.id}`, 'Note for our team')}
            <button className="btn sm" disabled={busy} onClick={() => decideDoc(d, 'accept')}>Accept</button>
            <button className="btn sm ghost" disabled={busy} onClick={() => decideDoc(d, 'refuse')}>Refuse</button>
            <button className="btn sm ghost" disabled={busy} onClick={() => decideDoc(d, 'reupload')}>Ask again</button>
            {d.kind === 'aadhaar' ? <button className="btn sm danger" disabled={busy} onClick={() => decideDoc(d, 'refuse', true)}>Unmasked Aadhaar</button> : null}</span></td></tr>)}
        {!docs.length ? <tr><td colSpan={4} className="muted small">No documents.</td></tr> : null}
      </tbody></table> : null}
    </Card>
    <PaperHistory />
    {rules ? <CheckPapers cfg={rules} busy={busy} save={v => run(() => api('/admin/trust/rules', { method: 'PUT', body: { checkPapers: v } }), 'Saved successfully.', load)} /> : null}
    {rules ? <TrustRules cfg={rules} busy={busy} save={f => run(async () => api('/admin/trust/rules', { method: 'PUT', body: await f() }), 'Saved successfully.', load)} /> : null}
    <Card title="Retention">
      {rules ? <>
        <p className="small">ID pictures kept <b>{String(rules.docFileKeepDays ?? '-')}</b> days after a decision · consent proof kept <b>{String(rules.consentKeepDays ?? '-')}</b> days · alarm after <b>{String(rules.viewAlarmPerDay ?? '-')}</b> picture views a day per staff member.</p>
        <div className="row"><input aria-label="ID picture days" placeholder="ID picture days (1–90)" value={keep.docFileKeepDays ?? ''} onChange={e => setKeep({ ...keep, docFileKeepDays: e.target.value })} />
          <input aria-label="Consent proof days" placeholder="Consent proof days (365–2555)" value={keep.consentKeepDays ?? ''} onChange={e => setKeep({ ...keep, consentKeepDays: e.target.value })} />
          <button className="btn sm" disabled={busy} onClick={saveKeep}>Ask to change</button></div>
      </> : <p className="muted small">Not available (Trust & Seals is switched off, or you lack the permission).</p>}
    </Card>
  </div>;
}
