// Effects engine (owner yes 26 Dec): the catalogue the phone plays, the rule order, the guards, and that nothing of it loads at start.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { NAMED, PRESETS, GROUPS, SIDES, channel, effectPick, engineOn, familyOf, moneyPlace, safeAt, sideOf, switchedOn, textPlace, timing, type Def } from '../src/lib/effectsRules.ts';

const src = fileURLToPath(new URL('../src/', import.meta.url));
const read = (p: string) => readFileSync(join(src, p), 'utf8');
const idx = JSON.parse(read('lib/effects/index.json'));
const fams: Def[] = GROUPS.flatMap(g => JSON.parse(read(`lib/effects/${g}.json`)));
const byKey = Object.fromEntries(fams.map(f => [f.key, f]));
const ON = { features: { effectsEngine: true }, motion: { effects: { sides: { glow: true, hush: true, shop: true }, groups: { reveal: true, '3d': true, feedback: true },
  places: { 'glow.grid_load': { fx: 'fx_007_rise_in' }, 'glow.pay_with_upi': { fx: '3d.coin_spin' }, 'hush.photo_send': { fx: '3d.chat_bubble_pop', preset: 'fast-bold-spring' }, 'glow.like_on_flick': { fx: 'fx_042_heart_beat' } } } } };

test('catalogue: 42 named effects in the seven demo families, 18 presets, more than 1,700 effects, every 3D family heavy, unique keys', () => {
  assert.equal(idx.named.length, 42); assert.deepEqual(Object.fromEntries(idx.named.map((n: string[]) => [n[0], n[2]])), NAMED);
  const groups = ['motion', 'reveal', 'vibe', 'loading', 'touch', 'ambient', 'feedback'];
  idx.named.forEach((n: string[], i: number) => { assert.equal(Number(n[0].slice(3, 6)), i + 1); assert.equal(byKey[n[2]].group, groups[Math.floor(i / 6)], n[0]); });
  assert.equal(PRESETS.length, 18); assert.equal(new Set(PRESETS).size, 18);
  assert.deepEqual(idx.presets.speed.map((x: unknown[]) => x[0]).flatMap((a: string) => idx.presets.strength.map((y: unknown[]) => y[0]).flatMap((b: string) => idx.presets.feel.map((z: unknown[]) => `${a}-${b}-${z[0]}`))), PRESETS);
  assert.deepEqual(idx.groups.map((g: string[]) => g[0]), [...GROUPS]); assert.deepEqual(idx.sides.map((s: string[]) => s[0]), [...SIDES]);
  assert.equal(new Set(fams.map(f => f.key)).size, fams.length); assert.ok(fams.length * 18 >= 1700, String(fams.length * 18));
  assert.ok(fams.filter(f => f.group === '3d').length >= 36);
  for (const f of fams) if (f.d3 || f.group === '3d') assert.ok(f.heavy, f.key);
  for (const k of ['fx_031_aurora', 'fx_032_film_grain', 'fx_034_rising_particles', 'fx_041_confetti']) assert.ok(byKey[NAMED[k]].heavy, k);
});

test('rule order: the phone always wins, then motion master, the side switch, reduced and the person, the main switch, low-end, the side, the place, the switches', () => {
  assert.equal(effectPick(ON, 'glow.grid_load')?.family, 'reveal.rise_in');
  assert.equal(effectPick(ON, 'glow.grid_load', { phone: true }), null);                                        // Reduce Motion / plain mode / less motion
  assert.equal(effectPick({ ...ON, motion: { ...ON.motion, master: false } }, 'glow.grid_load'), null);
  assert.equal(effectPick({ ...ON, theme: { social: { motion: { enabled: false } } } }, 'glow.grid_load'), null);
  assert.equal(effectPick({ ...ON, motion: { ...ON.motion, reduced: { social: true } } }, 'glow.grid_load'), null);
  const chooser = { ...ON, motion: { ...ON.motion, userControl: { social: true } } };
  assert.equal(effectPick(chooser, 'glow.grid_load', { picks: { social: 'reduced', chat: 'on' } }), null);          // the person chose less motion
  assert.ok(effectPick(chooser, 'glow.grid_load', { picks: { social: 'on', chat: 'on' } }));
  assert.equal(effectPick({ ...ON, features: { effectsEngine: false } }, 'glow.grid_load'), null);
  assert.equal(effectPick(ON, 'glow.grid_load', { lowEnd: true }), null);                                         // low-end / low battery
  assert.ok(effectPick({ ...ON, motion: { ...ON.motion, heavyLowEnd: true } }, 'glow.grid_load', { lowEnd: true }));
  assert.equal(effectPick(ON, 'glow.grid_load', { web: true }), null);                                            // the web app needs its own side
  assert.equal(effectPick(ON, 'glow.explore_grid'), null);                                                         // no assignment: today's movement
  const off = { ...ON, motion: { effects: { ...ON.motion.effects, sides: { hush: true } } } };
  assert.equal(effectPick(off, 'glow.grid_load'), null); assert.equal(effectPick(off, 'hush.photo_send')?.preset, 'fast-bold-spring');
  assert.equal(engineOn({}, 'glow'), false);                                                                       // nothing set: OFF
});

test('switches: the most exact one set wins; nothing set is OFF', () => {
  const e = { groups: { reveal: true }, families: { 'reveal.wipe': false }, items: { fx_009_blur_in: false, 'reveal.wipe~fast-bold-spring': true } };
  assert.ok(switchedOn(e, 'fx_007_rise_in')); assert.ok(!switchedOn(e, 'fx_008_wipe')); assert.ok(switchedOn(e, 'reveal.wipe~fast-bold-spring'));
  assert.ok(!switchedOn(e, 'fx_009_blur_in')); assert.ok(!switchedOn(e, 'fx_001_float')); assert.equal(familyOf('3d.coin_spin~slow-soft-smooth'), '3d.coin_spin');
});

test('sides, money and reading guards; heavy skipped on low-end phones', () => {
  assert.equal(sideOf('glow.cart_badge'), 'shop'); assert.equal(sideOf('both.raji_orb_breath'), 'raji'); assert.equal(sideOf('ads.r72_ads_manager_web_brand_card_hover_lift'), 'ads');
  assert.equal(sideOf('glow.r72_discover_search_explore_tile_hover_lift'), 'glow'); assert.equal(sideOf('both.toasts', 'chat'), 'hush'); assert.equal(sideOf('hush.r72_hush_extras_watch_queue_reorder'), 'hush');
  assert.ok(moneyPlace('glow.pay_with_upi') && moneyPlace('both.payment_confirmed') && moneyPlace('glow.tip_received') && !moneyPlace('glow.r72_glow_feed_card_tilt_on_scroll'));
  assert.equal(safeAt('glow.pay_with_upi', byKey['3d.coin_spin']), false); assert.equal(safeAt('both.payment_confirmed', byKey['feedback.confetti']), false);
  assert.equal(safeAt('both.payment_confirmed', byKey['feedback.success_pop']), true);
  assert.ok(textPlace('glow.r72_glow_live_new_follower_toast')); assert.equal(safeAt('glow.r72_glow_live_new_follower_toast', byKey['loading.spinner']), false);
  assert.equal(safeAt('hush.photo_send', byKey['3d.chat_bubble_pop']), true); assert.equal(safeAt('hush.photo_send', byKey['3d.chat_bubble_pop'], true), false);
  assert.equal(safeAt('hush.photo_send', byKey['3d.chat_bubble_pop'], true, true), true);
});

test('timing and movement: speed and strength from admin, loops a few times, words never fade below half', () => {
  const p = effectPick({ ...ON, motion: { effects: { ...ON.motion.effects, speed: 2, strength: 0.5 } } }, 'hush.photo_send')!;
  const t = timing(byKey['3d.chat_bubble_pop'], p); assert.equal(t.ms, Math.round(380 * 0.55 / 2)); assert.equal(t.k, 1.8 * 0.5); assert.equal(t.times, 1);
  assert.equal(timing(byKey['loading.spinner'], { ...p, preset: 'base-mid-smooth' }).times, 8); assert.equal(timing(byKey['loading.spinner'], p).bezier, null);
  assert.deepEqual(channel('o', [[0, 0.2], [1, 1]], 1, true).outputRange, [0.5, 1]); assert.deepEqual(channel('o', [[0, 0], [1, 1]], 1, false).outputRange, [0, 1]);
  assert.deepEqual(channel('ty', [[0, 2], [1, 0]], 0.5, false).outputRange, [9, 0]); assert.deepEqual(channel('ry!', [[0, -90], [1, 0]], 3, false).outputRange, ['-90deg', '0deg']);
  for (const f of fams) for (const [c, pts] of Object.entries(f.n)) { assert.equal(pts[0][0], 0, f.key + c); assert.equal(pts[pts.length - 1][0], 1, f.key + c); }
  for (const f of fams) if (f.play === 'in' && f.n.o) assert.equal(f.n.o[f.n.o.length - 1][1], 1, f.key);       // an entrance ends fully shown
});

test('the catalogue never loads at start: only lib/effectsLoad.ts reads the movement files, and only inside a function', () => {
  const files: string[] = []; const walk = (d: string) => { for (const n of readdirSync(d)) { const p = join(d, n); if (statSync(p).isDirectory()) walk(p); else if (/\.tsx?$/.test(n)) files.push(p); } }; walk(src);
  const users = files.filter(f => /effects\/[a-z0-9]+\.json/.test(readFileSync(f, 'utf8'))).map(f => f.slice(src.length));
  assert.deepEqual(users, ['lib/effectsLoad.ts']);
  const s = read('lib/effectsLoad.ts'); assert.ok(!/^import .*\.json/m.test(s)); assert.ok(!/^(const|let|var) .*require\(/m.test(s));
  for (const line of s.split('\n').filter(l => l.includes("require('./effects/"))) assert.match(line, /^\s+case '[a-z0-9]+': return require\('\.\/effects\/[a-z0-9]+\.json'\);$/);
  for (const f of ['lib/config.ts', 'lib/motion.tsx', 'lib/effectsRules.ts', 'lib/motionKit.tsx', 'lib/motionEvent.tsx']) assert.ok(!/from '\.\/effectsLoad'|require\('\.\/effects/.test(read(f)), f);
  const rules = read('lib/effectsRules.ts'); assert.ok(!/from '\.\/effects/.test(rules));
});

test('motion kit: Mo, Ev and the keyed pieces ask the engine first and keep today\'s movement otherwise', () => {
  const kit = read('lib/motionKit.tsx'), ev = read('lib/motionEvent.tsx');
  for (const n of ['Rise', 'Pop', 'Drop', 'Shake', 'Stamp', 'FlipIn', 'Shine', 'Swing', 'Slide', 'Settle']) assert.match(kit, new RegExp(`export const ${n} = withEffect\\(${n}Today, (true|false)\\);`));
  assert.match(kit, /export function Mo\(p: MoProps\) \{\n  const play = useEffectFor\(p\.motionKey\)/); assert.match(ev, /export function Ev\(p: P\) \{\n  const play = useEffectFor\(p\.motionKey\)/);
  assert.match(read('components/Sponsored.tsx'), /<AdEffect fx=\{/);
  assert.match(read('lib/effectsKit.tsx'), /pointerEvents="none"/);
});
