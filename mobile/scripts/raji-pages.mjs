// The pages RAJI can open by name in the chat ("open my bookings"): backend/app/data/raji_pages.json, written from the app's own lists and gates, so there is no second list to keep.
// Run after a page or a switch was added: node --import ./test/resolve-ts.mjs scripts/raji-pages.mjs   (test/rajiPages.test.ts fails while the file is behind the app)
import { readFileSync, writeFileSync } from 'node:fs';
import { PAGES } from '../src/engines/pageWords.ts';
import { OPT_IN_ROUTES, PAID_ROUTES, SECTION_SWITCH, SEEN_ROUTES } from '../src/lib/sectionSwitches.ts';
import { NEEDS } from '../src/lib/settingsSearch.ts';
import { sideOfRoute } from '../src/lib/sides.ts';
import { ENTRIES } from '../src/screens/extras/entries.ts';

export const FILE = new URL('../../backend/app/data/raji_pages.json', import.meta.url);
const src = p => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
const word = (line, k) => line.match(new RegExp(`\\b${k}: '((?:[^'\\\\]|\\\\.)*)'`))?.[1]?.replace(/\\'/g, "'") ?? line.match(new RegExp(`\\b${k}: "([^"]*)"`))?.[1];

/** route -> { t: its name, needs: every group must be on ("a|b": one is enough), addon?, side? }. Pages about paying and receipts are not here: those have their own rules. */
export function pages() {
  const me = src('screens/MeSections.tsx'), set = src('screens/SettingsFinder.tsx'), out = {}, names = new Set();
  const rows = [...me.slice(me.indexOf('DEFAULT_SECTIONS'), me.indexOf('export function useMeSections')).matchAll(/\{ route: '\w+'[^{}]*\}/g)].map(m => ({ route: word(m[0], 'route'), t: word(m[0], 'label'), needs: [word(m[0], 'needs')] }));
  const own = PAGES.map(p => ({ route: p.route, t: p.t, needs: p.needs ?? [] }));
  const more = ENTRIES.filter(e => !e.needsConv).map(e => ({ route: e.route, t: e.title, needs: [], addon: e.flag }));
  const settings = set.slice(set.indexOf('SETTINGS_INDEX'), set.indexOf('const INDEX')).split('\n').filter(l => /\{ id: '/.test(l) && !/\b(params|tab):/.test(l)).map(l => ({ route: word(l, 'route'), t: word(l, 't'), needs: [] }));
  for (const p of [...rows, ...own, ...more, ...settings]) {
    if (!p.route || !p.t || PAID_ROUTES[p.route] || SEEN_ROUTES[p.route]) continue;
    const name = p.t.toLowerCase(), was = out[p.route];
    if (names.has(name) && !(was && was.t.toLowerCase() === name)) continue;      // two pages with one name: the menu's own page keeps it
    const needs = [...new Set([...(was?.needs ?? []), ...p.needs, ...(OPT_IN_ROUTES[p.route] ?? []), SECTION_SWITCH[p.route], NEEDS[p.route]].filter(Boolean))];
    names.add(name); const side = sideOfRoute(p.route), addon = p.addon ?? was?.addon;
    out[p.route] = { t: was?.t ?? p.t, needs, ...(addon ? { addon } : {}), ...(side ? { side } : {}) };
  }
  return Object.fromEntries(Object.entries(out).sort(([a], [b]) => (a < b ? -1 : 1)));
}
export const text = () => '{\n' + Object.entries(pages()).map(([k, v]) => `${JSON.stringify(k)}: ${JSON.stringify(v)}`).join(',\n') + '\n}\n';
if (process.argv[1]?.endsWith('raji-pages.mjs')) { writeFileSync(FILE, text()); console.log(Object.keys(pages()).length, 'pages'); }
