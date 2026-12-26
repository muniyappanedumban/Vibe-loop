// Next phase 57 statePages (owner yes 21 Dec, features.statePages OFF): one website page per Indian state and union territory.
// Same names and codes as the app's list (mobile/src/lib/india.ts); the slug is the address: /in/tamil-nadu.
export type IndiaState = { code: string; name: string; ut?: boolean; slug: string };
const RAW: [string, string, boolean?][] = [
  ['AP', 'Andhra Pradesh'], ['AR', 'Arunachal Pradesh'], ['AS', 'Assam'], ['BR', 'Bihar'], ['CG', 'Chhattisgarh'], ['GA', 'Goa'], ['GJ', 'Gujarat'], ['HR', 'Haryana'],
  ['HP', 'Himachal Pradesh'], ['JH', 'Jharkhand'], ['KA', 'Karnataka'], ['KL', 'Kerala'], ['MP', 'Madhya Pradesh'], ['MH', 'Maharashtra'], ['MN', 'Manipur'], ['ML', 'Meghalaya'],
  ['MZ', 'Mizoram'], ['NL', 'Nagaland'], ['OR', 'Odisha'], ['PB', 'Punjab'], ['RJ', 'Rajasthan'], ['SK', 'Sikkim'], ['TN', 'Tamil Nadu'], ['TS', 'Telangana'],
  ['TR', 'Tripura'], ['UP', 'Uttar Pradesh'], ['UK', 'Uttarakhand'], ['WB', 'West Bengal'],
  ['AN', 'Andaman & Nicobar Islands', true], ['CH', 'Chandigarh', true], ['DH', 'Dadra & Nagar Haveli and Daman & Diu', true], ['DL', 'Delhi', true],
  ['JK', 'Jammu & Kashmir', true], ['LA', 'Ladakh', true], ['LD', 'Lakshadweep', true], ['PY', 'Puducherry', true],
];
export const slugOf = (name: string) => name.toLowerCase().replace(/&/g, 'and').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
export const STATES: IndiaState[] = RAW.map(([code, name, ut]) => ({ code, name, slug: slugOf(name), ...(ut ? { ut: true } : {}) }));
export const stateBySlug = (slug?: string) => STATES.find(s => s.slug === slug) ?? null;
