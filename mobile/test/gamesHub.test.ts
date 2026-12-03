// R51 Games section: reads the server registry; only admin-allowed games; the person's own switch; never opens an unbuilt game.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const s = __RFS(new URL('../src/screens/GamesHub.tsx', import.meta.url), 'utf8');
test('server registry, own switch, rules', () => { assert.match(s, /'GET', '\/games\/registry'/); assert.match(s, /'PUT', `\/me\/games\/\$\{g\.id\}`, \{ on: v \}/); assert.match(s, /regRules\(g\)\.map/); });
test('only built and open games can be played', () => { assert.match(s, /g\.built && g\.open && LOCAL_ROUTE\[g\.id\] \? <Btn small title="Play here"/); assert.match(s, /\.filter\(g => g\.built !== false\)/); assert.doesNotMatch(s, /coming soon/); assert.match(s, /Games are turned off by VibeLoop\./); });
