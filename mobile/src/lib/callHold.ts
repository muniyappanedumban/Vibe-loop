/** Call hold: while either side holds the call, nothing is heard or sent in both directions. One rule for the microphone, the camera and what comes in. */
type Track = { enabled: boolean };
export const applyHold = (o: { held: boolean; muted: boolean; camOff: boolean }, mine: { mic: Track[]; cam: Track[] }, theirs: Track[]): void => {
  mine.mic.forEach(t => { t.enabled = !o.held && !o.muted; });
  mine.cam.forEach(t => { t.enabled = !o.held && !o.camOff; });
  theirs.forEach(t => { t.enabled = !o.held; });
};
