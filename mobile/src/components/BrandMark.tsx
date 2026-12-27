// The LoopVib mark: "Sun in a ring" (logo 3, picked by the owner for the 19 Dec redesign) on its blue tile, drawn in code so it stays sharp at any size.
// Same drawing as LoopVib-REDESIGN/LOGO-sun-ring.svg. Decorative: the name is always written beside it.
import React from 'react';
import Svg, { Circle, Rect } from 'react-native-svg';

export function BrandMark({ size = 32 }: { size?: number }) {
  return <Svg width={size} height={size} viewBox="0 0 64 64" accessibilityElementsHidden importantForAccessibility="no-hide-descendants"><BrandArt small={size <= 32} /></Svg>;
}
/** The drawing alone, 64 wide, for a picture that is itself an Svg (DesignSheet). small: a thicker ring where it would blur.
 *  tile=false: the ring and sun only, for a coloured ground (module splashes). */
export function BrandArt({ small, tile = true, line = '#fff' }: { small?: boolean; tile?: boolean; /** the ring's colour on a plain ground */ line?: string }) {
  return (
    <>
      {tile ? <Rect width={64} height={64} rx={16} fill="#2F6BFF" /> : null}
      <Circle cx={32} cy={32} r={18} fill="none" stroke={line} strokeWidth={small ? 7.5 : 6.5} strokeLinecap="round" strokeDasharray="86.4 26.7" transform="rotate(-20 32 32)" />
      <Circle cx={32} cy={32} r={7.5} fill="#FFB21E" />
    </>
  );
}
/** The ring alone at any size, on a coloured ground. */
export function BrandRing({ size = 56, line }: { size?: number; line?: string }) {
  return <Svg width={size} height={size} viewBox="0 0 64 64" accessibilityElementsHidden importantForAccessibility="no-hide-descendants"><BrandArt tile={false} line={line} /></Svg>;
}
