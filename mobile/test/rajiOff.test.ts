// Owner, 14 Dec: RAJI isn't shown by default. With its switch off no door is drawn: menu, search, Profile tools and the RAJI page.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { homeFrom, toolsFrom } from '../src/lib/simplePlaces';
import { sectionOn } from '../src/lib/sectionSwitches';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
const off = [{}, { rji: false }, { rji: false, rjiEverywhere: true }];
test('menu: Ask RAJI only with both switches on, read from the menu itself', () => {
  const s = src('components/MenuHost.tsx'); const rule = /const askOn = useConfig\((s => .+?)\);/.exec(s)![1].replace(/ as any/g, '');
  const on = new Function(`return (${rule})`)() as (s: any) => boolean; const at = (features: any) => on({ cfg: { features } });
  for (const f of off) assert.equal(at(f), false); assert.equal(at({ rji: true }), false); assert.equal(at({ rji: true, rjiEverywhere: true }), true);
  assert.equal(s.split('ask_rji').length, 2, 'one Ask RAJI row'); assert.match(s, /\{askOn \? <Pressable onPress=\{ask\}/);
});
test('search and Profile tools: nothing while RAJI is off, even when the admin placed it', () => {
  assert.match(src('screens/SearchAll.tsx'), /feats\.rji === true && feats\.rjiEverywhere === true \? <Chip label=\{\$t\(K \+ 'ask_rji'/);
  for (const features of [{ rji: false }]) { assert.deepEqual(toolsFrom({ features, simple: { tools: ['rji'] } }), []); assert.equal(homeFrom({ features, simple: { home: 'rji' } }), null); assert.equal(sectionOn('RjiAi', features), false); }
});

test('RAJI chat off and RAJI 1.0 on: the RAJI page opens RAJI 1.0, before the "chat is off" page', () => {
  const s = readFileSync(new URL('../src/screens/RjiAi.tsx', import.meta.url), 'utf8');
  const open = s.indexOf('if (rjiOn && !on && raji01) return <RajiAsk'), shut = s.indexOf('if (!on) return <Screen>');
  assert.ok(open > 0 && open < shut);
  assert.match(readFileSync(new URL('../src/screens/RajiAsk.tsx', import.meta.url), 'utf8'), /toSettings \? <Btn/);
});
