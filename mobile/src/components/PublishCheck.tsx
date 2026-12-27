// UX gap 17 (features.publishFinalCheck, OFF): one last look before a post goes out. Which account, who sees it, when, where else,
// and what may be wrong (no photo, a broken link, a time too close). One Post / Schedule button that stays busy until the post is saved.
// The composer still makes every check itself; this sheet only shows them first. Switch OFF: the composer posts as today.
import { FirstLine } from './Glyph';
import React from 'react';
import { ActivityIndicator, Pressable, ScrollView, Text, View, useWindowDimensions } from 'react-native';
import { MoModal } from '../lib/motion';
import { Avatar, Btn } from './UI';
import { Icon, type IconName } from './Icon';
import { C, S, T } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { blocks, type Warn } from '../lib/publishCheck';

const K = 'app.components.PublishCheck.';
export type CheckFacts = { asName: string; asHandle: string | null; asHue: number; who: string; when: string; also: string[]; warns: Warn[]; scheduled: boolean; story: boolean };
const WARN = (w: Warn): string => ({
  empty: $t(K + 'w_empty', 'Write something or add a photo or video first.'),
  no_media: $t(K + 'w_no_media', 'No photo or video. It goes out as words only.'),
  bad_link: $t(K + 'w_bad_link', 'The website link looks broken. It must start with https:// and have a full address.'),
  too_soon: $t(K + 'w_too_soon', 'Pick a time at least a minute from now.'),
} as Record<Warn, string>)[w];

function Line({ icon, label, value }: { icon: IconName; label: string; value: string }) {
  return <View style={{ flexDirection: 'row', gap: S.md, alignItems: 'flex-start', paddingVertical: 8 }} accessible accessibilityLabel={`${label}: ${value}`}>
    <FirstLine of={T.tiny.fontSize}><Icon name={icon} size={18} color={C.violet} /></FirstLine><View style={{ flex: 1 }}><Text style={[T.tiny, { color: C.inkSoft }]}>{label}</Text><Text style={[T.body, { color: C.ink }]}>{value}</Text></View></View>;
}

export function PublishCheck({ open, facts, busy, progress, onPost, onClose }: { open: boolean; facts: CheckFacts; busy: boolean; progress: number | null; onPost: () => void; onClose: () => void }) {
  const { height } = useWindowDimensions();
  if (!open) return null;
  const stop = blocks(facts.warns);
  const go = facts.story ? $t(K + 'share_story', 'Share story') : facts.scheduled ? $t(K + 'schedule', 'Schedule') : $t(K + 'post', 'Post');
  const working = progress != null && progress < 1 ? $t(K + 'uploading', 'Uploading {n}%').replace('{n}', String(Math.round(progress * 100))) : $t(K + 'saving', 'Saving…');
  return <MoModal visible transparent animationType="slide" onRequestClose={() => { if (!busy) onClose(); }}>
    <Pressable style={{ flex: 1, backgroundColor: 'rgba(0,0,0,0.35)' }} onPress={() => { if (!busy) onClose(); }} accessibilityRole="button" accessibilityLabel={$t(K + 'close', 'Close')} />
    <View accessibilityViewIsModal style={{ maxHeight: height * 0.8, backgroundColor: C.bg, borderTopLeftRadius: 20, borderTopRightRadius: 20, padding: S.lg }}>
      <Text style={[T.h3, { marginBottom: S.sm }]} accessibilityRole="header">{$t(K + 'title', 'Ready to go?')}</Text>
      <ScrollView keyboardShouldPersistTaps="handled" style={{ flexGrow: 0 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, paddingVertical: 8 }} accessible accessibilityLabel={`${$t(K + 'as', 'Posting as')}: ${facts.asName}`}>
          <Avatar name={facts.asName} hue={facts.asHue} size={36} />
          <View style={{ flex: 1 }}><Text style={[T.tiny, { color: C.inkSoft }]}>{$t(K + 'as', 'Posting as')}</Text><Text style={[T.body, { color: C.ink, fontWeight: '700' }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{facts.asName}{facts.asHandle ? `  @${facts.asHandle.replace(/^@/, '')}` : ''}</Text></View>
        </View>
        <Line icon="eye" label={$t(K + 'who', 'Who sees it')} value={facts.who} />
        <Line icon="clock" label={$t(K + 'when', 'When')} value={facts.when} />
        {facts.also.length ? <Line icon="send" label={$t(K + 'also', 'Also goes to')} value={facts.also.join(', ')} /> : null}
        {facts.warns.map(w => <View key={w} accessibilityRole="alert" style={{ flexDirection: 'row', gap: S.sm, alignItems: 'flex-start', backgroundColor: C.warnSoft, borderRadius: 12, padding: S.sm, marginTop: S.sm }}>
          <FirstLine of={T.small.fontSize}><Icon name="flag" size={16} color={C.tangerine} /></FirstLine><Text style={[T.small, { flex: 1, color: C.ink }]}>{WARN(w)}</Text></View>)}
      </ScrollView>
      <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.md }}>
        <Btn kind="ghost" title={$t(K + 'edit', 'Keep editing')} disabled={busy} onPress={onClose} style={{ flex: 1 }} />
        <Btn icon={busy ? undefined : 'send'} title={busy ? working : go} disabled={busy || stop} onPress={onPost} style={{ flex: 2 }} />
      </View>
      <View style={{ flexDirection: 'row', justifyContent: 'center', alignItems: 'center', gap: 8, marginTop: S.sm, minHeight: 24, opacity: busy ? 1 : 0 }} accessibilityElementsHidden={!busy} accessibilityLiveRegion="polite">{busy ? <ActivityIndicator color={C.violet} /> : null}<Text style={T.small}>{$t(K + 'wait', 'Stay here until it says done')}</Text></View>
    </View>
  </MoModal>;
}
