/** R72 / tab vibeloop6: hear a tone in Hush notifications (features.tonePreview, strict OFF). The tones are the sounds the app ships (assets/sounds);
 *  which ones are offered is the admin's defaults.hush.tones. Pure: test/tonePreview.test.ts. A preview only: nothing is saved and no push changes. */
export const TONES = ['move', 'hit', 'dice', 'point', 'win', 'out'] as const;
export type Tone = typeof TONES[number];
const NAMES: Record<Tone, string> = { move: 'Tap', hit: 'Knock', dice: 'Rattle', point: 'Chime', win: 'Bright', out: 'Low' };
/** Only known tones, each once, in the admin's order. Not a list: the two the server starts with. */
export function offeredTones(v: unknown): Tone[] {
  if (!Array.isArray(v)) return ['point', 'win'];
  return v.filter((x, i): x is Tone => typeof x === 'string' && (TONES as readonly string[]).includes(x) && v.indexOf(x) === i);
}
export const toneName = (t: Tone) => NAMES[t];
