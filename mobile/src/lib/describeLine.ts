// The sentence for a picture, from measured facts only. Pure, tested.
export type Seen = { shape: 'wide' | 'tall' | 'square'; light: '' | 'dark' | 'bright'; colours: string[]; text: string; wordsRead: boolean; /** a page full of writing */ page?: boolean };
type Say = (key: string, fallback: string) => string;
export function describeLine(s: Seen, faces: number | null, $t: Say, max: number): string {
  const colour: Record<string, string> = { black: $t('app.lib.describeLine.black', 'black'), white: $t('app.lib.describeLine.white', 'white'), grey: $t('app.lib.describeLine.grey', 'grey'), brown: $t('app.lib.describeLine.brown', 'brown'), red: $t('app.lib.describeLine.red', 'red'), orange: $t('app.lib.describeLine.orange', 'orange'), yellow: $t('app.lib.describeLine.yellow', 'yellow'), green: $t('app.lib.describeLine.green', 'green'), turquoise: $t('app.lib.describeLine.turquoise', 'turquoise'), blue: $t('app.lib.describeLine.blue', 'blue'), purple: $t('app.lib.describeLine.purple', 'purple'), pink: $t('app.lib.describeLine.pink', 'pink') };
  const out = [s.shape === 'wide' ? $t('app.lib.describeLine.wide', 'A wide picture.') : s.shape === 'tall' ? $t('app.lib.describeLine.tall', 'A tall picture.') : $t('app.lib.describeLine.square', 'A square picture.')];
  if (s.page) out.push($t('app.lib.describeLine.page', 'It looks like a page with writing.'));
  if (s.light === 'dark') out.push($t('app.lib.describeLine.dark', 'It is dark.')); if (s.light === 'bright') out.push($t('app.lib.describeLine.bright', 'It is bright.'));
  const c = s.colours.map(x => colour[x]).filter(Boolean); if (c.length) out.push($t('app.lib.describeLine.colours', 'Colours: {a}.').replace('{a}', () => c.join(', ')));
  if (faces) out.push(faces === 1 ? $t('app.lib.describeLine.face', 'One face.') : $t('app.lib.describeLine.faces', '{n} faces.').replace('{n}', String(faces)));      // none found is not said: a phone can miss one
  const line = out.join(' '); if (!s.text) return line.slice(0, max);
  const words = $t('app.lib.describeLine.words', 'Words in it: “{a}”'), room = max - line.length - 1 - (words.length - 3); if (room < 8) return line.slice(0, max);
  const said = s.text.length <= room ? s.text : s.text.slice(0, room - 1).replace(/\s+\S*$/, '') + '…'; return `${line} ${words.replace('{a}', () => said)}`;
}
