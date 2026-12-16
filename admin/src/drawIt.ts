// The choices of "Draw it here" (pages/DrawIt.tsx), apart from React so that they are tested alone. Colours and shapes: backend/app/make_pictures.py.
export const SHAPES = [['wide', 'Wide 16:9'], ['post', 'Post 4:5'], ['square', 'Square'], ['story', 'Tall 9:16']] as const;
export const COLOURS = [['sky', 'Sky'], ['indigo', 'Indigo'], ['rose', 'Rose'], ['saffron', 'Saffron'], ['night', 'Night']] as const;
export type Draw = { size: typeof SHAPES[number][0]; colour: typeof COLOURS[number][0]; price: string; photo: string | null; sec: string };
export const secs = (v: string) => Math.max(5, Math.min(15, Math.round(Number(v)) || 6));
export const drawBody = (d: Draw, title: string, text: string, film: boolean) => ({ title: title.trim(), text: text.trim().slice(0, 160), price: d.price.trim(), photo: d.photo, size: d.size, colour: d.colour, ...(film ? { moving: d.photo ? 'drop' : 'pop', sec: secs(d.sec) } : {}) });
/** What the server drew, as a file, to go through the ordinary upload and its check. */
export function fileOf(r: { png?: string; mp4?: string }): File {
  const b = atob(r.mp4 ?? r.png ?? ''), x = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) x[i] = b.charCodeAt(i);
  return r.mp4 ? new File([x], 'loopvib.mp4', { type: 'video/mp4' }) : new File([x], 'loopvib.png', { type: 'image/png' });
}
