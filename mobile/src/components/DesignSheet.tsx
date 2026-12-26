// One design drawn from its draw steps (lib/designKinds). What the person sees is what is saved: the same drawing gives the PNG.
import React, { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import { Platform } from 'react-native';
import Svg, { Circle, ClipPath, Defs, G, Image as SvgImage, Path, Rect, Text as SvgText } from 'react-native-svg';
import type { Op } from '../lib/designKinds';
import { BrandArt } from './BrandMark';

/** In a browser the saved picture is drawn from the sheet's own text, where a photo named by a blob: address shows as broken. So the photo itself is put in. */
function useInline(uri?: string | null): string | null | undefined {
  const web = Platform.OS === 'web' && !!uri && !uri.startsWith('data:'); const [d, setD] = useState<{ of: string; data: string } | null>(null);
  useEffect(() => { if (!web) return; let live = true; fetch(uri!).then(r => r.blob()).then(b => { const f = new FileReader(); f.onload = () => { if (live) setD({ of: uri!, data: String(f.result) }); }; f.readAsDataURL(b); }).catch(() => {}); return () => { live = false; }; }, [uri]);
  return web && d?.of === uri ? d!.data : uri;
}

/** The same for a list. */
function useInlines(list?: (string | null)[]): (string | null)[] {
  const [got, setGot] = useState<Record<string, string>>({}); const web = Platform.OS === 'web'; const key = (list ?? []).join('|');
  useEffect(() => { if (!web) return; let live = true; for (const u of list ?? []) if (u && !u.startsWith('data:') && !got[u]) fetch(u).then(r => r.blob()).then(b => { const f = new FileReader(); f.onload = () => { if (live) setGot(g => ({ ...g, [u]: String(f.result) })); }; f.readAsDataURL(b); }).catch(() => {}); return () => { live = false; }; }, [key]);   // eslint-disable-line react-hooks/exhaustive-deps
  return (list ?? []).map(u => (web && u ? got[u] ?? u : u));
}

/** The phone's own letters: nothing is loaded. */
const faceOf = (f: string) => (Platform.OS === 'ios' ? (f === 'serif' ? 'Georgia' : 'Snell Roundhand') : Platform.OS === 'web' ? (f === 'serif' ? 'Georgia, "Times New Roman", serif' : '"Snell Roundhand", "Segoe Script", cursive') : f);
export type SheetRef = { png: (width: number, height: number) => Promise<string> };
export const DesignSheet = forwardRef<SheetRef, { ops: Op[]; w: number; h: number; shown: number; photoUri?: string | null; photo2Uri?: string | null; /** more than two pictures: addresses on this device, op n picks one */ photos?: (string | null)[]; /** Creative Studio: the shape of the finished picture (Post, Story, Cover…); the design sits in the middle on its own colour */ frame?: { w: number; h: number; bg: string } }>(({ frame, ops, w, h, shown, photoUri: first, photo2Uri: second, photos }, ref) => {
  const photoUri = useInline(first), photo2Uri = useInline(second); const svg = useRef<any>(null); const many = useInlines(photos); const at = (n?: number) => (photos ? many[n ?? 0] : n ? photo2Uri : photoUri);
  useImperativeHandle(ref, () => ({ png: (width, height) => new Promise<string>((ok, no) => {
    const t = setTimeout(() => no(new Error('The picture could not be made. Please try again.')), 10_000);      // no answer: say so instead of waiting for ever
    try { svg.current?.toDataURL((x: string) => { clearTimeout(t); x ? ok(x) : no(new Error('The picture could not be made. Please try again.')); }, { width, height }); } catch (e) { clearTimeout(t); no(e as Error); } }) }), []);
  const A = frame ? frame.w / frame.h : w / h; const fw = frame && A > w / h ? h * A : w, fh = frame && A <= w / h ? w / A : h; const ox = (fw - w) / 2, oy = (fh - h) / 2;
  return <Svg ref={svg} width={shown} height={shown * fh / fw} viewBox={`${-ox} ${-oy} ${fw} ${fh}`}>{frame ? <Rect x={-ox} y={-oy} width={fw} height={fh} fill={frame.bg} /> : null}<G fontFamily={Platform.OS === 'web' ? 'system-ui, sans-serif' : undefined}>
    {ops.map((o, i) => o.t === 'rect' ? <Rect key={i} x={o.x} y={o.y} width={o.w} height={o.h} rx={o.r} fill={o.fill} opacity={o.opacity} />
      : o.t === 'text' ? <SvgText key={i} x={o.x} y={o.y} fontSize={o.size} fontWeight={o.weight ?? '400'} fill={o.fill} textAnchor={o.anchor ?? 'start'} opacity={o.opacity} stroke={o.stroke} strokeWidth={o.stroke ? o.sw : undefined} strokeLinejoin="round" {...(o.face ? { fontFamily: faceOf(o.face) } : {})}>{o.text}</SvgText>
      : o.t === 'circle' ? <Circle key={i} cx={o.x} cy={o.y} r={o.r} fill={o.fill} />
      : o.t === 'path' ? <Path key={i} d={o.d} fill={o.fill ?? 'none'} stroke={o.stroke} strokeWidth={o.sw} fillRule={o.at ? (o.even ? 'evenodd' : 'nonzero') : o.stroke ? undefined : 'evenodd'} transform={o.at ? `translate(${o.at[0]} ${o.at[1]}) scale(${o.at[2]})` : undefined} strokeLinejoin="round" strokeLinecap="round" opacity={o.opacity} />
      : o.t === 'photoText' ? <G key={i}><Defs><ClipPath id={`pt${i}`}><SvgText x={o.x} y={o.y} fontSize={o.size} fontWeight="900" textAnchor="middle">{o.text}</SvgText></ClipPath></Defs>{photoUri ? <SvgImage x={o.px} y={o.py} width={o.w} height={o.h} href={{ uri: photoUri }} preserveAspectRatio="xMidYMid slice" clipPath={`url(#pt${i})`} /> : null}</G>
      : o.t === 'brand' ? <G key={i} transform={`translate(${o.x} ${o.y}) scale(${o.size / 64})`}><BrandArt small={o.size <= 32} /></G>
      : at(o.n) && o.r ? <G key={i}><Defs><ClipPath id={`pr${i}`}><Rect x={o.x} y={o.y} width={o.w} height={o.h} rx={o.r} /></ClipPath></Defs><SvgImage x={o.x} y={o.y} width={o.w} height={o.h} href={{ uri: at(o.n)! }} preserveAspectRatio="xMidYMid slice" clipPath={`url(#pr${i})`} /></G>
      : at(o.n) ? <SvgImage key={i} x={o.x} y={o.y} width={o.w} height={o.h} href={{ uri: at(o.n)! }} preserveAspectRatio={o.meet ? 'xMidYMid meet' : o.top ? 'xMidYMin slice' : 'xMidYMid slice'} /> : null)}
  </G></Svg>;
});
