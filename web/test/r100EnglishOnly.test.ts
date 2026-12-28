// R100 (owner decision, 2 Dec 2026): English only for launch. The Ads Manager web is English, offers no language picker and ships no
// other-language strings until a language is native-reviewed and switched on.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { pickedLang, readLook } from '../src/siteLookModel.ts';

const src = new URL('../src/', import.meta.url);
const files = (readdirSync(src, { recursive: true }) as string[]).filter(f => /\.(tsx?|css)$/.test(f)).map(f => [f, readFileSync(new URL(f, src), 'utf8')] as const);   // every subfolder too (vibeloop2)

test('the page is declared English', () => {
  assert.match(readFileSync(new URL('../index.html', import.meta.url), 'utf8'), /<html lang="en-IN">/);
});

test('the scan reaches subfolders', () => { assert.ok(files.length > 10); });

// The one picker (webLanguages, OFF) and the names of the languages in it. Staff type the words and list only languages a native speaker checked.
const PICKER = 'siteLook.tsx', NAMES = 'siteLookModel.ts';
test('no language picker, no locale switching, no other-language text', () => {
  for (const [f, whole] of files) {
    const s = f === PICKER ? whole.replace(/export const SiteLangPick[\s\S]*?\n\};/, '') : f === NAMES ? whole.replace(/export const LANG_NAMES[^\n]*/, '') : whole;
    assert.ok(!/i18n|setLocale|changeLanguage|navigator\.language|uiLang|<select[^>]*lang/i.test(s), `${f} switches language`);
    assert.ok(!/[ऀ-෿؀-ۿ]/.test(s), `${f} has text in an Indic or Urdu script`);
  }
});

test('the one picker stays away until its switch is on and a native speaker has checked a language', () => {
  const app = files.find(([f]) => f === 'workspace.tsx')![1], look = files.find(([f]) => f === PICKER)![1];
  assert.equal(app.match(/<SiteLangPick\b/g)?.length, 1);
  assert.match(app, /f\?\.webLanguages === true \? <SiteLangPick\b/);
  assert.match(app, /const lang = f\?\.webLanguages === true \? pickedLang\(/);
  assert.match(look, /SiteLangPick = [^\n]*\n\s*if \(!look\?\.langs\?\.length\) return null;/);
  const picked = { getItem: () => 'ta' };
  const seen = (texts: Record<string, string>) => pickedLang(readLook([{ key: 'adsPortal', look: { texts } }], 'adsPortal', 0), picked);
  assert.equal(seen({}), 'en');
  assert.equal(seen({ 'ta:web.signOut': 'x' }), 'en');                      // words typed, nobody checked them
  assert.equal(seen({ 'languages.reviewed': 'ta' }), 'ta');
});
