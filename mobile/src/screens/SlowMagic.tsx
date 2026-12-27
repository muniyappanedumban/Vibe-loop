/* Slow Magic (tab vibeloop6, gap L1107): one part of your own video Drop plays in slow motion; the rest as filmed.
   PUT/DELETE /posts/{id}/slow-magic. features.slowMagic, strict OFF. Taking it off always works. */
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { SpeedLine } from '../components/engines/SpeedLine';
import type { Curve } from '../lib/speedCurve';
import { FACTORS, slowMagicOn, slowSpan } from '../lib/greenScreen';
import { Btn, Card, Chip, Field, Header, Screen } from '../components/UI';
import { C, S, T } from '../theme/tokens';

export function SlowMagic({ route }: any) {
  const on = useConfig(s => slowMagicOn(s.cfg.features)); const pid: string = route?.params?.id;
  const loopOn = useConfig(s => (s.cfg.features as any)?.loopMagic === true);   // L948 Loop Magic on the same screen
  const [start, setStart] = useState('1'); const [end, setEnd] = useState('3'); const [factor, setFactor] = useState<number>(0.5); const [ramp, setRamp] = useState(false);
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const lineOn = useSwitch('speedCurve'); const [part, setPart] = useState(false);      // the whole video on a line, or one part as before
  const run = (method: 'PUT' | 'DELETE', curve?: Curve) => {
    if (!online()) return; setMsg(null);
    const span = curve ? { start: 0, end: 1 } : method === 'PUT' ? slowSpan(start, end) : null;
    if (typeof span === 'string') return setMsg({ ok: false, t: span });
    setBusy(true);
    call<any>(method, `/posts/${pid}/slow-magic`, curve ? { ...span, factor: 0.5, curve } : method === 'PUT' ? { ...span, factor, ramp } : undefined)
      .then(r => setMsg({ ok: true, t: method === 'PUT' ? $t("app.screens.SlowMagic.queued", "Your video is being made with the slow part. It updates in a few minutes.")
        : r?.pending ? $t("app.screens.SlowMagic.pending", "Removed. The video changes when videos can be made again.") : r?.removed ? $t("app.screens.SlowMagic.removed", "Back to normal speed.") : $t("app.screens.SlowMagic.none", "This video has no slow part.") }))
      .catch((e: any) => setMsg({ ok: false, t: e?.message ?? $t("app.screens.SlowMagic.not_saved", "Not saved. Try again.") })).finally(() => setBusy(false));
  };
  return <Screen>
    <Header title={$t("app.screens.SlowMagic.title", "Slow Magic")} sub={$t("app.screens.SlowMagic.sub", "Slow down one moment of your video")} />
    {!on ? <Text style={T.small}>{$t("app.screens.SlowMagic.off", "Slow Magic isn't available right now.")}</Text> : <Card>
      {lineOn ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}><Chip label={$t("app.screens.SlowMagic.by_line", "Speed curve")} active={!part} onPress={() => setPart(false)} /><Chip label={$t("app.screens.SlowMagic.by_part", "One part")} active={part} onPress={() => setPart(true)} /></View> : null}
      {lineOn && !part ? <SpeedLine busy={busy} onApply={c => run('PUT', c)} /> : <>
      <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.sm }}>
        <View style={{ flex: 1 }}><Field label={$t("app.screens.SlowMagic.from", "From (seconds)")} value={start} onChangeText={setStart} keyboardType="decimal-pad" /></View>
        <View style={{ flex: 1 }}><Field label={$t("app.screens.SlowMagic.to", "To (seconds)")} value={end} onChangeText={setEnd} keyboardType="decimal-pad" /></View>
      </View>
      <Text style={[T.h3, { marginTop: S.md }]}>{$t("app.screens.SlowMagic.how_slow", "Speed")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        {FACTORS.map(f => <Chip key={f} label={f === 0.5 ? $t("app.screens.SlowMagic.half", "Half speed") : f === 0.25 ? $t("app.screens.SlowMagic.quarter", "Quarter speed") : `${f}x ${$t("app.screens.SlowMagic.faster", "faster")}`} active={factor === f} onPress={() => setFactor(f)} />)}
      </View>
      <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.sm }}>
        <Chip label={$t("app.screens.SlowMagic.ramp", "Ease in and out")} active={ramp} onPress={() => setRamp(r => !r)} />
      </View>
      <Btn title={$t("app.screens.SlowMagic.apply", "Apply")} onPress={() => run('PUT')} disabled={busy} style={{ marginTop: S.md }} /></>}
      <Btn title={$t("app.screens.SlowMagic.remove", "Remove slow part")} kind="ghost" onPress={() => run('DELETE')} disabled={busy} style={{ marginTop: S.sm }} />
      {msg ? <Text accessibilityRole={msg.ok ? undefined : 'alert'} style={[T.small, { marginTop: S.sm, color: msg.ok ? C.ink : C.danger }]}>{msg.t}</Text> : null}
    </Card>}
    {loopOn ? <Card style={{ marginTop: S.md }}>
      <Text style={T.h3}>{$t("app.screens.SlowMagic.loop_title", "Seamless loop")}</Text>
      <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.SlowMagic.loop_how", "The start fades into the end, so the video plays round without a jump. It gets half a second shorter.")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        <Btn small title={$t("app.screens.SlowMagic.loop_apply", "Make it loop")} disabled={busy} onPress={() => { if (!online()) return; setBusy(true); setMsg(null); call('PUT', `/posts/${pid}/loop-magic`, { fade: 0.5 }).then(() => setMsg({ ok: true, t: $t("app.screens.SlowMagic.loop_queued", "Your video is being made to loop. It updates in a few minutes.") })).catch((e: any) => setMsg({ ok: false, t: e?.message ?? 'Not saved' })).finally(() => setBusy(false)); }} />
        <Btn small kind="ghost" title={$t("app.screens.SlowMagic.loop_remove", "Remove loop")} disabled={busy} onPress={() => { if (!online()) return; setBusy(true); setMsg(null); call<any>('DELETE', `/posts/${pid}/loop-magic`).then((r: any) => setMsg({ ok: true, t: r?.pending ? $t("app.screens.SlowMagic.pending", "Removed. The video changes when videos can be made again.") : $t("app.screens.SlowMagic.loop_removed", "Loop removed.") })).catch((e: any) => setMsg({ ok: false, t: e?.message ?? 'Not saved' })).finally(() => setBusy(false)); }} />
      </View>
    </Card> : null}
  </Screen>;
}
