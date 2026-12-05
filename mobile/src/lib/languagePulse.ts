// L1151 Language Pulse (features.languagePulse, OFF): public posts by the language they are written in. Pure helpers;
// the posts come from GET /discover/by-language?lang=&before=&limit= (server keeps the list of codes and the feed's filters).
export const PULSE_LANGS: { code: string; name: string }[] = [
  { code: 'en', name: 'English' }, { code: 'hi', name: 'हिन्दी' }, { code: 'ta', name: 'தமிழ்' }, { code: 'te', name: 'తెలుగు' },
  { code: 'bn', name: 'বাংলা' }, { code: 'kn', name: 'ಕನ್ನಡ' }, { code: 'ml', name: 'മലയാളം' }, { code: 'gu', name: 'ગુજરાતી' },
  { code: 'pa', name: 'ਪੰਜਾਬੀ' }, { code: 'or', name: 'ଓଡ଼ିଆ' }, { code: 'ur', name: 'اردو' },
];
export const PULSE_PAGE = 20;

/** Only codes the server also offers (when it said), in this order. */
export function pulseLangs(server?: string[] | null): { code: string; name: string }[] {
  return Array.isArray(server) && server.length ? PULSE_LANGS.filter(l => server.includes(l.code)) : PULSE_LANGS;
}

export function pulsePath(lang: string, before?: string | null, limit = PULSE_PAGE): string {
  const n = Math.max(1, Math.min(50, Math.floor(limit) || PULSE_PAGE));
  return `/discover/by-language?lang=${encodeURIComponent(lang)}&limit=${n}${before ? `&before=${encodeURIComponent(before)}` : ''}`;
}

/** Adds a page; a post already shown is never shown twice. */
export function mergePulse<T extends { id: string }>(have: T[], page: T[]): T[] {
  const seen = new Set(have.map(p => p.id));
  return [...have, ...page.filter(p => !seen.has(p.id) && (seen.add(p.id), true))];
}
