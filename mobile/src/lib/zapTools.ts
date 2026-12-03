// The Zap camera's zoom and flash (features.zapTools, OFF). expo-camera's zoom is a share (0 to 1) of what the phone can do.
export const ZOOMS = [0, 0.05, 0.1, 0.2, 0.35, 0.5] as const;
export type Flash = 'off' | 'auto' | 'on';
export const nextFlash = (f: Flash): Flash => (f === 'off' ? 'auto' : f === 'auto' ? 'on' : 'off');
/** One step in or out; stays inside the list. */
export const zoomStep = (i: number, by: 1 | -1) => Math.min(ZOOMS.length - 1, Math.max(0, i + by));
