// Near me (owner 13 Dec 2026; server switch travelSuggest, OFF): add a missing place where the middle of the map is, or tell staff of a mistake
// on a place. It goes to the staff desk only; nothing shows on the map until staff accept it, and the page says so.
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field } from './UI';
import { call } from '../lib/api';
import { addReady, fixReady, SuggestKind } from '../lib/cityMap';

type At = { lat: number; lng: number };
const SENT = () => $t('app.components.PlaceSuggest.sent', 'Sent to our team. It shows on the map after they check it.');

export function AddPlace({ side, kinds, at, where }: { side: string; kinds: SuggestKind[]; at: At; /** instead of "Move the map …" */ where?: string }) {
  const [open, setOpen] = useState(false); const [name, setName] = useState(''); const [kind, setKind] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const send = () => { if (busy || !addReady(name, kind)) return; setBusy(true); setMsg(null);
    call('POST', `/travel/map/suggest?side=${side}`, { what: 'add', name: name.trim(), kind, lat: at.lat, lng: at.lng })
      .then(() => { setMsg(SENT()); setName(''); setKind(''); setOpen(false); }).catch(e => setMsg(e?.message ?? 'Not sent. Please try again.')).finally(() => setBusy(false)); };
  if (!open) return <View style={{ marginTop: S.sm }}><Btn small kind="ghost" icon="plus" style={{ alignSelf: 'flex-start' }} title={$t('app.components.PlaceSuggest.add', 'Add a missing place')} onPress={() => { setOpen(true); setMsg(null); }} />
    {msg ? <Text style={[T.small, { marginTop: 6 }]} accessibilityLiveRegion="polite">{msg}</Text> : null}</View>;
  return <Card style={{ marginTop: S.sm }}>
    <Text style={T.h3}>{$t('app.components.PlaceSuggest.add', 'Add a missing place')}</Text>
    <Text style={[T.small, { marginBottom: S.sm }]}>{where ?? $t('app.components.PlaceSuggest.where', 'Move the map so the place is in the middle, then fill this in.')}</Text>
    <Field placeholder={$t('app.components.PlaceSuggest.name', 'Name of the place')} value={name} onChangeText={setName} maxLength={120} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>{kinds.map(k => <Chip key={k.kind} label={k.name} active={kind === k.kind} onPress={() => setKind(k.kind)} />)}</View>
    {msg ? <Text style={[T.small, { marginTop: 6 }]} accessibilityLiveRegion="polite">{msg}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}><Btn small title={busy ? '…' : $t('app.components.PlaceSuggest.send', 'Send')} disabled={busy || !addReady(name, kind)} onPress={send} />
      <Btn small kind="ghost" title={$t('app.components.PlaceSuggest.cancel', 'Cancel')} onPress={() => setOpen(false)} /></View>
  </Card>;
}

export function ReportPlace({ side, place }: { side: string; place: { id: string; lat: number; lng: number } }) {
  const [open, setOpen] = useState(false); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const send = () => { if (busy || !fixReady(note)) return; setBusy(true); setMsg(null);
    call('POST', `/travel/map/suggest?side=${side}`, { what: 'fix', placeId: place.id, lat: place.lat, lng: place.lng, note: note.trim() })
      .then(() => { setMsg($t('app.components.PlaceSuggest.fix_sent', 'Sent to our team. Thank you.')); setNote(''); setOpen(false); }).catch(e => setMsg(e?.message ?? 'Not sent. Please try again.')).finally(() => setBusy(false)); };
  return <View style={{ marginTop: S.sm }}>
    {open ? <><Field placeholder={$t('app.components.PlaceSuggest.wrong', 'What is wrong? (closed, moved, wrong name)')} value={note} onChangeText={setNote} maxLength={300} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}><Btn small title={busy ? '…' : $t('app.components.PlaceSuggest.send', 'Send')} disabled={busy || !fixReady(note)} onPress={send} />
        <Btn small kind="ghost" title={$t('app.components.PlaceSuggest.cancel', 'Cancel')} onPress={() => setOpen(false)} /></View></>
      : <Btn small kind="ghost" icon="flag" style={{ alignSelf: 'flex-start' }} title={$t('app.components.PlaceSuggest.fix', 'Report a mistake')} onPress={() => { setOpen(true); setMsg(null); }} />}
    {msg ? <Text style={[T.small, { marginTop: 6 }]} accessibilityLiveRegion="polite">{msg}</Text> : null}
  </View>;
}
