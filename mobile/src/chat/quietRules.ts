/** Quiet hours for single nights (audit E/039). 0 = Monday, the evening a night starts on, as on the server. Pure (test/quietNights.test.ts). */
export type Night = { off: true } | { off?: false; from: number; to: number };
export type Nights = Record<string, Night>;
export const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
export const nightWords = (n: Night | undefined) => (!n ? 'As usual' : n.off ? 'No quiet hours' : `${n.from}:00–${n.to}:00`);
