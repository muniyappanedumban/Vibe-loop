// Words as a see-through picture, in any language the phone can write: react-native-svg draws them off the screen, the file goes on a sheet (lib/sheet).
import React, { useImperativeHandle, useRef } from 'react';
import { View } from 'react-native';
import Svg, { Text as Words } from 'react-native-svg';
export type WordPicRef = { make: () => Promise<string | null> };
export const WordPic = React.forwardRef<WordPicRef, { text: string; w: number; h: number; color: string; size: number }>(function WordPic({ text, w, h, color, size }, ref) {
  const svg = useRef<any>(null);
  useImperativeHandle(ref, () => ({ make: async () => { if (!text.trim() || !svg.current?.toDataURL) return null; const data = await new Promise<string>((ok, no) => { const t = setTimeout(() => no(new Error('words')), 4000); svg.current.toDataURL((d: string) => { clearTimeout(t); ok(d); }, { width: Math.round(w * 3), height: Math.round(h * 3) }); });
    const F: any = await import('expo-file-system/legacy'); const to = `${F.cacheDirectory}words-${Date.now()}.png`; await F.writeAsStringAsync(to, data.replace(/^data:[^,]*,/, '').replace(/\s/g, ''), { encoding: 'base64' }); return to; } }), [text, w, h]);
  return <View pointerEvents="none" accessible={false} style={{ position: 'absolute', left: -9999, width: w, height: h }}><Svg ref={svg} width={w} height={h} viewBox={`0 0 ${w} ${h}`}><Words x={w / 2} y={h * 0.5 + size * 0.35} fontSize={size} fontWeight="700" fill={color} textAnchor="middle">{text}</Words></Svg></View>;
});
