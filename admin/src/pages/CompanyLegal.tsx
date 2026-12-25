/* vl5tab: Company & legal details. GET/PUT /admin/company (config.read / finance.write). The business name has its own
   second-person approval (Business name & documents); GSTIN lives in GST & invoices. Public fields: GET /legal/company. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, ApprovalPending, useApi } from '../api';
import { Off } from '../TurnOn';

type Officer = { name: string; email: string; phone: string; postalAddress: string; phonePublic: boolean };
type Company = { registeredBusinessName: string; brandName: string; registeredAddress: string; cin: string; grievanceOfficer: Officer; nodalContact: string;
  supportEmail: string; complaintAckHours: number; complaintResolveDays: number; courtCity: string; refundPolicyText: string; refundPolicyUpdatedAt: number | null };
const EMAIL = /^[^@\s<>]+@[^@\s<>]+\.[A-Za-z]{2,}$/;

export function CompanyLegal() {
  const { Card, ApiErr } = KIT; const q = useApi<Company>('/admin/company'); const me = useApi<{ perms: string[] }>('/admin/me/permissions');
  const [f, setF] = useState<Company | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  useEffect(() => { if (q.data) setF(q.data); }, [q.data]);
  const can = !!me.data?.perms.includes('finance.write');
  if (q.error) return <ApiErr msg={q.error} off={q.off} retry={q.reload} />;
  if (!f) return <p className="muted" role="status">Loading…</p>;
  const set = (p: Partial<Company>) => setF({ ...f, ...p }); const g = f.grievanceOfficer; const setG = (p: Partial<Officer>) => set({ grievanceOfficer: { ...g, ...p } });
  const bad = [g.email && !EMAIL.test(g.email.trim()) ? 'Grievance Officer email' : '', f.supportEmail && !EMAIL.test(f.supportEmail.trim()) ? 'Support email' : ''].filter(Boolean);
  const empty = ([['Registered business name', f.registeredBusinessName && !/^(vibeloop|loopvib)$/i.test(f.registeredBusinessName)], ['Registered address', f.registeredAddress], ['Grievance Officer name', g.name],
    ['Grievance Officer email', g.email], ['Grievance Officer postal address', g.postalAddress], ['Support email', f.supportEmail], ['Refund policy', f.refundPolicyText]] as [string, unknown][]).filter(([, v]) => !v).map(([k]) => k);
  const save = async () => { setBusy(true); setMsg(''); try { const { registeredBusinessName: _n, refundPolicyUpdatedAt: _u, ...body } = f; await api('/admin/company', { method: 'PUT', body }); setMsg('Saved successfully.'); q.reload(); } catch (e) { setMsg(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); } };
  const inp = (label: string, v: string, on: (s: string) => void, max = 200) => <label className="col">{label}<input aria-label={label} maxLength={max} disabled={!can} value={v} onChange={e => on(e.target.value)} /></label>;
  return <div className="grid">
    <Card title="Still empty"><p className="note">Until these are filled, the legal drafts keep their [brackets] and the website keeps its current text.</p>
      {empty.length ? <ul>{empty.map(k => <li key={k}>{k}</li>)}</ul> : <p className="small">Everything is filled.</p>}</Card>
    <Card title="Business">
      <p className="small">Registered business name: <b>{f.registeredBusinessName}</b> (changed in <a href="#/legaldesk">Business name &amp; documents</a>; a second finance person approves). GSTIN and GST legal name: <a href="#/taxdesk">GST &amp; invoices</a>.</p>
      {inp('Brand name', f.brandName, v => set({ brandName: v }), 60)}{inp('Registered address (not public)', f.registeredAddress, v => set({ registeredAddress: v }), 400)}
      {inp('CIN (optional, not public)', f.cin, v => set({ cin: v }), 30)}{inp('Support email', f.supportEmail, v => set({ supportEmail: v }))}
      {inp('Court city', f.courtCity, v => set({ courtCity: v }), 80)}{inp('Nodal contact (optional, not public)', f.nodalContact, v => set({ nodalContact: v }), 300)}
      <label className="col">Acknowledge complaints within (hours)<input type="number" min={1} max={72} disabled={!can} value={f.complaintAckHours} onChange={e => set({ complaintAckHours: Number(e.target.value) })} /></label>
      <label className="col">Resolve complaints within (days)<input type="number" min={1} max={30} disabled={!can} value={f.complaintResolveDays} onChange={e => set({ complaintResolveDays: Number(e.target.value) })} /></label></Card>
    <AccountCard can={can} />
    <AccountGateways can={can} />
    <Card title="Grievance Officer">
      {inp('Name', g.name, v => setG({ name: v }), 120)}{inp('Email', g.email, v => setG({ email: v }))}{inp('Postal address', g.postalAddress, v => setG({ postalAddress: v }), 400)}
      {inp('Phone (optional)', g.phone, v => setG({ phone: v }), 30)}
      <label className="row"><input type="checkbox" disabled={!can} checked={g.phonePublic} onChange={e => setG({ phonePublic: e.target.checked })} /> Show the phone number publicly</label>
      <p className="note mt">Preview (as the public sees it)</p>
      <address className="banner" style={{ fontStyle: 'normal' }}><b>Grievance Officer:</b> {g.name || '[name]'}<br />{f.registeredBusinessName}<br />{g.postalAddress || '[postal address]'}<br />
        Email: {g.email || '[email]'}{g.phonePublic && g.phone ? <><br />Phone: {g.phone}</> : null}<br />We acknowledge complaints within {f.complaintAckHours} hours and resolve them within {f.complaintResolveDays} days.</address></Card>
    <Card title="Refund and cancellation policy"><p className="note">Markdown, up to 20,000 characters.{f.refundPolicyUpdatedAt ? ` Last changed ${new Date(f.refundPolicyUpdatedAt).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}.` : ''}</p>
      <textarea aria-label="Refund policy" rows={14} maxLength={20000} disabled={!can} value={f.refundPolicyText} onChange={e => set({ refundPolicyText: e.target.value })} style={{ width: '100%' }} />
      <p className="small muted">{f.refundPolicyText.length} / 20000</p></Card>
    {can ? <div className="row">{bad.length ? <p className="small" role="alert">Not a valid email: {bad.join(', ')}</p> : null}<button className="btn prism" disabled={busy || bad.length > 0} onClick={save}>Save</button>{msg ? <p className="small" role="status">{msg}</p> : null}</div>
      : <p className="small muted">You can view these; changing them needs finance.write.</p>}
  </div>;
}

type Account = { holder: string; bank: string; last4: string; ifsc: string; by: string; approvedBy: string; at: number; matches: boolean };
const NONE = { holder: '', bank: '', number: '', again: '', ifsc: '', reason: '' };
/** Where everything LoopVib earns goes. Never a person's account; two people change it; the owner is told. */
function AccountCard({ can }: { can: boolean }) {
  const { Card } = KIT; const q = useApi<{ account: Account | null; name: string }>('/admin/company/account'); const [f, setF] = useState(NONE); const [open, setOpen] = useState(false); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const c = q.data?.account; const ok = f.holder.trim() && f.bank.trim() && /^[\d\s]{9,24}$/.test(f.number) && f.number === f.again && f.ifsc.trim().length === 11 && f.reason.trim().length >= 5;
  const save = async () => { setBusy(true); setMsg(''); try { await api('/admin/company/account', { method: 'PUT', body: f }); setMsg('Sent. Another person must approve it.'); setF(NONE); setOpen(false); q.reload(); } catch (e) { if (e instanceof ApprovalPending) { setMsg('Sent. Another person must approve it.'); setF(NONE); setOpen(false); } else setMsg((e as Error).message); } finally { setBusy(false); } };
  const inp = (label: string, k: keyof typeof NONE, max: number, num = false) => <label className="col">{label}<input aria-label={label} autoComplete="off" inputMode={num ? 'numeric' : undefined} maxLength={max} value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} /></label>;
  return <Card title="Company account"><p className="note">Everything LoopVib earns goes here and nowhere else, never to a person. The name must be the company's. Two people change it, and the owner is told.</p>
    {q.error ? <Off r={q} /> : c ? <p className="small"><b>{c.bank}</b>, account ending {c.last4}, {c.ifsc}<br />{c.holder}{c.matches ? '' : '. The company’s name has changed: enter the account again.'}<br /><span className="muted">Asked by {c.by}, approved by {c.approvedBy}</span></p> : <p className="small">Not set</p>}
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {can && !open ? <button className="btn" onClick={() => setOpen(true)}>{c ? 'Change' : 'Fill in'}</button> : null}
    {can && open ? <>{inp('Name on the account', 'holder', 120)}{inp('Bank', 'bank', 80)}{inp('Account number', 'number', 24, true)}{inp('Account number again', 'again', 24, true)}{inp('IFSC', 'ifsc', 11)}{inp('Why', 'reason', 300)}
      <div className="row mt"><button className="btn prism" disabled={busy || !ok} onClick={() => void save()}>Send for approval</button><button className="btn ghost" onClick={() => { setOpen(false); setF(NONE); }}>Cancel</button></div></> : null}
  </Card>;
}

const GATEWAY: Record<string, string> = { razorpay: 'Razorpay', cashfree: 'Cashfree', phonepe: 'PhonePe', paytm: 'Paytm', payu: 'PayU' };
/** Which gateways pay into the company account (backend company_account.py). No real payment is taken by one that isn't confirmed. */
function AccountGateways({ can }: { can: boolean }) {
  const { Card, Pill } = KIT; const q = useApi<{ missing: string | null; gateways: { name: string; confirmed: boolean }[]; income: { name: string }[] }>('/admin/company/account/gateways');
  const [last, setLast] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const d = q.data; const put = async (body: Record<string, unknown>) => { setBusy(true); setMsg(''); try { await api('/admin/company/account/gateways', { method: 'PUT', body }); setMsg('Saved successfully.'); q.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Gateways that pay into it">{!d ? <p className="note">{q.error || 'Loading…'}</p> : <>
    <p className="small">What goes there: {d.income.map(x => x.name.toLowerCase()).join('; ')}. A store’s own share is sent to the store by the payment company.</p>
    {d.missing ? <p className="note" role="status">No real payment is taken: {d.missing}.</p> : <><p className="note">Look in the gateway’s own page where it pays out, and type the last 4 digits shown there. After a change of the account, confirm each one again.</p>
      <table className="tbl"><thead><tr><th>Gateway</th><th>Pays into it</th><th></th></tr></thead><tbody>{d.gateways.map(g => { const n = GATEWAY[g.name] ?? g.name; return <tr key={g.name}><td>{n}</td><td><Pill tone={g.confirmed ? 'mint' : 'amber'}>{g.confirmed ? 'Confirmed' : 'Not confirmed'}</Pill></td>
        <td>{!can ? null : g.confirmed ? <button className="btn sm" disabled={busy} onClick={() => void put({ gateway: g.name, yes: false })}>Take back</button>
          : <div className="row"><input className="narrow" inputMode="numeric" maxLength={4} aria-label={`Last 4 digits shown by ${n}`} placeholder="Last 4 digits" value={last[g.name] ?? ''} onChange={e => setLast({ ...last, [g.name]: e.target.value.replace(/\D/g, '') })} />
            <button className="btn sm" disabled={busy || (last[g.name] ?? '').length !== 4} onClick={() => void put({ gateway: g.name, last4: last[g.name], yes: true })}>Confirm</button></div>}</td></tr>; })}</tbody></table></>}
    {msg ? <p className="small" role="status">{msg}</p> : null}</>}</Card>;
}
