// R51 Games section: reads the server registry; only admin-allowed games; the person's own switch; never opens an unbuilt game.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
const s = fs.readFileSync(new URL('../src/screens/GamesHub.tsx', import.meta.url), 'utf8');
test('server registry, own switch, rules', () => { assert.match(s, /'GET', '\/games\/registry'/); assert.match(s, /'PUT', `\/me\/games\/\$\{g\.id\}`, \{ on: v \}/); assert.match(s, /g\.rules\.map/); });
test('only built and open games can be played', () => { assert.match(s, /g\.built && g\.open && LOCAL_ROUTE\[g\.id\] \? <Btn small title="Play here"/); assert.match(s, /coming soon/); assert.match(s, /Games are turned off by VibeLoop\./); });
