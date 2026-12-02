// R132 (owner-approved R126 prototype screens 15, 30, 74): Trustcheck, advertiser type, Studio creatives and the Trusted Business seal.
// Pure rules only (tested in test/trustModel.test.ts). Every part sits behind its own admin switch from /app-config features and is
// OFF unless the switch is exactly true (same pattern as 'adworks.looks'). The server decides and enforces; the web only shows.
type Features = Record<string, unknown> | null | undefined;

export const TRUSTCHECK_FLAG = 'adworks.trustcheck';
export const ADVERTISER_TYPE_FLAG = 'adworks.advertiserType';
export const STUDIO_CREATIVES_FLAG = 'adworks.studioCreatives';
export const TRUSTED_SEAL_FLAG = 'adworks.trustedSeal';
const on = (key: string) => (f: Features) => f?.[key] === true;
export const trustcheckOn = on(TRUSTCHECK_FLAG);
export const advertiserTypeOn = on(ADVERTISER_TYPE_FLAG);
export const studioCreativesOn = on(STUDIO_CREATIVES_FLAG);
export const trustedSealOn = on(TRUSTED_SEAL_FLAG);

// ---------- Trustcheck slabs ----------
export type SlabKey = 'local' | 'regional' | 'national' | 'charity';
export type Slab = { key: SlabKey; name: string; price: number; note: string };   // price in paise, incl. GST, one time
/** Fallback prices (paise) used only when the server sends none. The server config is the source of truth. */
export const FALLBACK_SLABS: Slab[] = [
  { key: 'local', name: 'Local', price: 17900, note: 'One city or PIN area' },
  { key: 'regional', name: 'Regional', price: 44900, note: 'Up to 3 states' },
  { key: 'national', name: 'National', price: 129900, note: 'All of India' },
  { key: 'charity', name: 'Registered charity', price: 0, note: '12A/80G proof' },
];
const KEYS = FALLBACK_SLABS.map(s => s.key);
/** Server prices win slab by slab; a missing, negative or non-integer price keeps the fallback. Charity is always free. */
export function mergeSlabs(server: unknown): Slab[] {
  const m = server && typeof server === 'object' ? server as Record<string, unknown> : {};
  return FALLBACK_SLABS.map(s => {
    if (s.key === 'charity') return s;
    const v = m[s.key];
    const price = typeof v === 'number' && Number.isInteger(v) && v >= 0 ? v : (v && typeof v === 'object' && Number.isInteger((v as { price?: unknown }).price) && (v as { price: number }).price >= 0 ? (v as { price: number }).price : s.price);
    return { ...s, price };
  });
}
/** Which slab fits: a registered charity is free; otherwise by how many states the ads reach (0/1 with one city → local). */
export function pickSlab(p: { charity?: boolean; states?: number; wholeIndia?: boolean }): SlabKey {
  if (p.charity) return 'charity';
  if (p.wholeIndia || (p.states ?? 1) > 3) return 'national';
  if ((p.states ?? 1) > 1) return 'regional';
  return 'local';
}
export const isSlabKey = (x: unknown): x is SlabKey => typeof x === 'string' && (KEYS as string[]).includes(x);

// ---------- documents (from the Trust Vault) ----------
export type DocKey = 'pan' | 'gstin' | 'udyam' | 'personId' | 'charityProof';
export type Need = 'needed' | 'optional';
export type DocState = 'in_vault' | 'added' | 'not_added' | 'realmark';
export const DOC_NAMES: Record<DocKey, string> = { pan: 'PAN', gstin: 'GSTIN', udyam: 'Udyam / registration', personId: 'Authorised person ID', charityProof: '12A / 80G proof' };
/** GSTIN and Udyam are never required to advertise, whatever the server or slab says. */
export const ALWAYS_OPTIONAL: readonly DocKey[] = ['gstin', 'udyam'];
export function docNeed(doc: DocKey, slab: SlabKey, serverSays?: Need): Need {
  if (ALWAYS_OPTIONAL.includes(doc)) return 'optional';
  if (doc === 'pan' || doc === 'personId') return 'needed';
  if (doc === 'charityProof') return slab === 'charity' ? 'needed' : 'optional';
  return serverSays === 'needed' ? 'needed' : 'optional';
}
export type VaultDoc = { key: string; state?: string };
const STATES: DocState[] = ['in_vault', 'added', 'not_added', 'realmark'];
/** The documents table for a slab, with the vault state of each (unknown → not added; person ID → Realmark check). */
export function docRows(slab: SlabKey, vault: VaultDoc[] | null): { key: DocKey; name: string; need: Need; state: DocState }[] {
  const keys: DocKey[] = ['pan', 'gstin', 'udyam', 'personId', ...(slab === 'charity' ? ['charityProof' as const] : [])];
  return keys.map(key => {
    const v = vault?.find(d => d.key === key)?.state;
    const state: DocState = STATES.includes(v as DocState) ? v as DocState : key === 'personId' ? 'realmark' : 'not_added';
    return { key, name: DOC_NAMES[key], need: docNeed(key, slab), state };
  });
}
export const STATE_TEXT: Record<DocState, [string, 'ok' | 'muted' | 'warn']> = { in_vault: ['In vault', 'ok'], added: ['Added', 'ok'], not_added: ['Not added', 'muted'], realmark: ['Use Realmark check', 'warn'] };

// ---------- advertiser type ----------
export type AdvType = 'individual' | 'business' | 'agency' | 'organisation' | 'political' | 'regulated';
export const ADV_TYPES: { key: AdvType; name: string; check: string; needs?: string }[] = [
  { key: 'individual', name: 'Individual', check: 'Realmark check' },
  { key: 'business', name: 'Business', check: 'Trustcheck slab' },
  { key: 'agency', name: 'Agency', check: 'Agency + client letters' },
  { key: 'organisation', name: 'Organisation / NGO', check: 'Darpan / 12A' },
  { key: 'political', name: 'Political', check: 'ECI pre-certificate, ad library', needs: 'Political ads in election periods need an ECI / Media Certification (MCMC) certificate and appear in the public ad library with spend.' },
  { key: 'regulated', name: 'Regulated', check: 'Licence by sector', needs: 'Regulated sectors (for example health, finance, education) need the sector licence before ads run.' },
];
/** Extra certificate a type must upload before its ads can run, or null. */
export const extraNeed = (t: AdvType): 'eci_mcmc' | 'licence' | null => t === 'political' ? 'eci_mcmc' : t === 'regulated' ? 'licence' : null;

// ---------- Studio creatives ----------
export type StudioCreative = { id: string; title: string; madeWith: string; size?: string; status: string; ai?: boolean };
/** The "Made with AI" label: shown whenever the server or the tool says AI was used, and nothing on the web can drop it. */
export const madeWithAi = (c: Pick<StudioCreative, 'ai' | 'madeWith'>) => c.ai === true || /\bAI\b/.test(c.madeWith);
/** Labels for a creative; an edit can never remove 'Made with AI' once it applies. */
export function creativeLabels(c: Pick<StudioCreative, 'ai' | 'madeWith'>, requested: string[] = []): string[] {
  const out = requested.filter(l => l !== 'Made with AI');
  return madeWithAi(c) ? ['Made with AI', ...out] : out;
}
export const STUDIO_TOOLS = [['Short video ad', '9:16 · 6–30 s'], ['Feed video', '1:1 or 4:5'], ['Poster', 'From your themes'], ['Audio ad', 'Text to audio']] as const;

// ---------- Trusted Business seal ----------
/** Shown only when the switch is on AND the server says this advertiser passed Trustcheck. */
export const showSeal = (f: Features, trusted: unknown) => trustedSealOn(f) && trusted === true;
export const SEAL_GREEN = '#1d8a4f';
