// Loops that take new members, and the offers waiting for me (features.loopExtras, OFF).
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Field, Header, LoadState, Screen, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { LoopOffers, useLoopExtras } from '../components/LoopOffers';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { useGet } from '../lib/useGet';
import { count } from '../lib/plural';

type Open = { id: string; title: string; theme?: string; owner: string | null; room: number };
export function OpenLoops({ navigation }: any) {
  const on = useLoopExtras(); const [theme, setTheme] = useState(''); const [ask, setAsk] = useState<string | null>(null); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false); const [sent, setSent] = useState<string[]>([]);
  const { d, err, load } = useGet<{ items: Open[] }>(on ? '/loops-open' : null); const kudos = useGet<{ points: number }>(on ? '/me/loop-kudos' : null); const { toast, show } = useToast();
  if (!on) return <Screen><Header title={$t("app.screens.OpenLoops.title", "Open Loops")} /><OffNote text={$t("app.screens.OpenLoops.off", "This isn't switched on right now.")} of={['loopExtras']} /></Screen>;
  const items = (d?.items ?? []).filter(x => (x.theme ?? '').toLowerCase().includes(theme.trim().toLowerCase()));
  const send = async (id: string) => {
    setBusy(true);
    try { await call('POST', `/loops/${encodeURIComponent(id)}/join-requests`, { note }); setSent(x => [...x, id]); setAsk(null); setNote(''); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    <Header title={$t("app.screens.OpenLoops.title", "Open Loops")} sub={kudos.d?.points ? `${kudos.d.points} kudos from creators` : $t("app.screens.OpenLoops.sub", "Help creators test before they post")} />
    <LoopOffers onJoin={id => navigation.navigate('LoopDetail', { id })} />
    <Field label={$t("app.screens.OpenLoops.theme", "Theme")} value={theme} onChangeText={setTheme} maxLength={40} placeholder={$t("app.screens.OpenLoops.theme_eg", "comedy, food, travel")} />
    {items.map(x => <Card key={x.id} style={{ marginTop: S.md }}>
      <Text style={T.h3}>{x.title}</Text><Text style={[T.small, { marginVertical: S.sm }]}>{[x.owner, x.theme, count(x.room, $t("app.screens.OpenLoops.place_left_one", "place left"), $t("app.screens.OpenLoops.place_left_other", "places left"))].filter(Boolean).join(' · ')}</Text>
      {sent.includes(x.id) ? <Text style={T.small}>{$t("app.screens.OpenLoops.sent", "Request sent. The creator decides.")}</Text>
        : ask === x.id ? <View><Field label={$t("app.screens.OpenLoops.note", "Note to the creator (optional)")} value={note} onChangeText={setNote} maxLength={200} multiline />
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small title={$t("app.screens.OpenLoops.send", "Send request")} disabled={busy} onPress={() => send(x.id)} /><Btn small kind="ghost" title={$t("app.screens.OpenLoops.cancel", "Cancel")} onPress={() => setAsk(null)} /></View></View>
        : <Btn small kind="ghost" title={$t("app.screens.OpenLoops.ask", "Ask to join")} onPress={() => { setAsk(x.id); setNote(''); }} />}</Card>)}
    {!items.length ? <LoadState loading={!d && !err} err={err} onRetry={load} empty={d ? (theme.trim() ? $t("app.screens.OpenLoops.none_theme", "No open Loops with this theme.") : $t("app.screens.OpenLoops.none", "No Loops take new members right now.")) : null} /> : null}
  </Screen>{toast}</View>;
}
