// Two-camera cut (owner 21 Dec, idea 3; features.studioAngles, OFF; server studio_angles.py lines the two files up by sound).
// Pure: at the moment t the clip is split, and the part after it plays the same moment from the other file. offset: seconds to add to a time in A to reach B.
import * as E from './studioEdit';

export type Pair = { a: E.File; b: E.File; offset: number };

export function switchAngle(p: E.Project, t: number, pair: Pair): E.Project {
  const q = E.split(p, t); if (q === p) return p;
  const i = E.at(q.clips, t + 0.001).i, c = q.clips[i]; if (!c || c.kind !== 'video') return p;
  const fromA = c.url === pair.a.url; if (!fromA && c.url !== pair.b.url) return p;
  const to = fromA ? pair.b : pair.a, shift = fromA ? pair.offset : -pair.offset;
  const start = Math.round((c.start + shift) * 1000) / 1000, end = Math.round((c.end + shift) * 1000) / 1000;
  if (start < 0 || (to.dur > 0 && end > to.dur)) return p;            // the other camera wasn't filming then
  return { ...q, clips: q.clips.map((x, j) => j === i ? { ...x, url: to.url, name: to.name, dur: to.dur, start, end } : x) };
}
