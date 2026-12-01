// India-only forms (owner R44 item 11): +91 mobile numbers, 6-digit PIN, states/UTs from the server's /geo/states (geo_india.py),
// GSTIN/PAN shapes, INR and IST (api.ts rupees/when). Pure, tested in web/test/india.test.ts.
/** A 10-digit Indian mobile number as +91XXXXXXXXXX, or null. Accepts spaces, dashes, a leading 0, +91 or 91. Empty → ''. */
export function indianMobile(raw: string): string | null {
  const d = raw.replace(/[\s()-]/g, '');
  if (!d) return '';
  const m = d.match(/^(?:\+91|91|0)?([6-9]\d{9})$/);
  return m ? `+91${m[1]}` : null;
}
/** India Post PIN: 6 digits, never starting with 0. */
export const isPin = (p: string) => /^[1-9]\d{5}$/.test(p.trim());
/** GSTIN (15: state code, PAN, entity, Z, check) or PAN (10). Empty is allowed (optional field). */
export function taxIdProblem(raw: string): string | null {
  const t = raw.trim().toUpperCase();
  if (!t) return null;
  if (/^[A-Z]{5}\d{4}[A-Z]$/.test(t)) return null;
  if (/^(0[1-9]|[1-3]\d)[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/.test(t)) return null;
  return 'Enter a 15-character GSTIN or a 10-character PAN.';
}
export type IndianAddress = { line: string; city: string; state: string; pin: string };
/** One address string for the server's single field: "line, city, State PIN" (only the parts filled in). */
export const joinAddress = (a: IndianAddress) => [a.line.trim(), a.city.trim(), [a.state, a.pin.trim()].filter(Boolean).join(' ')].filter(Boolean).join(', ');
export function addressProblem(a: IndianAddress): string | null {
  const any = a.line.trim() || a.city.trim() || a.state || a.pin.trim();
  if (!any) return null;
  if (!a.state) return 'Choose the state or union territory.';
  if (!isPin(a.pin)) return 'Enter the 6-digit PIN code.';
  return null;
}
/** Ads run in India only: whatever a saved campaign or template says, the web sends IN. */
export const INDIA_ONLY = ['IN'] as const;
