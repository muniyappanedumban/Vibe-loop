import { OffNote } from '../components/OffNote';
/* Green screen (tab vibeloop6, owner 5 Dec): on your own video Drop filmed in front of a plain green or blue background, pick
   one of your own pictures and the server puts it behind you (PUT /posts/{id}/green-screen). features.greenScreen, strict OFF.
   Taking it off (DELETE) always works. */
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { uploadMedia } from '../lib/uploads';
import { Btn, Card, Chip, Header, Screen } from '../components/UI';
import { C, S, T } from '../theme/tokens';

import { greenScreenOn, KEYS, STRENGTHS } from '../lib/greenScreen';

export function GreenScreen({ route, navigation }: any) {
  const on = useConfig(s => greenScreenOn(s.cfg.features)); const pid: string = route?.params?.id;
  const [key, setKey] = useState<typeof KEYS[number]>('green'); const [strength, setStrength] = useState<number>(4);
  const [bg, setBg] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const pick = async () => {
    setMsg(null);
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.85 }); if (r.canceled) return;
    const a = r.assets[0]; setBusy(true);
    try { setBg((await uploadMedia(a.uri, a.mimeType ?? 'image/jpeg', a.fileName ?? 'background.jpg')).url); }
    catch (e: any) { setMsg({ ok: false, t: e?.message ?? $t("app.screens.GreenScreen.upload_failed", "The picture didn't upload. Try again.") }); }
    finally { setBusy(false); }
  };
  const apply = () => {
    if (!bg || !online()) return; setBusy(true); setMsg(null);
    call('PUT', `/posts/${pid}/green-screen`, { background: bg, key, strength })
      .then(() => setMsg({ ok: true, t: $t("app.screens.GreenScreen.queued", "Your video is being made with the new background. It updates in a few minutes.") }))
      .catch((e: any) => setMsg({ ok: false, t: e?.message ?? $t("app.screens.GreenScreen.not_saved", "Not saved. Try again.") })).finally(() => setBusy(false));
  };
  const remove = () => {
    if (!online()) return; setBusy(true); setMsg(null);
    call<any>('DELETE', `/posts/${pid}/green-screen`)
      .then((r: any) => setMsg({ ok: true, t: r.pending ? $t("app.screens.GreenScreen.pending", "Removed. The video changes when videos can be made again.") : r.removed ? $t("app.screens.GreenScreen.removed", "Back to the video as you filmed it.") : $t("app.screens.GreenScreen.none", "This video has no background swap.") }))
      .catch((e: any) => setMsg({ ok: false, t: e?.message ?? $t("app.screens.GreenScreen.not_saved", "Not saved. Try again.") })).finally(() => setBusy(false));
  };
  return <Screen>
    <Header title={$t("app.screens.GreenScreen.title", "Green screen")} sub={$t("app.screens.GreenScreen.sub", "Put your own picture behind you")} />
    {!on ? <OffNote text={$t("app.screens.GreenScreen.off", "Green screen isn't available right now.")} /> : <Card>
      <Text style={T.small}>{$t("app.screens.GreenScreen.how", "Works best when you filmed in front of a plain green or blue wall or cloth, with even light.")}</Text>
      <Text style={[T.h3, { marginTop: S.md }]}>{$t("app.screens.GreenScreen.colour", "Background colour")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        {KEYS.map(k => <Chip key={k} label={k === 'green' ? $t("app.screens.GreenScreen.green", "Green") : $t("app.screens.GreenScreen.blue", "Blue")} active={key === k} onPress={() => setKey(k)} />)}
      </View>
      <Text style={[T.h3, { marginTop: S.md }]}>{$t("app.screens.GreenScreen.strength", "How much to take out")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        {STRENGTHS.map(n => <Chip key={n} label={String(n)} active={strength === n} onPress={() => setStrength(n)} />)}
      </View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>
        <Btn title={bg ? $t("app.screens.GreenScreen.change_picture", "Change picture") : $t("app.screens.GreenScreen.pick_picture", "Pick your picture")} kind="ghost" icon="image" onPress={pick} disabled={busy} />
        <Btn title={$t("app.screens.GreenScreen.apply", "Apply")} onPress={apply} disabled={busy || !bg} />
      </View>
      <Btn title={$t("app.screens.GreenScreen.remove", "Remove background swap")} kind="ghost" onPress={remove} disabled={busy} style={{ marginTop: S.sm }} />
      {msg ? <Text accessibilityRole={msg.ok ? undefined : 'alert'} style={[T.small, { marginTop: S.sm, color: msg.ok ? C.ink : C.danger }]}>{msg.t}</Text> : null}
    </Card>}
  </Screen>;
}
