// Festivals that dress the app (theme/festivalLook.ts): only while on, from midnight to midnight in India, readable everywhere, quiet days without shapes.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { fallKey, festColors, festivalOf, mayDress, mayFall, pickFestival, type Festival } from '../src/theme/festivalLook';
import { allSkyColors, setFestival, skyColors } from '../src/theme/skyline';
import { contrast } from '../src/lib/contrast';
import { backNow } from '../src/lib/festivalIcon';
const src = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
const book = JSON.parse(src('../backend/app/data/festivals.json')).festivals as any[];
const at = (s: string) => Date.parse(s + '+05:30');
const fest = (o: Partial<Festival> = {}): Festival => ({ id: 'onam', name: 'Onam', kind: 'festival', calm: false, colors: ['#8A5A00', '#A3271C', '#FFF0D6'], night: ['#FFC56B', '#FF9E90'], fall: 'petals', art: 'pookalam', pat: [8, 3, 0], scene: 'boat', frame: 'pookalam', icon: 'Onam', greet: 'Happy Onam', startAt: at('2027-09-12T00:00:00'), endAt: at('2027-09-13T00:00:00'), ...o });

test('OFF changes nothing, and no festival changes nothing', () => {
  const now = fest({ startAt: 0, endAt: 4e12 }); const was = JSON.stringify([skyColors('glow', 'light'), skyColors('hush', 'dark'), skyColors('glow', 'glass')]);
  assert.equal(festivalOf({ features: {}, festival: { now, next: null } }), null); assert.equal(festivalOf({ features: { festivalLooks: true } }), null); assert.equal(festivalOf({ features: { festivalLooks: true }, festival: { now, next: null } })?.id, 'onam');
  setFestival({ glow: now, hush: now }); assert.notEqual(JSON.stringify([skyColors('glow', 'light'), skyColors('hush', 'dark'), skyColors('glow', 'glass')]), was);
  setFestival(null); assert.equal(JSON.stringify([skyColors('glow', 'light'), skyColors('hush', 'dark'), skyColors('glow', 'glass')]), was); assert.ok(allSkyColors().length);
});
test('it changes at midnight in India without asking the server', () => {
  const f = { now: null, next: fest() }; assert.equal(pickFestival(f, at('2027-09-11T23:59:59')), null); assert.equal(pickFestival(f, at('2027-09-12T00:00:00'))?.id, 'onam'); assert.equal(pickFestival(f, at('2027-09-12T23:59:59'))?.id, 'onam'); assert.equal(pickFestival(f, at('2027-09-13T00:00:00')), null);
  const two = { now: fest({ endAt: at('2027-09-13T00:00:00') }), next: fest({ id: 'next', startAt: at('2027-09-13T00:00:00'), endAt: at('2027-09-14T00:00:00') }) }; assert.equal(pickFestival(two, at('2027-09-12T12:00:00'))?.id, 'onam'); assert.equal(pickFestival(two, at('2027-09-13T00:00:00'))?.id, 'next');
  assert.equal(pickFestival({ now: { ...fest(), colors: ['red'] }, next: null }, at('2027-09-12T09:00:00')), null); assert.equal(pickFestival('x'), null);
  assert.equal(fallKey(fest(), at('2027-09-12T00:30:00')), 'onam:2027-09-12');
});
test('every festival can be read, by day and by night, on both sides', () => {
  assert.ok(book.length > 250);
  for (const x of book) for (const side of ['glow', 'hush'] as const) for (const mode of ['light', 'dark'] as const) {
    const base = skyColors(side, mode), c = festColors({ colors: x.colors, night: x.colors }, mode === 'dark', mode === 'light' ? base.surface2 : base.surface, side === 'hush');
    for (const g of [...c.gradient, c.accent]) assert.ok(contrast(g, c.onAccent) >= 4.5, `${x.id} ${mode} button ${g}`);
    for (const g of [base.bg, base.surface]) assert.ok(contrast(c.accent, g) >= 4.4, `${x.id} ${mode} ${side} accent on ${g}`);
  }
});
test('the person goes before the festival', () => {
  assert.ok(mayDress({})); for (const k of ['own', 'design', 'contrast', 'safe'] as const) assert.equal(mayDress({ [k]: true }), false);
  const b = { seen: null, still: false, low: false, weak: false, quiet: false }, f = fest({ startAt: 0, endAt: 4e12 }); assert.ok(mayFall(f, b));
  for (const k of ['still', 'low', 'weak', 'quiet'] as const) assert.equal(mayFall(f, { ...b, [k]: true }), false); assert.equal(mayFall(f, { ...b, seen: fallKey(f) }), false);      // once a day
  assert.equal(mayFall(fest({ calm: true }), b), false); assert.equal(mayFall(fest({ fall: '' }), b), false); assert.equal(mayFall(null, b), false);
});
test('a borrowed icon goes back after the festival, never over a newer choice', () => {
  const b = { icon: 'Onam', was: 'Night', until: 100 }; assert.equal(backNow(b, 'Onam', 99), undefined); assert.equal(backNow(b, 'Onam', 100), 'Night'); assert.equal(backNow(b, 'Holi', 100), undefined); assert.equal(backNow(null, 'Onam', 100), undefined); assert.equal(backNow({ ...b, was: null }, 'Onam', 100), null);
});
test('each icon the catalogue names is drawn, built and offered', () => {
  const pick = src('src/components/AppIconPicker.tsx'), app = JSON.parse(src('app.json')); const built = app.expo.plugins.find((p: any) => p[0] === 'expo-alternate-app-icons')[1].map((x: any) => x.name);
  for (const n of new Set(book.map(x => x.icon).filter(Boolean)) as Set<string>) { assert.ok(built.includes(n), n); assert.ok(pick.includes(`name: '${n}'`), n); assert.ok(existsSync(new URL(`../assets/icon-${n.toLowerCase()}.png`, import.meta.url)), n); }
});
test('it is on the two homes, in the look page and never on a page about money or safety', () => {
  for (const [p, s] of [['src/screens/Social.tsx', 'glow'], ['src/chat/screens/Chats.tsx', 'hush'], ['src/chat/screens/ChatListSimple.tsx', 'hush']]) assert.ok(src(p).includes(`<FestivalDay side="${s}" />`), p);
  assert.match(src('src/lib/sectionSwitches.ts'), /FestivalDays: \['festivalLooks'\]/); assert.match(src('src/screens/extras/index.ts'), /ADDON_SCREENS, \{ FestivalDays \}/); assert.match(src('src/components/FestivalDay.tsx'), /f && !quiet\(\)/);
});
