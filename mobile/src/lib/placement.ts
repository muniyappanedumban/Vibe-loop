// R187 one placement rule for every layer (text, sticker, icon, image overlay): the preview draws with it and the server's exports
// (backend/app/placement.py, the same rule) burn layers in with it, so a layer is on the same pixels in the preview, the saved photo,
// the download and the published video. Both copies are checked against backend/tests/fixtures/placement_cases.json. Pure.
// A layer's size is a part of the picture's width (before scale). With an anchor its box touches that edge of the safe area (margin,
// a part of the shorter side); without one, x/y are its centre (0..1), as every layer saved before R187. rot turns it about its centre.
export const ANCHORS = ['tl', 'tc', 'tr', 'ml', 'mc', 'mr', 'bl', 'bc', 'br'] as const;
export type Anchor = (typeof ANCHORS)[number];
export const MARGIN = 0.05;
export type Placeable = { anchor?: Anchor | null; x?: number; y?: number; size?: number; scale?: number; rot?: number; margin?: number };
export type Placed = { cx: number; cy: number; w: number; h: number; rot: number };

const r3 = (n: number) => Math.round(n * 1000) / 1000;
const clamp01 = (n: number) => Math.min(Math.max(n, 0), 1);

export function place(l: Placeable, W: number, H: number, aspect = 1): Placed {
  const scale = l.scale || 1, w = (l.size || 0.2) * W * scale, h = w * (aspect > 0 ? aspect : 1);
  let cx: number, cy: number;
  if (l.anchor && (ANCHORS as readonly string[]).includes(l.anchor)) {
    const m = (l.margin ?? MARGIN) * Math.min(W, H);
    const col = 'lcr'.indexOf(l.anchor[1]), row = 'tmb'.indexOf(l.anchor[0]);
    cx = [m + w / 2, W / 2, W - m - w / 2][col < 0 ? 1 : col];
    cy = [m + h / 2, H / 2, H - m - h / 2][row];
  } else { cx = clamp01(l.x ?? 0.5) * W; cy = clamp01(l.y ?? 0.5) * H; }
  return { cx: r3(cx), cy: r3(cy), w: r3(w), h: r3(h), rot: l.rot || 0 };
}

/** Back to the saved form (x, y as parts of the picture) after a drag: the anchor goes, the centre stays exactly where it was seen. */
export const toCustom = (p: Placed, W: number, H: number) => ({ anchor: null, x: r3(p.cx / W), y: r3(p.cy / H) });
