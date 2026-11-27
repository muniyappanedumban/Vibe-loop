// Consent records (DPDP s.6, vibeloop3 #204): GET/POST /me/consents. Missing endpoint (older server) = nothing to ask.
import { create } from 'zustand';
import { call, online, useSession } from './api';

export type DocKey = 'terms' | 'privacy' | 'marketing';
export type DocState = { current: string; acceptedVersion: string | null; accepted: boolean; needsConsent: boolean; at: number | null };
export type Consents = { documents: Record<DocKey, DocState>; needsConsent: DocKey[] };

export const DOCS: Record<DocKey, { title: string; what: string; required: boolean }> = {
  terms: { title: 'Terms of Service', what: 'The rules for using VibeLoop: what you can post, how accounts work, and what happens if rules are broken.', required: true },
  privacy: { title: 'Privacy Policy', what: 'What we collect, why, how long we keep it, who it is shared with, and your rights to see, fix or erase it.', required: true },
  marketing: { title: 'Offers & news (optional)', what: 'Occasional emails or notifications about new features and offers. Off unless you turn it on; the app works the same either way.', required: false },
};
export const docUrl = (d: DocKey) => `${useSession.getState().apiUrl.replace(/\/+$/, '')}/_site/legal/${d === 'marketing' ? 'privacy' : d}`;

export const useConsents = create<{ c: Consents | null; load: () => Promise<Consents | null>; give: (d: DocKey, accepted: boolean) => Promise<void> }>((set, get) => ({
  c: null,
  load: async () => {
    if (!online()) return null;
    try { const c = await call<Consents>('GET', '/me/consents'); set({ c }); return c; } catch { set({ c: null }); return null; }  // 404 on older servers: don't block anything
  },
  give: async (d, accepted) => {
    const cur = get().c?.documents?.[d]?.current ?? (await get().load())?.documents?.[d]?.current;
    try { const c = await call<Consents>('POST', '/me/consents', { document: d, version: cur, accepted }); set({ c }); }
    catch (e: any) {
      if (e?.status !== 409) throw e;  // a new version was published meanwhile: reload and ask again with the latest
      const fresh = await get().load(); const c = await call<Consents>('POST', '/me/consents', { document: d, version: fresh?.documents?.[d]?.current, accepted }); set({ c });
    }
  },
}));
