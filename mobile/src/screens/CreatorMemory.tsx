// What worked and what didn't (backend/app/routes_creator_tools.py, switches creatorTools and creatorMemory, OFF): your own notes, only for you. "Never again" ones come back when a new idea looks like them.
import { t as $t, useConfig } from '../lib/config';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Screen, ToggleRow, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useGet } from '../lib/useGet';

type Memo = { id: string; kind: 'worked' | 'failed'; text: string; reason: string; neverRepeat: boolean };
const K = 'app.screens.CreatorMemory.';
export function CreatorMemory() {
  const { d, setD, err, load } = useGet<{ items: Memo[] }>('/me/creator-memory'); const [kind, setKind] = useState<'worked' | 'failed'>('worked'); const [text, setText] = useState(''); const [reason, setReason] = useState(''); const [never, setNever] = useState(false);
  const [sure, setSure] = useState<string | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const act = async (run: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await run(); } catch (e: any) { show(e?.message ?? $t(K + 'wrong', 'Something went wrong'), 'err'); } finally { setBusy(false); } };
  const add = () => act(async () => { const x = await call<Memo>('POST', '/me/creator-memory', { kind, text, reason, neverRepeat: kind === 'failed' && never }); setD({ items: [x, ...(d?.items ?? [])] }); setText(''); setReason(''); setNever(false); show($t(K + 'saved', 'Saved')); });
  const ok = text.trim().length >= 5 && (kind === 'worked' || reason.trim().length >= 5);
  return <View style={{ flex: 1 }}><Screen><Header title={$t(K + 'title', 'What worked for me')} sub={$t(K + 'sub', 'Your own notes. Only you see them')} />
    {!d ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
      <Card style={{ marginBottom: S.md }}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.sm }}><Chip label={$t(K + 'worked', 'It worked')} active={kind === 'worked'} onPress={() => setKind('worked')} /><Chip label={$t(K + 'failed', "It didn't work")} active={kind === 'failed'} onPress={() => setKind('failed')} /></View>
        <Field label={$t(K + 'what', 'What did you try?')} value={text} onChangeText={setText} multiline maxLength={500} />
        <Field label={kind === 'failed' ? $t(K + 'why_not', "Why didn't it work?") : $t(K + 'why', 'Why did it work? (optional)')} value={reason} onChangeText={setReason} multiline maxLength={500} />
        {kind === 'failed' ? <ToggleRow label={$t(K + 'never', 'Warn me if I try it again')} value={never} onChange={setNever} /> : null}
        <Btn small icon="check" title={$t(K + 'save', 'Save')} disabled={!ok || busy} onPress={add} style={{ alignSelf: 'flex-start', marginTop: S.sm }} /></Card>
      {d.items.length ? d.items.map(m => <Card key={m.id} style={{ marginBottom: S.sm }}><Text style={T.small}>{m.kind === 'worked' ? $t(K + 'worked', 'It worked') : $t(K + 'failed', "It didn't work")}{m.neverRepeat ? ` · ${$t(K + 'warns', 'warns me')}` : ''}</Text><Text style={T.body}>{m.text}</Text>{m.reason ? <Text style={T.small}>{m.reason}</Text> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>{sure === m.id ? <><Btn small kind="danger" disabled={busy} title={$t(K + 'delete', 'Delete')} onPress={() => act(async () => { await call('DELETE', `/me/creator-memory/${m.id}`); setD({ items: d.items.filter(x => x.id !== m.id) }); setSure(null); })} /><Btn small kind="ghost" title={$t(K + 'keep', 'Keep')} onPress={() => setSure(null)} /></>
          : <Btn small kind="ghost" icon="trash" title={$t(K + 'delete', 'Delete')} onPress={() => setSure(m.id)} />}</View></Card>) : <Text style={T.small}>{$t(K + 'none', 'Nothing here yet.')}</Text>}</>}
  </Screen>{toast}</View>;
}
/** On Edit post: marks one as a try-out. It then can't be boosted or sold early (monetize_eligibility.post_monetizable). */
export function TryOutCard({ postId, say }: { postId: string; say: (m: string, kind?: 'err') => void }) {
  const on = useConfig(s => (s.cfg.features as any).creatorTools === true && (s.cfg.features as any).creatorMemory === true); const { d, setD } = useGet<{ items: string[] }>(on ? '/me/experimental' : null);
  if (!on || !d) return null; const is = d.items.includes(postId);
  return <Card style={{ marginTop: S.md }}><ToggleRow label={$t(K + 'try_out', 'This is a try-out')} value={is} onChange={v => { call('PUT', `/posts/${encodeURIComponent(postId)}/experimental`, { on: v }).then(() => setD({ items: v ? [...d.items, postId] : d.items.filter(x => x !== postId) })).catch(e => say(e?.message ?? $t(K + 'wrong', 'Something went wrong'), 'err')); }} />
    <Text style={T.small}>{$t(K + 'try_out_sub', "While this is on, the post can't be boosted or sold early.")}</Text></Card>;
}
