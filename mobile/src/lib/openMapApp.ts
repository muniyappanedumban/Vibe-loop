// Directions without any key or road server of ours: the phone's own map app, to the place only (lib/raji.ts startLink; the starting point is never put in the link).
import { Linking, Platform } from 'react-native';
import { startLink } from './raji';
import { openLinkSafely } from './linkSafety';
import { mapLink } from './travel';

export function openMapApp(p: { lat: number; lng: number; name?: string }) {
  if (Platform.OS === 'web') { void openLinkSafely(mapLink(p.lat, p.lng)); return; }      // a browser has no map app
  Linking.openURL(startLink(Platform.OS, p)).catch(() => { void openLinkSafely(mapLink(p.lat, p.lng)); });
}
