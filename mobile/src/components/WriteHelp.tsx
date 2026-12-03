// R132 screens 26 and 71: a first script, caption, title or description from the person's own idea (backend studio_write.py, our own text model).
// They read and change it before it goes anywhere. Strict OFF: features.studioWrite; and nothing shows while the server has no text model.
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field } from './UI';
import { call, useSession } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';

export type Kind = 'script' | 'caption' | 'title' | 'description';
const name = (k: Kind) => ({ script: $t("app.components.WriteHelp.script", "Script"), caption: $t("app.components.WriteHelp.caption", "Caption"), title: $t("app.components.WriteHelp.title", "Title"), description: $t("app.components.WriteHelp.description", "Description") })[k];

type P = { idea: string; kinds: Kind[]; use: string; onUse: (text: string) => void };
export function WriteHelp(p: P) {
  const on = useConfig(c => (c.cfg.features as any).studioWrite === true); const me = useSession(s => s.activeId);
  return on && me ? <Open key={me} {...p} /> : null;
}

function Open({ idea, kinds, use, onUse }: P) {
  const [ready, setReady] = useState(false); const [busy, setBusy] = useState<Kind | null>(null); const [text, setText] = useState<string | null>(null); const [bad, setBad] = useState('');
  const here = useRef(true); const lock = useRef(false);
  useEffect(() => { here.current = true; call<{ ready: boolean }>('GET', '/studio/write').then(r => { if (here.current) setReady(r.ready === true); }, () => {}); return () => { here.current = false; }; }, []);
  if (!ready) return null;
  const write = async (kind: Kind) => {
    if (lock.current) return;
    if (idea.trim().length < 8) return setBad($t("app.components.WriteHelp.few_words", "Write a few words about your idea first."));
    lock.current = true; setBusy(kind); setBad('');
    try { const r = await call<{ text: string }>('POST', '/studio/write', { kind, idea: idea.trim().slice(0, 600) }); if (here.current) setText(r.text); }
    catch (e: any) { if (here.current) setBad(e?.message || $t("app.components.WriteHelp.no_text", "That didn't work. Try again.")); }
    finally { lock.current = false; if (here.current) setBusy(null); }
  };
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.h3}>{$t("app.components.WriteHelp.head", "Help me write")}</Text>
    <Text style={T.small}>{$t("app.components.WriteHelp.sub", "Free. Written by AI on our own computers, in English, from your words above.")}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>{kinds.map(k => <Chip key={k} label={name(k)} active={busy === k} onPress={() => { void write(k); }} />)}</View>
    {busy ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 8 }]}>{$t("app.components.WriteHelp.writing", "Writing")}</Text> : null}
    {bad ? <Text accessibilityRole="alert" style={[T.small, { marginTop: 8, color: C.danger }]}>{bad}</Text> : null}
    {text !== null ? <View style={{ marginTop: S.md }}>
      <Field label={$t("app.components.WriteHelp.made", "Made with AI. Check it and change what isn't true")} value={text} onChangeText={setText} multiline maxLength={2200} />
      <Btn small title={use} disabled={!text.trim() || !!busy} onPress={() => { onUse(text.trim()); setText(null); }} style={{ alignSelf: 'flex-start' }} /></View> : null}
  </Card>;
}
