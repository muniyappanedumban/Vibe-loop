// Heat check (modules/loopvib-heat, Android; switch rajiHeatCheck, OFF): while the phone is hot, RAJI does not run its
// on-phone model and answers from the server instead. A browser, an iPhone or an older app has no reader: then it is never "hot".
import { Platform } from 'react-native';
import { requireOptionalNativeModule } from 'expo';
import { useConfig } from './config';

const N: any = Platform.OS === 'android' ? requireOptionalNativeModule('LoopvibHeat') : null;
export const HOT_LEVEL = 3;      // PowerManager.THERMAL_STATUS_SEVERE
export const HOT_C = 45;         // battery temperature in °C

export function heat(): { level: number; batteryC: number } | null { try { return N ? N.state() : null; } catch { return null; } }
export function tooHot(on = (useConfig.getState().cfg.features as any)?.rajiHeatCheck === true): boolean {
  if (!on) return false; const h = heat(); if (!h) return false;
  return h.level >= HOT_LEVEL || h.batteryC >= HOT_C;
}
