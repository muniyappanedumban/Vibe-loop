// ONE LIST 952 Beat Sync: end each clip of a joined video on a beat of its music (JoinClips). Pure (tested). The music starts with the video
// (cutroom.py), and `speed` is applied after joining, so a clip of 2 s at 2× takes 1 s of music.
type Cut = { start: string; end: string; dur: number };
const MIN = 0.5;        // seconds a clip stays on screen
const r2 = (n: number) => Math.round(n * 100) / 100;
/** Beat cuts (beatCuts, OFF): cut on every beat, on every second one, or also halfway between two. */
export type Every = 'beat' | 'two' | 'half';
export const beatsFor = (beats: number[], every: Every) => every === 'two' ? beats.filter((_, i) => i % 2 === 0) : every === 'half' ? beats.flatMap((b, i) => (i + 1 < beats.length ? [b, r2((b + beats[i + 1]) / 2)] : [b])) : beats;
/** Beats of a tempo, when no music is chosen: up to `sec` seconds. */
export const tempoBeats = (bpm: number, sec: number) => Array.from({ length: Math.max(0, Math.floor((sec * bpm) / 60)) + 1 }, (_, i) => r2((i * 60) / bpm));
/** Only shortens, and never the last clip. A clip with no beat inside it keeps its end; cutting twice changes nothing more.
 * `over`: seconds that two clips share while one turns into the other (cutroom.py BEAT_SEC). The change then starts on the beat. */
export function cutToBeats<C extends Cut>(clips: C[], speed: number, beats: number[], over = 0): C[] {
  let t = 0, known = true; const min = Math.max(MIN, (3 * over) / speed), lap = over / speed;
  return clips.map((c, i) => {
    const start = Number(c.start) || 0, end = Number(c.end) || c.dur; if (!(end > start)) known = false;      // its length isn't known: nor is where the next one begins
    if (!known || i === clips.length - 1) return c;
    const stop = t + (end - start) / speed - lap, b = beats.filter(x => x >= t + min && x <= stop + 0.02).pop();
    const to = b === undefined ? end : Math.min(end, r2(start + (b - t) * speed + over)); t += (to - start) / speed - lap;
    return to === end ? c : { ...c, end: String(to) };
  });
}
