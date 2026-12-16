// Which of OUR OWN apps are on this phone, and opening one. Android answers by the app's own name (PACKAGES), an iPhone only for an address the app was built
// to ask about (SCHEMES; no address of ours is confirmed yet, so an iPhone opens the App Store page, which has its own Open button).
// Anything else stays "not known" and is never called missing. Same lists in plugins/withSisterApps.js and app.json (iOS); test/promoTap.test.ts compares them,
// and backend/tests/test_app_family.py compares the packages with App Family.
export const SCHEMES = ['nxaride'];
export const PACKAGES = ['com.dendo.update.user', 'com.dendo.update.store', 'com.dendo.update.delivery', 'com.nexaride.userapp', 'com.nexadriver'];
type Link = { platform?: string; url?: string; appUrl?: string | null; package?: string | null };
export type Fam = { id: string; link?: Link | null };
/** What the phone can do; lib/ownApps.ts gives the real one, tests a small one. */
export type Phone = { can: (u: string) => Promise<boolean>; has?: (pkg: string) => Promise<boolean>; launch?: (pkg: string) => void; open: (u: string) => Promise<unknown> };
export const schemeOf = (u: unknown): string => (typeof u === 'string' ? /^([a-z][a-z0-9+.-]{1,40}):\/\//i.exec(u)?.[1].toLowerCase() ?? '' : '');
export const askable = (items: Fam[], known: string[] = SCHEMES): { id: string; url: string }[] => items.map(i => ({ id: i.id, url: i.link?.appUrl ?? '' })).filter(x => known.includes(schemeOf(x.url))).slice(0, 10);
/** true, false, or null when this phone can't say. */
export async function isHere(it: Fam, p: Pick<Phone, 'can' | 'has'>, known: string[] = SCHEMES): Promise<boolean | null> {
  const l = it.link;
  try {
    if (l?.package && p.has && PACKAGES.includes(l.package)) return await p.has(l.package);
    if (l?.appUrl && known.includes(schemeOf(l.appUrl))) return await p.can(l.appUrl);
  } catch { /* not known */ }
  return null;
}
export async function onPhone(items: Fam[], can: (u: string) => Promise<boolean>, known?: string[], has_?: (pkg: string) => Promise<boolean>): Promise<string> {
  const has: string[] = [], lacks: string[] = [];
  for (const x of items.slice(0, 10)) { const y = await isHere(x, { can, has: has_ }, known); if (y !== null) (y ? has : lacks).push(x.id); }
  return (has.length ? `&has=${has.join(',')}` : '') + (lacks.length ? `&lacks=${lacks.join(',')}` : '');
}
/** Opens the app when it is here, else its store page or website. Says which: 'opened', 'store', or 'none' when there is nothing to open. */
export async function openWith(it: Fam, p: Phone, step?: (s: 'opened' | 'missing' | 'store') => void): Promise<'opened' | 'store' | 'none'> {
  const l = it.link;
  if (l?.package && p.launch) { try { p.launch(l.package); step?.('opened'); return 'opened'; } catch { /* not here: its address, then the store */ } }
  if (l?.appUrl) { try { await p.open(l.appUrl); step?.('opened'); return 'opened'; } catch { /* not here */ } }
  step?.((l?.package && p.launch) || l?.appUrl ? 'missing' : 'store');
  if (!l?.url) return 'none';
  try { await p.open(l.url); return 'store'; } catch { return 'none'; }
}
