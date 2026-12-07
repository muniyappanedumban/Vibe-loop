// ONE LIST 952 Beat Sync: end each clip of a joined video on a beat of its music (JoinClips). Pure (tested). The music starts with the video
// (cutroom.py), and `speed` is applied after joining, so a clip of 2 s at 2× takes 1 s of music.
type Cut = { start: string; end: string; dur: number };
const MIN = 0.5;        // seconds a clip stays on screen
const r2 = (n: number) => Math.round(n * 100) / 100;
/** Only shortens, and never the last clip. A clip with no beat inside it keeps its end; cutting twice changes nothing more. */
export function cutToBeats<C extends Cut>(clips: C[], speed: number, beats: number[]): C[] {
  let t = 0, known = true;
  return clips.map((c, i) => {
    const start = Number(c.start) || 0, end = Number(c.end) || c.dur; if (!(end > start)) known = false;      // its length isn't known: nor is where the next one begins
    if (!known || i === clips.length - 1) return c;
    const stop = t + (end - start) / speed, b = beats.filter(x => x >= t + MIN && x <= stop + 0.02).pop();
    const to = b === undefined ? end : Math.min(end, r2(start + (b - t) * speed)); t += (to - start) / speed;
    return to === end ? c : { ...c, end: String(to) };
  });
}
