// R94 evidence (W4), vibeloop7: fails if the feature is removed.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../' + p, import.meta.url), 'utf8');
test('W4 focus mode: Hush Me has the Focus switch (mute Glow, keep Hush) and Settings search finds it', () => {
  const me = src('src/chat/screens/Me.tsx'); assert.match(me, /id="focus"[^>]*title="Focus switch"/); assert.match(me, /focus_social_muted/);
  assert.match(src('src/screens/SettingsFinder.tsx'), /id: 'hm-focus'.*reveal: \['ChatMe', 'focus'\]/);
});
