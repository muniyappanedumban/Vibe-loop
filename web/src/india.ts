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
  if (/^(0[1-9]|[1-3]\d)[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/.test(t) && +t.slice(0, 2) <= 38) return gstinCheckOk(t) ? null : 'This GSTIN\u2019s last character doesn\u2019t match. Check it for a typo.';
  return 'Enter a 15-character GSTIN or a 10-character PAN.';
}
/** GSTIN check character (mod 36, weights 1/2 alternating). State codes 01–38 (38 = Ladakh). */
export function gstinCheckOk(g: string): boolean {
  const A = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'; let sum = 0;
  for (let i = 0; i < 14; i++) { const p = A.indexOf(g[i]) * (i % 2 ? 2 : 1); sum += Math.floor(p / 36) + (p % 36); }
  return A[(36 - (sum % 36)) % 36] === g[14];
}
/** A date of birth the way it is said, to be confirmed before it is saved for good: 1998-04-12 is 12 April 1998. */
export const birthText = (d: string) => new Date(`${d}T00:00:00Z`).toLocaleDateString('en-IN', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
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
/** A saved campaign's audience country as words; an empty or missing list is India (ads run in India only). */
export const countriesLabel = (c: unknown) => { const l = Array.isArray(c) ? c.filter((x): x is string => typeof x === 'string') : []; return (l.length ? l : ['IN']).map(x => x === 'IN' ? 'India' : x).join(', '); };
/** An older campaign that targeted somewhere other than India: say so before a save makes it India only. */
export const notOnlyIndia = (countries: string) => countries.split(',').map(x => x.trim().toUpperCase()).filter(Boolean).some(x => x !== 'IN');
