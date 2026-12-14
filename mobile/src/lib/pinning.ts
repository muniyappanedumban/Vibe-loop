// Certificate pinning (owner decision 5, features.certPinning; server: backend/app/app_packages.py GET /app/pinning).
// The answer is SIGNED by the server (Ed25519); the public key is built in (EXPO_PUBLIC_PIN_SIGN_KEY). No key in the build, no pinning.
// At launch: the last signed answer this phone kept is applied first (so a man in the middle can't switch it off), then a new one is asked
// for. A new answer counts only if its signature is right and it is newer. Every answer ends at its "until" (7 days): a phone that can't
// get a fresh one stops pinning then, so a lost certificate key can't lock anybody out for good.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Platform } from 'react-native';
import { trusted, type PinAnswer } from './pinRule';
export { canonical, trusted } from './pinRule';

const KEY = 'vl_pins_v1';
const PUB = process.env.EXPO_PUBLIC_PIN_SIGN_KEY || '';

const day = (ms: number) => new Date(ms).toISOString().slice(0, 10);

async function apply(a: PinAnswer) {
  const P = require('react-native-ssl-public-key-pinning');
  if (!P.isSslPinningAvailable()) return;
  if (!a.on || !Object.keys(a.hosts).length) { await P.disableSslPinning(); return; }
  await P.initializeSslPinning(Object.fromEntries(Object.entries(a.hosts).map(([h, pins]) => [h, { publicKeyHashes: pins, expirationDate: day(a.until) }])));
}

/** Called once at launch with the API address. Never throws: pinning problems must not stop the app. */
export async function startPinning(apiUrl: string): Promise<void> {
  if (Platform.OS === 'web' || !PUB) return;
  try {
    const raw = await AsyncStorage.getItem(KEY); let kept: PinAnswer | null = raw ? JSON.parse(raw) : null;
    if (kept && kept.until <= Date.now()) { kept = null; await AsyncStorage.removeItem(KEY); }
    if (kept) await apply(kept);
    const a = await fetch(`${apiUrl.replace(/\/$/, '')}/app/pinning`).then(r => (r.ok ? r.json() : null)).catch(() => null) as PinAnswer | null;
    if (trusted(a, kept, PUB)) { await AsyncStorage.setItem(KEY, JSON.stringify(a)); await apply(a!); }
  } catch { /* a phone without the module or storage: as before */ }
}
