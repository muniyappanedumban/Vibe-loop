// Magic Edit on the phone (owner, 13 Dec; features.magicEdit, OFF): what the server allows here, and the requests. Backend: magic_edit.py.
import { call, useSession } from './api';
import type { Use } from './textFonts';

export type ToolId = 'erase' | 'textRemove' | 'textFix' | 'sizes' | 'ownMark' | 'filters' | 'fonts' | 'icons' | 'ownFonts' | 'picture' | 'change';
export type ToolInfo = { ready: boolean; videos: boolean; left?: number | null; perDay?: number | null };
export type Tools = { tools: Partial<Record<ToolId, ToolInfo>>; sizes: string[]; maxVideoSec: number; morePrice: number | null };
export type Box = { x: number; y: number; w: number; h: number };
export type Stroke = { points: number[]; size: number };
export type Made = { url: string; width?: number; height?: number; size?: string | null };

export const loadTools = (use: Use) => call<Tools>('GET', `/media/magic-edit/tools?use=${use}`);
/** The tools of the Magic screen, in its order. A tool the admin or the person switched off, or that can't work on this file, isn't there. */
export const SCREEN: ToolId[] = ['erase', 'textRemove', 'ownMark', 'sizes', 'filters'];
export const toolsFor = (t: Tools | null, video: boolean): ToolId[] => (t ? SCREEN.filter(k => t.tools[k]?.ready && (!video || (t.tools[k]!.videos && k !== 'filters'))) : []);
/** A drawn box from two corners, inside the picture; null when it is only a tap. */
export function boxOf(a: [number, number], b: [number, number]): Box | null {
  const c = (n: number) => Math.max(0, Math.min(1, n)); const x = c(Math.min(a[0], b[0])), y = c(Math.min(a[1], b[1])), w = c(Math.max(a[0], b[0])) - x, h = c(Math.max(a[1], b[1])) - y;
  return w < 0.02 || h < 0.02 ? null : { x, y, w, h };
}
/** At most 500 points of a stroke: every n-th one, and always the last. */
export function thin(p: number[]): number[] {
  const n = p.length / 2, k = Math.ceil(n / 480); if (k <= 1) return p;
  const out: number[] = []; for (let i = 0; i < n; i += k) out.push(p[2 * i], p[2 * i + 1]); if ((n - 1) % k) out.push(p[2 * n - 2], p[2 * n - 1]); return out;
}
/** The rectangle a picture fills inside a box when all of it is shown. */
export function fitIn(W: number, H: number, ar: number): { w: number; h: number } { const w = Math.min(W, H * ar); return { w, h: w / ar }; }
export const rupees = (p: number) => `₹${(p / 100).toFixed(2).replace(/\.00$/, '')}`;

export type Price = { over: number; price: number | null; canBuy: boolean; perDay: number | null };
export const priceOf = (tool: ToolId, n: number, use: Use) => call<Price>('GET', `/media/magic-edit/price?tool=${tool}&n=${n}&use=${use}`);
export const findText = (url: string, use: Use) => call<{ boxes: Box[] }>('POST', '/media/magic-edit/find-text', { url, use }, 60000);

/** A video is worked on in the background: asked every few seconds until it is ready. */
export async function waitJob(id: string, alive: () => boolean): Promise<{ url: string; uri: string } | null> {
  const base = useSession.getState().apiUrl;
  for (;;) {
    await new Promise(r => setTimeout(r, 4000)); if (!alive()) return null;
    const j = await call<{ status: string; out?: string; view?: string | null; error?: string }>('GET', `/studio/jobs/${id}`).catch((e: any) => { if (e?.status === 404) throw e; return null; });
    if (j?.status === 'failed') throw new Error(j.error || 'The video could not be changed');
    if (j?.status === 'done' && j.out) return { url: j.out, uri: base + (j.view ?? j.out) };
  }
}
