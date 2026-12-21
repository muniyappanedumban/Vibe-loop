/* Leads: leads a business disputes (refund or keep the charge), the price of a valid lead and the limits of lead forms.
   GET /admin/leads/disputes, POST /admin/leads/responses/{id}/resolve (finance); GET/PUT /admin/leads/settings (config; the price needs finance too).
   Staff never see what people answered. Held lead forms are on Work Desk. */
import { LeadPlusCard, LeadsNextCard } from './NextAdsCards';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Dispute = { id: string; form: string; owner: string | null; at: number; why: string; billed: boolean; amount: number; reason: string };
type Settings = { billing: { enabled: boolean; pricePaise: number | null; leadsFree: boolean; chargeWhen: 'after' | 'before' | 'both'; applyFeeOn: boolean; applyFeePaise: number }; joinCaps: { group: number; town: number }; maxFormsPerOwner: number; maxResponsesPerForm: number; notify: boolean; effectivePricePaise: number | null; billingLive: boolean };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN')}`;
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

function Disputes({ can }: { can: boolean }) {
  const { Card, Gate } = KIT; const [at, setAt] = useState<string[]>([]);
  const r = useApi<{ items: Dispute[]; next: string | null }>(`/admin/leads/disputes${at.length ? `?after=${encodeURIComponent(at[at.length - 1])}` : ''}`);
  const [open, setOpen] = useState<string | null>(null); const [why, setWhy] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const decide = async (d: Dispute, decision: 'invalid' | 'valid') => { setBusy(true); setMsg('');
    try { const x = await api<{ refundedPaise: number }>(`/admin/leads/responses/${encodeURIComponent(d.id)}/resolve`, { method: 'POST', body: { decision, reason: why.trim() } });
      setMsg(decision === 'valid' ? 'Kept: the lead is valid' : x.refundedPaise ? `${rs(x.refundedPaise)} went back to the business’s ad wallet` : 'Marked invalid; nothing had been charged'); setOpen(null); r.reload(); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Disputed leads">{msg ? <p className="small" role="status">{msg}</p> : null}
    <Gate rs={[r]}>{() => <>{r.data!.items.length ? <table><thead><tr><th>Form</th><th>What the business says</th><th>Charged</th><th /></tr></thead><tbody>{r.data!.items.map(d => <tr key={d.id}>
      <td><b>{d.form}</b><br /><small className="muted">{d.owner ? `${d.owner} · ` : ''}{when(d.at)}</small></td><td className="small">{d.why}</td><td className="num">{d.billed ? rs(d.amount) : 'No'}</td>
      <td className="r">{!can ? null : open !== d.id ? <button className="btn sm ghost" onClick={() => { setOpen(d.id); setWhy(''); }}>Decide</button> : <div className="grid" style={{ gap: 6 }}>
        <input aria-label="Reason" placeholder="Why (5 characters or more)" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} />
        <div className="row end"><button className="btn sm" disabled={busy || why.trim().length < 5} onClick={() => decide(d, 'invalid')}>{d.billed ? 'Not valid: refund' : 'Not valid'}</button>
          <button className="btn sm ghost" disabled={busy || why.trim().length < 5} onClick={() => decide(d, 'valid')}>Valid</button><button className="btn sm ghost" onClick={() => setOpen(null)}>Cancel</button></div></div>}</td></tr>)}</tbody></table>
      : <p className="muted">No disputed leads.</p>}
      <div className="row mt">{at.length ? <button className="btn sm ghost" onClick={() => setAt(at.slice(0, -1))}>Back</button> : null}{r.data!.next ? <button className="btn sm ghost" onClick={() => setAt([...at, r.data!.next!])}>Next</button> : null}</div></>}</Gate></Card>;
}

function Price({ can, money }: { can: boolean; money: boolean }) {
  const { Card, Gate, Toggle, Pill } = KIT; const r = useApi<Settings>('/admin/leads/settings');
  const [e, setE] = useState<Record<string, string>>({}); const [why, setWhy] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const put = async (body: object) => { setBusy(true); setMsg(''); try { await api('/admin/leads/settings', { method: 'PUT', body: { ...body, reason: why.trim() } }); setE({}); setWhy(''); setMsg('Saved successfully.'); r.reload(); } catch (x) { setMsg((x as Error).message); } finally { setBusy(false); } };
  return <Gate rs={[r]}>{() => { const s = r.data!; const ready = why.trim().length >= 5 && !busy; const n = (k: string, now: number) => Number(e[k] ?? now);
    const field = (k: string, l: string, now: number | string, off: boolean) => <tr><td><label htmlFor={`lead-${k}`}>{l}</label></td><td className="r"><input id={`lead-${k}`} type="number" min={1} style={{ width: 120 }} disabled={off} value={e[k] ?? now} onChange={x => setE({ ...e, [k]: x.target.value })} /></td></tr>;
    const save = () => put({ ...('price' in e || 'fee' in e ? { billing: { ...('price' in e ? { pricePaise: e.price ? Math.round(Number(e.price) * 100) : null } : {}), ...('fee' in e ? { applyFeePaise: Math.max(0, Math.round(Number(e.fee || 0) * 100)) } : {}) } } : {}), ...('group' in e || 'town' in e ? { joinCaps: { group: n('group', s.joinCaps.group), town: n('town', s.joinCaps.town) } } : {}),
      ...('forms' in e ? { maxFormsPerOwner: n('forms', 0) } : {}), ...('answers' in e ? { maxResponsesPerForm: n('answers', 0) } : {}) });
    return <Card title="Price and limits" extra={<Pill tone={s.billingLive ? 'mint' : 'gray'}>{s.billingLive ? `${rs(s.effectivePricePaise!)} for each valid lead` : 'Leads are free'}</Pill>}>
      {can ? <input aria-label="Reason" style={{ width: '100%' }} placeholder="First write why you change something (5 characters or more)" maxLength={300} value={why} onChange={x => setWhy(x.target.value)} /> : null}
      <div className="row mt"><Toggle label="Charge for valid leads" on={s.billing.enabled} disabled={!ready || !can || !money} onClick={() => put({ billing: { enabled: !s.billing.enabled } })} /><span className="small">Charge for valid leads</span></div>
      <div className="row mt"><Toggle label="Leads are free" on={s.billing.leadsFree} disabled={!ready || !can || !money} onClick={() => put({ billing: { leadsFree: !s.billing.leadsFree } })} /><span className="small">Leads are free (nothing is charged while on)</span></div>
      <div className="row mt"><label className="small" htmlFor="lead-when">When to charge</label><select id="lead-when" value={s.billing.chargeWhen} disabled={!ready || !can || !money} onChange={x => put({ billing: { chargeWhen: x.target.value } })}><option value="after">After each valid lead</option><option value="before">Deposit before the form goes live</option><option value="both">Deposit, then each lead after it is used</option></select></div>
      <div className="row mt"><Toggle label="Fee to answer a form" on={s.billing.applyFeeOn} disabled={!ready || !can || !money} onClick={() => put({ billing: { applyFeeOn: !s.billing.applyFeeOn } })} /><span className="small">Fee to answer a form (never for job applications)</span></div>
      <div className="row mt"><Toggle label="Tell the business about each new lead" on={s.notify} disabled={!ready || !can} onClick={() => put({ notify: !s.notify })} /><span className="small">Tell the business about each new lead</span></div>
      <table className="mt"><tbody>{field('price', 'Price of a valid lead (₹1 to ₹9)', s.billing.pricePaise == null ? '' : s.billing.pricePaise / 100, !can || !money)}{field('fee', 'Fee to answer a form (₹)', s.billing.applyFeePaise / 100, !can || !money)}{field('forms', 'Open forms for one business', s.maxFormsPerOwner, !can)}{field('answers', 'Answers to one form', s.maxResponsesPerForm, !can)}
        {field('group', 'People in a Hush group joined through a form', s.joinCaps.group, !can)}{field('town', 'People in a Hood joined through a form', s.joinCaps.town, !can)}</tbody></table>
      {s.effectivePricePaise != null && s.effectivePricePaise !== s.billing.pricePaise ? <p className="note">The price book sets the price now: {rs(s.effectivePricePaise)}.</p> : null}
      {can ? <button className="btn sm mt" disabled={!ready || !Object.keys(e).length} onClick={save}>Save</button> : null}{msg ? <p className="small" role="status">{msg}</p> : null}</Card>; }}</Gate>;
}

export function LeadsDesk() {
  const { Gate } = KIT; const me = useApi<{ perms: string[] }>('/admin/me/permissions');
  return <Gate rs={[me]}>{() => { const has = (p: string) => me.data!.perms.includes(p);
    return <><Disputes can={has('finance.write')} />{has('finance.read') ? <Reveals /> : null}{has('config.read') ? <Price can={has('config.write')} money={has('finance.write')} /> : null}{has('marketing.read') ? <LeadPlusCard can={has('config.write')} /> : null}{has('marketing.read') ? <LeadsNextCard can={has('marketing.write')} /> : null}</>; }}</Gate>;
}

/* L1452 masked contact: the switch (features.maskedContact, OFF by default; turned on in Feature centre) and who showed which lead's
   phone and email, newest first. GET /admin/leads/reveals (finance.read). Staff never see the contact itself. */
type Reveal = { response: string; form: string | null; formName: string | null; by: string | null; at: number | null };
function Reveals() {
  const { Gate } = KIT; const q = useApi<{ on: boolean; items: Reveal[] }>('/admin/leads/reveals?limit=100');
  return <section className="card"><div className="card-h"><h3>Masked contact</h3></div>
    <Gate rs={[q]}>{() => <>
      <p className="muted">{q.data!.on ? 'On: businesses see a lead\'s phone and email only after they choose to show them, and each one is recorded here.'
        : 'Off: businesses see phone and email as before. Turn on maskedContact in Feature centre to hide them until shown.'}</p>
      {q.data!.items.length ? <div className="table-wrap"><table><thead><tr><th>When</th><th>Business</th><th>Form</th><th>Lead</th></tr></thead>
        <tbody>{q.data!.items.map(r => <tr key={r.response}><td>{r.at ? when(r.at) : ''}</td><td>{r.by ? '@' + r.by : ''}</td><td>{r.formName ?? r.form ?? ''}</td><td className="muted">{r.response}</td></tr>)}</tbody></table></div>
        : <p className="muted">No contact has been shown yet.</p>}
    </>}</Gate></section>;
}
