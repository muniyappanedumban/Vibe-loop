// R167-08 VibeCapsule, Glow part (tab vibeloop7): capsules to myself and on my own Drop (GET/POST /vibe-capsules). A capsule into a chat is a planned
// message (tab vibeloop2's chat). features.vibeCapsule (strict OFF), Time Capsules' own switch and my own off, asked by the server.
import React, { useEffect, useState } from 'react';
import { Text, TextInput } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { Mo } from '../lib/motionKit';
import { Btn, Header, LoadState, Row, Screen } from '../components/UI';
import { S, T } from '../theme/tokens';
import { vibeCapsuleOn } from '../lib/vibeModules';

type Cap = { id: string; title: string; unlockAt: number; sealed: boolean; text: string | null; postId?: string | null };
const WEEK = 7 * 86_400_000;

export function VibeCapsules({ route }: any) {
  const on = useConfig(s => vibeCapsuleOn(s.cfg.features)); const postId: string | undefined = route?.params?.postId;
  const [d, setD] = useState<Cap[] | null>(null); const [err, setErr] = useState<string | null>(null); const [title, setTitle] = useState(''); const [text, setText] = useState('');
  const load = () => { if (!online()) return; setErr(null); call<{ items: Cap[] }>('GET', '/vibe-capsules').then(r => setD(r.items)).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(() => { if (on) load(); }, [on]);
  const make = () => call('POST', '/vibe-capsules', { title, text, unlockAt: Date.now() + WEEK, ...(postId ? { postId } : {}) }).then(() => { setTitle(''); setText(''); load(); }).catch(e => setErr(e?.message ?? 'Could not save'));
  return <Screen onRefresh={on && online() ? async () => load() : undefined}>
    <Header title={$t("app.screens.VibeCapsules.title", "Capsules")} sub={postId ? $t("app.screens.VibeCapsules.sub_drop", "Opens on your Drop in a week") : $t("app.screens.VibeCapsules.sub", "Words for your future self")} />
    {!on ? <Text style={T.small}>{$t("app.screens.VibeCapsules.off", "Capsules aren't available right now.")}</Text> : <LoadState offline={!online()} loading={!d && !err} err={d ? null : err} onRetry={load} />}
    {on ? <>
      <TextInput value={title} onChangeText={setTitle} maxLength={80} placeholder={$t("app.screens.VibeCapsules.title_ph", "Title")} style={[T.body, { marginTop: S.md }]} />
      <TextInput value={text} onChangeText={setText} maxLength={5000} multiline placeholder={$t("app.screens.VibeCapsules.text_ph", "What should it say?")} style={[T.body, { marginTop: S.sm }]} />
      <Btn title={$t("app.screens.VibeCapsules.seal", "Seal for a week")} disabled={!title.trim() || !text.trim()} onPress={make} style={{ marginTop: S.sm }} />
    </> : null}
    {on && d ? d.map(c => <Mo key={c.id} motionKey="glow.interest_chips" trigger={c.sealed}><Row icon="library" title={c.title} sub={c.sealed ? new Date(c.unlockAt).toLocaleDateString() : (c.text ?? '')} /></Mo>) : null}
    {d && err ? <Text style={T.small}>{err}</Text> : null}
  </Screen>;
}
