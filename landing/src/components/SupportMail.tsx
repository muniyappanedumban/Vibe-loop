import { COMPANY } from '../content/company';
import { useCompany } from '../lib/businessName';

/** The support address: Admin > Company & legal decides it; until it is set, the built-in one. */
export function SupportMail({ subject }: { subject?: string }) {
  const { supportEmail } = useCompany();
  return <a href={`mailto:${supportEmail}${subject ? `?subject=${encodeURIComponent(subject)}` : ''}`}>{supportEmail}</a>;
}
/** A written text that names the built-in address, shown with today's. */
export function WithSupport({ text }: { text: string }) { const { supportEmail } = useCompany(); return <>{text.split(COMPANY.email).join(supportEmail)}</>; }
