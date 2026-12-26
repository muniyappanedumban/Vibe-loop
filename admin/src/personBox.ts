// Finding a person by name or @name instead of typing their ID. Pure; test/personBox.test.ts.
export type Found = { id: string; handle: string; name: string };
/** What is searched for: nothing for one sign, for a whole ID, or for the person just chosen. */
export const toFind = (text: string, chosen: Found | null) => { const t = text.trim(); return t.length < 2 || t === chosen?.id || /^usr_/.test(t) ? '' : t.replace(/^@+/, '@'); };
/** The server's answer is a list, or a list inside "items". */
export const found = (r: Found[] | { items?: Found[] }): Found[] => (Array.isArray(r) ? r : r.items ?? []).slice(0, 8);
export const inWords = (p: Found) => [p.name, p.handle].filter(Boolean).join(' · ') || p.id;
