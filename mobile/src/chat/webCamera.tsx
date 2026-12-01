// Browser camera for /app/ (web): same surface as expo-camera's { useCameraPermissions, CameraView.takePictureAsync }
// so LiveCamera keeps one code path. getUserMedia → <video> → canvas → JPEG data URI. Nothing is uploaded until Send.
import React, { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import { View } from 'react-native';

const md = () => (typeof navigator !== 'undefined' ? navigator.mediaDevices : undefined);
export const webCameraAvailable = () => !!md()?.getUserMedia;

export function useCameraPermissions(): [{ granted: boolean } | null, () => Promise<{ granted: boolean }>] {
  const [p, setP] = useState<{ granted: boolean } | null>(null);
  useEffect(() => {
    const q = (navigator as any).permissions?.query?.({ name: 'camera' });
    if (q) q.then((s: any) => setP({ granted: s.state === 'granted' })).catch(() => setP({ granted: false })); else setP({ granted: false });
  }, []);
  const ask = async () => {
    try { const s = await md()!.getUserMedia({ video: true }); s.getTracks().forEach(t => t.stop()); const r = { granted: true }; setP(r); return r; }
    catch { const r = { granted: false }; setP(r); return r; }
  };
  return [p, ask];
}

export const CameraView = forwardRef<any, { style?: any; facing?: 'front' | 'back' }>(({ style, facing = 'front' }, ref) => {
  const video = useRef<HTMLVideoElement | null>(null);
  useEffect(() => {
    let stream: MediaStream | null = null; let dead = false;
    md()?.getUserMedia({ video: { facingMode: facing === 'front' ? 'user' : 'environment' }, audio: false }).then(s => {
      if (dead) { s.getTracks().forEach(t => t.stop()); return; }
      stream = s; if (video.current) { video.current.srcObject = s; video.current.play().catch(() => {}); }
    }).catch(() => {});
    return () => { dead = true; stream?.getTracks().forEach(t => t.stop()); };
  }, [facing]);
  useImperativeHandle(ref, () => ({
    takePictureAsync: async ({ quality = 0.8 }: { quality?: number } = {}) => {
      const v = video.current; if (!v || !v.videoWidth) throw new Error('Camera is not ready yet');
      const c = document.createElement('canvas'); c.width = v.videoWidth; c.height = v.videoHeight;
      const g = c.getContext('2d')!; if (facing === 'front') { g.translate(c.width, 0); g.scale(-1, 1); }
      g.drawImage(v, 0, 0); return { uri: c.toDataURL('image/jpeg', quality), width: c.width, height: c.height };
    },
  }), [facing]);
  return <View style={style}>{React.createElement('video', { ref: video, muted: true, playsInline: true, autoPlay: true,
    style: { width: '100%', height: '100%', objectFit: 'cover', transform: facing === 'front' ? 'scaleX(-1)' : undefined } })}</View>;
});
