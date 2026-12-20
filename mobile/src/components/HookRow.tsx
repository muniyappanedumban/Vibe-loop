// L1101 Hook 3 (features.hookTemplates, OFF): a "3-second hooks" row in the Flick composer. Picking one puts its text on the first 3 s
// as a timed caption (the composer's own caption mechanism) and remembers {id, topic} so the post keeps canvas.hook.
import { vsp } from '../theme/tokens';
import React, { useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { Chip, Field } from './UI';
import { T } from '../theme/tokens';
import { useGet } from '../lib/useGet';
import { t as $t } from '../lib/config';
import { fillHook, type HookTemplate } from '../lib/hookTemplates';

export type HookPick = { id: string; topic: string; text: string; tpl: HookTemplate };

export function HookRow({ on, picked, onPick }: { on: boolean; picked: string | null; onPick: (p: HookPick | null) => void }) {
  const { d } = useGet<{ items: HookTemplate[] }>(on ? '/studio/hooks' : null);
  const [topic, setTopic] = useState('');
  const items = d?.items ?? [];
  if (!on || !items.length) return null;
  const pick = (t: HookTemplate, top: string) => onPick({ id: t.id, topic: top, text: fillHook(t.pattern, top), tpl: t });
  return (
    <View style={{ marginTop: 12 }} accessibilityLabel={$t("app.components.HookRow.title", "3-second hooks")}>
      <Text style={T.h3}>{$t("app.components.HookRow.title", "3-second hooks")}</Text>
      <Text style={T.small}>{topic.trim() ? $t("app.components.HookRow.help", "Pick an opening line for the first 3 seconds.") : $t("app.components.HookRow.help_first", "Type your topic to see opening lines for the first 3 seconds.")}</Text>
      <Field label={$t("app.components.HookRow.topic", "Your topic")} placeholder={$t("app.components.HookRow.topic_hint", "e.g. street food")} value={topic} maxLength={40}
        onChangeText={v => { setTopic(v); const t = items.find(x => x.id === picked); if (t) pick(t, v); }} />
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6, paddingVertical: vsp(4) }}>
        {picked ? <Chip label={$t("app.components.HookRow.none", "No hook")} onPress={() => onPick(null)} /> : null}
        {(topic.trim() ? items : []).map(t => <Chip key={t.id} label={fillHook(t.pattern, topic)} active={picked === t.id} onPress={() => pick(t, topic)} />)}
      </ScrollView>
    </View>
  );
}
