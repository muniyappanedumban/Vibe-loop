// R100 (owner, 2 Dec): English only for 5 Dec. The language packs stay OFF; the picker offers English alone; no machine pack reaches users.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const rd = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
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
  assert.match(cfgSrc, /export const t = \(key: string, fallback: string\) => packText\(/); assert.match(cfgSrc, /packText\(cfg, key\) \?\? fallback/);
  assert.match(cfgSrc, /langPacksOn\(cfg\.features as any\) \? cfg\.languages\.strings\[key\] : undefined/); assert.match(cfgSrc, /syncRtl\(shownLang\(/);
  const me = rd('src/chat/screens/Me.tsx'); assert.match(me, /offeredLangs\(cfg\)\.map/); assert.doesNotMatch(me, /cfg\.languages\.available\.map/);
  assert.match(rd('src/screens/CreatorHub.tsx'), /banner\.suggestLang && online\(\) && langPacksOn\(/);
});
