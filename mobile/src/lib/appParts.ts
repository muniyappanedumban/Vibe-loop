// The one search also finds the app's own parts by name ("lift", "my day"): the rows of the Me pages, already without what is switched off (searchMore, OFF). Pure.
export type Part = { route: string; label: string; sub?: string; icon?: string };
/** What people call a part when they don't know its name. */
const ALSO: Record<string, string> = {
  LiftGo: 'taxi cab ride car carpool auto', ShopHome: 'buy order grocery food online', ShopStoreHome: 'sell seller my store', TravelHome: 'trip tour holiday visit',
  MyDay: 'health water steps habit reminder', RjiAi: 'assistant help ask', Business: 'promote advertise boost', BloodHelp: 'donor hospital', ElderCare: 'medicine tablets',
  Learn: 'course study class', SettingsHub: 'settings options', ContentHub: 'help support contact', Trust: 'block report safety', PetCorner: 'dog cat animal vet', CallLog: 'calls call history',
};
const clean = (s: string) => s.normalize('NFC').toLowerCase().replace(/[^\p{L}\p{M}\p{N}]+/gu, ' ').trim();
/** Called that, then beginning with it, then a word of it, then what it does; each screen once. */
export function findParts(rows: Part[], q: string, shown: (label: string) => string = x => x, most = 4): Part[] {
  const k = clean(q); if (k.length < 2) return [];
  const starts = (s: string) => ` ${clean(s)}`.includes(` ${k}`);
  const fit = (r: Part) => { const names = [clean(r.label), clean(shown(r.label))];
    return names.includes(k) ? 0 : names.some(n => n.startsWith(k)) ? 1 : names.some(starts) ? 2 : k.length > 2 && starts(ALSO[r.route] ?? '') ? 3 : k.length > 3 && starts(r.sub ?? '') ? 4 : null; };
  const seen = new Set<string>();
  return rows.map((r, i) => ({ r, i, f: fit(r) })).filter(x => x.f !== null).sort((a, b) => a.f! - b.f! || a.i - b.i).map(x => x.r).filter(r => !seen.has(r.route) && !!seen.add(r.route)).slice(0, most);
}
