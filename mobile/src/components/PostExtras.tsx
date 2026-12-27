// The author's extras on a post (post_extras.py; owner yes 21 Dec): captions in more languages (RAJI drafts, the author checks), before and
// after for a two-photo post, and the festival frame of the author's state. Each part shows only when its switch is on.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { call } from '../lib/api';
import { Card, Btn, Chip, Field, ToggleRow } from './UI';
import { S, T } from '../theme/tokens';

const K = 'app.components.PostExtras.';
const LANGS: [string, string][] = [['ta', 'தமிழ்'], ['hi', 'हिन्दी'], ['en', 'English'], ['te', 'తెలుగు'], ['kn', 'ಕನ್ನಡ'], ['ml', 'മലയാളം']];

export function PostExtras({ post }: { post: any }) {
  const capOn = [useSwitch('captionLangs'), !useSwitch('captionCheck')].every(Boolean),      // captionCheck: the checked list (ideas/Hooks CaptionCheck) takes its place
     baOn = useSwitch('beforeAfter'), frOn = useSwitch('festivalFrame');
  const [caps, setCaps] = useState<Record<string, string>>({}); const [lang, setLang] = useState('ta'); const [msg, setMsg] = useState<string | null>(null); const [fest, setFest] = useState<any>(null);
  const two = (post?.media?.length ?? 0) === 2;
  useEffect(() => { if (frOn) call<any>('GET', '/me/festival-frame').then(r => setFest(r.frame)).catch(() => {}); }, [frOn]);
  if (!post || !(capOn || (baOn && two) || frOn)) return null;
  const put = (b: object, ok: string) => call('PUT', `/posts/${post.id}/extras`, b).then(() => setMsg(ok)).catch(e => setMsg(e?.message ?? 'Error'));
  const draft = () => call<any>('POST', '/rji/translate', { text: post.text ?? '', to: lang }).then(r => setCaps(c => ({ ...c, [lang]: r.text ?? r.reply ?? '' }))).catch(e => setMsg(e?.message ?? 'Error'));
  return <Card style={{ marginTop: S.md, gap: S.sm }}>
    <Text accessibilityRole="header" style={T.h3}>{$t(K + 'title', 'More for this post')}</Text>
    {msg ? <Text accessibilityRole="alert" style={T.small}>{msg}</Text> : null}
    {capOn ? <View style={{ gap: S.sm }}>
      <Text style={T.small}>{$t(K + 'caps', 'Caption in more languages. Each person sees their own.')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{LANGS.map(([k, n]) => <Chip key={k} label={n} active={lang === k} onPress={() => setLang(k)} />)}</View>
      <Field value={caps[lang] ?? ''} onChangeText={v => setCaps(c => ({ ...c, [lang]: v }))} multiline placeholder={$t(K + 'cap_hint', 'Write the caption, or let RAJI draft it')} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small kind="ghost" title={$t(K + 'draft', 'RAJI draft')} onPress={draft} /><Btn small title={$t(K + 'save', 'Save captions')} onPress={() => put({ captions: caps }, $t(K + 'saved', 'Saved'))} /></View>
    </View> : null}
    {baOn && two ? <ToggleRow label={$t(K + 'ba', 'Show as before and after')} value={post.layout === 'beforeAfter'} onChange={v => put({ layout: v ? 'beforeAfter' : null }, $t(K + 'saved', 'Saved'))} /> : null}
    {frOn ? (fest ? <ToggleRow label={$t(K + 'frame', 'Festival frame: {name}').replace('{name}', fest.name)} value={!!post.frame} onChange={v => put({ frame: v }, $t(K + 'saved', 'Saved'))} />
      : <Text style={T.small}>{$t(K + 'no_fest', 'No festival in your state right now.')}</Text>) : null}
  </Card>;
}
