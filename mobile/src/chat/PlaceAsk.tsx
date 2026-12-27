// Send a place or a way in a chat (server: card kinds "place" and "way"; switches placeDrop, placeWay). The places are picked by hand; where the person is, is not asked here.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { LocationPicker, type PickedPlace } from '../components/LocationPicker';
import { t as $t } from '../lib/config';
import type { Goal } from '../lib/openMapApp';
import { S } from '../theme/tokens';
import { tok } from './smart';
import { CBtn, CCard, ct } from './ui';

const K = 'app.chat.PlaceAsk.';
export function PlaceAsk({ one, send, onClose, show }: { /** a single place may be sent too */ one: boolean; send: (text: string) => Promise<unknown>; onClose: () => void; show: (m: string, err?: boolean) => void }) {
  const [ask, setAsk] = useState<'place' | 'from' | 'to' | null>(null), [from, setFrom] = useState<Goal | null>(null), [to, setTo] = useState<Goal | null>(null), [busy, setBusy] = useState(false);
  const out = async (text: string) => { if (busy) return; setBusy(true); try { await send(text); onClose(); } catch (e: any) { show(e.message, true); } finally { setBusy(false); } };
  const got = (p: PickedPlace | null) => {
    const k = ask; setAsk(null); if (!p) { if (k === 'from') setFrom(null); if (k === 'to') setTo(null); return; }
    if (p.lat == null || p.lng == null) return show($t(K + 'no_point', "This place isn't on the map. Choose one from the list."), true);
    const g = { lat: p.lat, lng: p.lng, name: p.place }; if (k === 'from') setFrom(g); else if (k === 'to') setTo(g); else void out(tok.place(g.lat, g.lng, g.name));
  };
  const now = ask === 'from' ? from : ask === 'to' ? to : null;
  return <CCard style={{ gap: S.sm, marginBottom: S.sm }}>
    <Text style={ct.h3}>{$t(K + 'title', 'Send a place or a way')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      {one ? <CBtn small kind="ghost" title={$t(K + 'one', 'One place')} disabled={busy} onPress={() => setAsk('place')} /> : null}
      <CBtn small kind="ghost" title={from ? $t(K + 'from_p', 'From {p}').replace('{p}', from.name ?? '') : $t(K + 'from', 'Way: where does it begin?')} disabled={busy} onPress={() => setAsk('from')} />
      <CBtn small kind="ghost" title={to ? $t(K + 'to_p', 'To {p}').replace('{p}', to.name ?? '') : $t(K + 'to', 'Where does it end?')} disabled={busy} onPress={() => setAsk('to')} />
    </View>
    <Text style={ct.small}>{$t(K + 'why', 'Only this chat gets the places you choose. Where you are now is not sent.')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{from && to ? <CBtn small title={$t(K + 'send', 'Send the way')} disabled={busy} onPress={() => out(tok.way(from, to))} /> : null}
      <CBtn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={onClose} /></View>
    {ask ? <LocationPicker visible exact current={now ? { place: now.name ?? '', lat: now.lat, lng: now.lng, approximate: false } : null} onClose={() => setAsk(null)} onPick={got} /> : null}
  </CCard>;
}
