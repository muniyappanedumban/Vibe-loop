// R167-01 VibeID (tab vibeloop7): one Glow identity card (GET /me/vibe-id, /vibe-id/{id}); who sees each part (PUT /me/vibe-id); a 24-hour verify code (POST /me/vibe-id/link).
// features.vibeId (strict OFF) and the person's own off, both asked by the server. Seals come from trust.py: none shown = no seal, never "unverified".
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { Mo } from '../lib/motionKit';
import { Btn, Card, Chip, Header, LoadState, Screen } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { S, T } from '../theme/tokens';
import { vibeIdOn } from '../lib/vibeModules';
export { vibeIdOn };

type Who = 'everyone' | 'friends' | 'nobody';
type IdCard = { id: string; name: string; handle: string; shortId: string | null; interests: string[]; seals: { type: string }[]; show?: Record<string, Who> };
const PARTS = ['shortId', 'interests', 'seals'] as const;
const WHO: Who[] = ['everyone', 'friends', 'nobody'];

export function VibeId({ route }: any) {
  const on = useConfig(s => vibeIdOn(s.cfg.features)); const id: string | undefined = route?.params?.id;
  const [d, setD] = useState<IdCard | null>(null); const [err, setErr] = useState<string | null>(null); const [code, setCode] = useState<string | null>(null);
  const load = () => { if (!online()) return; setErr(null); call<IdCard>('GET', id ? `/vibe-id/${encodeURIComponent(id)}` : '/me/vibe-id').then(setD).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(() => { if (on) load(); }, [on, id]);
  const set = (part: string, who: Who) => call<IdCard>('PUT', '/me/vibe-id', { [part]: who }).then(setD).catch(e => setErr(e?.message ?? 'Could not save'));
  const link = () => call<{ code: string }>('POST', '/me/vibe-id/link').then(r => setCode(r.code)).catch(e => setErr(e?.message ?? 'Could not make a code'));
  return <Screen onRefresh={on && online() ? async () => load() : undefined}>
    <Header title={$t("app.screens.VibeId.title", "VibeID")} sub={$t("app.screens.VibeId.sub", "Your identity in one card")} />
    {!on ? <OffNote text={$t("app.screens.VibeId.off", "VibeID isn't available right now.")} of={['vibeId']} /> : <LoadState offline={!online()} loading={!d && !err} err={d ? null : err} onRetry={load} />}
    {on && d ? <Mo motionKey="glow.interest_chips" trigger={d.id}><Card>
      <Text style={T.h2}>{d.name}</Text><Text style={T.small}>@{d.handle.replace(/^@/, '')}{d.shortId ? ` · ${d.shortId}` : ''}</Text>
      {d.seals.length ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.VibeId.seals", "Seals")}: {d.seals.map(x => x.type).join(', ')}</Text> : null}
      {d.interests.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>{d.interests.map(i => <Chip key={i} label={i} />)}</View> : null}
    </Card></Mo> : null}
    {on && d?.show ? PARTS.map(p => <View key={p} style={{ marginTop: S.md }}>
      <Text style={T.tiny}>{p === 'shortId' ? $t("app.screens.VibeId.part_short_id", "Short ID") : p === 'interests' ? $t("app.screens.VibeId.part_interests", "Interests") : $t("app.screens.VibeId.seals", "Seals")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{WHO.map(w => <Chip key={w} label={w === 'everyone' ? $t("app.screens.VibeId.everyone", "Everyone") : w === 'friends' ? $t("app.screens.VibeId.friends", "Friends") : $t("app.screens.VibeId.nobody", "Nobody")} active={d.show?.[p] === w} onPress={() => set(p, w)} />)}</View>
    </View>) : null}
    {on && d?.show ? <Text style={[T.small, { marginTop: S.lg }]}>{$t("app.screens.VibeId.code_who", "A verify code shows your seals to whoever scans it")}</Text> : null}
    {on && d?.show ? <Btn title={$t("app.screens.VibeId.make_code", "Make a verify code")} onPress={link} style={{ marginTop: S.lg }} /> : null}
    {code ? <Text selectable style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.VibeId.code_note", "Ends in 24 hours")}: {code}</Text> : null}
    {d && err ? <Text style={T.small}>{err}</Text> : null}
  </Screen>;
}
