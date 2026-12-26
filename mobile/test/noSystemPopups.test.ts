// Owner, 3 Dec: the phone's grey pop-ups and the browser's never appear; lib/dialog asks in the app's own design.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path';
import { answer, confirm, notify, useDialog } from '../src/lib/dialog.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

const root = path.resolve(import.meta.dirname, '..');
const files = [path.join(root, 'App.tsx'), ...fs.readdirSync(path.join(root, 'src'), { recursive: true }).map(f => path.join(root, 'src', String(f))).filter(f => /\.tsx?$/.test(f))];
test('no system pop-ups in the app', () => {
  const bad = files.filter(f => /\bAlert\.(alert|prompt)\(|(window|globalThis)( as any\))?\??\.(alert|confirm|prompt)\b|ToastAndroid|ActionSheetIOS/.test(__RFS(f, 'utf8'))).map(f => path.relative(root, f));
  assert.deepEqual(bad, []);
});
test('one question at a time; closing it means no', async () => {
  const top = () => useDialog.getState().queue[0];
  const a = confirm({ title: 'A' }), b = confirm({ title: 'B' }), c = notify('C'), first = top();
  assert.equal(first.title, 'A'); answer(first, first.cancelValue); assert.equal(await a, false);
  answer(first, true); assert.equal(top().title, 'B');      // a second tap leaves the next question open
  answer(top(), top().buttons[1].value); assert.equal(await b, true);
  answer(top(), undefined); await c; assert.equal(useDialog.getState().queue.length, 0);
});
