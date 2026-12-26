// L1101 Hook 3 (features.hookTemplates, OFF): a "3-second hooks" row in the Flick composer. Picking one puts its text on the first 3 s
// as a timed caption (the composer's own caption mechanism) and remembers {id, topic} so the post keeps canvas.hook.
// Owner 26 Dec (openingPlan, OFF): instead of the row, one idea with four openings (say, words, picture, sound), and a look over the start before posting.
import { C, S, T, vsp } from '../theme/tokens';
import React, { useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { Btn, Chip, Field } from './UI';
import { Icon } from './Icon';
import { useGet } from '../lib/useGet';
import { t as $t, useSwitch } from '../lib/config';
import { fillHook, type HookTemplate } from '../lib/hookTemplates';
import { lookOver, openings, type Line, type LookId, type OpeningKind } from '../lib/openings';
import type { Caption } from './VideoClip';

export type HookPick = { id: string; topic: string; text: string; tpl: HookTemplate };
type Video = { caption: string; captions: Caption[]; trimStart: number; coverAt?: number };
const K = 'app.components.HookRow.';

export function HookRow({ on, picked, onPick, video }: { on: boolean; picked: string | null; onPick: (p: HookPick | null) => void; video?: Video }) {
  const { d } = useGet<{ items: Line[] }>(on ? '/studio/hooks' : null); const plan = useSwitch('openingPlan');
  const [topic, setTopic] = useState(''); const [turn, setTurn] = useState<Partial<Record<OpeningKind, number>>>({});
  const items = d?.items ?? [];
  if (!on || !items.length) return null;
  const pick = (t: HookTemplate, top: string) => onPick({ id: t.id, topic: top, text: fillHook(t.pattern, top), tpl: t });
  const title = plan ? $t(K + 'first_seconds', 'Your first 3 seconds') : $t("app.components.HookRow.title", "3-second hooks");
  return (
    <View style={{ marginTop: 12 }} accessibilityLabel={title}>
      <Text style={T.h3}>{title}</Text>
      <Text style={T.small}>{plan ? $t(K + 'plan_help', 'Type what it is about. You get a first line, words, a first picture and a first sound that belong together.') : topic.trim() ? $t("app.components.HookRow.help", "Pick an opening line for the first 3 seconds.") : $t("app.components.HookRow.help_first", "Type your topic to see opening lines for the first 3 seconds.")}</Text>
      <Field label={$t("app.components.HookRow.topic", "Your topic")} placeholder={$t("app.components.HookRow.topic_hint", "e.g. street food")} value={topic} maxLength={40}
        onChangeText={v => { setTopic(v); const t = items.find(x => x.id === picked); if (t) pick(t, v); }} />
      {plan ? openings(items, topic, turn).map(o => <View key={o.kind} style={{ paddingVertical: vsp(8), gap: 4 }}>
        <Text style={T.small}>{o.kind === 'say' ? $t(K + 'k_say', 'Say first') : o.kind === 'text' ? $t(K + 'k_text', 'Words on the video') : o.kind === 'picture' ? $t(K + 'k_picture', 'First picture') : $t(K + 'k_sound', 'First sound')}</Text>
        <Text style={T.body}>{o.words}</Text>
        {o.line.own ? <Text style={T.small}>{$t(K + 'own', 'Only if it is true for you.')}</Text> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
          {o.kind === 'text' && picked !== o.line.id ? <Btn small kind="ghost" title={$t(K + 'put_on', 'Put it on the video')} onPress={() => pick(o.line, topic)} /> : null}
          {o.kind === 'text' && picked ? <Btn small kind="ghost" title={$t(K + 'take_off', 'Take the words off')} onPress={() => onPick(null)} /> : null}
          {o.more ? <Btn small kind="ghost" title={$t(K + 'another', 'Another')} onPress={() => setTurn(x => ({ ...x, [o.kind]: (x[o.kind] ?? 0) + 1 }))} /> : null}
        </View></View>) : <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6, paddingVertical: vsp(4) }}>
        {picked ? <Chip label={$t("app.components.HookRow.none", "No hook")} onPress={() => onPick(null)} /> : null}
        {(topic.trim() ? items : []).map(t => <Chip key={t.id} label={fillHook(t.pattern, topic)} active={picked === t.id} onPress={() => pick(t, topic)} />)}
      </ScrollView>}
      {plan && video ? <StartLook v={video} /> : null}
    </View>
  );
}

const say = (id: LookId, ok: boolean): string => ({
  words_there: ok ? $t(K + 'l_there', 'Words are there from the first second.') : $t(K + 'l_there_no', 'Put a few words on the first second. Many people watch without sound.'),
  words_short: ok ? $t(K + 'l_short', 'The first words are short.') : $t(K + 'l_short_no', 'Shorten the first words to six or fewer.'),
  no_hello: ok ? $t(K + 'l_hello', 'It starts right away.') : $t(K + 'l_hello_no', 'Leave out the hello. Begin with what people came for.'),
  topic_first: ok ? $t(K + 'l_topic', 'The caption says early what it is about.') : $t(K + 'l_topic_no', 'Say in the first line of the caption what it is about, in 3 to 16 words.'),
  cover: ok ? $t(K + 'l_cover', 'You chose a cover.') : $t(K + 'l_cover_no', 'Choose a cover with the best moment.'),
  all_words: ok ? $t(K + 'l_words', 'People who cannot hear it can read along.') : $t(K + 'l_words_no', 'Add captions for people who cannot hear it.'),
})[id];

/** What is there and what is not yet, from the video itself. Advice: a post never waits for it. */
function StartLook({ v }: { v: Video }) {
  const l = lookOver(v); const n = l.filter(x => x.ok).length;
  return <View style={{ marginTop: S.sm, padding: S.md, borderRadius: 14, backgroundColor: C.surface }} testID="start-look">
    <Text style={T.body}>{$t(K + 'look', 'Look over the start: {n} of {m}').replace('{n}', String(n)).replace('{m}', String(l.length))}</Text>
    {l.map(x => <View key={x.id} style={{ flexDirection: 'row', gap: 8, alignItems: 'center', paddingVertical: vsp(3) }}>
      <Icon name={x.ok ? 'check' : 'plus'} size={16} color={x.ok ? C.violet : C.inkSoft} /><Text style={[T.small, { flex: 1 }]}>{say(x.id, x.ok)}</Text></View>)}
  </View>;
}
