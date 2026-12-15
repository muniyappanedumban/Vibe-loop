import { test } from 'node:test'; import assert from 'node:assert/strict';
import { trayTiles, sectionOn, toggled, TRAY_TOOLS } from '../src/chat/trayTools';
const all = () => true;
test('grid off: every section shows as today, whatever the person hid', () => {
  for (const t of TRAY_TOOLS) assert.equal(sectionOn(t.id, { grid: false, picked: null, hidden: new Set(['fun']) }), true);
});
test('grid on: only the picked tool opens, never a hidden one', () => {
  assert.equal(sectionOn('fun', { grid: true, picked: 'fun', hidden: new Set() }), true);
  assert.equal(sectionOn('share', { grid: true, picked: 'fun', hidden: new Set() }), false);
  assert.equal(sectionOn('fun', { grid: true, picked: 'fun', hidden: new Set(['fun']) }), false);
});
test('tiles follow the admin switch, the screen and the person (edit mode still lists hidden ones)', () => {
  const ids = (x: { id: string }[]) => x.map(t => t.id);
  assert.deepEqual(ids(trayTiles({ avail: all, admin: k => k !== 'later', hidden: new Set(['fun']), editing: false })), ['media', 'send-as', 'stickers', 'avatar-stickers', 'moji-favs', 'date', 'share']);
  assert.ok(ids(trayTiles({ avail: all, admin: all, hidden: new Set(['fun']), editing: true })).includes('fun'));
  assert.ok(!ids(trayTiles({ avail: k => k !== 'stickers', admin: all, hidden: new Set(), editing: true })).includes('stickers'));
});
test('toggle hides and shows again', () => { const h = toggled(new Set(), 'fun'); assert.ok(h.has('fun')); assert.ok(!toggled(h, 'fun').has('fun')); });
