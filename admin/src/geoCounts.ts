export type Counts = Record<string, { districts: number; pincodes: number }>;
/** "KA,31,1354" lines → counts for each state, or what is wrong with them. */
export function readCounts(text: string, codes: string[]): Counts | string {
  const out: Counts = {};
  for (const line of text.split('\n').map(x => x.trim()).filter(Boolean)) {
    const m = /^([A-Za-z]{2})\s*,\s*(\d{1,3})\s*,\s*(\d{1,5})$/.exec(line); if (!m) return `Can't read this line: ${line.slice(0, 60)}`;
    const c = m[1].toUpperCase(); if (!codes.includes(c)) return `No state or union territory has the code ${c}`;
    if (out[c]) return `${c} is there twice`;
    out[c] = { districts: Number(m[2]), pincodes: Number(m[3]) };
  }
  const left = codes.filter(c => !out[c]); return left.length ? `Still missing: ${left.join(', ')}` : out;
}
