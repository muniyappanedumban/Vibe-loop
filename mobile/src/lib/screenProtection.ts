// R44 #3 screenshot / screen-recording protection: what the server says applies (GET /me/screen-protection, vibeloop2 753ab2f5).
// The app ASKS the server and shows the honest limits; it only enforces when the native module is in the build.
// expo-screen-capture is NOT installed yet (waiting for the owner's own yes), so this build never claims to block anything.
export type Mode = 'off' | 'optional' | 'always';
export type Protection = { hush: boolean; glow: boolean; modes: { hush: Mode; glow: Mode }; limits: { android?: string; ios?: string; always?: string } };
/** Can the person change it here? Only while the admin mode is "optional"; turning it off is always allowed. */
export const canToggle = (mode: Mode, on: boolean) => mode === 'optional' || (on && mode !== 'always');
/** The words for this build: the server's own limits text, plus that this build cannot block yet. */
export const NOT_IN_BUILD = 'This version of the app can’t block screenshots yet. Your choice is saved and takes effect in an update.';
export const nativeBlockAvailable = (): boolean => false;   // flips when expo-screen-capture is added (owner decision D-SC1)
