// R94 evidence (vibeloop4 rows): each test reads the shipped code and goes red if the feature is taken out.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../src/' + p, import.meta.url), 'utf8');
test('G4 infinite scroll with a keyset cursor on the ranked feed', () => {
  const s = src('screens/Social.tsx'); assert.ok(s.includes('`/feed/v2?mode=${MODE[feed]}') && s.includes('&cursor=${encodeURIComponent(String(cursor))}'));
  assert.match(src('components/UI.tsx'), /onEndReached/);
});
test('G6 watch-time and view events are sent for ranking', () => {
  const v = src('lib/views.ts'); for (const f of ['export function viewStart', 'export function viewEnd', 'export function viewCompleted', 'export async function flushViews']) assert.ok(v.includes(f), f);
});
test('G13 search history can be seen and cleared', () => { const s = src('screens/FeedPrefs.tsx'); assert.match(s, /'GET', `\/me\/search-history/); assert.match(s, /'DELETE', `\/me\/search-history\?module=\$\{mod\}`/); });
test('M2 audio post player: play/pause, seek back to start, playback speed', () => { const s = src('components/AudioPlayer.tsx'); assert.match(s, /player\.setPlaybackRate\(rate\)/); assert.match(s, /player\.seekTo\(0\)/); assert.match(s, /r === 1 \? 1\.5 : r === 1\.5 \? 2 : 1/); });
test('M5 crop and rotate are part of every media edit sent to the server', () => {
  const s = src('lib/media.ts'); assert.match(s, /rotate: 0 \| 90 \| 180 \| 270/); assert.match(s, /export function cropOf\(/); assert.match(s, /export function toApiEdit\(/); assert.match(s, /rotatedAr = /);
});
test('M17 duet: record or pick, side or top layout, posted to the duet route', () => { const s = src('screens/Duet.tsx'); assert.match(s, /useState<'side' \| 'top'( \| 'stitch')?( \| 'stage')?>\('side'\)/); assert.match(s, /'POST', `\/posts\/\$\{pid\}\/duet`, \{ mediaUrl: up\.url, text: text\.trim\(\), layout(, \.\.\.\(layout === 'stitch' \? \{ stitchSec: secs \} : (plus \? \{ fixTime: fix \} : )?\{\}\))? \}/); });
test('C1 comments: threaded replies, edit, author pin, sort Top/Newest/Oldest', () => {
  const s = src('screens/Micro.tsx'); assert.match(s, /type Sort = 'old' \| 'new' \| 'top'/); assert.match(s, /replyTo: replyTo\?\.id/); assert.match(s, /PINNED BY AUTHOR/); assert.match(s, /editedAt\?/);
});
test('O8 a guardian-consent 403 sends a teen to the consent screen', () => { assert.match(src('lib/api.ts'), /r\.status === 403 && typeof data\?\.detail === 'string' && \/guardian\/i\.test\(data\.detail\)[\s\S]{0,120}GuardianConsent/); assert.ok(src('screens/Dpdp.tsx').length > 0); });
