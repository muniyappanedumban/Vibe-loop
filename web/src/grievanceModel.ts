// R125 J10 row 8 (IT Rules 2021 r.3(2), Consumer Protection (E-Commerce) Rules 2020 r.4/5): every Ads Manager page shows who handles
// grievances, how to reach them and the times we commit to. Source: GET /speakup/grievance-officer (public; the same one the app uses).
// Never blank: if the server can't be reached or nothing is published, say "details coming soon" with the support email.
export const SUPPORT_EMAIL = 'support@dendo.store';
export type GrievanceAnswer = { configured?: boolean; title?: string; body?: string; contacts?: { type?: string; label?: string; value?: string }[]; ackHours?: number; resolveDays?: number };
export type GrievanceView = { title: string; body: string; contacts: { kind: 'email' | 'phone' | 'link' | 'text'; label: string; value: string; href?: string }[]; times: string; pending: boolean };

export function grievanceView(d: GrievanceAnswer | null | undefined): GrievanceView {
  const times = d && Number.isFinite(d.ackHours) && Number.isFinite(d.resolveDays) ? `We acknowledge within ${d.ackHours} hours and resolve within ${d.resolveDays} days.` : '';
  const contacts = (d?.contacts ?? []).filter(c => typeof c?.value === 'string' && c.value.trim()).map(c => {
    const v = c.value!.trim(), kind = c.type === 'email' ? 'email' : c.type === 'phone' ? 'phone' : /^https:\/\//.test(v) ? 'link' : 'text';
    return { kind, label: (c.label || '').trim() || v, value: v, href: kind === 'email' ? `mailto:${v}` : kind === 'phone' ? `tel:${v.replace(/[^\d+]/g, '')}` : kind === 'link' ? v : undefined } as GrievanceView['contacts'][number];
  });
  if (!d || d.configured !== true || !contacts.length)
    return { title: 'Grievance Officer', body: 'Grievance Officer details coming soon. File a grievance via Help & support.', contacts: [{ kind: 'email', label: 'Support', value: SUPPORT_EMAIL, href: `mailto:${SUPPORT_EMAIL}` }], times, pending: true };
  return { title: (d.title || '').trim() || 'Grievance Officer', body: (d.body || '').trim(), contacts, times, pending: false };
}
