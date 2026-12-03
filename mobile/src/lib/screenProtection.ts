// R44 #3 screenshot / screen-recording protection: what the server says applies (GET /me/screen-protection, vibeloop2 753ab2f5).
// The app ASKS the server and shows the honest limits; it only enforces when the native module is in the build.
// expo-screen-capture (owner yes R46/R47, added by vibeloop1 8dcc15a3): Android blocks (FLAG_SECURE); iPhone can't block, only detect.
// Contract f377791f (owner spec 21:20): two layers per side. offered = the admin's switch; mine = the person's; inForce = offered AND mine.
export type Side = { offered: boolean; mine: boolean; inForce: boolean };
export type Protection = { hush: Side; glow: Side; limits: { android?: string; ios?: string } };
/** Turning ON needs the admin's offer; turning OFF is always allowed (the choice is kept while not offered). */
export const canToggle = (s: Side, wantOn: boolean) => !wantOn || s.offered;
/** The words for this build: the server's own limits text, plus that this build cannot block yet. */
export const NOT_IN_BUILD = 'This version of the app can’t block screenshots yet. Your choice is saved and takes effect in an update.';
let SC: any;   // the native module, loaded once; null on web or in a build without it
export function screenCapture(): any { if (SC !== undefined) return SC; try { SC = require('expo-screen-capture'); } catch { SC = null; } return SC; }
/** Blocking is real only on Android with the module in the build. iPhone: never claimed. */
export const nativeBlockAvailable = (os: string = require('react-native').Platform.OS): boolean => os === 'android' && !!screenCapture()?.preventScreenCaptureAsync;
/** Applies only when the admin AND the person say on (the server's effective answer), per Hush / Glow. */
export const shouldBlock = (p: Protection | null, side: 'hush' | 'glow', os: string, available: boolean) => !!p && p[side]?.inForce === true && os === 'android' && available;
/** iPhone can't block; where the module can see a screenshot, the chat is told it was DETECTED (never "blocked"). */
export const shouldDetect = (p: Protection | null, side: 'hush' | 'glow', os: string, hasListener: boolean) => !!p && p[side]?.inForce === true && os === 'ios' && hasListener;
/** A Blink's page stays open under a chat opened from it: only a screenshot of the Blink itself is the author's business. */
export const blinkInFront = (r: { name: string | null; overlay: string | null }, covered: boolean) => r.name === 'Sparks' && !r.overlay && !covered;
/** One notice per chat per 10 s, however many screenshots are taken in a burst. */
export function throttle(ms: number, now: () => number = Date.now) { let last = -Infinity; return () => { const t = now(); if (t - last < ms) return false; last = t; return true; }; }
