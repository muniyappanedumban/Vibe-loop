// The Creator Passport as a picture (1080 × 1680), drawn out of sight on this device when the person saves it. Same facts as the card and the PDF; no seals.
import { t as $t } from '../lib/config';
import React, { useEffect, useRef } from 'react';
import { Platform, View } from 'react-native';
import Svg, { G, Rect, Text as SvgText } from 'react-native-svg';
import QRCode from 'react-native-qrcode-svg';
import { cardLines } from '../lib/cardLines';

const W = 360, H = 560, SOFT = '#C9CEE0';
export function PassportImage({ d, accent, title, stats, note, onDone }: { d: any; accent: string; title: string; stats: string; note: string; onDone: (png: string) => void }) {
  const ref = useRef<any>(null); const sent = useRef(false); const over = useRef(false);
  const done = (png: string) => { if (over.current) return; over.current = true; onDone(png); };
  useEffect(() => { over.current = false; const t = setTimeout(() => done(''), 10_000); return () => { over.current = true; clearTimeout(t); }; }, []);   // no answer: say so instead of waiting for ever
  const take = () => { if (sent.current) return; sent.current = true; requestAnimationFrame(() => ref.current?.toDataURL((x: string) => done(x), { width: W * 3, height: H * 3 })); };   // a frame later: the QR is drawn too
  const name = cardLines(d.name ?? '', 20, 2); let y = 100;
  const row = (text: string, size: number, fill: string, gap = 6, weight = '400') => { y += size * 1.35; const at = y; y += gap; return <SvgText key={`${at}`} x={28} y={at} fontSize={size} fontWeight={weight as any} fill={fill}>{text}</SvgText>; };
  return <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" onLayout={take} style={{ position: 'absolute', top: 0, left: 0, width: W, height: H, opacity: 0, zIndex: -1 }}>
    <Svg ref={ref} width={W} height={H} viewBox={`0 0 ${W} ${H}`}><G fontFamily={Platform.OS === 'web' ? 'system-ui, sans-serif' : undefined}>
      <Rect width={W} height={H} fill="#0E1838" /><Rect width={W} height={10} fill={accent} />
      <SvgText x={28} y={48} fontSize={20} fontWeight="800" fill="#fff">{$t("app.components.PassportImage.loopvib", "LoopVib")}</SvgText><SvgText x={28} y={68} fontSize={12} fill={SOFT}>{title}</SvgText>
      {name.map(l => row(l, 26, '#fff', 0, '800'))}{(y += 8, row(d.handle, 13, SOFT, 10))}
      {[d.tagline, d.bio, d.chatBio].filter(Boolean).flatMap((t: string) => cardLines(t, 46, 3)).slice(0, 7).map(l => row(l, 12, SOFT, 2))}
      {stats ? row(stats, 13, '#fff', 0, '700') : null}
      {d.link ? <><Rect x={W - 140} y={H - 170} width={112} height={112} rx={8} fill="#fff" /><G x={W - 134} y={H - 164}><QRCode value={d.link} size={100} color="#0E1838" backgroundColor="#fff" /></G>
        <G>{cardLines(d.link.split('://').pop(), 28, 3).map((l, i) => <SvgText key={i} x={28} y={H - 90 + i * 13} fontSize={10} fill={SOFT}>{l}</SvgText>)}</G></> : null}
      <SvgText x={28} y={H - 24} fontSize={9} fill={SOFT}>{note}</SvgText>
    </G></Svg></View>;
}
