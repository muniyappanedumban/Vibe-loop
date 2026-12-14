/** Date of birth: asked once, kept by the server. People type it the Indian way, DD-MM-YYYY (owner R90); the server still receives
 *  YYYY-MM-DD (toIsoBirth). What is typed is checked only for its form; who is old enough is the server's
 *  answer; tooYoung only says it earlier, on the date's own step, instead of after the name, e-mail and @ID. */
const parse = (v: string): [number, number, number] | null => { const m = /^(\d{2})-(\d{2})-(\d{4})$/.exec(v.trim()); return m ? [+m[3], +m[2], +m[1]] : null; };
export const birthProblem = (v: string): string | null => {
  const p = parse(v); if (!p) return 'Write it as DD-MM-YYYY, for example 12-04-1998'; const [y, mo, d] = p;
  const t = new Date(Date.UTC(y, mo - 1, d)); return t.getUTCFullYear() === y && t.getUTCMonth() === mo - 1 && t.getUTCDate() === d ? null : 'That date doesn’t exist';
};
/** DD-MM-YYYY → YYYY-MM-DD for the server; null when it isn't a real date. */
export const toIsoBirth = (v: string): string | null => { if (birthProblem(v)) return null; const [y, mo, d] = parse(v)!; return `${y}-${String(mo).padStart(2, '0')}-${String(d).padStart(2, '0')}`; };
/** As the person types digits, put the dashes in: "12041998" → "12-04-1998". */
export const maskBirth = (t: string) => { const d = t.replace(/\D/g, '').slice(0, 8); return [d.slice(0, 2), d.slice(2, 4), d.slice(4)].filter(Boolean).join('-'); };
/** True when the person has not reached minAge yet, counted by the calendar day of `now`. False for a date that isn't real. */
export const tooYoung = (v: string, minAge: number, now = new Date()): boolean => { const p = birthProblem(v) ? null : parse(v); if (!p) return false; const [y, mo, d] = p;
  const age = now.getFullYear() - y - (now.getMonth() + 1 < mo || (now.getMonth() + 1 === mo && now.getDate() < d) ? 1 : 0); return age < minAge; };
