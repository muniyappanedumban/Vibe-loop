// Design centre (step 62 of the owner's design, 26 Dec): the whole look from one card on Appearance. It owns nothing: every part has its page already, and this
// says which one, what waits for a second person, what is planned and what changed last, with one press back. Pure; test/designCentre.test.ts.
export type Part = { name: string; page: string; what: string };
export const PARTS: [string, Part[]][] = [
  ['The look', [
    { name: 'Colours', page: 'appearance?part=look', what: 'Of the page, cards, text and lines, in light and dark' }, { name: 'Letters', page: 'appearance?part=look', what: 'The letter shapes and their size' },
    { name: 'Spaces and corners', page: 'appearance?part=look', what: 'How round and how close things are' }, { name: 'Look of the app', page: 'appearance?part=look', what: 'Which design people get first' },
    { name: 'People choose for themselves', page: 'appearance?part=look', what: 'Whether a person may pick another look' }, { name: 'Festivals', page: 'festivals', what: 'Another look on set dates and places' }]],
  ['Pages', [
    { name: 'Layouts', page: 'blueprint', what: 'What stands on a screen, and in which order' }, { name: 'Bottom buttons and menus', page: 'navigation', what: 'Names, order and which ones show' },
    { name: 'Sections', page: 'sections', what: 'Parts of a screen: shown, open or closed' }, { name: 'Areas and pages', page: 'screens', what: 'Open or close a part of the app or one page' },
    { name: 'Website', page: 'websites', what: 'Texts, pictures and parts of loopvib.com' }, { name: 'Our ads', page: 'reach', what: 'Where ads stand and how they look' }]],
  ['Pictures and movement', [
    { name: 'Icons', page: 'vibemarks', what: 'Our own icons' }, { name: 'First pictures', page: 'obart', what: 'What new people see first' }, { name: 'Prints', page: 'socialengines', what: 'The name print, the day ring and the feelings' },
    { name: 'Movements', page: 'motion', what: 'What moves, and how fast' }, { name: 'Effects', page: 'effects', what: 'Effects in chats, stories and videos' }, { name: 'Ready designs', page: 'maker', what: 'Designs people start from' }]],
  ['Checks and versions', [
    { name: 'Easy to use', page: 'a11y', what: 'For people who see, hear or move with difficulty' }, { name: 'Checker', page: 'systemcheck', what: 'What goes wrong in the app' },
    { name: 'Approvals', page: 'settingsapprovals', what: 'What waits for a second person' }, { name: 'Set times', page: 'schedules', what: 'On and off by itself between two times' }, { name: 'Everything that changed', page: 'audit', what: 'Who, when and why' }]],
];
/** The keys of a settings layer that make the look. A press back changes these and leaves everything else as it is now. */
export const LOOK_KEYS = ['theme', 'designs', 'appearance', 'motion', 'sections', 'nav', 'navV2', 'areas'] as const;
const WORDS: Record<string, string> = { theme: 'colours', designs: 'design', appearance: 'light, dark and glass', motion: 'movement', sections: 'sections', nav: 'bottom buttons', navV2: 'bottom buttons', areas: 'parts of the app' };
export type Change = { version: number; by: string; at: number; before: Record<string, unknown> | null; after: Record<string, unknown> | null };
const same = (a: unknown, b: unknown) => JSON.stringify(sorted(a) ?? null) === JSON.stringify(sorted(b) ?? null);
const sorted = (v: unknown): unknown => Array.isArray(v) ? v.map(sorted) : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => a < b ? -1 : 1).map(([k, x]) => [k, sorted(x)])) : v;
export const lookOfChange = (c: Change) => LOOK_KEYS.filter(k => !same(c.before?.[k], c.after?.[k]));
export const wordsOf = (keys: readonly string[]) => [...new Set(keys.map(k => WORDS[k] ?? k))].join(', ');
/** Only the changes of the look, newest first (the server gives them in that order). */
export const lookChanges = (all: Change[]) => all.filter(c => lookOfChange(c).length > 0);
/** The layer as it is now, with the look from before this change. null = it is already so. */
export function backTo(now: Record<string, unknown>, c: Change): Record<string, unknown> | null {
  const out = { ...now }; let moved = false;
  for (const k of lookOfChange(c)) { const old = c.before?.[k]; if (same(now[k], old)) continue; moved = true; if (old === undefined) delete out[k]; else out[k] = old; }
  return moved ? out : null;
}
export const looksIn = (changes: { path: string[] }[]) => changes.some(c => (LOOK_KEYS as readonly string[]).includes(c.path[0] ?? ''));
