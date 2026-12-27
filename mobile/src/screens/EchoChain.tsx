// R167-09 VibeEcho (tab vibeloop7): an Echo with the Echoes it answers and the replies under it (GET /echoes/{id}/chain). Replying is POST /echoes/{id}/replies
// with an uploaded voice clip, the same as any Echo. features.vibeEcho (strict OFF) and my own off, asked by the server.
import { withParams } from '../components/RouteGuard';
import { inkOn } from '../lib/contrast';
import React, { useEffect, useState } from 'react';
import { Platform, Pressable, Text, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { Mo } from '../lib/motionKit';
import { Header, LoadState, Row, Screen, useToast } from '../components/UI';
import { C, S, T } from '../theme/tokens';
import { vibeEchoOn } from '../lib/vibeModules';
import { uploadMedia } from '../lib/uploads';
import { useVoiceRecorder, VoicePlayer } from '../chat/VoiceNote';
import { absUrl } from '../chat/media';

type Echo = { id: string; postId: string; user: { name: string } | null; durationSec: number; at: number; url: string };
type Chain = { echo: Echo; answers: Echo[]; replies: Echo[] };

function EchoChainPage({ route, navigation }: any) {
  const on = useConfig(s => vibeEchoOn(s.cfg.features)); const id: string | undefined = route?.params?.id;
  const [d, setD] = useState<Chain | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { if (!online() || !id) return; setErr(null); call<Chain>('GET', `/echoes/${encodeURIComponent(id)}/chain`).then(setD).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(() => { if (on) load(); }, [on, id]);
  const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const rec = useVoiceRecorder(async f => {      // the same rules as any Echo: 10 seconds; the server checks them again
    if (f.durationSec > 10) return show($t("app.screens.EchoChain.too_long", "Echoes are up to 10 seconds"), 'err');
    setBusy(true);
    try { const up = await uploadMedia(f.uri, 'audio/m4a', `echo-${Date.now()}.m4a`); await call('POST', `/echoes/${encodeURIComponent(id!)}/replies`, { url: up.url, durationSec: Math.max(1, f.durationSec) }); show($t("app.screens.EchoChain.sent", "Reply posted")); load(); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  }, m => show(m, 'err'));
  const row = (e: Echo) => <View key={e.id}><Row icon="mic" title={e.user?.name ?? $t("app.screens.EchoChain.someone", "Someone")} sub={`${e.durationSec}s`} onPress={e.id === id ? undefined : () => navigation.push('EchoChain', { id: e.id })} />{e.url ? <VoicePlayer uri={absUrl(e.url)} me={false} durationSec={e.durationSec} /> : null}</View>;
  return <View style={{ flex: 1 }}><Screen onRefresh={on && online() ? async () => load() : undefined}>
    <Header title={$t("app.screens.EchoChain.title", "Echo chain")} sub={$t("app.screens.EchoChain.sub", "Voice reactions that answer each other")} />
    {!on ? <Text style={T.small}>{$t("app.screens.EchoChain.off", "Echo chains aren't available right now.")}</Text> : <LoadState offline={!online()} loading={!d && !err} err={d ? null : err} onRetry={load} />}
    {on && d ? <Mo motionKey="glow.interest_chips" trigger={d.replies.length}>
      {d.answers.map(row)}
      <Text style={[T.tiny, { marginTop: S.sm }]}>{$t("app.screens.EchoChain.this", "This Echo")}</Text>{row(d.echo)}
      {Platform.OS !== 'web' ? <Pressable onPressIn={rec.start} onPressOut={() => rec.stop(true)} disabled={busy} accessibilityRole="button" accessibilityLabel={$t("app.screens.EchoChain.hold", "Hold to record your reply")}
        style={{ minHeight: 44, borderRadius: 22, marginTop: S.sm, backgroundColor: rec.on ? C.danger : C.violet, alignItems: 'center', justifyContent: 'center', opacity: busy ? 0.6 : 1 }}>
        <Text style={{ color: inkOn(rec.on ? C.danger : C.violet), fontWeight: '700' }}>{busy ? $t("app.screens.EchoChain.posting", "Posting…") : rec.on ? $t("app.screens.EchoChain.release", "Release to post") : $t("app.screens.EchoChain.answer", "Hold to answer")}</Text></Pressable> : <Text style={T.small}>{$t("app.screens.EchoChain.in_app", "Record a reply in the phone app")}</Text>}
      <Text style={[T.tiny, { marginTop: S.sm }]}>{$t("app.screens.EchoChain.replies", "Replies")}</Text>{d.replies.length ? d.replies.map(row) : <Text style={[T.small, { marginTop: S.xs }]}>{$t("app.screens.EchoChain.no_replies", "No replies yet. Answer this Echo with your own.")}</Text>}
    </Mo> : null}
  </Screen>{toast}</View>;
}
export const EchoChain = withParams(EchoChainPage, ['id'], 'Echo chain');
