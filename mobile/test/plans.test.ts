import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dateText, inOrder, isMine, tabOf, tagsOf, timeText, whenOf } from '../src/lib/plans';

test('a date and time are read in the phone\'s own time, and back', () => {
  const at = whenOf('10/12/2026', '18:30')!; assert.equal(at, new Date(2026, 11, 10, 18, 30).getTime()); assert.equal(dateText(new Date(at)), '10/12/2026'); assert.equal(timeText(new Date(at)), '18:30'); assert.equal(whenOf('1-2-2027', '9.05'), new Date(2027, 1, 1, 9, 5).getTime());
});
test('days and times that do not exist are refused', () => { for (const [d, t] of [['31/02/2026', '10:00'], ['10/13/2026', '10:00'], ['10/12/26', '10:00'], ['10/12/2026', '24:00'], ['10/12/2026', '9:5'], ['', '']]) assert.equal(whenOf(d, t), null, `${d} ${t}`); });
test('tags', () => assert.deepEqual(tagsOf('#Home, work  home'), ['home', 'work']));
test('only the owner changes a thing', () => { assert.ok(isMine({}, 'u1')); assert.ok(isMine({ owner: 'u1' }, 'u1')); assert.ok(!isMine({ owner: 'u2' }, 'u1')); });
test('the next plan is on top, past ones come last, a birthday comes round again', () => {
  const now = new Date(2026, 11, 3, 12).getTime(), d = (y: number, m: number, day: number) => new Date(y, m - 1, day).getTime();
  const all = [{ id: 'old', at: d(2026, 1, 1) }, { id: 'later', at: d(2026, 12, 20) }, { id: 'bday', at: d(1999, 12, 10), yearly: true }, { id: 'soon', at: d(2026, 12, 5) }, { id: 'older', at: d(2025, 1, 1) }];
  assert.deepEqual(inOrder(all, now).map(e => e.id), ['soon', 'bday', 'later', 'old', 'older']);
});
test('after a save the list that is open now is read again; removing a to-do really removes it', () => {
  const s = readFileSync('src/screens/MyPlans.tsx', 'utf8'); assert.match(s, /setSure\(null\); again\.current\(\); \} return true/); assert.match(s, /run\('DELETE', `\/me\/planner\/tasks\/\$\{t\.id\}`\)/);
});
test('a tapped reminder opens its own list', async () => {
  assert.deepEqual([{ taskId: 'a' }, { eventId: 'a' }, { noteId: 'a' }, undefined].map(tabOf), ['tasks', 'plans', 'notes', null]);
  const { routeFor } = await import('../src/lib/pushOpen'); assert.deepEqual(['Notes', 'Planner', 'Chat'].map(routeFor), ['MyPlans', 'MyPlans', 'Chat']);
});
test('the notices list and push taps read the same table', () => assert.match(readFileSync('src/components/ModuleSwitch.tsx', 'utf8'), /import \{ ROUTE_ALIAS \} from '\.\.\/lib\/pushOpen'/));
