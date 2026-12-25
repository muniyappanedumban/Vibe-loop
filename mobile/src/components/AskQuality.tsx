// "Quality for this upload" (uploadQualityEach, OFF): asked before a pick by lib/media for people who turned on "Ask each time".
// Closing it picks nothing. Where a phone can't show it over another open sheet, the usual choice is used, so a pick never hangs.
import React, { useEffect, useRef } from 'react';
import { Pressable, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { S, T } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';
import { MoModal } from '../lib/motion';
import { answerQuality, useAskQuality } from '../lib/qualityAsk';
import { UPLOAD_QUALITY, qualitySub, useUploadQuality } from '../lib/uploadQuality';
import { Btn, Card } from './UI';

export function AskQuality() {
  const ins = useSafeAreaInsets(); const open = useAskQuality(s => s.ask); const usual = useUploadQuality(s => s.q); const limits = useConfig(s => (s.cfg as any).limits); const shown = useRef(false);
  useEffect(() => { shown.current = false; if (!open) return; const id = setTimeout(() => { if (!shown.current) answerQuality(useUploadQuality.getState().q); }, 1500); return () => clearTimeout(id); }, [open]);
  if (!open) return null;
  return (
    <MoModal transparent animationType="fade" visible onShow={() => { shown.current = true; }} onRequestClose={() => answerQuality(null)}>
      <View style={{ flex: 1, backgroundColor: 'rgba(0,0,0,.5)', justifyContent: 'flex-end', padding: S.lg, paddingBottom: S.lg + ins.bottom }}>
        <Pressable accessible={false} style={{ position: 'absolute', top: 0, bottom: 0, left: 0, right: 0 }} onPress={() => answerQuality(null)} />
        <Card>
          <Text accessibilityRole="header" style={[T.h3, { marginBottom: 4 }]}>{$t("app.components.AskQuality.title", "Quality for this upload")}</Text>
          <Text style={[T.small, { marginBottom: S.md }]}>{$t("app.components.AskQuality.sub", "Only for this one. Your usual choice stays.")}</Text>
          {UPLOAD_QUALITY.map(o => <View key={o.key} style={{ marginBottom: S.sm }}>
            <Btn title={o.label} kind={o.key === usual ? undefined : 'ghost'} onPress={() => answerQuality(o.key)} />
            <Text style={[T.tiny, { textAlign: 'center', marginTop: 4 }]}>{qualitySub(o.key, limits)}</Text>
          </View>)}
          <Btn small kind="ghost" title={$t("app.components.AskQuality.cancel", "Cancel")} onPress={() => answerQuality(null)} />
        </Card>
      </View>
    </MoModal>
  );
}
