// RAJI on this device. On a phone the RAJI switches decide. On the web app the admin's "RAJI on the web app" (rajiWeb, OFF) and the person's own switch decide too.
import { Platform } from 'react-native';
import { useConfig } from './config';
export const rajiHere = (os: string, web: { admin?: boolean; mine?: boolean } | undefined): boolean => os !== 'web' || (web?.admin === true && web?.mine === true);
export const useRajiHere = (): boolean => useConfig(s => rajiHere(Platform.OS, (s.cfg as any).rajiWeb));
