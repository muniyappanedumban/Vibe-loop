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
