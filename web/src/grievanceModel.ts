// R125 J10 row 8 (IT Rules 2021 r.3(2), Consumer Protection (E-Commerce) Rules 2020 r.4/5): every Ads Manager page shows who handles
// grievances, how to reach them and the times we commit to. Source: GET /speakup/grievance-officer (public; the same one the app uses).
// Never blank: if the server can't be reached or nothing is published, say how to complain, with the support email.
export const SUPPORT_EMAIL = 'support@dendo.store';
export type GrievanceAnswer = { configured?: boolean; title?: string; body?: string; contacts?: { type?: string; label?: string; value?: string }[]; ackHours?: number; resolveDays?: number };
export type GrievanceView = { title: string; body: string; contacts: { kind: 'email' | 'phone' | 'link' | 'text'; label: string; value: string; href?: string }[]; times: string; pending: boolean };

/** vl5tab: GET /legal/company (Admin > Company & legal details). Used when the grievance page isn't published. */
export type CompanyAnswer = { supportEmail?: string; grievanceOfficer?: { name?: string; email?: string; postalAddress?: string; phone?: string } };
const okEmail = (v: unknown): v is string => typeof v === 'string' && /^[^@\s<>]+@[^@\s<>]+\.[A-Za-z]{2,}$/.test(v.trim());

/** The address an admin set, or the built-in one. */
export const supportOf = (co?: CompanyAnswer | null): string => (okEmail(co?.supportEmail) ? co!.supportEmail!.trim() : SUPPORT_EMAIL);

export function grievanceView(d: GrievanceAnswer | null | undefined, co?: CompanyAnswer | null): GrievanceView {
  const times = d && Number.isFinite(d.ackHours) && Number.isFinite(d.resolveDays) ? `We acknowledge within ${d.ackHours} hours and resolve within ${d.resolveDays} days.` : '';
  const contacts = (d?.contacts ?? []).filter(c => typeof c?.value === 'string' && c.value.trim()).map(c => {
    const v = c.value!.trim(), kind = c.type === 'email' ? 'email' : c.type === 'phone' ? 'phone' : /^https:\/\//.test(v) ? 'link' : 'text';
    return { kind, label: (c.label || '').trim() || v, value: v, href: kind === 'email' ? `mailto:${v}` : kind === 'phone' ? `tel:${v.replace(/[^\d+]/g, '')}` : kind === 'link' ? v : undefined } as GrievanceView['contacts'][number];
  });
  const go = co?.grievanceOfficer, sup = supportOf(co);
  if ((!d || d.configured !== true || !contacts.length) && go?.name?.trim() && okEmail(go.email)) {
    const c: GrievanceView['contacts'] = [{ kind: 'email', label: go.email.trim(), value: go.email.trim(), href: `mailto:${go.email.trim()}` }];
    if (go.phone?.trim()) c.push({ kind: 'phone', label: go.phone.trim(), value: go.phone.trim(), href: `tel:${go.phone.replace(/[^\d+]/g, '')}` });
    return { title: 'Grievance Officer', body: [go.name.trim(), go.postalAddress?.trim()].filter(Boolean).join(', '), contacts: c, times, pending: false };
  }
  const shown = sup === SUPPORT_EMAIL ? 'Email support' : sup;   // the old company name is never shown; an address saved by the admin is
  if (!d || d.configured !== true || !contacts.length)
    return { title: 'Complaints', body: 'Have a complaint? Send it through Helpdesk or by email.', contacts: [{ kind: 'email', label: shown, value: shown, href: `mailto:${sup}` }], times, pending: true };
  return { title: (d.title || '').trim() || 'Grievance Officer', body: (d.body || '').trim(), contacts, times, pending: false };
}
