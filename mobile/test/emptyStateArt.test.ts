import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const s = readFileSync('src/components/SystemStates.tsx', 'utf8');
test('L26 StatusPanel: admin art when uploaded, a built-in icon otherwise; colours from tokens', () => {
  const body = s.slice(s.indexOf('export function StatusPanel('));
  assert.match(body, /const art = useMotionArt\('admin\.empty_state_art'\)/);
  assert.match(body, /kind === 'empty' && art \? <MotionArt [\s\S]*?: <View accessible=\{false\}[\s\S]*?<Icon name=\{ICON\[kind\]\}/);
  assert.doesNotMatch(body.slice(0, body.indexOf('\n}\n')), /'#[0-9A-Fa-f]{3,8}'/);
});
