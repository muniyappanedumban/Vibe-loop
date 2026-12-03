// R72 shared wrapper: every proposed motion has a kind + trigger; the wrapper reads the key through useMotion (switch + Reduce Motion).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { R72 } from '../src/lib/r72Kinds.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('300 R72 keys, all in the catalogue, each with a known effect', () => {
  const cat = new Set(JSON.parse(__RFS(new URL('../src/lib/motionCatalogue.json', import.meta.url), 'utf8')).map((r: any) => r.key));
  const keys = Object.keys(R72); assert.equal(keys.length, 300);
  for (const k of keys) { assert.ok(cat.has(k), k); assert.ok(['pop', 'rise', 'slide', 'shimmer', 'wobble'].includes(R72[k][0]), k); }
});
test('Mo: off or unknown → still; tap motions never play on mount', () => {
  const s = __RFS(new URL('../src/lib/motionKit.tsx', import.meta.url), 'utf8');
  assert.match(s, /export function Mo\(/); assert.match(s, /on=\{on && !!r\}/); assert.match(s, /changesOnly=\{!appear\}/);
});
test('what a tap brings onto the screen plays the first time too; a pinned label never just because comments opened', () => {
  const f = (p: string) => __RFS(new URL('../src/' + p, import.meta.url), 'utf8');
  for (const [p, k] of [['screens/Social.tsx', 'glow.r72_blinks_stories_reaction_float_up'], ['chat/screens/Chats.tsx', 'hush.r72_hush_messages_reply_preview_dismiss'], ['chat/screens/Parity.tsx', 'glow.r72_create_make_timer_count_ring'], ['screens/Connect.tsx', 'glow.r72_discover_search_typeahead_row_stagger']]) assert.ok(f(p).includes(`<Mo motionKey="${k}" now `), k);
  assert.match(f('screens/Micro.tsx'), /comment_pin_slide_top" trigger=\{!!c\.pinned\}>\{c\.pinned \? /); assert.match(f('lib/motionKit.tsx'), /appear = now \|\| !r \|\| r\[1\] === 'appear'/);
});
