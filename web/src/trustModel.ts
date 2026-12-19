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
export type SlabKey = 'local' | 'regional' | 'national' | 'seva';
export type Slab = { key: SlabKey; name: string; price: number | null; note: string };   // price in paise, incl. GST, one time; null = not published
/** No prices here: an amount is shown only when the admin's price list publishes it (the prototype's numbers were samples). */
export const TRUST_SLABS: Slab[] = [
  { key: 'local', name: 'Local', price: null, note: 'One city or PIN area' },
  { key: 'regional', name: 'Regional', price: null, note: 'Up to 3 states' },
  { key: 'national', name: 'National', price: null, note: 'All of India' },
  { key: 'seva', name: 'Registered charity', price: 0, note: '12A/80G proof' },
];
const KEYS = TRUST_SLABS.map(s => s.key);
/** Published price per slab; a missing, negative or non-integer one is null (never a made-up amount). Charity is always free. */
export function mergeSlabs(server: unknown): Slab[] {
  const m = server && typeof server === 'object' ? server as Record<string, unknown> : {};
  return TRUST_SLABS.map(s => {
    if (s.key === 'seva') return s;
    const v = m[s.key];
    const price = typeof v === 'number' && Number.isInteger(v) && v >= 0 ? v : (v && typeof v === 'object' && Number.isInteger((v as { price?: unknown }).price) && (v as { price: number }).price >= 0 ? (v as { price: number }).price : s.price);
    return { ...s, price };
  });
}
/** Which slab fits: a registered charity is free; otherwise by how many states the ads reach (0/1 with one city → local). */
export function pickSlab(p: { charity?: boolean; states?: number; wholeIndia?: boolean }): SlabKey {
  if (p.charity) return 'seva';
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
  return slab === 'seva' || serverSays === 'needed' ? 'needed' : 'optional';   // charity proof
}
export type VaultDoc = { key: string; state?: string };
const STATES: DocState[] = ['in_vault', 'added', 'not_added', 'realmark'];
/** The documents table for a slab, with the vault state of each (unknown → not added; person ID → Realmark check). */
export function docRows(slab: SlabKey, vault: VaultDoc[] | null, needs: Partial<Record<DocKey, Need>> = {}): { key: DocKey; name: string; need: Need; state: DocState }[] {
  const keys: DocKey[] = ['pan', 'gstin', 'udyam', 'personId', ...(slab === 'seva' ? ['charityProof' as const] : [])];
  return keys.map(key => {
    const v = vault?.find(d => d.key === key)?.state;
    const state: DocState = STATES.includes(v as DocState) ? v as DocState : key === 'personId' ? 'realmark' : 'not_added';
    return { key, name: DOC_NAMES[key], need: docNeed(key, slab, needs[key]), state };
  });
}
export const STATE_TEXT: Record<DocState, [string, 'ok' | 'muted' | 'warn']> = { in_vault: ['In vault', 'ok'], added: ['Added', 'ok'], not_added: ['Not added', 'muted'], realmark: ['Use Realmark check', 'warn'] };

// ---------- advertiser type ----------
export type AdvType = 'individual' | 'business' | 'agency' | 'org' | 'political' | 'regulated';
export const ADV_TYPES: { key: AdvType; name: string; check: string; needs?: string }[] = [
  { key: 'individual', name: 'Individual', check: 'Realmark check' },
  { key: 'business', name: 'Business', check: 'Trustcheck slab' },
  { key: 'agency', name: 'Agency', check: 'Agency + client letters' },
  { key: 'org', name: 'Organisation / NGO', check: 'Darpan / 12A' },
  { key: 'political', name: 'Political', check: 'ECI pre-certificate, ad library', needs: 'Political ads in election periods need an ECI / Media Certification (MCMC) certificate and appear in the public ad library with spend.' },
  { key: 'regulated', name: 'Regulated', check: 'Licence by sector', needs: 'Regulated sectors (for example health, finance, education) need the sector licence before ads run.' },
];
/** Extra certificate a type must upload before its ads can run, or null. */
export const extraNeed = (t: AdvType): 'eci_mcmc' | 'licence' | null => t === 'political' ? 'eci_mcmc' : t === 'regulated' ? 'licence' : null;

// ---------- Studio creatives ----------
export type StudioCreative = { id: string; title: string; madeWith: string; size?: string | number; status: string; ai?: boolean; mediaId?: string; kind?: string };
export const sizeText = (s: StudioCreative['size']) => (typeof s === 'number' ? `${(s / 1_048_576).toFixed(1)} MB` : s || '—');
/** What a new ad of this format can take from Studio. AI-made ones stay out: an ad creative can't carry the "Made with AI" label yet. */
export function studioFits(items: StudioCreative[], format: string): StudioCreative[] {
  const kinds = format === 'audio' ? ['audio', 'image'] : ['video', 'flick'].includes(format) ? ['video'] : ['image', 'lead_form', 'event', 'group_invite', 'banner_ad', 'job_ad', 'product_ad', 'service_ad', 'collection_ad'].includes(format) ? ['image'] : format === 'text' ? [] : ['image', 'video'];
  return items.filter(c => c.mediaId && !madeWithAi(c) && kinds.includes(c.kind ?? ''));
}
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
export const SEAL_GREEN = '#1638B8';      // name kept for imports; deep blue (no green, palette 19 Dec)

// ---------- mapping the server contract (R123 design §12, backend/app/trust.py) ----------
export const TRUSTCHECK_KIND = 'trusted_business';
export type ServerDoc = { id: string; kind: string; status: string };
export type ServerCheck = { id: string; kind: string; slab?: string | null; status: string; reason?: string | null; at: number };
export type ServerSeal = { type: string; status: string; until?: number | null };
const KIND_TO_DOC: Record<string, DocKey> = { pan: 'pan', gstin: 'gstin', business_reg: 'udyam', charity_reg: 'charityProof',
  aadhaar: 'personId', passport: 'personId', driving_licence: 'personId', voter_id: 'personId' };
/** Documents a check can use: not refused, expired or withdrawn. */
export const LIVE_DOC = ['added', 'in_review', 'accepted'];
const RANK: Record<DocState, number> = { in_vault: 3, added: 2, realmark: 1, not_added: 0 };
/** Server docs → the table's vault states (accepted → in vault; added / in review → added; anything else → not added). */
export function vaultFromServer(docs: ServerDoc[]): VaultDoc[] {
  const best = new Map<DocKey, DocState>();
  for (const d of docs) {
    const k = KIND_TO_DOC[d.kind]; if (!k) continue;
    const st: DocState = d.status === 'accepted' ? 'in_vault' : d.status === 'added' || d.status === 'in_review' ? 'added' : 'not_added';
    if (RANK[st] > RANK[best.get(k) ?? 'not_added'] || !best.has(k)) best.set(k, st);
  }
  return [...best].filter(([, st]) => st !== 'not_added').map(([key, state]) => ({ key, state }));
}
/** Ids of live documents to attach to a check (the server takes 1..6). */
export const liveDocIds = (docs: ServerDoc[]) => docs.filter(d => LIVE_DOC.includes(d.status)).map(d => d.id).slice(0, 6);
/** /trust/needs items → per-document level. GSTIN and Udyam stay optional (docNeed enforces it again). */
export function needsFromServer(items: { item: string; level: string }[]): Partial<Record<DocKey, Need>> {
  const out: Partial<Record<DocKey, Need>> = {};
  for (const i of items) { const k = KIND_TO_DOC[i.item]; if (k && !ALWAYS_OPTIONAL.includes(k) && (i.level === 'needed' || i.level === 'optional')) out[k] = i.level; }
  return out;
}
/** Catalogue price codes → slab prices for mergeSlabs. Code is exactly trust.trustcheck.<slab> (vibeloop8 §12). */
export const TRUSTCHECK_PRICE_PREFIX = 'trust.trustcheck.';
export function slabPricesFromCatalogue(prices: unknown): Partial<Record<SlabKey, number>> {
  const p = prices && typeof prices === 'object' ? prices as Record<string, unknown> : {}; const out: Partial<Record<SlabKey, number>> = {};
  for (const s of KEYS) { const v = p[TRUSTCHECK_PRICE_PREFIX + s]; if (typeof v === 'number') out[s] = v; }
  return out;
}
/** The newest Trustcheck (trusted_business) check, or null. */
export const latestTrustcheck = (checks: ServerCheck[]) => checks.filter(c => c.kind === TRUSTCHECK_KIND).sort((a, b) => b.at - a.at)[0] ?? null;
/** True only for a live trusted_business seal. */
export const hasTrustedSeal = (seals: ServerSeal[]) => seals.some(s => s.type === TRUSTCHECK_KIND && s.status === 'active');
export type CheckBody = { kind: string; slab?: SlabKey; scope: 'glow' | 'hush' | 'both'; docs: string[]; consent: true; noticeVersion: string; orderId?: string };
/** Trustcheck = POST /me/trust/checks with kind trusted_business and a slab. Consent is always sent with the notice version read from
 *  the catalogue (409 when the notice changed; 402 {message, sku} when the price is live and no paid order is given). */
export const trustcheckBody = (slab: SlabKey, docs: string[], noticeVersion: string, orderId?: string): CheckBody =>
  ({ kind: TRUSTCHECK_KIND, slab, scope: 'glow', docs, consent: true, noticeVersion, ...(orderId ? { orderId } : {}) });
