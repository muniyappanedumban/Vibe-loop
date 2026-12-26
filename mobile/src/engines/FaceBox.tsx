// The page of my own avatar (backend/app/eye_page.py ?do=face), locked (LockedPage). It looks at photos the person picked and draws the 3D head. A photo goes from the app into this page on the same phone and nowhere else;
// the page has no camera, keeps nothing, and lets go of all it saw when it closes. onGone: the page itself is dead (not opened, or ended by the phone); the one who shows it puts up a new one (another key).
import React, { forwardRef, useImperativeHandle, useRef } from 'react';
import { useSession } from '../lib/api';
import { faceAddress, readFace, type FaceSays, type FaceTell } from './faceRules';
import { LockedPage, type LockedRef } from './LockedPage';
export type FaceBoxRef = { tell: (m: FaceTell) => void };
export const FaceBox = forwardRef<FaceBoxRef, { onSay: (m: FaceSays) => void; onGone: () => void; style?: any; label: string }>(function FaceBox({ onSay, onGone, style, label }, ref) {
  const server = useSession(s => s.apiUrl), page = useRef<LockedRef>(null); useImperativeHandle(ref, () => ({ tell: m => page.current?.tell(m) }), []);
  return <LockedPage ref={page} server={server} src={faceAddress(server)} label={label} style={style} onText={raw => { const m = readFace(raw); if (m) onSay(m); }} onGone={onGone} />;
});
