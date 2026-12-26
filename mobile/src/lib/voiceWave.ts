// The shape of a voice note (features.voiceLooks, OFF): 34 loudness steps as 34 letters 0-9a-z. Pure (test/chatParts.test.ts).
// The server measures an ordinary note (engine_chat.py); in an encrypted chat the phone that records it does, and it travels inside the message.
export const STEPS = 34;
const L = '0123456789abcdefghijklmnopqrstuvwxyz';
export const readWave = (w: unknown): number[] | null => (typeof w === 'string' && w.length === STEPS && /^[0-9a-z]+$/.test(w) ? [...w].map(c => Math.max(0.08, L.indexOf(c) / 35)) : null);
/** From the recorder's level in dB (-160 to 0), taken as often as we like. null: nothing heard. */
export function packWave(db: number[]): string | null {
  if (!db.length) return null; const loud = db.map(v => (Number.isFinite(v) ? Math.pow(10, Math.max(-60, Math.min(0, v)) / 20) : 0));
  const part = Array.from({ length: STEPS }, (_, i) => { const a = Math.floor((i * loud.length) / STEPS), b = Math.max(a + 1, Math.floor(((i + 1) * loud.length) / STEPS)); return Math.max(...loud.slice(a, b)); });
  const top = Math.max(...part); if (top <= 0.0011) return null; return part.map(v => L[Math.round(Math.pow(v / top, 0.7) * 35)]).join('');
}
/** The speeds one tap goes through: normal, faster up to the admin's top, then slow. */
export const speeds = (top: number): number[] => [1, 1.5, 2, 2.5, 3].filter(v => v === 1 || v * 100 <= top).concat(0.5);
export const nextSpeed = (now: number, top: number) => { const s = speeds(top); return s[(s.indexOf(now) + 1) % s.length]; };
/** How many words of the text are said at `at` (0 to 1): longer words take longer. */
export function saidAt(words: string[], at: number): number { const len = words.map(w => w.length + 2), all = len.reduce((a, b) => a + b, 0); let n = 0, t = 0; while (n < words.length && t + len[n] / 2 <= at * all) t += len[n++]; return n; }
/** The filled shape of the wave, w wide and h high. */
export const wavePath = (a: number[], w: number, h: number) => { const x = (i: number) => ((i / (a.length - 1)) * w).toFixed(1), y = (v: number) => ((v * h) / 2).toFixed(1); return `M${a.map((v, i) => `${x(i)} ${h / 2 - +y(v)}`).join('L')}L${[...a].map((v, i) => `${x(i)} ${h / 2 + +y(v)}`).reverse().join('L')}Z`; };
