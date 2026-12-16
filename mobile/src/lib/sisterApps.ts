// Which of OUR OWN apps are on this phone (Promotion Centre, appCheck, OFF). A phone answers only for addresses the app was built to ask about,
// so anything else stays "not known" and is never called missing. The same list is in plugins/withSisterApps.js (Android) and app.json (iOS); test/promoTap.test.ts compares the three.
export const SCHEMES = ['nxaride'];
export type Fam = { id: string; link?: { appUrl?: string | null } | null };
export const schemeOf = (u: unknown): string => (typeof u === 'string' ? /^([a-z][a-z0-9+.-]{1,40}):\/\//i.exec(u)?.[1].toLowerCase() ?? '' : '');
export const askable = (items: Fam[], known: string[] = SCHEMES): { id: string; url: string }[] => items.map(i => ({ id: i.id, url: i.link?.appUrl ?? '' })).filter(x => known.includes(schemeOf(x.url))).slice(0, 10);
export async function onPhone(items: Fam[], can: (u: string) => Promise<boolean>, known?: string[]): Promise<string> {
  const has: string[] = [], lacks: string[] = [];
  for (const x of askable(items, known)) { try { ((await can(x.url)) ? has : lacks).push(x.id); } catch { /* not known */ } }
  return (has.length ? `&has=${has.join(',')}` : '') + (lacks.length ? `&lacks=${lacks.join(',')}` : '');
}
