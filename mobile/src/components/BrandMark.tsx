// The LoopVib mark ("Loop with echo", picked by the owner on 13 Dec 2026) on its blue-to-violet tile, drawn in code so it stays sharp at any size.
// Same drawing as scripts/brand/make_logo.py; change it there first. Decorative: the name is always written beside it.
import React from 'react';
import Svg, { Defs, G, LinearGradient, Path, Rect, Stop } from 'react-native-svg';

export function BrandMark({ size = 32 }: { size?: number }) {
  return <Svg width={size} height={size} viewBox="0 0 64 64" accessibilityElementsHidden importantForAccessibility="no-hide-descendants"><BrandArt small={size <= 32} /></Svg>;
}
/** The drawing alone, 64 wide, for a picture that is itself an Svg (DesignSheet). small: thicker loop and one echo line where it would blur. */
export function BrandArt({ small }: { small?: boolean }) {
  return (
    <>
      <Defs><LinearGradient id="bm" x1="0" y1="0" x2="1" y2="1"><Stop offset="0" stopColor="#2F6BFF" /><Stop offset="1" stopColor="#7C5CFF" /></LinearGradient></Defs>
      <Rect width={64} height={64} rx={14.4} fill="url(#bm)" />
      <G transform="translate(32 32) scale(0.72) translate(-35 -30)" fill="none" stroke="#fff" strokeLinecap="round">
        <G transform="rotate(-24 30 36)"><Rect x={10} y={24} width={40} height={24} rx={12} strokeWidth={small ? 8.5 : 6.5} /></G>
        {small ? <Path d="M48 9q9 3 11 12" strokeWidth={6.5} /> : <Path d="M46 12q6 2 8 8M49 4q10 3 13 13" strokeWidth={4.5} strokeOpacity={0.72} />}
      </G>
    </>
  );
}
