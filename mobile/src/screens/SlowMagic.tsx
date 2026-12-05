/* Slow Magic (tab vibeloop6, gap L1107): one part of your own video Drop plays in slow motion; the rest as filmed.
   PUT/DELETE /posts/{id}/slow-magic. features.slowMagic, strict OFF. Taking it off always works. */
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { FACTORS, slowMagicOn, slowSpan } from '../lib/greenScreen';
import { Btn, Card, Chip, Field, Header, Screen } from '../components/UI';
import { C, S, T } from '../theme/tokens';

export function SlowMagic({ route }: any) {
  const on = useConfig(s => slowMagicOn(s.cfg.features)); const pid: string = route?.params?.id;
  const [start, setStart] = useState('1'); const [end, setEnd] = useState('3'); const [factor, setFactor] = useState<number>(0.5); const [ramp, setRamp] = useState(false);
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const run = (method: 'PUT' | 'DELETE') => {
    if (!online()) return; setMsg(null);
    const span = method === 'PUT' ? slowSpan(start, end) : null;
    if (typeof span === 'string') return setMsg({ ok: false, t: span });
    setBusy(true);
    call<any>(method, `/posts/${pid}/slow-magic`, method === 'PUT' ? { ...span, factor, ramp } : undefined)
      .then(r => setMsg({ ok: true, t: method === 'PUT' ? $t("app.screens.SlowMagic.queued", "Your video is being made with the slow part. It updates in a few minutes.")
        : r?.pending ? $t("app.screens.SlowMagic.pending", "Removed. The video changes when videos can be made again.") : r?.removed ? $t("app.screens.SlowMagic.removed", "Back to normal speed.") : $t("app.screens.SlowMagic.none", "This video has no slow part.") }))
      .catch((e: any) => setMsg({ ok: false, t: e?.message ?? $t("app.screens.SlowMagic.not_saved", "Not saved. Try again.") })).finally(() => setBusy(false));
  };
  return <Screen>
    <Header title={$t("app.screens.SlowMagic.title", "Slow Magic")} sub={$t("app.screens.SlowMagic.sub", "Slow down one moment of your video")} />
    {!on ? <Text style={T.small}>{$t("app.screens.SlowMagic.off", "Slow Magic isn't available right now.")}</Text> : <Card>
      <View style={{ flexDirection: 'row', gap: S.sm }}>
        <View style={{ flex: 1 }}><Field label={$t("app.screens.SlowMagic.from", "From (seconds)")} value={start} onChangeText={setStart} keyboardType="decimal-pad" /></View>
        <View style={{ flex: 1 }}><Field label={$t("app.screens.SlowMagic.to", "To (seconds)")} value={end} onChangeText={setEnd} keyboardType="decimal-pad" /></View>
      </View>
      <Text style={[T.h3, { marginTop: S.md }]}>{$t("app.screens.SlowMagic.how_slow", "Speed")}</Text>
      <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.sm }}>
        {FACTORS.map(f => <Chip key={f} label={f === 0.5 ? $t("app.screens.SlowMagic.half", "Half speed") : f === 0.25 ? $t("app.screens.SlowMagic.quarter", "Quarter speed") : `${f}x ${$t("app.screens.SlowMagic.faster", "faster")}`} active={factor === f} onPress={() => setFactor(f)} />)}
      </View>
      <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.sm }}>
        <Chip label={$t("app.screens.SlowMagic.ramp", "Ease in and out")} active={ramp} onPress={() => setRamp(r => !r)} />
      </View>
      <Btn title={$t("app.screens.SlowMagic.apply", "Apply")} onPress={() => run('PUT')} disabled={busy} style={{ marginTop: S.md }} />
      <Btn title={$t("app.screens.SlowMagic.remove", "Remove slow part")} kind="ghost" onPress={() => run('DELETE')} disabled={busy} style={{ marginTop: S.sm }} />
      {msg ? <Text accessibilityRole={msg.ok ? undefined : 'alert'} style={[T.small, { marginTop: S.sm, color: msg.ok ? C.ink : C.danger }]}>{msg.t}</Text> : null}
    </Card>}
  </Screen>;
}
