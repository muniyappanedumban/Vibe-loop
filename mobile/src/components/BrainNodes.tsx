// Under the Brain Map: the person's own best Loops, Drops and closest fans. Each one opens, and can hold a private note (creatorTools, OFF).
import { noGreen } from '../theme/skylineTheme';   // R190: no green under Skyline
import React, { useState } from 'react';
import { View } from 'react-native';
import { C, S } from '../theme/tokens';
import { Btn, Card, Field, LoadState, Row, useToast } from './UI';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { useGet } from '../lib/useGet';
import { brainNodes, type BrainNode } from '../lib/brainNodes';

const COLOR = { loop: C.violet, drop: noGreen('#14B88D'), fan: C.pink } as const, ICON = { loop: 'loops', drop: 'image', fan: 'user' } as const;

export function BrainNodes({ loops, navigation }: { loops: Parameters<typeof brainNodes>[0]; navigation: any }) {
  const live = online(); const tools = useConfig(s => s.cfg.features.creatorTools === true) && live; const [open, setOpen] = useState<string | null>(null);
  const drops = useGet<{ topPosts: any[] }>(live ? '/me/creator/analytics?days=365' : null); const fans = useGet<{ items: any[] }>(tools ? '/me/top-fans' : null);
  const nodes = brainNodes(loops, drops.d?.topPosts ?? [], fans.d?.items ?? []); const err = drops.err ?? fans.err; const wait = live && !err && (!drops.d || (tools && !fans.d));
  return <View>
    {nodes.length ? <Card style={{ marginTop: S.md }}>{nodes.map(n => <View key={n.id}>
      <Row icon={ICON[n.kind]} tint={COLOR[n.kind]} title={n.label} sub={n.sub} onPress={() => setOpen(open === n.id ? null : n.id)} />
      {open === n.id ? <View style={{ marginBottom: S.md }}><View style={{ flexDirection: 'row' }}><Btn small kind="ghost" title={$t("app.components.BrainNodes.open", "Open")} onPress={() => navigation.navigate(n.route, n.params)} /></View>{tools ? <Note key={n.id} node={n} /> : null}</View> : null}</View>)}</Card> : null}
    {err ? <LoadState err={err} onRetry={() => { drops.load(); fans.load(); }} /> : wait ? <LoadState loading /> : null}
  </View>;
}

function Note({ node }: { node: BrainNode }) {
  const n = useGet<{ text: string }>(`/me/notes/${encodeURIComponent(node.id)}`); const [text, setText] = useState<string | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const save = async () => {
    setBusy(true);
    try { await call('PUT', `/me/notes/${encodeURIComponent(node.id)}`, { text }); await n.load(); setText(null); show('Saved'); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  if (!n.d) return <LoadState loading={!n.err} err={n.err} onRetry={n.load} />;
  return <View style={{ marginTop: S.sm }}><Field label={$t("app.components.BrainNodes.note", "Private note (only you can read it)")} value={text ?? n.d.text} onChangeText={setText} maxLength={2000} multiline />
    <Btn small title={$t("app.components.BrainNodes.save", "Save note")} disabled={busy || text === null || text === n.d.text} onPress={save} />{toast}</View>;
}
