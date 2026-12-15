// Owner 12 Dec (c), owner's yes: "N people in this photo, tag them?" (features.faceTagNudge, OFF).
// Counts faces on this phone only (ML Kit through react-native-vision-camera-face-detector, approved 5 Dec). Never identifies
// anybody, never sends the picture or the faces anywhere. Tagging then uses the existing @mention flow, where each person agrees.
let finder: { detectFaces(uri: string): unknown[] } | null | undefined;

export function countFaces(uri: string): number | null {
  try {
    if (finder === undefined) { const m = require('react-native-vision-camera-face-detector'); finder = m?.createImageFaceDetector ? m.createImageFaceDetector({}) : null; }
    return finder ? finder.detectFaces(uri).length : null;
  } catch { finder = null; return null; }
}

/** Show the nudge only when there are faces and nobody is tagged yet. Pure, tested. */
export const shouldNudge = (faces: number | null, text: string): boolean => !!faces && faces > 0 && !/@[\w.]{2,30}/.test(text);

type Outline = { x: number; y: number }[]; export type FaceSpot = { x: number; y: number; w: number; h: number; outline?: Outline };
let outliner: { detectFaces(uri: string): any[] } | null | undefined;
/** Where the faces are and the outline of the clearest one, in the photo's own points (My Style). Null when this phone can't say. Who it is, is never asked. */
export function facesIn(uri: string): FaceSpot[] | null {
  try {
    const n = countFaces(uri); if (n === null) return null;      // with outlines on, the reader finds only one face, so they are counted first
    if (outliner === undefined) { const m = require('react-native-vision-camera-face-detector'); outliner = m?.createImageFaceDetector ? m.createImageFaceDetector({ runContours: true, performanceMode: 'accurate' }) : null; }
    const f = outliner && n ? outliner.detectFaces(uri) : []; return n > 1 ? Array.from({ length: n }, () => ({ x: 0, y: 0, w: 0, h: 0 })) : f.map(q => ({ x: q.bounds.x, y: q.bounds.y, w: q.bounds.width, h: q.bounds.height, outline: q.contours?.FACE?.map((p: any) => ({ x: p.x, y: p.y })) }));
  } catch { outliner = null; return null; }
}
