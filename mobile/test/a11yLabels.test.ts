// UX gap 40 (owner, 26 Dec): no new button that a screen reader can only call "button". a11yTouch checks that every touchable has a role
// or a label; this one checks that it has words: scripts/check-a11y-labels.mjs finds the ones with none, and the counts in
// scripts/a11y-labels-baseline.json may only go down. Fixed one? Run `node scripts/check-a11y-labels.mjs --baseline`.
import { test } from 'node:test'; import assert from 'node:assert/strict';
// @ts-ignore plain .mjs helper
import { scan, scanSource, baseline } from '../scripts/check-a11y-labels.mjs';

const silent = (jsx: string): number => scanSource(`const A = () => ${jsx};`).length;

test('icon-only, symbol-only and empty-title buttons are caught', () => {
  assert.equal(silent('<Pressable onPress={x} accessibilityRole="button"><Icon name="close" size={20} /></Pressable>'), 1);
  assert.equal(silent('<Pressable onPress={x}><Text>✕</Text></Pressable>'), 1);
  assert.equal(silent('<PressScale onPress={x}><View><Icon name="heart" /></View></PressScale>'), 1);
  assert.equal(silent('<Pressable onPress={x}>{on ? <Icon name="pause" /> : <Icon name="play" />}</Pressable>'), 1);
  assert.equal(silent('<Btn small kind="ghost" title="" icon="trash" onPress={x} />'), 1);
  assert.equal(silent('<Card onPress={x}><Icon name="more" /></Card>'), 1);
});
test('buttons with a label or words inside are left alone (a label would replace what is read today)', () => {
  assert.equal(silent('<Pressable onPress={x} accessibilityLabel="Close"><Icon name="close" /></Pressable>'), 0);
  assert.equal(silent('<Pressable onPress={x}><Icon name="send" /><Text>Send</Text></Pressable>'), 0);
  assert.equal(silent('<Pressable onPress={x}><Text>{name}</Text></Pressable>'), 0);
  assert.equal(silent('<Pressable onPress={x}><Text>{$t("app.x.go", "Go")}</Text></Pressable>'), 0);
  assert.equal(silent('<Btn small kind="ghost" title="Delete" icon="trash" iconOnly onPress={x} />'), 0);
  assert.equal(silent('<Card onPress={x}><Row icon="shop" title={name} /></Card>'), 0);
  assert.equal(silent('<Card><Icon name="more" /></Card>'), 0);   // no onPress: not a button
});
test('words from elsewhere, or hidden on purpose, are not counted', () => {
  assert.equal(silent('<Pressable onPress={x}>{children}</Pressable>'), 0);
  assert.equal(silent('<Pressable {...p}><Icon name="x" /></Pressable>'), 0);
  assert.equal(silent('<Pressable accessible={false} style={fill} onPress={close} />'), 0);
  assert.equal(silent('<Pressable importantForAccessibility="no-hide-descendants" onPress={x}><Icon name="x" /></Pressable>'), 0);
});
test('no file has more unnamed buttons than its baseline, and no new file has any', () => {
  const base = baseline(); const now: Record<string, number[]> = scan(); const over: string[] = [];
  for (const [f, lines] of Object.entries(now)) if (lines.length > (base.files[f] ?? 0)) over.push(`${f}: ${lines.length} > ${base.files[f] ?? 0} (line ${lines.join(', ')})`);
  assert.deepEqual(over, [], 'give these an accessibilityLabel in plain English (then run extract-strings), or readable words inside');
  assert.ok(Object.values(now).flat().length <= base.total);
});
