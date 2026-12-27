// A task for RAJI in the person's own words (features.rajiOwnTasks, OFF; backend raji_parts.py). RAJI shows When, Then and And first; Start saves it through
// the routes that own tasks and rules. Reading a sentence stores nothing, and nothing is ever sent or paid by a task.
import React, { useState } from 'react';
import { View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { call } from '../lib/api';
import { Btn, Chip, Field } from './UI';
import { SpeakToSearch } from './SpeakToSearch';
import { Card, Text } from '../screens/rjiKit';
import { useSkyline } from '../theme/skylineHooks';
import { C, T } from '../theme/tokens';

const K = 'app.screens.RajiOwn.';
export type Got = { ok: boolean; say?: string; when?: string; then?: string; also?: string; start?: { method: 'POST' | 'PUT'; path: string; body: Record<string, unknown> } };
/** Only the two routes that own tasks and rules: anything else is refused here, whatever the answer says. */
export const mayStart = (g: Got | null): boolean => !!g?.ok && ((g.start?.method === 'POST' && g.start.path === '/rji/tasks') || (g.start?.method === 'PUT' && g.start.path === '/rji/rules'));

export function RajiOwnWords({ onStarted }: { onStarted: (rule: boolean) => void }) {
  const on = useConfig(x => (x.cfg.features as any).rajiOwnTasks === true && (x.cfg.features as any).rjiScheduling === true); const sky = useSkyline('glow'), k = { accent: sky?.c.accent ?? C.violet, ink: sky?.c.ink ?? C.ink, soft: sky?.c.inkSoft ?? C.inkSoft };
  const [text, setText] = useState(''), [got, setGot] = useState<Got | null>(null), [busy, setBusy] = useState(false), [err, setErr] = useState<string | null>(null);
  if (!on) return null;
  const run = (p: Promise<unknown>) => { setBusy(true); setErr(null); return p.catch(e => setErr(e?.message ?? $t(K + 'bad', 'That did not work. Try again.'))).finally(() => setBusy(false)); };
  const read = () => run(call<Got>('POST', '/rji/tasks/read', { text: text.trim() }).then(setGot));
  const start = () => run(call(got!.start!.method, got!.start!.path, got!.start!.body).then(() => { const rule = got!.start!.path === '/rji/rules'; setGot(null); setText(''); onStarted(rule); }));
  const eg = [$t(K + 'eg1', 'Every morning at 8, remind me to drink water'), $t(K + 'eg2', 'When someone comments “price”, tell me'), $t(K + 'eg3', 'On Friday at 6 pm, remind me to call Amma')];
  return <Card><Field label={$t(K + 'ask', 'Tell RAJI in your own words')} placeholder={eg[0]} value={text} onChangeText={v => { setText(v); setGot(null); }} multiline maxLength={400} />
    {!text ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>{eg.map(e => <Chip key={e} label={e} color={k.accent} onPress={() => setText(e)} />)}</View> : null}
    {got?.ok ? <View accessibilityLiveRegion="polite" style={{ gap: 10, marginVertical: 8 }}>{([[$t(K + 'when', 'When'), got.when], [$t(K + 'then', 'Then'), got.then], [$t(K + 'and', 'And'), got.also]] as const).map(([l, v]) =>
      <View key={l} style={{ flexDirection: 'row', gap: 12 }}><Text style={[T.small, { color: k.soft, width: 46 }]}>{l}</Text><Text style={[T.body, { color: k.ink, flex: 1 }]}>{v}</Text></View>)}</View> : null}
    {got && !got.ok ? <Text accessibilityLiveRegion="polite" style={[T.body, { color: k.ink, marginVertical: 8 }]}>{got.say}</Text> : null}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.pink, marginBottom: 8 }]}>{err}</Text> : null}
    <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
      {mayStart(got) ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Btn small title={$t(K + 'start', 'Start')} disabled={busy} onPress={start} /><Btn small kind="ghost" title={$t(K + 'change', 'Change the words')} disabled={busy} onPress={() => setGot(null)} /></View>
        : <Btn small title={$t(K + 'check', 'Check it')} disabled={busy || text.trim().length < 3} onPress={read} />}
      <SpeakToSearch say={{ label: $t(K + 'hold', 'Hold and speak'), max: 300 }} onWords={w => { setGot(null); setText(x => `${x}${x.trim() ? ' ' : ''}${w}`.slice(0, 400)); }} /></View></Card>;
}
