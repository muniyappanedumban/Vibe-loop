// B5 (features.blinkShots, strict OFF; vibeloop2 52a03070c): the phone noticed a screenshot of somebody's Blink; the server tells its author once.
// iPhone only, like Hush: many phones can't notice one, so nothing here ever promises it or says "blocked". The person who took it is told too.
import { useEffect } from 'react';
import { Platform } from 'react-native';
import { call } from './api';
import { t, useConfig } from './config';
import { flash } from './flash';
import { isCovered, useRoute } from './guard';
import { blinkInFront, screenCapture, throttle } from './screenProtection';
export function useBlinkShot(id: string | undefined, mine: boolean) {
  const on = useConfig(s => (s.cfg.features as any).blinkShots === true);
  useEffect(() => {
    const mod = screenCapture(); if (!on || !id || mine || Platform.OS !== 'ios' || !mod?.addScreenshotListener) return;
    const once = throttle(10_000); const sub = mod.addScreenshotListener(() => { if (blinkInFront(useRoute.getState(), isCovered()) && once()) call('POST', `/sparks/${encodeURIComponent(id)}/screenshot`).then(() => flash(t('blink.shot', 'The author may be told about your screenshot.'))).catch(() => {}); });
    return () => sub.remove();
  }, [id, mine, on]);
}
