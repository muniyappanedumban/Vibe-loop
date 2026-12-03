// V3: an emoji sent alone moves by its mood (its library category). Pure.
import type { FxKind } from '../lib/motion';
const TONE: Record<string, FxKind> = { Chatty: 'nudge', Cheer: 'pop', Calm: 'float', Curious: 'wobble', Cozy: 'rise', Cheeky: 'spin' };
export const toneOf = (category: string | undefined): FxKind => TONE[category ?? ''] ?? 'pop';
