// My own avatar as a drawing (myAvatar, OFF): lib/myAvatar says what to draw, this draws it. One drawing, so it can become a picture (lib/svgFile). over: the 3D head instead of the drawn one, on the same background.
import React, { useId } from 'react';
import Svg, { ClipPath, Defs, G, Image, Path, Rect, Text as SvgText } from 'react-native-svg';
import { CLIPS, type Face, type Part } from '../../lib/moods';
import { drawMe, type Clothes, type Ground, type Recipe } from '../../lib/myAvatar';
const draw = (list: Part[], id: string) => list.map((p, i) => <Path key={i} d={p.d} fill={p.f ?? 'none'} fillRule={p.even ? 'evenodd' : 'nonzero'} stroke={p.s} strokeWidth={p.w} strokeLinecap="round" strokeLinejoin="round" opacity={p.o ?? 1} clipPath={p.clip ? `url(#${p.clip}${id})` : undefined} />);
export const MeFace = React.forwardRef<any, { r: Recipe; size: number; face?: Face; clothes?: Clothes | null; ground?: Ground | null; over?: string | null; /** the small word on every finished picture */ mark?: string; label?: string }>(function MeFace({ r, size, face, clothes, ground, over, mark, label }, ref) {
  const id = useId().replace(/\W/g, ''), p = drawMe(r, { clothes, ground }, face), tilt = `rotate(${(((face?.tilt ?? 0) * 180) / Math.PI).toFixed(2)} 0 26)`, w = (mark?.length ?? 0) * 2.3 + 6;
  return <Svg ref={ref} width={size} height={size} viewBox="-60 -62 120 120" accessible={!!label} accessibilityRole={label ? 'image' : undefined} accessibilityLabel={label}>
    <Defs><ClipPath id={`head${id}`}><Path d={p.head} /></ClipPath><ClipPath id={`body${id}`}><Path d={CLIPS.body} /></ClipPath></Defs>{draw(p.ground, id)}
    {over === undefined ? <><G transform={tilt}>{draw(p.back, id)}</G>{draw(p.body, id)}<G transform={tilt}>{draw(p.front, id)}</G></> : over ? <Image href={{ uri: over }} x={-60} y={-62} width={120} height={120} preserveAspectRatio="xMidYMid meet" /> : null}
    {mark ? <><Rect x={-w / 2} y={49.4} width={w} height={6.4} rx={3.2} fill="#10121C" opacity={0.62} /><SvgText x={0} y={53.9} fontSize={4.2} fontWeight="600" textAnchor="middle" fill="#FFFFFF">{mark}</SvgText></> : null}</Svg>;
});
