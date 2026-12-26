// R123/R132 Trust & Seals, the person's side (server contract: .coord/R123_DESIGN_vibeloop8.md §12, trust.py). Pure: forms, words, what may be sent.
// An Aadhaar number is never read, kept or sent: last 4 digits only, and only the masked picture.
export type Doc = { id: string; kind: string; last4: string | null; status: string; reason: string | null; reuploadDue: number | null; validUntil: number | null; at: number };
export type Check = { id: string; kind: string; scope: string; docs: string[]; status: string; reason: string | null; at: number; decidedAt: number | null };
export type MySeal = { type: string; plan?: string | null; until?: number | null; showGlow: boolean; showHush: boolean; status: string };
export type Catalogue = { seals: { type: string; glow: boolean; hush: boolean }[]; notice: string; noticeText: string | null; aadhaarNote?: string };
export type Draft = { kind: string; number: string; last4: string; fields: Record<string, string>; files: string[]; /** DD/MM/YYYY, only where the paper ends */ ends?: string };
/** both: exactly two files, in this order (trust.py shop_proof); its fields are optional */
/** named: only on a page that asks for it by name (a driver's papers). ends: 'must' always asks the last day; true asks it on a page that says so. pics: exactly this many photos */
type Def = { label: string; named?: boolean; ends?: true | 'must'; pics?: string[]; both?: [string, string]; num?: string; re?: RegExp; eg?: string; fields: [string, string][] };
export const DOCS: Record<string, Def> = {
  pan: { label: 'PAN', num: 'PAN number', re: /^[A-Z]{5}\d{4}[A-Z]$/, eg: 'ABCPE1234F', fields: [['name', 'Name on the PAN']] },
  aadhaar: { label: 'Aadhaar (masked)', fields: [['name', 'Name on the Aadhaar'], ['yob', 'Year of birth']] },
  passport: { label: 'Passport', num: 'Passport number', re: /^[A-Z]\d{7}$/, eg: 'A1234567', fields: [['name', 'Name on the passport'], ['dob', 'Date of birth']] },
  driving_licence: { label: 'Driving licence', ends: true, num: 'Licence number', re: /^[A-Z0-9-]{8,20}$/, eg: 'TN2920200001234', fields: [['name', 'Name on the licence'], ['dob', 'Date of birth']] },
  voter_id: { label: 'Voter ID', num: 'Voter ID number', re: /^[A-Z]{3}\d{7}$/, eg: 'ABC1234567', fields: [['name', 'Name on the card']] },
  professional_licence: { label: 'Professional licence', num: 'Registration number', re: /^[A-Z0-9/-]{3,30}$/, eg: 'TNMC/12345', fields: [['name', 'Name on the licence'], ['council', 'Council or body']] },
  charity_reg: { label: 'Charity registration', num: 'Registration number', re: /^[A-Z0-9/-]{3,30}$/, eg: 'TN/2020/0001', fields: [['legalName', 'Registered name']] },
  business_reg: { label: 'Company papers', num: 'Registration number', re: /^[A-Z0-9-]{5,30}$/, eg: 'U12345TN2020PTC1', fields: [['legalName', 'Registered name']] },
  fssai: { label: 'FSSAI licence or registration', num: 'FSSAI number', re: /^[12]\d{13}$/, eg: '12345678901234', fields: [['legalName', 'Name on the licence'], ['address', 'Address on the licence']] },
  shop_proof: { label: 'Small shop: photo and bill', both: ['a photo of your shop', 'a bill or bank statement'], fields: [['legalName', 'Shop name (optional)']] },
  vehicle_papers: { label: 'Vehicle papers', named: true, ends: 'must', num: 'Vehicle number', re: /^[A-Z0-9-]{6,15}$/, eg: 'TN29AB1234', fields: [['name', 'Owner on the papers']] },
  vehicle_insurance: { label: 'Vehicle insurance', named: true, ends: 'must', num: 'Policy number', re: /^[A-Z0-9/-]{5,40}$/, eg: 'OG-25-1234-5678', fields: [['name', 'Name on the insurance']] },
  vehicle_photos: { label: 'Vehicle photos', named: true, pics: ['the front', 'the back', 'the left side', 'the right side'], fields: [] },
  teaching_paper: { label: 'Teaching paper', named: true, fields: [['name', 'Name on the paper'], ['school', 'School, college or body']] },
  gstin: { label: 'GSTIN (optional)', num: 'GSTIN', re: /^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/, eg: '33ABCDE1234F1Z5', fields: [['legalName', 'Name on the GST certificate']] },
  udyam: { label: 'Udyam (optional)', num: 'Udyam number', re: /^UDYAM-[A-Z]{2}-\d{2}-\d{7}$/, eg: 'UDYAM-TN-01-0000001', fields: [['legalName', 'Name on the Udyam certificate']] },
};
export const CHECKS: { kind: string; label: string; purpose: string }[] = [{ kind: 'realmark', label: 'Realmark: this is really me', purpose: 'just_me' }, { kind: 'maker', label: 'Maker: I make content', purpose: 'content_maker' },
  { kind: 'inner_circle', label: 'Inner Circle: exclusive content', purpose: 'content_maker' }, { kind: 'pro', label: 'Pro: my profession', purpose: 'professional' }, { kind: 'teacher', label: 'Checked by us: I teach', purpose: '' }, { kind: 'seva', label: 'Seva: a charity', purpose: 'business' },
  { kind: 'trusted_business', label: 'Trusted Business', purpose: 'business' }];
/** Trustcheck (screen 8) is asked for one size of business; every other check has none. */
export const SLABS: [string, string][] = [['local', 'One town or area'], ['regional', 'One state'], ['national', 'All over India'], ['seva', 'Charity']];
export const BUSINESS = 'trusted_business';
export const checkBody = (c: { kind: string; slab: string; scope: string; docs: string[]; notice: string }) => ({ kind: c.kind, ...(c.kind === BUSINESS ? { slab: c.slab } : {}), scope: c.scope, docs: c.docs, consent: true, noticeVersion: c.notice });
const clean = (s: string) => s.replace(/\s/g, '').toUpperCase(); const long = (s: string) => /\d{12}/.test(s.replace(/[\s-]/g, ''));
/** '31/12/2027' → the last moment of that day in India; null when it is no real day. */
export function lastDay(text: string): number | null {
  const m = /^\s*(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\s*$/.exec(text); if (!m) return null; const [d, mo, y] = [Number(m[1]), Number(m[2]), Number(m[3])];
  const t = new Date(Date.UTC(y, mo - 1, d)); return t.getUTCDate() === d && t.getUTCMonth() === mo - 1 ? t.getTime() + 86_400_000 - 1 - 19_800_000 : null;
}
export function docProblem(d: Draft, now = Date.now()): string | null {
  const k = DOCS[d.kind]; if (!k) return 'Choose a document.';
  if (d.kind === 'aadhaar') { if (!/^\d{4}$/.test(d.last4)) return 'Only the last 4 digits of the Aadhaar number.'; } else if (k.re && !k.re.test(clean(d.number))) return `That ${k.num} doesn’t look right${k.eg ? ` (for example ${k.eg})` : ''}.`;
  for (const [f, label] of k.fields) { const v = (d.fields[f] ?? '').trim(); if (!v && !k.both) return `Fill in: ${label}.`; if (long(v)) return 'Never type an Aadhaar number here.'; }
  if (d.ends !== undefined || k.ends === 'must') { const t = lastDay(d.ends ?? ''); if (t == null) return 'Type the last day, for example 31/12/2027.'; if (t <= now) return 'That paper has ended already.'; }
  if (k.pics) return d.files.length === k.pics.length ? null : `Now add ${k.pics[d.files.length] ?? k.pics[0]}.`;
  if (k.num && /^\d{12}$/.test(clean(d.number))) return 'That looks like an Aadhaar number. It is never kept, so please don’t send it.';
  if (k.both) return d.files.length === 2 ? null : `Add ${k.both[0]} first, then ${k.both[1]}.`;
  return d.files.length ? null : 'Add a photo or PDF of the document.';
}
/** Exactly what is sent. Built field by field, so nothing else typed on the page can go along. */
export function docBody(d: Draft) {
  const fields = Object.fromEntries(DOCS[d.kind].fields.map(([f]) => [f, (d.fields[f] ?? '').trim()]).filter(([, v]) => v));
  const until = lastDay(d.ends ?? ''), ends = until != null ? { validUntil: until } : {};
  if (!DOCS[d.kind].num && d.kind !== 'aadhaar') return { kind: d.kind, fields, files: d.files, ...ends };
  return d.kind === 'aadhaar' ? { kind: d.kind, last4: d.last4, fields, files: d.files, ...ends } : { kind: d.kind, number: clean(d.number), fields, files: d.files, ...ends };
}
const DOC_WORDS: Record<string, string> = { added: 'Saved. Not used for anything yet', in_review: 'Being checked', accepted: 'Accepted', old: 'Counts until the new one is checked', refused: 'Not accepted', reupload: 'Please upload it again', expired: 'Out of date', withdrawn: 'Withdrawn' };
const CHECK_WORDS: Record<string, string> = { in_review: 'Being checked by a person on our team', approved: 'Approved', refused: 'Not approved', unable: 'We couldn’t check it', withdrawn: 'You withdrew it' };
const day = (t: number) => new Date(t).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' });
export const docLine = (d: Doc) => [DOC_WORDS[d.status] ?? d.status, d.status === 'reupload' && d.reuploadDue ? `by ${day(d.reuploadDue)}` : '', d.reason ?? ''].filter(Boolean).join(' · ');
export const checkLine = (c: Check) => [CHECK_WORDS[c.status] ?? c.status, c.reason ?? ''].filter(Boolean).join(' · ');
export const usable = (d: Doc) => ['added', 'in_review', 'accepted'].includes(d.status);
/** trustHistory (OFF): every check that was decided or withdrawn, newest decision first, and whether it can be sent again (not approved, or not possible to check). */
export const decided = (cs: Check[]) => cs.filter(c => c.status !== 'in_review').map(c => ({ ...c, again: c.status === 'refused' || c.status === 'unable' }))
  .sort((a, b) => (b.decidedAt ?? b.at) - (a.decidedAt ?? a.at));
/** The documents of a check sent again: only those that can still be used, at most six. */
export const againDocs = (want: unknown, docs: Doc[]): string[] => (Array.isArray(want) ? docs.filter(d => usable(d) && want.includes(d.id)).map(d => d.id).slice(0, 6) : []);
