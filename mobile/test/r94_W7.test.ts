// R94 evidence (W7), vibeloop7: fails if the feature is removed.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../' + p, import.meta.url), 'utf8');
test('W7 alternate app icons: plugin with the Night and Sunrise variants, picker behind features.appIcons (OFF)', () => {
  const app = JSON.parse(src('app.json')); const plug = app.expo.plugins.find((p: any) => Array.isArray(p) && p[0] === 'expo-alternate-app-icons');
  assert.ok(plug, 'plugin missing'); const fest = JSON.parse(src('../backend/app/data/festivals.json')).festivals.map((f: any) => f.icon).filter(Boolean);
  assert.deepEqual(plug[1].map((v: any) => v.name).sort(), [...new Set(['Christmas', 'Diwali', 'Eid', 'Holi', 'Monsoon', 'Night', 'Onam', 'Pongal', 'Sunrise', ...fest])].sort());   // 8 + Monsoon (7 Dec): 10 variants with the Classic one; 26 Dec: one for each festival that has a drawing (festivals.json)
  assert.match(src('src/components/AppIconPicker.tsx'), /useFeature\('appIcons'\)/);
  assert.match(src('src/components/AppIconPicker.tsx'), /name: 'Monsoon'.*icon-monsoon\.png/);   // the picker lists Monsoon with its image
});
