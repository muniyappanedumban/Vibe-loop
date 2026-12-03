import { readLook, safeLink } from '../../src/lib/siteLook';
const EQ = (a: unknown, b: unknown) => expect(a).toEqual(b);

const D = [{ key: 'landing', look: { banner: { text: ' New  offer ', link: '/help', until: 100 }, header: [{ text: 'Docs', link: 'https://example.in/a' }, { text: 'Bad', link: 'javascript:alert(1)' }], footer: [], note: 'n', title: 't', description: '', hideFromSearch: true } }];
test('the look staff set is read; a banner ends on time; only safe links stay', () => {
  const l = readLook(D, 'landing', 99)!;
  EQ(l.banner, { text: 'New offer', link: '/help' }); EQ(readLook(D, 'landing', 100)!.banner, null); EQ(l.header, [{ text: 'Docs', link: 'https://example.in/a' }]); EQ(l.hideFromSearch, true);
  for (const bad of ['//evil.in', '/\\evil.in', 'http://x.in', 'data:x', 'https://u:p@x.in', 'https://x.in:8', ' /a', 5, null]) EQ(safeLink(bad), '');
  for (const none of [null, {}, [], [{ key: 'landing' }], 'x', D.map(x => ({ ...x, key: 'other' }))]) EQ(readLook(none, 'landing', 1), null);
  EQ(readLook([{ key: 'landing', look: {} }], 'landing', 1), { banner: null, header: [], footer: [], note: '', title: '', description: '', hideFromSearch: false });
});
