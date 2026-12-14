// Private share links had a server part and no screen (register row "Link sharing", 14 Dec).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { HOURS, VIEWS, linkOf, tokenOf, untilText } from '../src/lib/privateLink.ts';
import { parseIncoming } from '../src/lib/incoming.ts';

const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const TOK = 'Abc_def-0123456789abcdefABCDEF12';

test('a made link opens the PrivateLink screen from outside, and only with a well-formed token', () => {
  assert.deepEqual(parseIncoming(linkOf(TOK)), { kind: 'open', target: { route: 'PrivateLink', params: { token: TOK } } });
  assert.equal(parseIncoming('loopvib://open/PrivateLink?token=short'), null);
  assert.equal(parseIncoming('loopvib://open/PrivateLink?id=p1'), null);
});

test('a pasted link or bare token gives the token; anything else gives nothing', () => {
  assert.equal(tokenOf('  ' + linkOf(TOK) + '\n'), TOK);
  assert.equal(tokenOf(TOK), TOK);
  assert.equal(tokenOf('vibeloop://open/PrivateLink?token=' + TOK), TOK);
  for (const bad of ['', 'https://example.com/x?token=' + TOK, 'loopvib://open/Settings?token=' + TOK, 'a b c', 'x'.repeat(400)]) assert.equal(tokenOf(bad), '');
});

test('the choices stay inside what the server takes (1..168 hours, 1..1000 openings)', () => {
  for (const [h] of HOURS) assert.ok(h >= 1 && h <= 168);
  for (const [v] of VIEWS) assert.ok(v >= 0 && v <= 1000);
  assert.equal(untilText({ until: 5 * 3_600_000, maxViews: 5, views: 2 }, 0), '5 hours left · opened 2 of 5');
  assert.equal(untilText({ until: 72 * 3_600_000, maxViews: null, views: 0 }, 0), '3 days left · opened 0');
  assert.equal(untilText({ until: 10, maxViews: null, views: 1 }, 0), 'under 1 hour left · opened 1');
});

test('the screen is behind its switch, reached from the own-Drop menu and from Me, and never fetches a given Drop again', () => {
  assert.match(read('../src/lib/sectionSwitches.ts'), /PrivateLink: 'privateShareLinks'/);
  assert.match(read('../src/screens/Social.tsx'), /plinkOn && \(p as any\)\.audience !== 'chosen' \?[^\n]*navigate\('PrivateLink', \{ id: p\.id \}\)/);
  assert.match(read('../src/screens/MeSections.tsx'), /route: 'PrivateLink'[^\n]*needs: 'privateShareLinks'/);
  assert.match(read('../src/screens/PostMedia.tsx'), /if \(given\) \{ setP\(given\); setBusy\(false\); return; \}/);
  const scr = read('../src/screens/PrivateLink.tsx');
  assert.match(scr, /shown only this once/);
  assert.doesNotMatch(scr, /https?:\/\//);      // the link never points at a web page
});
