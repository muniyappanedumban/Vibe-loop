import { api } from './api';
import { SUPPORT_EMAIL, supportOf, type CompanyAnswer } from './grievanceModel';
import { useLoad } from './ui';

let asked: Promise<CompanyAnswer | null> | null = null;   // once per visit
const company = () => (asked ??= api<CompanyAnswer>('/legal/company').catch(() => { asked = null; return null; }));
/** The support address from Admin > Company & legal; the built-in one until it is set. */
export function SupportMail({ subject }: { subject?: string }) {
  const q = useLoad(company, []); const to = q.data ? supportOf(q.data) : SUPPORT_EMAIL;
  return <a href={`mailto:${to}${subject ? `?subject=${encodeURIComponent(subject)}` : ''}`}>{to === SUPPORT_EMAIL ? 'Email support' : to}</a>;   // owner 15 Dec: the old company name is never shown
}
