// The quiet pages (features.quietPages, OFF; package step 64): Pings, Drafts, Saved, Help and your numbers open with a loop print and one line that says what matters, and a draft or a
// collection shows its picture. Only the look: data, addresses and rules stay with the pages, and nothing is sent or stored from here.
import React from 'react';
import { Image, Text, View } from 'react-native';
import { useSwitch } from '../lib/config';
import { S, vfs } from '../theme/tokens';
import { LoopPrint } from './LoopPrint';

/** The first view of a quiet page. It never repeats the name of the page: that stands above it. */
export function QuietHead({ who, big, line, small }: { /** what the pattern is made from */ who: string; /** a number or a short word in front of the line */ big?: string; line: string; small?: string }) {
  const on = useSwitch('quietPages'); if (!on) return null;
  return <View accessible accessibilityLabel={[big, line, small].filter(Boolean).join('. ')} style={{ minHeight: 148, borderRadius: 26, overflow: 'hidden', marginBottom: S.md, justifyContent: 'flex-end', backgroundColor: '#0B1022' }}>
    <LoopPrint who={who} cols={12} rows={5} />
    <View style={{ margin: S.sm, paddingHorizontal: S.md, paddingVertical: S.sm, borderRadius: 20, backgroundColor: 'rgba(11,16,34,0.88)', alignSelf: 'flex-start', maxWidth: '94%' }}>
      {big ? <Text style={{ color: '#FFFFFF', fontSize: vfs(38), fontWeight: '800' }}>{big}</Text> : null}
      <Text style={{ color: '#FFFFFF', fontSize: vfs(big ? 15 : 22), fontWeight: big ? '600' : '800' }}>{line}</Text>
      {small ? <Text style={{ color: '#C9D2F0', fontSize: vfs(13), marginTop: 2 }}>{small}</Text> : null}
    </View></View>;
}
/** The picture of a draft or a collection; without one, the pattern of its own name. Only for the eye. */
export function QuietThumb({ who, uri, size = 60 }: { who: string; uri?: string | null; size?: number }) {
  const on = useSwitch('quietPages'); if (!on) return null;
  return <View style={{ width: size, height: size, borderRadius: 16, overflow: 'hidden', backgroundColor: '#0B1022' }} accessibilityElementsHidden importantForAccessibility="no-hide-descendants" aria-hidden>
    {uri ? <Image source={{ uri }} style={{ width: size, height: size }} accessibilityIgnoresInvertColors /> : <LoopPrint who={who} cols={3} rows={3} />}</View>;
}
