// R132: every server call for Trustcheck, advertiser type, Trust Vault documents and Studio creatives, in one place.
// The server side (vibeloop8) may not be live yet: a 404/405 means "not available on this server" and each call resolves to
// { available: false } so the screens show an honest empty state instead of made-up data. Nothing here invents values.
import { api, ApiError } from './api';
import type { AdvType, SlabKey, StudioCreative, VaultDoc } from './trustModel';

export type Maybe<T> = { available: true; data: T } | { available: false };
const NA = { available: false } as const;
async function call<T>(path: string, opts?: Parameters<typeof api>[1]): Promise<Maybe<T>> {
  try { return { available: true, data: await api<T>(path, opts) }; }
  catch (e) { if (e instanceof ApiError && (e.status === 404 || e.status === 405 || e.status === 501)) return NA; throw e; }
}

export type TrustcheckState = { slabs?: unknown; chosen?: SlabKey | null; status?: string; trusted?: boolean; advertiserType?: AdvType | null };
export const getTrustcheck = () => call<TrustcheckState>('/business/trustcheck');
export const startTrustcheck = (slab: SlabKey) => call<TrustcheckState>('/business/trustcheck', { method: 'POST', body: { slab } });
export const getVaultDocs = () => call<VaultDoc[] | { items: VaultDoc[] }>('/business/trust-vault/docs')
  .then(r => r.available ? { available: true as const, data: Array.isArray(r.data) ? r.data : r.data.items ?? [] } : r);
export const setAdvertiserType = (type: AdvType) => call<{ advertiserType: AdvType }>('/business/advertiser-type', { method: 'PUT', body: { type } });
export const getStudioCreatives = () => call<StudioCreative[] | { items: StudioCreative[] }>('/business/studio-creatives')
  .then(r => r.available ? { available: true as const, data: Array.isArray(r.data) ? r.data : r.data.items ?? [] } : r);
