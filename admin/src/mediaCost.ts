// The media cost card's prices and checks (pages/MediaCostCard.tsx, backend media_costs.py). Pure, so it can be tested.
export type Rates = { storagePerGBMonth: number; trafficPerGB: number; transcodePerMin: number; turnPerGB: number; sfuPerPersonMin: number; workPerHour: number; hlsSizes: number; relaySharePct: number; voiceKbps: number; videoKbps: number };
export type Line = { part: string; qty: number | null; unit: string; price: number; cost: number | null };
export type Model = { month: string; lines: Line[]; total: number; callMinutes: { audio: number; video: number }; notCounted: string[] };
export const PRICES: [keyof Rates, string][] = [['storagePerGBMonth', 'Storage, per GB a month'], ['trafficPerGB', 'Traffic, per GB sent'], ['transcodePerMin', 'Video sizes, per minute made'], ['turnPerGB', 'Call relay (TURN), per GB'], ['sfuPerPersonMin', 'Group call server (SFU), per person-minute'], ['workPerHour', 'Server work, per hour']];
export const GUESSES: [keyof Rates, string, number, number][] = [['hlsSizes', 'Video sizes made per upload', 1, 8], ['relaySharePct', 'Calls that need a relay (%)', 0, 100], ['voiceKbps', 'Voice call kbps', 8, 512], ['videoKbps', 'Video call kbps', 64, 20000]];
/** Prices are typed in rupees and kept in paise; the guesses are whole numbers in their own range. */
export function rateProblem(r: Rates): string | null {
  for (const [k, l] of PRICES) if (!Number.isInteger(r[k]) || r[k] < 0 || r[k] > 10_000_000) return `${l}: a price from ₹0 to ₹1,00,000`;
  for (const [k, l, lo, hi] of GUESSES) if (!Number.isInteger(r[k]) || r[k] < lo || r[k] > hi) return `${l}: a whole number from ${lo} to ${hi}`;
  return null;
}

