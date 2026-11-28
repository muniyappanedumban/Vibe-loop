// vlq #346 radius ads: the app adds a coarse (~1 km, 2 decimals) point to /ads/slot ONLY if location permission was already
// granted for another feature (never prompts for ads) and personalised ads aren't switched off. Never stored by the server.
import { Platform } from 'react-native';
let cache: { q: string; at: number } | null = null;
export async function adAreaQuery(): Promise<string> {
  if (Platform.OS === 'web') return '';
  if (cache && Date.now() - cache.at < 10 * 60_000) return cache.q;
  let q = '';
  try {
    const L = require('expo-location');
    const p = await L.getForegroundPermissionsAsync();
    if (p?.granted) { const pos = await L.getLastKnownPositionAsync({ maxAge: 30 * 60_000 }); if (pos) q = `&lat=${pos.coords.latitude.toFixed(2)}&lng=${pos.coords.longitude.toFixed(2)}`; }
  } catch {}
  cache = { q, at: Date.now() }; return q;
}
