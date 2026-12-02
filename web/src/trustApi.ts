// R132: every server call for Trustcheck, Trust Vault documents, needs and seals, in one place. Paths and shapes follow the server
// contract in .coord/R123_DESIGN_vibeloop8.md §12 (backend/app/trust.py, vibeloop8). The server answers 404 while features.trust
// (or trustVault / realmark) is off; a 404/405/501 resolves to { available: false } so screens show an honest empty state.
// Studio creatives: GET /business/studio-creatives -> {items} (vibeloop2 Studio lane); 404 while adworks.studioCreatives is off.
import { api, ApiError } from './api';
import { type AdvType, type CheckBody, type ServerCheck, type ServerDoc, type ServerSeal, type StudioCreative } from './trustModel';

export type Maybe<T> = { available: true; data: T } | { available: false };
const NA = { available: false } as const;
async function call<T>(path: string, opts?: Parameters<typeof api>[1]): Promise<Maybe<T>> {
  try { return { available: true, data: await api<T>(path, opts) }; }
  catch (e) { if (e instanceof ApiError && (e.status === 404 || e.status === 405 || e.status === 501)) return NA; throw e; }
}

export type NeedsAnswer = { purpose: string; items: { item: string; level: 'needed' | 'optional' | 'off'; have: boolean }[] };
export type Catalogue = { seals: { type: string; glow: boolean; hush: boolean }[]; lengths: number[]; prices: Record<string, number>; notice: string; noticeText: string };

export const getVaultDocs = () => call<(ServerDoc & Record<string, unknown>)[]>('/me/trust/docs');
export const getNeeds = () => call<NeedsAnswer>('/trust/needs?purpose=ads_manager&side=glow');
export const getChecks = () => call<ServerCheck[]>('/me/trust/checks');
export const getSeals = () => call<ServerSeal[]>('/me/trust/seals');
export const getCatalogue = () => call<Catalogue>('/trust/seals/catalogue');
export const startTrustcheck = (body: CheckBody) => call<ServerCheck>('/me/trust/checks', { method: 'POST', body });

/** The business's own advertiser kind lives on the business account (GET /business/account: advertiserKind, trustcheckSlab, trustedBusiness; vibeloop8 fd33e0eb3).
 *  advertiserType on the account is a different, older field (R26: normal/professional) and is never written here. */
export const setAdvertiserType = (kind: AdvType) => call<{ advertiserKind: AdvType }>('/business/account/kind', { method: 'PUT', body: { kind } });
export const getStudioCreatives = async (): Promise<Maybe<StudioCreative[]>> => {
  const r = await call<{ items?: StudioCreative[] } | StudioCreative[]>('/business/studio-creatives');
  if (!r.available) return r;
  const d = r.data; return { available: true, data: Array.isArray(d) ? d : Array.isArray(d?.items) ? d.items : [] };
};
