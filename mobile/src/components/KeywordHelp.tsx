// Keyword help (content_keywords.py; keywordSuggest OFF, then not shown): titles, caption shapes, 3-5 hashtags, a findability score with reasons and
// warnings, from the creator's own words. Suggestions only: a tap puts a suggestion in the caption box; nothing changes by itself.
import { t as $t, useSwitch } from '../lib/config';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Chip } from './UI';
import { call } from '../lib/api';

const K = 'app.components.KeywordHelp.'; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const;
type Part = { id: string; ok: boolean; say: string };
type Res = { keywords: { primary: string | null; hashtags: string[] }; titles: string[]; captions: { kind: string; text: string }[]; warnings: { id: string; say: string }[]; seo: { score: number; parts: Part[]; note: string } };

export function KeywordHelp({ text, place, onUse }: { text: string; place?: string; onUse: (t: string) => void }) {
  const on = useSwitch('keywordSuggest'); const [r, setR] = useState<Res | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  if (!on) return null;
  const go = () => { setBusy(true); setErr(''); call<Res>('POST', '/keywords/suggest', { text, ...(place ? { place } : {}) }).then(setR).catch(e => setErr(e?.message ?? $t(K + 'fail', 'That did not work. Try again.'))).finally(() => setBusy(false)); };
  const addTags = (tags: string[]) => onUse([text.trim(), tags.filter(t => !text.toLowerCase().includes(t.toLowerCase())).join(' ')].filter(Boolean).join(' '));
  return <View style={{ marginTop: S.sm }}>
    <Btn small kind="ghost" icon="spark" style={{ alignSelf: 'flex-start' }} title={$t(K + 'check', 'Help people find this')} disabled={busy || !text.trim()} onPress={go} />
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text> : null}
    {r ? <View accessibilityLiveRegion="polite" style={{ marginTop: S.sm, padding: S.md, borderRadius: 14, backgroundColor: C.surface }}>
      <Text style={T.h3}>{$t(K + 'score', 'Easy to find: {n}/100').replace('{n}', String(r.seo.score))}</Text>
      {r.seo.parts.filter(p => !p.ok).map(p => <Text key={p.id} style={T.small}>• {p.say}</Text>)}
      {r.warnings.map(w => <Text key={w.id} style={[T.small, { color: C.warn }]}>• {w.say}</Text>)}
      {r.keywords.hashtags.length ? <><Text style={[T.body, { marginTop: S.sm }]}>{$t(K + 'tags', 'Hashtags')}</Text><View style={wrap}>{r.keywords.hashtags.map(h => <Chip key={h} label={h} onPress={() => addTags([h])} />)}</View>
        <Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: 4 }} title={$t(K + 'add_all', 'Add all')} onPress={() => addTags(r.keywords.hashtags)} /></> : null}
      {r.titles.length ? <><Text style={[T.body, { marginTop: S.sm }]}>{$t(K + 'titles', 'First line ideas')}</Text><View style={wrap}>{r.titles.map(t => <Chip key={t} label={t} onPress={() => onUse(`${t}\n${text}`)} />)}</View></> : null}
      {r.captions.map(c => <Btn key={c.kind} small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: 4 }} title={$t(K + 'use_' + c.kind, c.kind === 'short' ? 'Use the short caption' : c.kind === 'explain' ? 'Use the explaining caption' : 'Use the question caption')} onPress={() => onUse(c.text)} />)}
      <Text style={[T.tiny, { marginTop: S.sm }]}>{r.seo.note}</Text></View> : null}
  </View>;
}

/** On the author's own post: its keywords and findability (contentKeywords OFF, then not shown). */
export function PostKeywords({ pid }: { pid: string }) {
  const on = useSwitch('contentKeywords'); const [r, setR] = useState<{ keywords: { primary: string | null; secondary: string[]; hashtags: string[] }; seo: { score: number; parts: Part[] } } | null>(null); const [open, setOpen] = useState(false);
  if (!on) return null;
  return <View style={{ marginTop: S.sm }}>
    <Btn small kind="ghost" icon="search" style={{ alignSelf: 'flex-start' }} title={$t(K + 'post_kw', 'How people find this')} onPress={() => { setOpen(!open); if (!r) call<any>('GET', `/posts/${pid}/keywords`).then(setR).catch(() => {}); }} />
    {open && r ? <View style={{ padding: S.md, borderRadius: 14, backgroundColor: C.surface }}><Text style={T.h3}>{$t(K + 'score', 'Easy to find: {n}/100').replace('{n}', String(r.seo.score))}</Text>
      {r.keywords.primary ? <Text style={T.body}>{$t(K + 'about', 'About: {k}').replace('{k}', r.keywords.primary)}</Text> : null}
      {r.keywords.secondary.length ? <Text style={T.small}>{r.keywords.secondary.join(', ')}</Text> : null}
      {r.seo.parts.filter(p => !p.ok).map(p => <Text key={p.id} style={T.small}>• {p.say}</Text>)}</View> : null}
  </View>;
}
