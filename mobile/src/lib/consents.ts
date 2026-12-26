// Consent records (DPDP s.6, vibeloop3 #204): GET/POST /me/consents. Missing endpoint (older server) = nothing to ask.
import { create } from 'zustand';
import { call, online, useSession } from './api';
import { onLeave, same, scope } from './accountScope';
import { clearMine } from './avatarFiles';

export type DocKey = 'terms' | 'privacy' | 'marketing' | 'voice' | 'face';
export type DocState = { current: string; acceptedVersion: string | null; accepted: boolean; needsConsent: boolean; at: number | null };
export type Consents = { documents: Record<DocKey, DocState>; needsConsent: DocKey[] };

export const DOCS: Record<DocKey, { title: string; what: string; required: boolean }> = {
  terms: { title: 'Terms of Service', what: 'The rules for using LoopVib: what you can post, how accounts work, and what happens if rules are broken.', required: true },
  privacy: { title: 'Privacy Policy', what: 'What we collect, why, how long we keep it, who it is shared with, and your rights to see, fix or erase it.', required: true },
  marketing: { title: 'Offers & news (optional)', what: 'Occasional emails or notifications about new features and offers. Off unless you turn it on; the app works the same either way.', required: false },
  voice: { title: 'Voice help with Saathi (optional)', what: 'Lets you speak to Saathi and hear replies. Your voice is used only to answer that request. Off unless you turn it on; you can turn it off any time, and typing always works.', required: false },
  face: { title: 'My avatar from my photos (optional)', what: 'Lets your phone look at the shape of the face in photos you choose, to draw an avatar. The photos are not sent and not kept. Only steps, colours, your choices and a short report on the photos (light, angle, how many, whether they differ) are kept; drawn pictures of the avatar for films and stickers only after a second yes. Taking this back deletes that avatar and those pictures.', required: false },
};
export const docUrl = (d: DocKey) => `${useSession.getState().apiUrl.replace(/\/+$/, '')}/_site/legal/${d === 'marketing' || d === 'voice' || d === 'face' ? 'privacy' : d}`;

export const useConsents = create<{ c: Consents | null; load: () => Promise<Consents | null>; give: (d: DocKey, accepted: boolean) => Promise<void> }>((set, get) => ({
  c: null,
  load: async () => {
    if (!online()) return null;
    const mine = scope(); try { const c = await call<Consents>('GET', '/me/consents'); if (same(mine)) set({ c }); return c; } catch { if (same(mine)) set({ c: null }); return null; }  // 404 on older servers: don't block anything
  },
  give: async (d, accepted) => {
    const cur = get().c?.documents?.[d]?.current ?? (await get().load())?.documents?.[d]?.current;
    try { const c = await call<Consents>('POST', '/me/consents', { document: d, version: cur, accepted }); set({ c }); }
    catch (e: any) {
      if (e?.status !== 409) throw e;  // a new version was published meanwhile: reload and ask again with the latest
      const fresh = await get().load(); const c = await call<Consents>('POST', '/me/consents', { document: d, version: fresh?.documents?.[d]?.current, accepted }); set({ c });
    }
    if (d === 'face' && !accepted) clearMine();      // its pictures on this phone go too
  },
}));

/** Open a legal document; if it isn't published yet (404), say so instead of opening a broken page. Returns false then. */
export async function openDoc(d: DocKey): Promise<boolean> {
  const url = docUrl(d);
  try { const r = await fetch(url, { method: 'GET' }); if (!r.ok) return false; } catch { /* offline: let the browser try */ }
  const { Linking } = require('react-native') as typeof import('react-native');
  Linking.openURL(url).catch(() => {}); return true;
}
export const NOT_PUBLISHED = 'Being finalised — the full text will be published here shortly. The summary above is what it covers.';
onLeave(() => useConsents.setState({ c: null }));
