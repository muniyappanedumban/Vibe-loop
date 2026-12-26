import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

test('every finding of the server about a film has its next step in the app, in the same words', () => {
  const read = (f: string) => readFileSync(new URL(f, import.meta.url), 'utf8'), app = read('../src/screens/StudioEditor.tsx');
  const rows = [...read('../../backend/app/look_checks.py').match(/FILM = \{([^}]+)\}/)![1].matchAll(/"(\w+)": "([^"]+)"/g)]; assert.equal(rows.length, 5);
  for (const [, key, text] of rows) assert.ok(app.includes(`${key}: () => w('todo_${key}', '${text}')`), key);
});
