/** Curated P19: accessibility choices that follow the person to a new phone. Pure (test/comfortSync.test.ts). */
import { cleanComfort, type Comfort } from './comfortRule';
import { cleanPicks, type MotionPicks } from './motionRules';
export type Choices = Comfort & { text: 's' | 'm' | 'l' | 'xl'; contrast: boolean; motion: MotionPicks };
/** What this phone knows about the account. null: never looked. 'none': looked, nothing saved. 'no': not here. Anything else: the choices as last saved, so it is on. */
export type Note = string | null;
export const syncOn = (n: Note) => n !== null && n !== 'none' && n !== 'no';
/** null: nothing usable was saved. */
export function cleanChoices(v: any): Choices | null {
  if (!v || typeof v !== 'object' || !['s', 'm', 'l', 'xl'].includes(v.text)) return null;
  return { text: v.text, contrast: v.contrast === true, ...cleanComfort(v), motion: cleanPicks(v.motion) };
}
export const pack = (c: Choices): string => JSON.stringify(cleanChoices(c));
const parse = (s: string | null): any => { try { return JSON.parse(s ?? 'null'); } catch { return null; } };
/** Text size and the like belong to the phone, which several accounts may share: only what was changed while THIS account was active goes into its copy.
 *  null: nothing to save. */
export function toSave(n: Note, changed: string | null): Choices | null {
  const c = parse(changed), kept = syncOn(n) ? cleanChoices(parse(n)) : null;
  return kept && c && typeof c === 'object' && Object.keys(c).length ? cleanChoices({ ...kept, ...c }) : null;
}
