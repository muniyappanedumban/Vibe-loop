// Twelve small drawings for the calm sounds (26 Dec 2026), our own, in one hand: a soft shape and one light line. 48 × 48.
import React from 'react';
import Svg, { Circle, Ellipse, G, Path } from 'react-native-svg';
import type { Calm } from './calmRules';

/** Two colours for each sound: the glow of its tile. */
export const CALM_INK: Record<Calm, [string, string]> = { rain: ['#3E6FB5', '#7FB2E5'], tin: ['#4B5F8C', '#9FB4DA'], sea: ['#0E7C8F', '#63C7CF'], river: ['#1E8573', '#76CDB4'], wind: ['#4C7A9B', '#B4D6E3'], night: ['#4338A0', '#9D92EE'], birds: ['#B8662B', '#F1B879'], bells: ['#B07A12', '#F3CD62'], tanpura: ['#9A4A33', '#E9A07E'], fire: ['#C2481F', '#FFB05C'], market: ['#A8396F', '#F19AC0'], train: ['#5A4A86', '#B9A5E6'] };
const line = (d: string, o = 1, w = 2.4) => <Path d={d} stroke="#fff" strokeOpacity={o} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" fill="none" />;
const soft = (d: string, o = 0.3) => <Path d={d} fill="#fff" fillOpacity={o} />;
const cloud = 'M14 25a7 7 0 0 1 1-13.9A9.5 9.5 0 0 1 33 12.5 6.3 6.3 0 0 1 34 25z';
const DRAW: Record<Calm, React.ReactNode> = {
  rain: <>{soft(cloud, 0.35)}{line(cloud)}{line('M16 31l-2 5M24 31l-2 7M32 31l-2 5')}</>,
  tin: <>{soft('M6 26 24 13l18 13v4H6z', 0.35)}{line('M6 26 24 13l18 13')}{line('M12 26v4M18 22v8M24 18v12M30 22v8M36 26v4', 0.75, 1.8)}{line('M15 5l-1 4M25 3l-1 5M35 6l-1 4M13 35v4M24 35v6M35 35v4')}</>,
  sea: <>{soft('M4 28c5-6 9-6 14 0s9 6 14 0 8-6 12-1v14H4z', 0.32)}{line('M4 28c5-6 9-6 14 0s9 6 14 0 8-6 12-1')}{line('M4 36c5-5 9-5 14 0s9 5 14 0 8-5 12-1', 0.7)}<Circle cx="33" cy="13" r="5" fill="#fff" fillOpacity={0.55} /></>,
  river: <>{soft('M20 6c8 7-9 11 0 19 8 7 2 12-4 17h20c5-7 6-13-1-19-8-7 3-11-2-17z', 0.32)}{line('M20 6c8 7-9 11 0 19 8 7 2 12-4 17M33 6c5 6-6 10 2 17 7 6 6 12 1 19')}{line('M26 15l3 1M25 32l4 1', 0.7, 2)}</>,
  wind: <>{line('M5 18h23a5 5 0 1 0-5-5')}{line('M5 26h33a5 5 0 1 1-5 5')}{line('M9 34h13a4 4 0 1 1-4 4', 0.75)}</>,
  night: <>{soft('M30 6a15 15 0 1 0 10 25A17 17 0 0 1 30 6z', 0.4)}{line('M30 6a15 15 0 1 0 10 25A17 17 0 0 1 30 6z')}{line('M38 10v5M35.5 12.5h5M43 20v3M41.5 21.5h3', 0.85, 1.8)}</>,
  birds: <>{soft('M9 27c4-9 13-12 20-8l8-3-4 8c0 9-9 14-17 11l-9 4z', 0.35)}{line('M9 27c4-9 13-12 20-8l8-3-4 8c0 9-9 14-17 11l-9 4 4-7z')}{line('M17 27c4 3 9 2 11-2', 0.8)}<Circle cx="28.5" cy="21.5" r="1.4" fill="#fff" /></>,
  bells: <>{soft('M14 33c3-3 3-7 3-12a7 7 0 0 1 14 0c0 5 0 9 3 12z', 0.38)}{line('M14 33c3-3 3-7 3-12a7 7 0 0 1 14 0c0 5 0 9 3 12z')}{line('M24 14V8M21 37a3 3 0 0 0 6 0')}{line('M9 16c-2 3-2 7 0 10M39 16c2 3 2 7 0 10', 0.6, 2)}</>,
  tanpura: <><Ellipse cx="17" cy="33" rx="10" ry="9" fill="#fff" fillOpacity={0.36} /><Ellipse cx="17" cy="33" rx="10" ry="9" stroke="#fff" strokeWidth={2.4} fill="none" />{line('M23 26 39 7M37 5l4 4')}{line('M14 35 36 9M18 37 38 12', 0.55, 1.4)}</>,
  fire: <>{soft('M24 5c3 7 11 10 11 20a11 11 0 0 1-22 0c0-5 3-7 4-11 3 2 4 4 4 7 3-5 4-9 3-16z', 0.38)}{line('M24 5c3 7 11 10 11 20a11 11 0 0 1-22 0c0-5 3-7 4-11 3 2 4 4 4 7 3-5 4-9 3-16z')}{line('M12 41l24-3M12 38l24 3', 0.8)}</>,
  market: <>{soft('M6 12h36l-3 9a4.5 4.5 0 0 1-9 0 4.5 4.5 0 0 1-9 0 4.5 4.5 0 0 1-9 0z', 0.38)}{line('M9 12h30l3 9a4.5 4.5 0 0 1-9 0 4.5 4.5 0 0 1-9 0 4.5 4.5 0 0 1-9 0 4.5 4.5 0 0 1-9 0z')}{line('M11 27v14M37 27v14M11 34h26')}{line('M24 5v3', 0.8)}</>,
  train: <>{soft('M12 7h24a4 4 0 0 1 4 4v20a5 5 0 0 1-5 5H13a5 5 0 0 1-5-5V11a4 4 0 0 1 4-4z', 0.32)}{line('M12 7h24a4 4 0 0 1 4 4v20a5 5 0 0 1-5 5H13a5 5 0 0 1-5-5V11a4 4 0 0 1 4-4zM8 21h32M24 7v14')}<G><Circle cx="16" cy="29" r="2.2" fill="#fff" /><Circle cx="32" cy="29" r="2.2" fill="#fff" /></G>{line('M15 36l-4 6M33 36l4 6', 0.8)}</>,
};
export const CalmArt = React.memo(function CalmArt({ k, size = 44 }: { k: Calm; size?: number }) { return <Svg width={size} height={size} viewBox="0 0 48 48">{DRAW[k]}</Svg>; });
