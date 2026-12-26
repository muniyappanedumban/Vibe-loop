// Redesign 19 Dec: rows and cards ignore a quick second tap; one settings place links the other pages; sign-in moves above the keyboard.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (f: string) => __RFS(new URL(`../src/${f}.tsx`, import.meta.url), 'utf8');
test('rows and cards open once per 600 ms', () => {
  const ui = src('components/UI'); assert.equal(ui.match(/onPress=\{oneTap\(onPress\)\}/g)?.length, 2); assert.match(ui, /now - lastTapAt < 600\) return/);
});
test('settings hub links every other settings page, through the admin-aware index', () => {
  const f = src('screens/SettingsFinder'); for (const id of ['hush', 'hnotif', 'player', 'sound']) assert.match(f, new RegExp(`'${id}'`));
  assert.match(f, /search\(INDEX, e\.t, \{ side: e\.side, features, sections \}\)/); assert.match(src('screens/Extras'), /<OtherSettings navigation=\{navigation\} \/>/);
});
test('settings shows download and delete once in the full list, both still in the privacy view', () => {
  const s = src('screens/System'); assert.match(s, /\{sec \? <Row icon="download"/); assert.match(s, /\{sec \? <Row icon="trash"/); assert.match(s, /<OtherNotifs navigation=\{navigation\} \/>/);
});
test('Skyline sign-in sits in a keyboard-avoiding view', () => { assert.match(src('screens/SkySignIn'), /<KeyboardAvoidingView behavior="padding"/); });
