// B/26: the lines of the mark on view-once media. Pure (tested).
const STEP = 130;
/** Lines that cover the whole screen, each one shifted, so that cropping a corner leaves the name in the picture. No name: no mark. */
export function markRows(name: string | null | undefined, at: Date, width: number, height: number): { text: string; top: number; left: number }[] | null {
  const n = (name ?? '').trim(); if (!n || !(width > 0) || !(height > 0)) return null;
  const two = (x: number) => String(x).padStart(2, '0'); const one = `${n} · ${two(at.getDate())}.${two(at.getMonth() + 1)}. ${two(at.getHours())}:${two(at.getMinutes())}`;
  const text = Array(Math.min(12, Math.ceil((width * 2) / (one.length * 7 + 30)))).fill(one).join('      ');
  return Array.from({ length: Math.ceil((height + width) / STEP) }, (_, i) => ({ text, top: i * STEP - width / 4, left: -width / 2 - (i % 2) * 60 }));
}
