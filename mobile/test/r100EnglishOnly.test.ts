// R100 (owner, 2 Dec): English only for 5 Dec. The language packs stay OFF; the picker offers English alone; no machine pack reaches users.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync, statSync } from 'node:fs'; import { join } from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const rd = (p: string) => __RFS(new URL('../' + p, import.meta.url), 'utf8');
const cfgSrc = rd('src/lib/config.ts');
const grab = (name: string) => { const a = cfgSrc.indexOf(`export const ${name} = `); const line = cfgSrc.slice(a, cfgSrc.indexOf('\n', a)).replace(`export const ${name} = `, '').replace(/;$/, '');
  return line.replace(/\(features: [^)]*\)/, '(features)').replace(/\(cfg: [^)]*\): string(\[\])?/, '(cfg)').replace(/ as any/g, ''); };
const langPacksOn = new Function(`return ${grab('langPacksOn')}`)();
const offeredLangs = new Function('langPacksOn', `return ${grab('offeredLangs')}`)(langPacksOn);
const shownLang = new Function('langPacksOn', `return ${grab('shownLang')}`)(langPacksOn);
const server = { features: {}, languages: { default: 'hi', available: ['en', 'hi', 'ta', 'te', 'bn'], strings: { 'app.x': 'हिंदी' } }, resolvedFor: { lang: 'hi' } };
test('by default the only offered language is English and English is what shows, whatever the server or profile says', () => {
  assert.deepEqual(offeredLangs(server), ['en']); assert.equal(shownLang(server), 'en'); assert.equal(langPacksOn(server.features), false);
  assert.match(cfgSrc, /languages: \{ default: 'en', available: \['en'\]/);   // the built-in default before any fetch
});
test('only languagePacks === true opens the packs (truthy strings do not)', () => {
  assert.deepEqual(offeredLangs({ ...server, features: { languagePacks: true } }), server.languages.available);
  assert.equal(shownLang({ ...server, features: { languagePacks: true } }), 'hi');
  for (const v of ['true', 1, 'yes', null]) assert.deepEqual(offeredLangs({ ...server, features: { languagePacks: v } }), ['en']);
});
test('t() and useT() never show pack text while packs are off; the picker, RTL and the language banner follow the switch', () => {
  assert.match(cfgSrc, /export const t = \(key: string, fallback: string\) => arrows\(said\(/); assert.match(cfgSrc, /const said = [\s\S]{0,120}const p = packText\(cfg, key, fallback\);\s+if \(cfg\.features\?\.skyline !== true\) return p \?\? fallback;/);   // the pack is still read in one place, behind its switch
  assert.match(cfgSrc, /langPacksOn\(cfg\.features as any\) \? cfg\.languages\.strings\[key\] : undefined/); assert.match(cfgSrc, /syncRtl\(shownLang\(/);
  const me = rd('src/chat/screens/Me.tsx'); assert.match(me, /langsFirst\(offeredLangs\(cfg\), placeLangs\)\.map/); assert.doesNotMatch(me, /cfg\.languages\.available\.map/);
  assert.match(rd('src/screens/CreatorHub.tsx'), /banner\.suggestLang && online\(\) && langPacksOn\(/);
});

test('no screen reads pack strings or the profile language directly: only config.ts may (vibeloop7 read of 5d142f94f)', () => {
  const root = new URL('../src/', import.meta.url).pathname;
  const walk = (d: string): string[] => readdirSync(d).flatMap(f => { const p = join(d, f); return statSync(p).isDirectory() ? walk(p) : /\.tsx?$/.test(f) ? [p] : []; });
  const bad = walk(root).filter(p => !p.endsWith('/lib/config.ts')).filter(p => /languages\??\.strings|resolvedFor\??\.lang\b/.test(__RFS(p, 'utf8'))).map(p => p.slice(root.length));
  assert.deepEqual(bad, []);
  assert.match(cfgSrc, /export const useStrings = \(\): Record<string, string> => useConfig\(s => \(langPacksOn\(/);
});

test('the store-level gate: with the switch off useStrings gives nothing and shownLang gives en', () => {
  const body = cfgSrc.slice(cfgSrc.indexOf('export const useStrings'), cfgSrc.indexOf('\n', cfgSrc.indexOf('export const useStrings')));
  assert.match(body, /langPacksOn\(s\.cfg\.features as any\) \? s\.cfg\.languages\?\.strings \?\? NO_STRINGS : NO_STRINGS/);
  assert.match(cfgSrc, /const NO_STRINGS: Record<string, string> = \{\};/);
});
