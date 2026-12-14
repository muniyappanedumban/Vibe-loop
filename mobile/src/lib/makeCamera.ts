// R171 Make camera (features.makeCamera, strict OFF): pure helpers, tested.
export const makeCameraOn = (features: unknown) => (features as Record<string, unknown>)?.makeCamera === true;
export const ASPECTS = { '9:16': 9 / 16, '4:5': 4 / 5, '1:1': 1 } as const;
export type Aspect = keyof typeof ASPECTS;
export const VIDEO_SECS = [15, 30, 60] as const;
export const TIMERS = [0, 3, 10] as const;
export const ZOOMS = [0, 0.25, 0.5] as const;     // expo-camera zoom 0..1
/** The guide box for an aspect inside the camera view (centred), so people see what the crop will keep. */
export function guide(viewW: number, viewH: number, a: Aspect): { x: number; y: number; w: number; h: number } {
  const r = ASPECTS[a]; let w = viewW, h = viewW / r;
  if (h > viewH) { h = viewH; w = viewH * r; }
  return { x: (viewW - w) / 2, y: (viewH - h) / 2, w, h };
}
/** The video length allowed: the person's choice, never above the admin's limit for short videos. */
export const allowedSecs = (pick: number, adminMax: number | undefined) => Math.max(1, Math.min(pick, adminMax && adminMax > 0 ? adminMax : pick));
