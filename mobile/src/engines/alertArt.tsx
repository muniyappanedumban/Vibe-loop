// The drawings of the sound alerts: big, simple, known from across a room (26 Dec 2026). 64 × 64, white on the colour of the alert.
import React from 'react';
import Svg, { Circle, Path, Rect } from 'react-native-svg';
import type { Alert } from './alerts';

/** A strong colour behind white for each sound (4.5 to 1 or better). */
export const ALERT_INK: Record<Alert, string> = { smoke: '#B3261E', baby: '#8A3FA8', bell: '#1D63B8', knock: '#8A4B16', cooker: '#B0460A', horn: '#9A2B52', loud: '#4A4A5E', own: '#147062' };
const l = (d: string, o = 1, w = 4) => <Path d={d} stroke="#fff" strokeOpacity={o} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" fill="none" />, f = (d: string, o = 0.28) => <Path d={d} fill="#fff" fillOpacity={o} />;
const DRAW: Record<Alert, React.ReactNode> = {
  smoke: <>{f('M32 6c5 11 18 16 18 31a18 18 0 0 1-36 0c0-8 5-12 7-19 5 4 7 7 7 12 5-8 6-14 4-24z', 0.35)}{l('M32 6c5 11 18 16 18 31a18 18 0 0 1-36 0c0-8 5-12 7-19 5 4 7 7 7 12 5-8 6-14 4-24z')}{l('M26 44c0 4 3 7 6 7s6-3 6-7', 0.9)}</>,
  baby: <><Circle cx="32" cy="32" r="21" fill="#fff" fillOpacity={0.3} /><Circle cx="32" cy="32" r="21" stroke="#fff" strokeWidth={4} fill="none" />{l('M22 27l6 3M42 27l-6 3M24 43c5-6 11-6 16 0')}{l('M29 11c1-4 6-4 6-1', 1, 3.5)}{l('M18 34v5M46 34v5', 0.85, 3.5)}</>,
  bell: <>{f('M18 44c5-4 5-9 5-16a9 9 0 0 1 18 0c0 7 0 12 5 16z', 0.35)}{l('M18 44c5-4 5-9 5-16a9 9 0 0 1 18 0c0 7 0 12 5 16zM28 50a4 4 0 0 0 8 0')}{l('M11 20c-3 5-3 11 0 16M53 20c3 5 3 11 0 16', 0.85)}</>,
  knock: <><Rect x="14" y="8" width="28" height="48" rx="3" fill="#fff" fillOpacity={0.3} /><Rect x="14" y="8" width="28" height="48" rx="3" stroke="#fff" strokeWidth={4} fill="none" /><Circle cx="35" cy="33" r="2.8" fill="#fff" />{l('M49 20l6-5M51 30h8M49 40l6 5')}</>,
  cooker: <>{f('M12 32h40v14a8 8 0 0 1-8 8H20a8 8 0 0 1-8-8z', 0.35)}{l('M12 32h40v14a8 8 0 0 1-8 8H20a8 8 0 0 1-8-8zM8 38h4M52 38h4M20 32c0-6 24-6 24 0M32 27v-5')}{l('M24 16c-3-3 3-5 0-9M32 14c-3-3 3-5 0-9M40 16c-3-3 3-5 0-9', 0.9, 3.5)}</>,
  horn: <>{f('M10 26h9l18-11v34L19 38h-9z', 0.35)}{l('M10 26h9l18-11v34L19 38h-9z')}{l('M44 24c4 5 4 11 0 16M51 17c8 9 8 21 0 30')}</>,
  loud: <>{l('M32 8v26M32 46v2M13 14l10 13M51 14 41 27', 1, 5)}{l('M10 40h10M44 40h10', 0.85)}</>,
  own: <>{f('M20 42c5-4 5-9 5-16a7 7 0 0 1 14 0c0 7 0 12 5 16z', 0.35)}{l('M20 42c5-4 5-9 5-16a7 7 0 0 1 14 0c0 7 0 12 5 16zM28 48a4 4 0 0 0 8 0')}{l('M48 12l2 4 4 1-3 3 1 4-4-2-4 2 1-4-3-3 4-1z', 1, 3)}</>,
};
export const AlertArt = React.memo(function AlertArt({ k, size }: { k: Alert; size: number }) { return <Svg width={size} height={size} viewBox="0 0 64 64">{DRAW[k]}</Svg>; });
