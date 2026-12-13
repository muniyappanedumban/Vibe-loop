// India places (INDIA-004): the 28 states + 8 union territories, and a PIN code → state suggestion.
// Codes match the backend's zone lists (e.g. TS for Telangana). Districts aren't bundled yet (too large for the app);
// a PIN lookup is a best guess from the first digits — people can always pick their state themselves.
export const IN_STATES: { code: string; name: string; ut?: boolean }[] = [
  { code: 'AP', name: 'Andhra Pradesh' }, { code: 'AR', name: 'Arunachal Pradesh' }, { code: 'AS', name: 'Assam' }, { code: 'BR', name: 'Bihar' },
  { code: 'CG', name: 'Chhattisgarh' }, { code: 'GA', name: 'Goa' }, { code: 'GJ', name: 'Gujarat' }, { code: 'HR', name: 'Haryana' },
  { code: 'HP', name: 'Himachal Pradesh' }, { code: 'JH', name: 'Jharkhand' }, { code: 'KA', name: 'Karnataka' }, { code: 'KL', name: 'Kerala' },
  { code: 'MP', name: 'Madhya Pradesh' }, { code: 'MH', name: 'Maharashtra' }, { code: 'MN', name: 'Manipur' }, { code: 'ML', name: 'Meghalaya' },
  { code: 'MZ', name: 'Mizoram' }, { code: 'NL', name: 'Nagaland' }, { code: 'OR', name: 'Odisha' }, { code: 'PB', name: 'Punjab' },
  { code: 'RJ', name: 'Rajasthan' }, { code: 'SK', name: 'Sikkim' }, { code: 'TN', name: 'Tamil Nadu' }, { code: 'TS', name: 'Telangana' },
  { code: 'TR', name: 'Tripura' }, { code: 'UP', name: 'Uttar Pradesh' }, { code: 'UK', name: 'Uttarakhand' }, { code: 'WB', name: 'West Bengal' },
  { code: 'AN', name: 'Andaman & Nicobar Islands', ut: true }, { code: 'CH', name: 'Chandigarh', ut: true }, { code: 'DH', name: 'Dadra & Nagar Haveli and Daman & Diu', ut: true },
  { code: 'DL', name: 'Delhi', ut: true }, { code: 'JK', name: 'Jammu & Kashmir', ut: true }, { code: 'LA', name: 'Ladakh', ut: true },
  { code: 'LD', name: 'Lakshadweep', ut: true }, { code: 'PY', name: 'Puducherry', ut: true },
];
export const stateName = (code?: string | null) => IN_STATES.find(s => s.code === (code ?? '').toUpperCase())?.name ?? null;

const BY3: Record<string, string> = { '160': 'CH', '194': 'LA', '396': 'DH', '403': 'GA', '605': 'PY', '737': 'SK', '744': 'AN', '790': 'AR', '791': 'AR', '792': 'AR',
  '793': 'ML', '794': 'ML', '795': 'MN', '796': 'MZ', '797': 'NL', '798': 'NL', '799': 'TR', '244': 'UK', '246': 'UK', '247': 'UK', '248': 'UK', '249': 'UK', '262': 'UK', '263': 'UK' };
const BY2: [number, number, string][] = [[11, 11, 'DL'], [12, 13, 'HR'], [14, 16, 'PB'], [17, 17, 'HP'], [18, 19, 'JK'], [20, 28, 'UP'], [30, 34, 'RJ'], [36, 39, 'GJ'],
  [40, 44, 'MH'], [45, 48, 'MP'], [49, 49, 'CG'], [50, 50, 'TS'], [51, 53, 'AP'], [56, 59, 'KA'], [60, 64, 'TN'], [67, 69, 'KL'], [70, 74, 'WB'], [75, 77, 'OR'],
  [78, 78, 'AS'], [80, 85, 'BR']];
const JH = new Set(['814', '815', '816', '825', '826', '827', '828', '829', '831', '832', '833', '834', '835']);
export const validPin = (pin: string) => /^[1-9]\d{5}$/.test(pin);
/** A 6-digit PIN → suggested state code, or null. */
export function stateForPin(pin: string): string | null {
  if (!validPin(pin)) return null;
  const p3 = pin.slice(0, 3); if (BY3[p3]) return BY3[p3]; if (JH.has(p3)) return 'JH';
  const p2 = Number(pin.slice(0, 2)); return BY2.find(([a, b]) => p2 >= a && p2 <= b)?.[2] ?? null;
}

/** The state dropdown's search: by name or code, case-insensitive; empty query = all. Pure, tested. */
export const filterStates = (q: string) => { const k = q.trim().toLowerCase(); return k ? IN_STATES.filter(x => x.name.toLowerCase().includes(k) || x.code.toLowerCase() === k) : IN_STATES; };
