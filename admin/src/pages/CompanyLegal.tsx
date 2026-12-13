/* vl5tab: Company & legal details. GET/PUT /admin/company (config.read / finance.write). The business name has its own
   second-person approval (Business name & documents); GSTIN lives in GST & invoices. Public fields: GET /legal/company. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Officer = { name: string; email: string; phone: string; postalAddress: string; phonePublic: boolean };
type Company = { registeredBusinessName: string; brandName: string; registeredAddress: string; cin: string; grievanceOfficer: Officer; nodalContact: string;
  supportEmail: string; complaintAckHours: number; complaintResolveDays: number; courtCity: string; refundPolicyText: string; refundPolicyUpdatedAt: number | null };
const EMAIL = /^[^@\s<>]+@[^@\s<>]+\.[A-Za-z]{2,}$/;

export function CompanyLegal() {
  const { Card, ApiErr } = KIT; const q = useApi<Company>('/admin/company'); const me = useApi<{ perms: string[] }>('/admin/me/permissions');
  const [f, setF] = useState<Company | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  useEffect(() => { if (q.data) setF(q.data); }, [q.data]);
  const can = !!me.data?.perms.includes('finance.write');
  if (q.error) return <ApiErr msg={q.error} retry={q.reload} />;
  if (!f) return <p className="muted" role="status">Loading…</p>;
  const set = (p: Partial<Company>) => setF({ ...f, ...p }); const g = f.grievanceOfficer; const setG = (p: Partial<Officer>) => set({ grievanceOfficer: { ...g, ...p } });
  const bad = [g.email && !EMAIL.test(g.email.trim()) ? 'Grievance Officer email' : '', f.supportEmail && !EMAIL.test(f.supportEmail.trim()) ? 'Support email' : ''].filter(Boolean);
  const empty = ([['Registered business name', f.registeredBusinessName && !/^(vibeloop|loopvib)$/i.test(f.registeredBusinessName)], ['Registered address', f.registeredAddress], ['Grievance Officer name', g.name],
    ['Grievance Officer email', g.email], ['Grievance Officer postal address', g.postalAddress], ['Support email', f.supportEmail], ['Refund policy', f.refundPolicyText]] as [string, unknown][]).filter(([, v]) => !v).map(([k]) => k);
  const save = async () => { setBusy(true); setMsg(''); try { const { registeredBusinessName: _n, refundPolicyUpdatedAt: _u, ...body } = f; await api('/admin/company', { method: 'PUT', body }); setMsg('Saved'); q.reload(); } catch (e) { setMsg(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); } };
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
