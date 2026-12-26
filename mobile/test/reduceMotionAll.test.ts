// R114 port (3b2a4ddac reduceMotionAll, adapted to the tip's one switch motionAllowed): the WHOLE catalogue, every config shape:
// with the phone's Reduce Motion on nothing moves, whatever admin and the person say; without it, everything switched on moves.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { placeAllowed } from '../src/lib/motionAllow';
import { cleanPicks } from '../src/lib/motionRules';
const CAT: any[] = JSON.parse(readFileSync(new URL('../src/lib/motionCatalogue.json', import.meta.url), 'utf8'));
const ROWS = Object.fromEntries(CAT.map(r => [r.key, r])); const motionAllowed = (cfg: any, key: string, rm: boolean, picks: any) => placeAllowed(ROWS[key], cfg, key, rm, picks);   // as lib/motion.tsx
const on = cleanPicks({ social: 'on', chat: 'on' });
const all = { theme: { social: { motion: { enabled: true } }, chat: { motion: { enabled: true } } }, motion: { areas: Object.fromEntries(CAT.map(r => [r.area, true])), places: Object.fromEntries(CAT.map(r => [r.key, true])), reduced: { social: false, chat: false }, userControl: { social: true, chat: true } } };
test('the whole catalogue with the phone\'s Reduce Motion: nothing moves, for every config shape', () => {
  assert.equal(CAT.length, 1385); let n = 0;   // + 8 for the chat mood set and send effects (vibeloop8, 26 Dec) · + both.raji_orb_breath (vibeloop4, 19 Dec redesign) · 1363 + R165's 9 per-place keys (4ef298e53) + 2 from the Flick sheet (daa77f9a1) + 2 for planned calls (vibeloop10, 13 Dec); mobile and backend catalogues both list 1374
  for (const r of CAT) for (const cfg of [all, {}, null, undefined, 'x', []] as any[]) { assert.equal(motionAllowed(cfg, r.key, true, on), false, r.key); n++; }
  assert.equal(n, 1385 * 6);
});
test('the same catalogue moves without it (so the case above can fail), and admin reduced / a person\'s off stop it', () => {
  for (const r of CAT) assert.equal(motionAllowed(all, r.key, false, on), true, r.key);
  const k = CAT[0].key; const mod = k.startsWith('hush.') ? 'chat' : 'social';
  assert.equal(motionAllowed({ ...all, motion: { ...all.motion, reduced: { social: true, chat: true } } }, k, false, on), false);
  assert.equal(motionAllowed(all, k, false, { ...on, [mod]: 'off' } as any), false);
  assert.equal(motionAllowed(all, 'no.such_key', false, on), false);   // unknown keys never animate
});
test('motion.master off stops every motion in the catalogue, whatever else is on (R124 kill switch)', () => {
  const off = { ...all, motion: { ...all.motion, master: false } };
  for (const r of CAT) assert.equal(motionAllowed(off, r.key, false, on), false, r.key);
  assert.equal(motionAllowed({ ...all, motion: { ...all.motion, master: true } }, CAT[0].key, false, on), true);
});
