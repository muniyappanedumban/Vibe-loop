// Face lenses (features.faceLenses + features.faceLens_<id>, strict OFF). Pure: which lenses are offered, and where a lens sits
// on a face the phone found. The face finder itself is a package the owner still has to approve (tab vibeloop4); see FaceLensLayer.
export const LENSES = ['shades', 'crown', 'catEars', 'bindi', 'moustache', 'halo', 'flowerCrown', 'stars', 'laceMask', 'sugarSkull', 'roseCrown', 'tiger'] as const;
export type LensId = typeof LENSES[number];
export type Pt = { x: number; y: number };
/** A face as the detector reports it, in screen points: its box, and the eyes, nose and mouth when it found them. */
export type Face = { x: number; y: number; width: number; height: number; roll?: number; leftEye?: Pt; rightEye?: Pt; nose?: Pt; mouth?: Pt };
export type Spot = { x: number; y: number; width: number; height: number; rotate: number };

/** Lenses the admin offers: the main switch AND the lens's own switch, both exactly true. */
/** Each tint's own admin switch, written out so the switch scanner (test_dead_switches) sees every one read. */
const SWITCH: Record<LensId, string> = { shades: 'faceLens_shades', crown: 'faceLens_crown', catEars: 'faceLens_catEars', bindi: 'faceLens_bindi',
  moustache: 'faceLens_moustache', halo: 'faceLens_halo', flowerCrown: 'faceLens_flowerCrown', stars: 'faceLens_stars',
  laceMask: 'faceLens_laceMask', sugarSkull: 'faceLens_sugarSkull', roseCrown: 'faceLens_roseCrown', tiger: 'faceLens_tiger' };
export function offered(features: unknown): LensId[] {
  const f = (features ?? {}) as Record<string, unknown>;
  return f.faceLenses === true ? LENSES.filter(l => f[SWITCH[l]] === true) : [];
}

const mid = (a: Pt, b: Pt): Pt => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 });

/** Where one lens goes on one face. Uses the eyes when found (they follow a tilted head), else the box. */
export function place(lens: LensId, f: Face): Spot {
  const w = f.width, h = f.height, rotate = f.roll ?? 0;
  const eyes = f.leftEye && f.rightEye ? mid(f.leftEye, f.rightEye) : { x: f.x + w / 2, y: f.y + h * 0.4 };
  const eyeGap = f.leftEye && f.rightEye ? Math.hypot(f.rightEye.x - f.leftEye.x, f.rightEye.y - f.leftEye.y) : w * 0.4;
  const top = { x: f.x + w / 2, y: f.y };
  const box = (c: Pt, bw: number, bh: number): Spot => ({ x: c.x - bw / 2, y: c.y - bh / 2, width: bw, height: bh, rotate });
  switch (lens) {
    case 'shades': return box(eyes, eyeGap * 2.3, eyeGap * 0.8);
    case 'bindi': return box({ x: eyes.x, y: eyes.y - eyeGap * 0.55 }, eyeGap * 0.22, eyeGap * 0.22);
    case 'moustache': { const n = f.nose ?? { x: eyes.x, y: eyes.y + h * 0.25 }, m = f.mouth ?? { x: n.x, y: n.y + h * 0.15 };
      return box(mid(n, m), w * 0.5, h * 0.12); }
    case 'crown': case 'flowerCrown': return box({ x: top.x, y: top.y - h * 0.12 }, w * (lens === 'crown' ? 0.75 : 1.0), h * 0.35);
    case 'catEars': return box({ x: top.x, y: top.y - h * 0.08 }, w * 1.1, h * 0.4);
    case 'halo': return box({ x: top.x, y: top.y - h * 0.22 }, w * 0.9, h * 0.18);
    case 'stars': return box({ x: top.x, y: top.y - h * 0.15 }, w * 1.3, h * 0.45);
    // 3D-look masks (owner 20 Dec): they sit on the eyes or cover the face, turn with the head and grow with it
    case 'laceMask': return box({ x: eyes.x, y: eyes.y - eyeGap * 0.08 }, eyeGap * 2.6, eyeGap * 1.15);
    case 'sugarSkull': case 'tiger': return box({ x: f.x + w / 2, y: f.y + h / 2 }, w * 1.04, h * 1.04);
    case 'roseCrown': return box({ x: top.x, y: top.y - h * 0.1 }, w * 1.15, h * 0.42);
  }
}

/** The face detector's face (react-native-vision-camera-face-detector, preview coordinates) as our Face. Pure, tested. */
export type Detected = { bounds: { x: number; y: number; width: number; height: number }; rollAngle?: number;
  landmarks?: { LEFT_EYE?: Pt; RIGHT_EYE?: Pt; NOSE_BASE?: Pt; MOUTH_BOTTOM?: Pt } };
export function fromDetector(d: Detected, mirrored = false): Face {
  const L = d.landmarks ?? {};
  // A mirrored front camera shows the person's left eye on the right: keep "left" meaning the left of the screen.
  const [le, re] = mirrored ? [L.RIGHT_EYE, L.LEFT_EYE] : [L.LEFT_EYE, L.RIGHT_EYE];
  return { ...d.bounds, roll: d.rollAngle ?? 0, leftEye: le, rightEye: re, nose: L.NOSE_BASE, mouth: L.MOUTH_BOTTOM };
}
