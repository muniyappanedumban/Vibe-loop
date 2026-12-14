// Found on an Android release build, 15 Dec 2026: the code shrinker renamed GLContext.flush, which expo-gl's C++ looks up by its name. Every photo look then closed the app.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('classes that native code looks up by name keep their names in a release build', () => {
  const plugins = JSON.parse(readFileSync('app.json', 'utf8')).expo.plugins as any[]; const rules: string = plugins.find(p => Array.isArray(p) && p[0] === 'expo-build-properties')[1].android.extraProguardRules;
  for (const c of ['org.webrtc.**', 'expo.modules.gl.**']) assert.ok(rules.split('\n').includes(`-keep class ${c} { *; }`), c);
});
