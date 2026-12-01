// Moksha Patam board geometry (R75 showcase): pure, no imports, so it can be tested.
// Square 1 is bottom-left; rows snake (left→right, then right→left); 100 is top-left. Coordinates are cell centres in a 0..size box.
export function cellXY(n: number, size: number): { x: number; y: number } {
  const c = size / 10; const k = Math.max(1, Math.min(100, n)) - 1; const row = Math.floor(k / 10); const col = row % 2 === 0 ? k % 10 : 9 - (k % 10);
  return { x: col * c + c / 2, y: size - (row * c + c / 2) };
}
/** The squares a token passes through on a plain roll (from+1 … to), before any snake or ladder. */
export const hopPath = (from: number, roll: number): number[] => { const end = from + roll; if (end > 100) return []; return Array.from({ length: roll }, (_, i) => from + i + 1); };
/** An S-shaped snake body from head (top) to tail (bottom) as an SVG path: two bends, our own drawing. */
export function snakePath(a: { x: number; y: number }, b: { x: number; y: number }, wiggle: number): string {
  const dx = b.x - a.x, dy = b.y - a.y; const len = Math.hypot(dx, dy) || 1; const nx = -dy / len, ny = dx / len; const w = wiggle * Math.min(1, len / 120);
  const p1 = { x: a.x + dx / 3 + nx * w, y: a.y + dy / 3 + ny * w }, p2 = { x: a.x + (2 * dx) / 3 - nx * w, y: a.y + (2 * dy) / 3 - ny * w };
  return `M${a.x.toFixed(1)},${a.y.toFixed(1)} C${p1.x.toFixed(1)},${p1.y.toFixed(1)} ${p2.x.toFixed(1)},${p2.y.toFixed(1)} ${b.x.toFixed(1)},${b.y.toFixed(1)}`;
}
/** Ladder rails and rungs between two squares. */
export function ladder(a: { x: number; y: number }, b: { x: number; y: number }, gap: number) {
  const dx = b.x - a.x, dy = b.y - a.y; const len = Math.hypot(dx, dy) || 1; const nx = (-dy / len) * gap / 2, ny = (dx / len) * gap / 2;
  const rails = [[a.x + nx, a.y + ny, b.x + nx, b.y + ny], [a.x - nx, a.y - ny, b.x - nx, b.y - ny]];
  const n = Math.max(2, Math.round(len / (gap * 1.1))); const rungs = Array.from({ length: n - 1 }, (_, i) => { const t = (i + 1) / n; const cx = a.x + dx * t, cy = a.y + dy * t; return [cx + nx, cy + ny, cx - nx, cy - ny]; });
  return { rails, rungs };
}
/** Checkerboard colour by the square's row and on-screen column (rows run both ways, so the number alone isn't enough). */
export const isDark = (n: number): boolean => { const k = n - 1; const row = Math.floor(k / 10); const col = row % 2 === 0 ? k % 10 : 9 - (k % 10); return (row + col) % 2 === 0; };
