import { pickTheme, readLook, themesOf } from '../../src/lib/siteLook';
const EQ = (a: unknown, b: unknown) => expect(a).toEqual(b);

test('as built: light and dark, by the visitor’s own device', () => {
  EQ(themesOf(null), { themes: ['light', 'dark'], theme: 'system' });
  EQ(themesOf({ themes: [], theme: 'glass' }), { themes: ['light', 'dark'], theme: 'system' });      // nothing allowed or a look not allowed: as built
  EQ(pickTheme(null, ['light', 'dark'], 'system', true), 'dark'); EQ(pickTheme(null, ['light', 'dark'], 'system', false), 'light');
});

test('staff allow glass and set the first look; a visitor’s own pick counts while staff allow it', () => {
  const l = readLook([{ key: 'landing', look: { themes: ['glass', 'light', 'sepia', 'glass'], theme: 'glass' } }], 'landing', 1)!;
  EQ([l.themes, l.theme], [['light', 'glass'], 'glass']);
  EQ(pickTheme(null, l.themes!, l.theme!, true), 'glass');      // staff's first look before the visitor picks
  EQ(pickTheme('light', l.themes!, l.theme!, true), 'light');      // the visitor's own pick
  EQ(pickTheme('dark', l.themes!, l.theme!, true), 'glass');      // dark is no longer allowed: staff's first look
  EQ(pickTheme('dark', ['light', 'glass'], 'system', true), 'light');      // device is dark but dark is not allowed: the first allowed
  EQ(readLook([{ key: 'landing', look: { theme: 'nope' } }], 'landing', 1)!.theme, 'system');
});
