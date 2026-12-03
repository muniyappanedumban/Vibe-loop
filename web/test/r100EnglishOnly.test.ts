// R100 (owner decision, 2 Dec 2026): English only for launch. The Ads Manager web is English, offers no language picker and ships no
// other-language strings until a language is native-reviewed and switched on.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';

const src = new URL('../src/', import.meta.url);
const files = (readdirSync(src, { recursive: true }) as string[]).filter(f => /\.(tsx?|css)$/.test(f)).map(f => [f, readFileSync(new URL(f, src), 'utf8')] as const);   // every subfolder too (vibeloop2)

test('the page is declared English', () => {
  assert.match(readFileSync(new URL('../index.html', import.meta.url), 'utf8'), /<html lang="en-IN">/);
});

test('the scan reaches subfolders', () => { assert.ok(files.length > 10); });

test('no language picker, no locale switching, no other-language text', () => {
  for (const [f, s] of files) {
    assert.ok(!/i18n|setLocale|changeLanguage|navigator\.language|uiLang|<select[^>]*lang/i.test(s), `${f} switches language`);
    assert.ok(!/[ऀ-෿؀-ۿ]/.test(s), `${f} has text in an Indic or Urdu script`);
  }
});
