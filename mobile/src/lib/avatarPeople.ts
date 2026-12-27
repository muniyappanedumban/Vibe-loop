/** The ready 3D people of the avatar maker (features.avatarPeople, OFF): the same ids, in the same order, as backend/app/user_app.py. What can be seen on each is said for a screen reader. test/avatarSpec.test.ts holds both lists together. */
import { t as $t } from './config';
const K = 'app.lib.avatarPeople.';
export const PEOPLE = ['longHair', 'cropHair', 'highBun', 'plumEnds', 'bigCurls', 'blackGlasses', 'headphones', 'partedFringe', 'roundGlasses', 'turban', 'headscarf', 'moustache', 'sideBraid', 'bangs', 'backCap', 'ponytail', 'buzzCut', 'pixie', 'topKnot', 'halfUp', 'twoBuns', 'hearingAid', 'stole', 'shortCoils', 'longSleek', 'curlsGlasses', 'sharpBob', 'longCream', 'bounceCurls', 'lowKnot', 'pinkFringe', 'longCentre', 'brownWaves', 'squareGlasses', 'pinkDrape', 'blueBun', 'violetScarf', 'amberShirt', 'greenCurls', 'sideSweep', 'tallQuiff', 'rustShirt', 'shortFringe', 'brownCurls', 'forestShirt', 'blueTips', 'whiteShirt', 'blueTurban'] as const;
export type PersonId = (typeof PEOPLE)[number];
/** What the picture shows, in words: hair, face and clothes only. An id this app doesn't know yet has no words of its own. */
export function personSays(id: string): string {
  const all: Record<PersonId, string> = {
    longHair: $t(K + 'long_hair', 'Long dark hair with a side parting and an orange top'),
    cropHair: $t(K + 'crop_hair', 'Short textured dark hair, light stubble and a teal hoodie'),
    highBun: $t(K + 'high_bun', 'Dark hair in a high bun, gold bell earrings and a green sari with a gold border'),
    plumEnds: $t(K + 'plum_ends', 'Chin-length hair with plum-coloured ends, silver hoops and a denim jacket over a white top'),
    bigCurls: $t(K + 'big_curls', 'Big round dark curls and a yellow hoodie'),
    blackGlasses: $t(K + 'black_glasses', 'Very short dark hair, black glasses and a cream shirt'),
    headphones: $t(K + 'headphones', 'Long brown waves, white headphones and a violet jumper'),
    partedFringe: $t(K + 'parted_fringe', 'Layered dark hair with a parted fringe and an open red checked shirt over a dark top'),
    roundGlasses: $t(K + 'round_glasses', 'Full shoulder-length curls, round gold glasses, a nose pin and a yellow top'),
    turban: $t(K + 'turban', 'An orange turban, a neat beard and a dark blue kurta'),
    headscarf: $t(K + 'headscarf', 'A sea-green headscarf that falls softly over the shoulders'),
    moustache: $t(K + 'moustache', 'Wavy dark hair combed to the side, a moustache and an open lilac shirt over a dark top'),
    sideBraid: $t(K + 'side_braid', 'A long braid over one shoulder, small gold earrings, and a mustard kurta with a rust collar'),
    bangs: $t(K + 'bangs', 'Straight chin-length hair with a full fringe and a sage green jumper'),
    backCap: $t(K + 'back_cap', 'A red cap with a visor over dark curls and a loose cream T-shirt'),
    ponytail: $t(K + 'ponytail', 'A high ponytail, silver hoops and a red sports top with a white band'),
    buzzCut: $t(K + 'buzz_cut', 'Very short hair, a warm smile and a sky blue kurta'),
    pixie: $t(K + 'pixie', 'Short swept hair, gold hoops and a black top under a denim jacket'),
    topKnot: $t(K + 'top_knot', 'Hair tied in a knot, light stubble and an open terracotta shirt over a white top'),
    halfUp: $t(K + 'half_up', 'Wavy hair half tied up and a wine red top with small gold flowers'),
    twoBuns: $t(K + 'two_buns', 'Two buns on top, a tiny nose pin and a pink hoodie'),
    hearingAid: $t(K + 'hearing_aid', 'Dark hair swept to the side, a small blue hearing aid and a striped top'),
    stole: $t(K + 'stole', 'A neat short beard, a cream kurta and a rust stole with a gold edge'),
    shortCoils: $t(K + 'short_coils', 'Short round coils, gold ear studs and a dark green top'),
    longSleek: $t(K + 'long_sleek', 'Long straight dark hair, gold bell earrings and a red top with a yellow stole'),
    curlsGlasses: $t(K + 'curls_glasses', 'Shoulder-length dark curls, round gold glasses and a turquoise top'),
    sharpBob: $t(K + 'sharp_bob', 'Straight dark hair cut at the chin and an open navy shirt over a white top'),
    longCream: $t(K + 'long_cream', 'Long dark waves, gold bell earrings and a cream top with a gold-edged stole'),
    bounceCurls: $t(K + 'bounce_curls', 'Bouncy dark curls to the chin, gold hoops and a coral top'),
    lowKnot: $t(K + 'low_knot', 'Dark hair tied low at the back, bell earrings and a purple top with a gold-edged stole'),
    pinkFringe: $t(K + 'pink_fringe', 'Straight dark hair with a fringe and pink ends, and a pink hoodie'),
    longCentre: $t(K + 'long_centre', 'Long straight hair parted in the middle, silver hoops and an open petrol shirt'),
    brownWaves: $t(K + 'brown_waves', 'Brown waves, a fine chain and an open wine-red shirt over a white top'),
    squareGlasses: $t(K + 'square_glasses', 'Brown curls, square black glasses and a yellow hoodie'),
    pinkDrape: $t(K + 'pink_drape', 'Long brown hair parted in the middle, bell earrings and a pink top with a gold stole'),
    blueBun: $t(K + 'blue_bun', 'Dark hair in a small bun on top, big hoops and a blue hoodie'),
    violetScarf: $t(K + 'violet_scarf', 'A violet scarf round the hair and a dark blue top'),
    amberShirt: $t(K + 'amber_shirt', 'Hair cut very short, a short beard and an open amber shirt over a black T-shirt'),
    greenCurls: $t(K + 'green_curls', 'Loose dark curls and a green T-shirt'),
    sideSweep: $t(K + 'side_sweep', 'Dark hair combed to the side, round gold glasses, light stubble and an open slate shirt'),
    tallQuiff: $t(K + 'tall_quiff', 'Brown hair brushed up, a short beard and a black hoodie'),
    rustShirt: $t(K + 'rust_shirt', 'Dark hair to the ears parted in the middle, light stubble and an open rust shirt'),
    shortFringe: $t(K + 'short_fringe', 'Short dark hair with a small fringe and a brick-red hoodie'),
    brownCurls: $t(K + 'brown_curls', 'Big brown curls and an orange T-shirt'),
    forestShirt: $t(K + 'forest_shirt', 'Short sides, dark hair swept over, light stubble and an open forest-green shirt'),
    blueTips: $t(K + 'blue_tips', 'Dark hair with blue tips, white headphones and a violet hoodie'),
    whiteShirt: $t(K + 'white_shirt', 'Layered brown hair and an open cream shirt over a black T-shirt'),
    blueTurban: $t(K + 'blue_turban', 'A blue turban, a full dark beard and a cream T-shirt'),
  };
  return all[id as PersonId] ?? $t(K + 'other', 'Another 3D person');
}
