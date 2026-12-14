// RAJI inside the makers (features.makerRaji; OFF). The person types an idea in their own words; RAJI drafts the text and the person
// decides whether to use it. Nothing is saved or made here, and when no model answers the note says so. Shown only when the server says it may be.
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Field } from './UI';
import { call } from '../lib/api';

const K = 'app.components.RajiDraft.';
type Draft = { text: string; aiMade: boolean; note: string; label?: string };
export function RajiDraft({ tool, hint, use, useTitle }: { tool: 'story' | 'design'; hint: string; use: (text: string) => void; useTitle: string }) {
  const [open, setOpen] = useState(false); const [idea, setIdea] = useState(''); const [busy, setBusy] = useState(false); const [d, setD] = useState<Draft | null>(null); const [err, setErr] = useState<string | null>(null);
  const ask = async () => {
    if (busy) return; setBusy(true); setErr(null);
    try { setD(await call<Draft>('POST', '/maker/raji/draft', { tool, idea: idea.trim() }, 60000)); }
    catch (e: any) { setErr(e?.status === 404 ? $t(K + 'off', 'RAJI isn’t available here right now.') : e?.message ?? $t(K + 'failed', 'RAJI couldn’t answer. Try again.')); } finally { setBusy(false); }
  };
  if (!open) return <Btn small kind="ghost" icon="spark" title={$t(K + 'open', 'Ask RAJI for a draft')} onPress={() => setOpen(true)} style={{ alignSelf: 'flex-start', marginBottom: S.md }} />;
  return <Card style={{ marginBottom: S.md }}>
    <Text style={T.h3} accessibilityRole="header">{$t(K + 'title', 'Ask RAJI for a draft')}</Text>
    <Field label={$t(K + 'idea', 'Your idea, in your own words')} placeholder={hint} value={idea} onChangeText={setIdea} multiline numberOfLines={3} maxLength={600} />
    <Text style={T.small}>{$t(K + 'rule', 'RAJI uses only what you write here. It doesn’t add prices, dates or names.')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
      <Btn small title={busy ? '…' : d ? $t(K + 'again', 'Draft again') : $t(K + 'ask', 'Draft it')} disabled={busy || idea.trim().length < 8} onPress={ask} />
      <Btn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={() => { setOpen(false); setD(null); setErr(null); }} /></View>
    {err ? <Text style={[T.small, { marginTop: S.sm }]} accessibilityLiveRegion="polite">{err}</Text> : null}
    {d ? <View style={{ marginTop: S.md }} accessibilityLiveRegion="polite">
      <Text style={T.small}>{d.aiMade ? $t(K + 'made', 'Written by {name}').replace('{name}', d.label ?? 'RAJI') : $t(K + 'own', 'Your own words')}</Text>
      <Text style={[T.body, { marginTop: 4 }]}>{d.text}</Text><Text style={[T.small, { marginTop: 4 }]}>{d.note}</Text>
      <Btn small kind="ink" title={useTitle} onPress={() => { use(d.text); setOpen(false); setD(null); }} style={{ alignSelf: 'flex-start', marginTop: S.sm }} /></View> : null}
  </Card>;
}
