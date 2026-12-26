// The drawn face (avatarMoods, OFF): lib/moods says what to draw, this draws it. The whole box is one drawing, so it can also become a photo (lib/svgFile).
import React, { useId } from 'react';
import Svg, { ClipPath, Defs, G, Path, Rect } from 'react-native-svg';
import { CLIPS, drawYou, type Face, type Part, type You } from '../../lib/moods';
const draw = (list: Part[], id: string) => list.map((p, i) => <Path key={i} d={p.d} fill={p.f ?? 'none'} fillRule={p.even ? 'evenodd' : 'nonzero'} stroke={p.s} strokeWidth={p.w} strokeLinecap="round" opacity={p.o ?? 1} clipPath={p.clip ? `url(#${p.clip}${id})` : undefined} />);
const RAYS = Array.from({ length: 6 }, (_, i) => `rotate(${i * 60})`);
export const MoodFace = React.forwardRef<any, { you: You; size: number; face?: Face; label?: string }>(function MoodFace({ you, size, face, label }, ref) {
  const id = useId().replace(/\W/g, ''); const p = drawYou(you, face); const tilt = `rotate(${(((face?.tilt ?? 0) * 180) / Math.PI).toFixed(2)} 0 26)`;
  return <Svg ref={ref} width={size} height={size} viewBox="-60 -62 120 120" accessible={!!label} accessibilityRole={label ? 'image' : undefined} accessibilityLabel={label}>
    <Defs><ClipPath id={`head${id}`}><Path d={CLIPS.head} /></ClipPath><ClipPath id={`body${id}`}><Path d={CLIPS.body} /></ClipPath></Defs>
    <Rect x={-60} y={-62} width={120} height={120} fill="#FFE27A" />{RAYS.map(r => <Path key={r} d="M0 0L-24-120L24-120Z" fill="#FFD64F" transform={r} />)}
    <G transform={tilt}>{draw(p.back, id)}</G>{draw(p.body, id)}<G transform={tilt}>{draw(p.front, id)}</G></Svg>;
});
