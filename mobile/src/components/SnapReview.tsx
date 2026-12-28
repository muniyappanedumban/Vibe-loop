/* What was taken, over the whole screen, with Share one tap away (features.snapFirst, OFF). Drawn by the composer (screens/Studio.tsx), which keeps every rule:
   this page only shows the picture, takes the words and calls back. "All settings" opens the page with everything else, with nothing lost. */
import React, { useEffect, useState } from 'react';
import { ActivityIndicator, BackHandler, Pressable, ScrollView, Text, TextInput, View, useWindowDimensions } from 'react-native';
import { t as $t } from '../lib/config';
import { useLowEdge } from '../lib/lowEdge';
import { fitIn } from '../lib/snapFirst';
import { useCover } from '../lib/cover';
import { useKeyboardLift } from '../lib/useKeyboardLift';
import { topEdge } from '../lib/topEdge';
import { S, vfs } from '../theme/tokens';
import { Icon, type IconName } from './Icon';
import { LightStatusBar } from './LightStatusBar';
import { RoundBtn, glass, shade } from './SnapCamera';

const K = 'app.components.SnapReview.';
export type SnapTool = { key: string; icon: IconName; label: string; go: () => void; on?: boolean };
type Props = { pic?: { w?: number; h?: number }; stage: (w: number, h: number) => React.ReactNode; tools: SnapTool[]; text: string; onText: (t: string) => void; max: number; hint: string; who: { key: string; label: string; icon: IconName }[]; whoAt: string; onWho: (k: string) => void; whoElse?: string | null;
  busy: boolean; progress: number | null; share: string; onShare: () => void; onDrop: () => void; panel?: React.ReactNode; note?: React.ReactNode; more?: string | null; onMore: () => void };
export function SnapReview(p: Props) {
  const { width: W, height: H } = useWindowDimensions(), low = useLowEdge(14), up = useKeyboardLift(); const [sure, setSure] = useState(false); const box = p.pic ? fitIn(W, H, p.pic.w, p.pic.h) : { w: W, h: H - up };
  useCover(); useEffect(() => { const b = BackHandler.addEventListener('hardwareBackPress', () => { if (sure) setSure(false); else if (!p.busy) setSure(true); return true; }); return () => b.remove(); }, [p.busy, sure]);   // back asks; back again keeps the picture (the question closes), as every sheet does
  return <View style={{ flex: 1, backgroundColor: '#0E0B14' }}><LightStatusBar />
    <View style={{ position: 'absolute', left: (W - box.w) / 2, top: p.pic ? (H - box.h) / 2 : 0, width: box.w, height: box.h }}>{p.stage(box.w, box.h)}</View>
    <View pointerEvents="box-none" style={{ position: 'absolute', top: topEdge(14), left: S.md, right: S.md, flexDirection: 'row', justifyContent: 'space-between' }}>
      <View style={{ gap: S.sm, alignItems: 'flex-start', flexShrink: 1 }}><RoundBtn icon="back" label={$t(K + 'again', 'Take another one')} onPress={() => { if (!p.busy) setSure(true); }} />{p.note}
        {p.more ? <Pressable onPress={p.onMore} accessibilityRole="button" style={{ minHeight: 44, justifyContent: 'center', borderRadius: 22, paddingHorizontal: S.md, backgroundColor: glass }}><Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(13) }}>{p.more}</Text></Pressable> : null}</View>
      <View style={{ gap: S.sm }}>{p.tools.map(t => <RoundBtn key={t.key} icon={t.icon} label={t.label} on={t.on} onPress={t.go} />)}</View>
    </View>
    <View pointerEvents="box-none" style={{ position: 'absolute', left: 0, right: 0, bottom: up }}>
      {p.panel ? <View style={{ backgroundColor: 'rgba(14,11,20,.66)', paddingVertical: S.sm }}>{p.panel}</View> : null}
      <View style={{ paddingHorizontal: S.md, paddingTop: S.sm, paddingBottom: up ? S.sm : low, gap: S.sm, backgroundColor: p.panel ? 'rgba(14,11,20,.66)' : undefined }}>
        <TextInput value={p.text} onChangeText={p.onText} maxLength={p.max} multiline placeholder={p.hint} placeholderTextColor="rgba(255,255,255,.85)" accessibilityLabel={p.hint} style={{ color: '#fff', fontSize: vfs(16), minHeight: 46, maxHeight: 110, borderRadius: 23, paddingHorizontal: S.lg, paddingVertical: S.sm, backgroundColor: glass }} />
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ flex: 1 }} contentContainerStyle={{ gap: S.xs }} accessibilityRole="radiogroup" accessibilityLabel={$t(K + 'who', 'Who sees it')}>{p.whoElse ? <Pressable onPress={p.onMore} accessibilityRole="radio" accessibilityState={{ checked: true }} style={who(true)}><Text style={whoT(true)}>{p.whoElse}</Text></Pressable> : null}
            {p.who.map(w => { const on = !p.whoElse && w.key === p.whoAt; return <Pressable key={w.key} onPress={() => p.onWho(w.key)} accessibilityRole="radio" accessibilityState={{ checked: on }} style={who(on)}><Icon name={w.icon} size={16} color={on ? '#0E0B14' : '#fff'} /><Text style={whoT(on)}>{w.label}</Text></Pressable>; })}</ScrollView>
          <Pressable onPress={p.onShare} disabled={p.busy} accessibilityRole="button" accessibilityState={{ busy: p.busy, disabled: p.busy }} accessibilityLabel={p.share} style={({ pressed }) => ({ minHeight: 52, borderRadius: 26, paddingHorizontal: S.lg, backgroundColor: '#2A63FF', flexDirection: 'row', alignItems: 'center', gap: S.sm, opacity: pressed || p.busy ? 0.8 : 1 })}>
            {p.busy ? <ActivityIndicator color="#fff" /> : <Icon name="send" size={18} color="#fff" />}<Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(16), flexShrink: 1 }}>{p.busy ? (p.progress != null && p.progress < 1 ? `${Math.round(p.progress * 100)}%` : $t(K + 'sending', 'Sharing')) : p.share}</Text></Pressable>
        </View>
      </View>
    </View>
    {sure ? <View accessibilityViewIsModal style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: 'rgba(0,0,0,.6)', justifyContent: 'flex-end' }}><View style={{ backgroundColor: '#1D1826', borderTopLeftRadius: 26, borderTopRightRadius: 26, padding: S.xl, paddingBottom: low + S.md, gap: S.sm }}>
      <Text accessibilityRole="header" style={{ color: '#fff', fontSize: vfs(19), fontWeight: '800', ...shade }}>{$t(K + 'sure', 'Leave this one?')}</Text><Text style={{ color: 'rgba(255,255,255,.85)', fontSize: vfs(14) }}>{$t(K + 'sure_why', 'It has not been shared yet.')}</Text>
      {([[$t(K + 'keep', 'Keep it'), () => setSure(false), true], [$t(K + 'drop', 'Leave it and go to the camera'), p.onDrop, false]] as const).map(([w, f, main]) => <Pressable key={w} onPress={f} accessibilityRole="button" style={{ minHeight: 50, borderRadius: 25, alignItems: 'center', justifyContent: 'center', backgroundColor: main ? '#fff' : 'transparent', borderWidth: main ? 0 : 1, borderColor: 'rgba(255,255,255,.4)' }}><Text style={{ color: main ? '#0E0B14' : '#fff', fontWeight: '800', fontSize: vfs(15) }}>{w}</Text></Pressable>)}
    </View></View> : null}
  </View>;
}
const who = (on: boolean) => ({ minHeight: 48, borderRadius: 24, paddingHorizontal: S.md, flexDirection: 'row' as const, alignItems: 'center' as const, gap: 6, backgroundColor: on ? '#fff' : glass }); const whoT = (on: boolean) => ({ color: on ? '#0E0B14' : '#fff', fontWeight: '700' as const, fontSize: vfs(14) });
