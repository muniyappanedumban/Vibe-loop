// Live engines: the shop and the food. What a page may take and be told (pure; see lib/liveEngines.ts). No imports from the app here.
import type { LivePart } from './part';
export const SHOP: LivePart = {
  // a rule of thumb, a taste game and a clock: nothing about a person is needed
  wordsOnly: ['partyBox', 'craveMap', 'hourMenu'],
  mayPhoto: ['unboxMoment', 'flameDial', 'fitFilm'],
  album: {},
  typed: { unboxMoment: [{ c: 'm', n: 28, what: 'present' }] },
  // these show facts of the shop, the cart, an order or a recipe: no person is cut out there
  noCut: ['doorClock', 'shopAisle', 'groupStreet', 'fridgeLight', 'cartBeat', 'productDuel', 'unboxMoment', 'dishApart', 'surpriseDish', 'warmClock', 'kitchenCity', 'dishTable', 'pauseShop', 'clothTouch', 'jewelLight', 'livingWindow', 'playableAd', 'dropCurtain'],
};
