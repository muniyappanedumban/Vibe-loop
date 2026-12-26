// A page that could not load says why AND has a way on. 26 Dec 2026: with the server failing, 43 pages showed only a red line; the only way on was to leave the page.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
const SRC = join(import.meta.dirname, '..', 'src');
const files = (d: string): string[] => readdirSync(d).flatMap(n => { const p = join(d, n); return statSync(p).isDirectory() ? files(p) : p.endsWith('.tsx') ? [p] : []; });
const read = (f: string) => readFileSync(join(SRC, f), 'utf8');

/** what is not a page asking the server: notes read from this phone (the text says what to do), and lists whose own tab asks again */
const OWN_WAY: Record<string, number> = { 'components/MyDayPart.tsx': 1, 'components/ProfileTabs.tsx': 1 };

test('an error shown with LoadState always comes with Try again', () => {
  const bare: Record<string, number> = {};
  for (const p of files(SRC)) for (const m of readFileSync(p, 'utf8').matchAll(/<LoadState\b(?:[^>]|=>)*?\/>/g)) {
    if (/\berr=\{/.test(m[0]) && !/\bonRetry=/.test(m[0])) { const f = p.slice(SRC.length + 1); bare[f] = (bare[f] ?? 0) + 1; }
  }
  assert.deepEqual(bare, OWN_WAY);
});

/** pages repaired on 26 Dec: how many places draw an error with a button (the lists that could not be read are looked at in notReadIsNotEmpty.test.ts) */
const PAGES: [string, RegExp, number][] = [
  ['screens/Badges.tsx', /<LoadState err=\{err\} onRetry=\{load\}/g, 1],
  ['screens/MyAccess.tsx', /<LoadState err=\{err\} onRetry=/g, 1],
  ['screens/MyReceipts.tsx', /<LoadState err=\{err\} onRetry=/g, 3],
  ['screens/TopicPage.tsx', /<LoadState err=\{err\} onRetry=/g, 1],
  ['screens/CreatorGrowth.tsx', /<LoadState err=\{err\} onRetry=/g, 3],
  ['components/FlickParts.tsx', /<LoadState err=\{err\} onRetry=\{go\}/g, 1],
  ['screens/Earn.tsx', /<LoadError msg=\{err\} onRetry=|"Try again"\)\} onPress=/g, 4],
  ['chat/ChatParts.tsx', /<Again text=\{err\} onPress=\{load\}/g, 1],
  ['chat/screens/BizChatTools.tsx', /<Again text=\{no\} onPress=\{load\}/g, 3],
  ['chat/screens/BizShopKeep.tsx', /<Again text=\{no\} onPress=/g, 1],
  ['chat/screens/BizInbox.tsx', /<Again text=\{no\} onPress=\{load\}/g, 1],
  ['chat/screens/SafetyNumber.tsx', /<LoadState loading=\{!err\} err=\{err\} onRetry=\{load\}/g, 1],
  ['chat/screens/ChatMedia.tsx', /<Again text=\{err\} onPress=/g, 1],
];
for (const [f, look, n] of PAGES) test(`${f}: an error has a way on`, () => assert.equal(read(f).match(look)?.length ?? 0, n));

test('a chat whose photos did not load is not called empty', () => {
  const m = read('chat/screens/ChatMedia.tsx');
  assert.match(m, /!shown\.length && !busy && !err \?/); assert.match(m, /!items\.length && !busy && !err \?/);
});
