// The avatar maker's ready 3D people (features.avatarPeople, OFF; needs avatarMaker): choose one, choose the colour behind, use it as the Glow or Hush photo.
// Which are offered and which stands first is the admin's choice; the pictures come from our server and the finished photo is made there (backend/app/avatar_maker.py).
import React, { useEffect, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { call, useSession } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { personSays } from '../lib/avatarPeople';
import { BG } from '../lib/avatarSpec';
import { C, S, T } from '../theme/tokens';
import { Swatches } from './Swatches';
import { Btn, Card } from './UI';

const K = 'app.components.AvatarPeople.';
type One = { id: string; image: string };
export function AvatarPeople({ onUse }: { onUse: (field: 'avatar_social' | 'avatar_chat', url: string) => void }) {
  const maker = useSwitch('avatarMaker'), people = useSwitch('avatarPeople'), on = maker && people; const server = useSession(s => s.apiUrl);
  const [open, setOpen] = useState(false), [list, setList] = useState<One[] | null>(null), [who, setWho] = useState<string | null>(null), [bg, setBg] = useState(0), [busy, setBusy] = useState(false), [err, setErr] = useState<string | null>(null), [turn, setTurn] = useState(0);
  useEffect(() => { if (!on || !open) return; let live = true; setErr(null);
    call<{ people: One[] }>('GET', '/me/avatar-maker/people').then(r => { if (live) { setList(r.people); setWho(w => (r.people.some(p => p.id === w) ? w : r.people[0]?.id ?? null)); } }).catch(e => { if (live) setErr(e.message); });
    return () => { live = false; }; }, [on, open, turn]);
  if (!on) return null;
  if (!open) return <Btn small kind="ghost" icon="user" title={$t(K + 'choose', 'Choose a 3D person')} onPress={() => setOpen(true)} style={{ marginTop: S.sm }} />;
  const src = (p: One) => ({ uri: server.replace(/\/$/, '') + p.image }), one = list?.find(p => p.id === who);
  const use = (field: 'avatar_social' | 'avatar_chat') => { if (busy || !one) return; setBusy(true); setErr(null);
    call<{ url: string }>('POST', '/me/avatar-maker/person', { person: one.id, bg }).then(r => onUse(field, r.url)).catch(e => setErr(e.message)).finally(() => setBusy(false)); };
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.h3} accessibilityRole="header">{$t(K + 'title', '3D people')}</Text>
    <Text style={T.small}>{$t(K + 'about', 'Made-up people, drawn in 3D. Nobody here is real.')}</Text>
    {one ? <View style={{ alignItems: 'center', marginVertical: S.sm }}><Image source={src(one)} style={{ width: 160, height: 160, borderRadius: 80, backgroundColor: BG[bg] }} accessibilityLabel={personSays(one.id)} /></View> : null}
    {err ? <View style={{ gap: S.xs }}><Text style={[T.small, { color: C.danger }]} accessibilityLiveRegion="polite">{err}</Text>{list ? null : <Btn small kind="ghost" title={$t(K + 'again', 'Try again')} onPress={() => setTurn(n => n + 1)} />}</View> : !list ? <Text style={T.small}>{$t(K + 'loading', 'Loading…')}</Text> : !list.length ? <Text style={T.small}>{$t(K + 'none', 'There are no 3D people to choose right now.')}</Text> : null}
    {list?.length ? <>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: S.sm }}>{list.map(p => <Pressable key={p.id} onPress={() => setWho(p.id)} accessibilityRole="button" accessibilityState={{ selected: p.id === who }} accessibilityLabel={personSays(p.id)}
        style={{ borderRadius: 34, borderWidth: 3, borderColor: p.id === who ? C.ink : 'transparent', padding: 1 }}><Image source={src(p)} style={{ width: 58, height: 58, borderRadius: 29, backgroundColor: BG[bg] }} /></Pressable>)}</View>
      <Text style={T.small}>{$t('app.components.AvatarMaker.background', 'Background')}</Text><Swatches list={BG} value={bg} onPick={setBg} label={$t('app.components.AvatarMaker.background', 'Background')} />
    </> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
      <Btn small title={$t('app.components.AvatarMaker.use_glow', 'Use as Glow photo')} disabled={busy || !one} onPress={() => use('avatar_social')} />
      <Btn small title={$t('app.components.AvatarMaker.use_hush', 'Use as Hush photo')} disabled={busy || !one} onPress={() => use('avatar_chat')} />
      <Btn small kind="ghost" title={$t('app.components.AvatarMaker.close', 'Close')} onPress={() => setOpen(false)} />
    </View>
  </Card>;
}
