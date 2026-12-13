// Motion tokens (owner 1 Dec: one place for durations and easing). Every animation in the app takes its timing from here
// and is gated by Reduce Motion / the admin motion switch (lib/motion.tsx useReduceMotion / useMotion). Values keep the
// app's existing feel (they are the numbers the screens used before, named).
import { Easing } from 'react-native';
export const DUR = {
  tick: 55, flick: 110, micro: 140, quick: 260, base: 320, settle: 380, emphasis: 520, slow: 500, gentle: 700, calm: 800,
  long: 900, wobble: 420, longer: 1100, story: 1400, breath: 2000, ambient: 3000, spin: 6000,
} as const;
/** ONE motion scale shared with web and landing (16-MOTION-AND-ANIMATIONS/WEB_AND_LANDING_vibeloop3.md "ONE motion scale"):
 *  fast = a tap, base = a change, enter = something arriving. The named DUR values above are the same steps (aliases). */
export const SCALE = { fast: DUR.micro, base: DUR.quick, enter: DUR.base } as const;
export const EASE = {
  standard: Easing.bezier(0.2, 0.7, 0.2, 1),   // web --ease cubic-bezier(.2,.7,.2,1)
  out: Easing.out(Easing.cubic), inOut: Easing.inOut(Easing.cubic), soft: Easing.out(Easing.quad), back: Easing.out(Easing.back(1.2)), wave: Easing.inOut(Easing.sin),
} as const;
export const SPRING = { press: { speed: 40, bounciness: 8 }, pop: { friction: 5, tension: 80 }, snap: { friction: 6, tension: 120 } } as const;
/** Layout changes (Collapsible open/close, Expand all). */
export const LAYOUT_MS = SCALE.enter;

/** R190 Skyline motion tokens (the preview's "Motion and admin" page: logo float, cards rise, hearts pulse, typing dots, call rings,
 *  bars grow, disc spin). Named by what moves, on the SAME scale as above (no new timings): the Skyline restyle uses these names, and
 *  every one still goes through useMotion (admin switches, the phone's Reduce Motion, heavy-on-low-end). */
export const SKYLINE_MOTION = {
  rise: { dur: SCALE.enter, ease: EASE.standard },          // cards and fields arriving
  press: { dur: SCALE.fast, ease: EASE.out, spring: SPRING.press },
  pulse: { dur: DUR.emphasis, ease: EASE.wave },            // hearts, the like
  float: { dur: DUR.breath, ease: EASE.wave },              // the logo on Splash and Sign in
  dots: { dur: DUR.base, ease: EASE.wave },                 // typing dots
  ring: { dur: DUR.story, ease: EASE.out },                 // call avatar rings
  grow: { dur: DUR.gentle, ease: EASE.standard },           // report bars
  spin: { dur: DUR.spin, ease: Easing.linear },             // the sound disc
  switch: { dur: SCALE.base, ease: EASE.standard },         // light / dark / glass change
} as const;
export type SkylineMotion = keyof typeof SKYLINE_MOTION;
