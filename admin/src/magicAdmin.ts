// Magic Edit admin (owner, 13 Dec; features.magicEdit OFF): names and checks for pages/MagicAdmin.tsx. Server: magic_edit.py, text_styles.py. Pure.
export const MAGIC_TEXT: Record<string, string> = { erase: 'Eraser', textRemove: 'Remove text', textFix: 'Fix spelling', sizes: 'Many sizes', ownMark: 'Remove own watermark', filters: 'Magic filters', fonts: 'Fonts and styles',
  icons: 'Icons', ownFonts: 'People’s own fonts', picture: 'Picture from words', change: 'Change a part' };
export const PLACES = [['posts', 'Posts'], ['blinks', 'Stories'], ['chat', 'Hush'], ['ads', 'Ads'], ['videos', 'Videos']] as const;
export type Place = (typeof PLACES)[number][0];
export type MagicTool = Record<Place, boolean> & { perDay: number; feature: string; on: boolean; ready: boolean; canVideo: boolean; counted: boolean };
export type Line = { id: string; code: string; on: boolean; price: number; slab: boolean };
export type MagicData = { on: boolean; tools: Record<string, MagicTool>; plans: string[]; sell: Record<string, string>; lines: Line[] };
export const perDayOk = (n: number) => Number.isInteger(n) && n >= 0 && n <= 1000;
/** Only the changed tools, and only what the server takes; "videos" is left out where a tool can't do videos. */
export const toolsBody = (tools: Record<string, MagicTool>, changed: Iterable<string>) => Object.fromEntries([...changed].map(k => { const { posts, blinks, chat, videos, ads, perDay, canVideo } = tools[k]; return [k, { posts, blinks, chat, ads, perDay, ...(canVideo ? { videos } : {}) }]; }));
export const lineText = (l: Line) => (!l.on && !l.slab ? 'OFF, nobody pays' : l.slab ? 'slab prices' : `₹${(l.price / 100).toFixed(2).replace(/\.00$/, '')} each`);
/** Empty = the usual daily count. undefined = not a usable number. */
export const ownLimit = (v: string): number | null | undefined => (v.trim() === '' ? null : perDayOk(Number(v)) ? Number(v) : undefined);
