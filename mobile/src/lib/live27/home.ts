// Live engines: festivals, birthdays, the pet and the family. What their pages may take (pure; see lib/liveEngines.ts). No imports from the app here.
import type { LivePart } from './part';
export const HOME: LivePart = {
  wordsOnly: [], mayPhoto: [], album: {}, noCut: ['lanternSky', 'kiteDuel', 'candleBlow', 'storyLamp', 'familyFrame'], blank: ['colourStorm', 'petStar', 'familyFrame'],
  typed: { candleBlow: [{ c: 'w', n: 12, what: 'for', from: 'me' }], petStar: [{ c: 'w', n: 10, what: 'pet', from: '' }], familyFrame: [{ c: 'w', n: 18, what: 'below', from: '' }] },
};
