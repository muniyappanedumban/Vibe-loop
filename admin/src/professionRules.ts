// R129 / R132 screen 65: certificates per profession (vibeloop8: GET/PUT /admin/trust/rules → professions). Pure; test/professionRules.test.ts.
export type Level = 'needed' | 'optional' | 'off';
export type Profession = { label: string; enabled: boolean; items: Record<string, Level>; from?: Record<string, number> };
export type Professions = Record<string, Profession>;
export const LEVELS: Level[] = ['needed', 'optional', 'off'];
/** What a profession can be asked for. adult_area is left out on purpose: no 18+ content at all (R127). */
export const ITEMS: [string, string][] = [['professional_licence', 'Professional registration or licence'], ['pro', 'Pro seal check'], ['business_reg', 'Business registration'], ['charity_reg', 'Charity registration'],
  ['pan', 'PAN'], ['bank', 'Bank account'], ['passport', 'Passport'], ['driving_licence', 'Driving licence'], ['voter_id', 'Voter ID'], ['aadhaar', 'Aadhaar (masked only)'], ['selfie', 'Selfie'], ['gstin', 'GSTIN'], ['udyam', 'Udyam']];
export const itemName = (k: string) => ITEMS.find(([x]) => x === k)?.[1] ?? k.replace(/_/g, ' ');
/** GST and Udyam are optional only, for every profession (R128); the server refuses it too. */
export const levelsFor = (item: string): Level[] => (item === 'gstin' || item === 'udyam' ? ['optional', 'off'] : LEVELS);
/** A profession's id from its name, as the server accepts it, or null. */
export function professionId(label: string): string | null {
  const id = label.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 31);
  return /^[a-z][a-z0-9_]{1,30}$/.test(id) ? id : null;
}
const canon = (p: Profession | undefined) => JSON.stringify(p ? [p.label, p.enabled, Object.entries(p.items).sort()] : null);
/** The PUT replaces the whole list, so one edit is laid over a fresh read. If someone changed the same profession meanwhile, nothing is sent. */
export function mergeEdit(fresh: Professions, loaded: Professions, id: string, next: Profession): { professions?: Professions; conflict?: true } {
  return canon(fresh[id]) !== canon(loaded[id]) ? { conflict: true } : { professions: { ...fresh, [id]: next } };
}
