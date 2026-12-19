// Ad pictures on the website (features.adPictures and adPictureVideo, OFF). The layouts are the app's own files, copied whole into ./adpic
// (web/test/adPictures.test.ts fails when a copy differs), so the same words give the same picture in both places. Pure: no page, no network.
import type { Op } from './adpic/designKinds';

const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
/** The drawing steps as one SVG text. second: the sheet's second picture (the mark). photo is a data: address, so the saved picture holds it and nothing is fetched while drawing. */
export function svgOf(ops: Op[], w: number, h: number, photo?: string | null, px?: { width: number; height: number }, second?: string | null): string {
  const body = ops.map((o, i) => {
    if (o.t === 'rect') return `<rect x="${o.x}" y="${o.y}" width="${o.w}" height="${o.h}"${o.r ? ` rx="${o.r}"` : ''} fill="${esc(o.fill)}"${o.opacity != null ? ` opacity="${o.opacity}"` : ''}/>`;
    if (o.t === 'text') return `<text x="${o.x}" y="${o.y}" font-size="${o.size}" font-weight="${o.weight ?? '400'}" fill="${esc(o.fill)}" text-anchor="${o.anchor ?? 'start'}">${esc(o.text)}</text>`;
    if (o.t === 'circle') return `<circle cx="${o.x}" cy="${o.y}" r="${o.r}" fill="${esc(o.fill)}"${(o as { opacity?: number }).opacity != null ? ` opacity="${(o as { opacity?: number }).opacity}"` : ''}/>`;
    if (o.t === 'path') return `<path d="${esc(o.d)}" fill="${esc(o.fill ?? 'none')}"${o.stroke ? ` stroke="${esc(o.stroke)}"` : ' fill-rule="evenodd"'}${o.sw ? ` stroke-width="${o.sw}"` : ''} stroke-linejoin="round" stroke-linecap="round"${o.opacity != null ? ` opacity="${o.opacity}"` : ''}/>`;
    if (o.t === 'photoText') return photo ? `<defs><clipPath id="pt${i}"><text x="${o.x}" y="${o.y}" font-size="${o.size}" font-weight="900" text-anchor="middle">${esc(o.text)}</text></clipPath></defs><image x="${o.px}" y="${o.py}" width="${o.w}" height="${o.h}" href="${esc(photo)}" preserveAspectRatio="xMidYMid slice" clip-path="url(#pt${i})"/>` : '';
    if (o.t === 'brand') return `<g transform="translate(${o.x} ${o.y}) scale(${o.size / 64})"><rect width="64" height="64" rx="16" fill="#2F6BFF"/><circle cx="32" cy="32" r="18" fill="none" stroke="#fff" stroke-width="6.5" stroke-linecap="round" pathLength="100" stroke-dasharray="76 24" transform="rotate(-20 32 32)"/><circle cx="32" cy="32" r="7.5" fill="#FFB21E"/></g>`;
    const src = o.n ? second : photo;
    return src ? `<image x="${o.x}" y="${o.y}" width="${o.w}" height="${o.h}" href="${esc(src)}" preserveAspectRatio="${(o as { meet?: boolean }).meet ? 'xMidYMid meet' : o.top ? 'xMidYMin slice' : 'xMidYMid slice'}"/>` : '';
  }).join('');
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${px?.width ?? w}" height="${px?.height ?? h}" viewBox="0 0 ${w} ${h}"><g font-family="system-ui, sans-serif">${body}</g></svg>`;
}

export type Status = { on: boolean; unlimited: boolean; freeLeft: number | null; credits?: number; paid: boolean; buyReady?: boolean; nextPaise: number; perMonth?: number; monthLeft?: number | null };
export const canMake = (s?: Status) => !!s && s.on && (s.unlimited || (s.freeLeft ?? 0) > 0 || (s.credits ?? 0) > 0 || (s.buyReady === true && s.paid && s.nextPaise > 0));
export function leftLine(s: Status, rupees: (p: number) => string): string {
  if (s.unlimited) return 'No daily limit on your plan';
  if (s.perMonth && s.monthLeft === 0) return 'All used for this month';
  if ((s.freeLeft ?? 0) > 0) return `${s.freeLeft} free left today`;
  if ((s.credits ?? 0) > 0) return `${s.credits} bought left`;
  if (s.paid && s.buyReady && s.nextPaise > 0) return `Today's free ones are used. The next one costs ${rupees(s.nextPaise)}.`;
  return "Today's free ones are used. More tomorrow.";
}
/** The server's "this one costs" answer. Anything else is not a price question. */
export function askOf(status: number, detail: unknown): { paise: number; balancePaise: number } | null {
  const d = detail as { paise?: unknown; balancePaise?: unknown } | null | undefined;
  return status === 402 && d && typeof d.paise === 'number' && d.paise > 0 ? { paise: d.paise, balancePaise: Math.max(0, Number(d.balancePaise) || 0) } : null;
}
export const newIdem = (now = Date.now(), rnd = Math.random()) => `mk-${now.toString(36)}-${Math.floor(rnd * 0xffffffff).toString(36).padStart(7, '0')}`;
