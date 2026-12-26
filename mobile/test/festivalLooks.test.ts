// Festivals that dress the app (theme/festivalLook.ts): only while on, from midnight to midnight in India, readable everywhere, quiet days without shapes.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { fallKey, festColors, festivalOf, mayDress, mayFall, pageMove, pickFestival, whiteOn, type Festival } from '../src/theme/festivalLook';
import { allSkyColors, setFestival, skyColors } from '../src/theme/skyline';
import { contrast } from '../src/lib/contrast';
import { PLAIN } from '../src/lib/quietRules';
import { backNow, loan } from '../src/lib/festivalIcon';
const src = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
const book = JSON.parse(src('../backend/app/data/festivals.json')).festivals as any[];
const TONES = { dark: { bg: '#170f14', card: '#2a1a20', card2: '#3c262c', text: '#fff9ee', soft: '#d9c2b8', main: '#ffb03a', second: '#ff8a6a', line: '#5a3c2e', onMain: '#0b0b12', danger: '#ff8a95' }, light: { bg: '#fffaf0', card: '#ffffff', card2: '#fff1dc', text: '#1a0f14', soft: '#6a4a3a', main: '#8a5000', second: '#b0321a', line: '#ecd9c4', onMain: '#ffffff', danger: '#b00010' } };
const at = (s: string) => Date.parse(s + '+05:30');
const fest = (o: Partial<Festival> = {}): Festival => ({ id: 'onam', name: 'Onam', kind: 'festival', colors: ['#8A5A00', '#A3271C', '#FFF0D6'], look: [], theme: TONES, fall: 'petals', art: 'pookalam', pat: [8, 3, 0], scene: 'boat', frame: 'pookalam', icon: 'Onam', greet: 'Happy Onam', startAt: at('2027-09-12T00:00:00'), endAt: at('2027-09-13T00:00:00'), ...o });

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
test('it changes ground, words and buttons in one place, and an unreadable theme is not worn', () => {
  const now = fest({ startAt: 0, endAt: 4e12 }), own = skyColors('glow', 'dark'); setFestival({ glow: now, hush: null }); const g = skyColors('glow', 'dark'), h = skyColors('hush', 'dark'); setFestival(null);
  assert.equal(g.bg, TONES.dark.bg); assert.equal(g.surface, TONES.dark.card); assert.equal(g.accent, TONES.dark.main); assert.equal(g.danger, TONES.dark.danger); assert.ok(own.danger && contrast(g.danger, g.surface2) >= 4.5); assert.equal(h.fest, undefined);
  const c = festColors(now, false, true); assert.deepEqual([...c.gradient], [TONES.light.second, TONES.light.main]); for (const x of c.gradient) assert.ok(contrast(x, c.onAccent) >= 4.5);
  assert.equal(pickFestival({ now: { ...now, theme: { ...TONES, light: { ...TONES.light, text: '#fff3e0' } } }, next: null }), null); assert.equal(pickFestival({ now: { ...now, theme: undefined }, next: null }), null);
});
test('the person goes before the festival', () => {
  assert.ok(mayDress({})); for (const k of ['own', 'design', 'contrast', 'safe'] as const) assert.equal(mayDress({ [k]: true }), false);
  const b = { seen: null, still: false, low: false, weak: false, quiet: false }, f = fest({ startAt: 0, endAt: 4e12 }); assert.ok(mayFall(f, b));
  for (const k of ['still', 'low', 'weak', 'quiet'] as const) assert.equal(mayFall(f, { ...b, [k]: true }), false); assert.equal(mayFall(f, { ...b, seen: fallKey(f) }), false);      // once a day
  assert.equal(mayFall(fest({ fall: '' }), b), false); assert.equal(mayFall(null, b), false);
});
test('a borrowed icon goes back after the festival, never over a newer choice', () => {
  const b = { icon: 'Onam', was: 'Night', until: 100 }; assert.equal(backNow(b, 'Onam', 99), undefined); assert.equal(backNow(b, 'Onam', 100), 'Night'); assert.equal(backNow(b, 'Holi', 100), undefined); assert.equal(backNow(null, 'Onam', 100), undefined); assert.equal(backNow({ ...b, was: null }, 'Onam', 100), null);
  assert.equal(loan(null, 'Night', 'Navratri', 9).was, 'Night'); assert.equal(loan({ icon: 'Navratri', was: 'Night', until: 9 }, 'Navratri', 'DurgaPuja', 20).was, 'Night'); assert.equal(loan({ icon: 'Navratri', was: 'Night', until: 9 }, 'Navratri', 'Navratri', 9).was, 'Night'); assert.equal(loan({ icon: 'Navratri', was: 'Night', until: 9 }, 'Sunset', 'Holi', 20).was, 'Sunset');      // two festivals one after the other: still their own icon
});
test('each icon the catalogue names is drawn, built and offered', () => {
  const pick = src('src/components/AppIconPicker.tsx'), app = JSON.parse(src('app.json')); const built = app.expo.plugins.find((p: any) => p[0] === 'expo-alternate-app-icons')[1].map((x: any) => x.name);
  for (const n of new Set(book.map(x => x.icon).filter(Boolean)) as Set<string>) { assert.ok(built.includes(n), n); assert.ok(pick.includes(`name: '${n}'`), n); assert.ok(existsSync(new URL(`../assets/icon-${n.toLowerCase()}.png`, import.meta.url)), n); }
});
test('it is on the two homes, in the look page and never on a page about money or safety', () => {
  for (const [p, s] of [['src/screens/Social.tsx', 'glow'], ['src/chat/screens/Chats.tsx', 'hush'], ['src/chat/screens/ChatListSimple.tsx', 'hush']]) assert.ok(src(p).includes(`<FestivalDay side="${s}" />`), p);
  for (const r of ['Subscription', 'Memberships', 'RjiPlans', 'Emergency', 'EmergencyCard', 'HelpNow', 'Security', 'MoneySetup', 'Payments', 'ShopCheckout', 'SecurityCenter', 'ChangePassword', 'Safety']) assert.ok(PLAIN.has(r), r); assert.ok(!PLAIN.has('SignIn') && !PLAIN.has('Main')); const app = src('App.tsx') + src('src/screens/extras/index.ts'); for (const r of PLAIN) assert.match(app, new RegExp(`\\b${r}\\b`), r);
  assert.ok(src('src/components/Gate.tsx').includes('<PlainPage name={key} />') && src('src/components/SideGate.tsx').includes('<PlainPage'));
  assert.match(src('src/lib/sectionSwitches.ts'), /FestivalDays: \['festivalLooks'\]/); assert.match(src('src/screens/extras/index.ts'), /ADDON_SCREENS, \{ FestivalDays \}/); assert.match(src('src/components/FestivalDay.tsx'), /f && !quiet\(\)/);
});
test('the still scene is behind pages and on the opening page, light enough to read over, never on plain pages', () => {
  const d = src('src/components/FestivalDay.tsx'); assert.ok(d.includes("? 0.1 : 0.08") && d.includes("!PLAIN.has((page ?? '').split('-')[0])") && d.includes('lowEndNow(') && !/Animated\.loop/.test(d));      // the two numbers the server's test reads the colours with
  assert.ok(src('src/components/UI.tsx').includes('<FestBack page={key} />') && src('src/chat/ui.tsx').includes('<FestBack side="hush" page={key} />') && src('src/components/LaunchSplash.tsx').includes('<FestOpen words />') && src('src/screens/Onboarding.tsx').includes('<FestOpen words />'));
  assert.ok(existsSync(new URL('../../backend/app/assets/live/fest/diwali.webp', import.meta.url)));
});

test('white words stand only where white can be read', () => {
  const now = fest({ startAt: 0, endAt: 4e12 }); assert.deepEqual(whiteOn(now), [TONES.light.main, TONES.light.second]); assert.deepEqual(whiteOn(now, true), [TONES.light.second, TONES.light.main]); for (const c of whiteOn(now)) assert.ok(contrast(c, '#FFFFFF') >= 4.5);
  const w = src('src/theme/festivalWear.ts'); assert.ok(w.includes('= whiteOn(f);') && w.includes('= whiteOn(f, true);') && src('index.ts').includes("chat: isDark('chat') }, sky);"));
  // the source is read: a ground in one accent never carries a fixed white word or icon in the same element
  const bad: string[] = []; const walk = (d: string) => { for (const e of readdirSync(new URL(`../${d}/`, import.meta.url), { withFileTypes: true })) { const p = `${d}/${e.name}`; if (e.isDirectory()) walk(p); else if (/\.tsx$/.test(e.name)) src(p).split('\n').forEach((l, i) => { if (/backgroundColor: (C\.violet|CC\.teal|C\.pink)[ ,}][^>]*>(\{[^<]{0,60})?<(Text|Icon|ChatIcon)\b[^>]*\bcolor(: '|=")#fff/i.test(l)) bad.push(`${p}:${i + 1}`); }); } };
  walk('src'); assert.deepEqual(bad.filter(b => !/Onboarding|screens\/Create\.tsx/.test(b)), []);
});
test('a payment sheet is never dressed, wherever it opens', () => {
  const p = src('src/components/PaySheet.tsx'); assert.ok(p.includes('held.current ??= holdPlain()') && p.includes('const onClose = () => { free(); shut(); };') && p.includes('useEffect(() => free, [])')); assert.match(src('src/theme/festivalWear.ts'), /holds > 0/);
  assert.match(src('src/theme/festivalWear.ts'), /if \(listening \|\| !\(next \|\| worn\)\) return;/);      // switched off: it goes away too
});
test('pages open the way of the festival, and not at all with less motion', () => {
  assert.equal(pageMove(null, false), 'slide_from_right'); assert.equal(pageMove(fest(), false), 'slide_from_right'); assert.equal(pageMove(fest({ move: 'fade_from_bottom' }), false), 'fade_from_bottom'); assert.equal(pageMove(fest({ move: 'spin' }), false), 'slide_from_right'); assert.equal(pageMove(fest({ move: 'fade' }), true), 'none');
  assert.ok(src('App.tsx').includes('animation: pageMove(wornFestival(), reduceMotion())')); assert.match(src('src/components/FestivalDay.tsx'), /f\?\.move && !still && wornFestival\(\)/);
});
test('the greeting of RAJI, the writer and the district are there only when they are on', () => {
  const d = src('src/components/FestivalDay.tsx'), p = src('src/screens/FestivalDays.tsx'); assert.match(d, /f\?\.raji \? fallKey\(f\) : ''/); for (const x of ['RjiAi', 'RajiAsk']) assert.ok(src(`src/screens/${x}.tsx`).includes('<RajiFestLine />'), x);
  for (const k of ['festivalMaker', 'festivalDistricts', 'festivalRaji']) assert.ok(p.includes(`useSwitch('${k}')`), k); assert.ok(!/rji\/posts|\/posts/.test(src('src/components/FestivalMake.tsx')));      // it writes, it never posts
});
test('a day of a district is kept with its state and has no card, words or sticker of its own; a borrowed icon goes back when the whole festival is over', () => {
  const p = src('src/screens/FestivalDays.tsx'); assert.ok(p.includes('states={[...new Set([d.state, m.home ?? \'\'])].filter(Boolean)}') && p.includes('put({ district: v, districtState: s })')); assert.ok(p.includes('{d.now.local ? null : <>') && p.includes('open === d.now.id && !d.now.local') && p.includes('writer && !d.now.local'));
  assert.ok(src('src/screens/SocialMore.tsx').includes('fest?.pic && !fest.local')); assert.ok(src('src/components/AppIconPicker.tsx').includes('fest.until ?? fest.endAt')); for (const k of ['left_lang', 'left_greeting']) assert.ok(src('src/components/FestivalMake.tsx').includes(k), k);
});
test('a festival notice has the drawing of its own day only, a mail is written but not sent, and a long talk comes part by part', () => {
  const sys = src('src/screens/System.tsx'), days = src('src/screens/FestivalDays.tsx'), make = src('src/components/FestivalMake.tsx');
  const pick = new Function('f', 'n', `return ${/festNotice = [^=]+(?:=>|: Festival \| null =>) (f && [^;]+);/.exec(sys)![1]}`), f = { startAt: 10, endAt: 20 };
  assert.equal(pick(f, { kind: 'festival', at: 12 }), f); for (const n of [{ kind: 'festival', at: 5 }, { kind: 'festival', at: 20 }, { kind: 'like', at: 12 }]) assert.equal(pick(f, n), null); assert.equal(pick(null, { kind: 'festival', at: 12 }), null); assert.ok(sys.includes('<Beside art={festOf(n)}><Row icon={festOf(n) ? undefined'));
  const mail = new Function('name', 'text', `return ${/mailOf = \(name: string, text: string\) => ([^;]+);/.exec(days)![1]}`); const m = mail('Pongal & Sankranti', 'Hello\nநன்றி?'); assert.ok(m.startsWith('mailto:?subject=Pongal%20%26%20Sankranti&body=Hello%0D%0A') && !/[\s?&]/.test(m.slice(m.indexOf('&body=') + 6))); assert.ok(days.includes('setNoMail(x.who + x.lang)'));
  assert.ok(make.includes("template: 'personTalk'") && make.includes('slice(0, n - 1)') && make.includes("kind: 'long'")); assert.ok(days.includes('film={go.film}'));
});
test('letters of a festival: only for Latin words, only ones the app or the post carries', async () => {
  const { latin, posterFont } = await import('../src/lib/festLetters'); assert.ok(latin('Happy Diwali!') && latin('Chapchâr Kût') && latin('Children’s Day') && !latin('தீபாவளி வாழ்த்துகள்') && !latin('Happy दिवाली') && !latin(''));
  const may = [{ id: 'elegant' }, { id: 'retro' }]; assert.equal(posterFont('sora', 'Happy Diwali', may), 'retro'); assert.equal(posterFont('sora', 'दिवाली', may), undefined); assert.equal(posterFont('outfit', 'Happy Holi', may), undefined); assert.equal(posterFont('sora', 'Happy Diwali'), undefined); assert.equal(posterFont(undefined, 'x', may), undefined);
  const known = new Set(['jakarta', 'outfit', 'manrope', 'sora']); for (const f of book) assert.ok(known.has(f.type), f.id);
});
