import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
// Owner 1 Dec design pass (R17): the main Hush and Glow screens take spacing and radius from the tokens (theme/tokens S, R).
// Values that are not on the scale (circle avatars = size/2, special shapes) stay literal on purpose.
const FILES = ['src/chat/screens/Chats.tsx', 'src/chat/screens/People.tsx', 'src/chat/screens/Me.tsx', 'src/screens/Social.tsx', 'src/screens/Money.tsx'];
test('no on-scale radius or spacing is written as a raw number on the main screens', () => {
  for (const f of FILES) {
    const s = __RFS(f, 'utf8');
    assert.doesNotMatch(s, /\bborderRadius: (10|16|22|999)\b(?!\.)/, f);
    assert.doesNotMatch(s, /\b(?:padding|margin)(?:Horizontal|Vertical|Top|Bottom|Left|Right)?: (4|8|12|16|24|32)\b(?!\.)/, f);
    assert.doesNotMatch(s, /\bgap: (4|8|12|16|24|32)\b(?!\.)/, f);
  }
});
