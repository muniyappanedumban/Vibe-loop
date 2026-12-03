import test from 'node:test';
import assert from 'node:assert/strict';
import { findMine, ofEvents, ofNotes, ofSaved, ofTasks } from '../src/lib/mineSearch';

const all = [...ofNotes([{ id: 'n1', title: 'Shopping', body: 'milk and Chai masala', tags: ['home'] }, { id: 'n2', private: true, title: 'chai secret', body: 'x' }, { id: 'n3', title: null, body: 'Chai stall ideas' }]),
  ...ofEvents([{ id: 'e1', title: 'Chai with Riya', at: 5, location: 'Indiranagar' }]), ...ofTasks([{ id: 't1', title: 'Call', note: null, checklist: [{ text: 'order chai cups' }] }]), ...ofSaved([{ id: 'p1', text: 'Best chai in town' }])];
const ids = (q: string) => findMine(all, q).map(m => m.id);
test('finds notes, plans, tasks and saved Drops; titles first', () => assert.deepEqual(ids('chai'), ['n3', 'e1', 'p1', 'n1', 't1']));
test('private notes are never found', () => assert.deepEqual(ids('secret'), []));
test('every word, any order; tags too; nothing typed finds nothing', () => { assert.deepEqual(ids('masala milk'), ['n1']); assert.deepEqual(ids('#home'), ['n1']); assert.deepEqual(ids('masala tea'), []); assert.deepEqual(ids('  '), []); });
test('missing fields never break it', () => assert.deepEqual(findMine([...ofNotes([{ id: 'a' }, null]), ...ofTasks([{ id: 'b' }]), ...ofEvents([{ id: 'c' }])], 'x'), []));
