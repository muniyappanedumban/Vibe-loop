// "Use my own": what the phone already knows and this person may put into an answer with one tap. It is read here and never sent. Nothing is asked for: no place, no
// contacts, no microphone. An answer without a line here simply starts with its example.
import { CITY, MON, min2t } from './lib/base';

type V = Record<string, unknown>;
const month = () => MON[new Date().getMonth()], clock = () => { const d = new Date(); return min2t(d.getHours() * 60 + d.getMinutes()); };
/** The person's own town, only when the book knows it. */
export const ownTown = async (): Promise<string | null> => { const { useStore } = await import('../store/useStore'); const c = String((useStore.getState() as any).user?.city ?? '').trim().toLowerCase(); return Object.keys(CITY).find(x => x.toLowerCase() === c) ?? null; };
const battery = async () => { const B = await import('expo-battery'); const n = await B.getBatteryLevelAsync(); return n >= 0 ? Math.max(1, Math.round(n * 100)) : null; };

const MINE: Record<string, () => Promise<V | null>> = {
  'trip-shady-seat': async () => ({ ...(await ownTown().then(p => (p ? { p } : {}))), m: month(), h: clock() }),
  'call-battery-to-the-end': async () => { const b = await battery(); return b === null ? null : { b }; },
};
export async function mineFor(id: string): Promise<V | null> { const f = MINE[id]; if (!f) return null; const m = await f(); return m && Object.keys(m).length ? m : null; }
