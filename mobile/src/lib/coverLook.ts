// The cover behind a story or post made without a picture (owner phone fault 29 Dec, lane 6): no hard purple gradient
// anywhere. The look is defined once, in vibeloop7's STORY_GROUND tokens (light / dark / glass); this only reads them, so the
// story maker and every Media cover wear the same ground. The tile size is STORY_PREVIEW. Pure, so it is tested.
import { STORY_GROUND, STORY_PREVIEW, type StoryGround } from '../theme/tokens';

export type CoverMode = StoryGround;
export type CoverLook = { /** two-stop wash from the tokens */ colors: readonly [string, string]; /** words on the cover */ ink: string; /** hairline edge (glass only) */ line: string | null; /** frosted blur behind a glass cover (0 = none) */ blur: number };

export function coverLook(mode: CoverMode): CoverLook {
  const g = STORY_GROUND[mode] ?? STORY_GROUND.light;
  return { colors: g.colors, ink: g.ink, line: mode === 'glass' ? 'rgba(255,255,255,0.22)' : null, blur: g.blur };
}

/** The cover on the Create page is a small preview tile (STORY_PREVIEW), not a full-height block. */
export const COVER_TILE = { h: STORY_PREVIEW.height, w: Math.round(STORY_PREVIEW.height * 1.4), radius: STORY_PREVIEW.radius, text: 15 } as const;
