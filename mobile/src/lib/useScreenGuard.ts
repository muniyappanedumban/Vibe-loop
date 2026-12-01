// R44 #3: while a protected screen is open, Android blocks screenshots and screen recording (FLAG_SECURE via expo-screen-capture),
// only when the server's effective answer for that side is on (admin AND person). Released when the screen closes. iPhone: nothing claimed.
import { useEffect } from 'react';
import { Platform } from 'react-native';
import { call, online } from './api';
import { screenCapture, nativeBlockAvailable, shouldBlock, shouldDetect, throttle, type Protection } from './screenProtection';

let cached: { at: number; p: Promise<Protection | null> } | null = null;
const protection = () => { if (!cached || Date.now() - cached.at > 60_000) cached = { at: Date.now(), p: online() ? call<Protection>('GET', '/me/screen-protection').catch(() => null) : Promise.resolve(null) }; return cached.p; };
export const forgetScreenProtection = () => { cached = null; };   // after the person changes it

export function useScreenGuard(side: 'hush' | 'glow', active = true, convId?: string) {
  useEffect(() => {   // iPhone: detection only. The other person sees "<name> took a screenshot" (server words: detected, not blocked).
    const mod = screenCapture(); if (!active || side !== 'hush' || !convId || Platform.OS !== 'ios' || !mod?.addScreenshotListener) return;
    let sub: { remove: () => void } | null = null, live = true; const once = throttle(10_000);
    protection().then(p => { if (live && shouldDetect(p, side, Platform.OS, true)) sub = mod.addScreenshotListener(() => { if (once()) call('POST', `/conv/${convId}/screenshot`).catch(() => {}); }); });
    return () => { live = false; sub?.remove(); };
  }, [side, active, convId]);
  useEffect(() => {
    if (!active || !nativeBlockAvailable(Platform.OS)) return;
    let on = false, live = true; const tag = `vl-${side}`;
    protection().then(p => { if (live && shouldBlock(p, side, Platform.OS, true)) { on = true; screenCapture().preventScreenCaptureAsync(tag).catch(() => {}); } });
    return () => { live = false; if (on) screenCapture()?.allowScreenCaptureAsync(tag).catch(() => {}); };
  }, [side, active]);
}
