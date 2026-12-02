import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('R21: chat info offers "Export chat (PDF)" only when the admin switched chatExport on, never on a pending request', () => {
  const s = __RFS('src/chat/screens/Chats.tsx', 'utf8');
  assert.match(s, /features\.chatExport === true\) && !c\.request/);
  assert.match(s, /downloadPdf\(`\/conv\/\$\{encodeURIComponent\(c\.id\)\}\/export\.pdf`/);
});
test('one PDF download helper for the app (LifeReel and chats share it)', () => {
  assert.match(__RFS('src/screens/LifeReel.tsx', 'utf8'), /import \{ downloadPdf \} from '\.\.\/lib\/downloadPdf'/);
  assert.doesNotMatch(__RFS('src/screens/LifeReel.tsx', 'utf8'), /async function downloadPdf/);
});
