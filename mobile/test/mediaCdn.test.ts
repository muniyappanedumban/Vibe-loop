// 20 Dec: public media through the CDN address only; signed and narrow files never (features.mediaCdn OFF).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
test('showUrl sends only plain public /media/ files to the CDN', () => {
  const s = readFileSync(new URL('../src/lib/showUrl.ts', import.meta.url), 'utf8');
  assert.match(s, /if \(cdn && v === u && u\.startsWith\('\/media\/'\) && !isNarrow\(u, s\.activeId\)\) return cdn \+ u;/);
  assert.match(s, /base\.startsWith\('https:\/\/'\)/);
  assert.match(readFileSync(new URL('../src/lib/config.ts', import.meta.url), 'utf8'), /mediaCdn\) call<\{ base\?: string \}>\('GET', '\/media-cdn'\)/);
});
