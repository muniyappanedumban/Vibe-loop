// CAT10K M028 private chats: unlock prompt (shown when the server answers 423 for a locked chat) and PIN settings.
// Server: /me/private, /me/private/unlock, /me/private/lock. The unlock token lives in memory only (lib/api usePrivateUnlock).
import { ListLoading, EmptyNote } from '../components/ListStates';
import React, { useCallback, useState } from 'react';
import { View, Text, ActivityIndicator } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, ToggleRow, Chip, useToast, LoadError } from '../components/UI';
import { call, usePrivateUnlock } from '../lib/api';
import { dateTime } from '../lib/locale';

export function PrivateUnlock({ navigation }: any) {
  const [pin, setPin] = useState(''); const [rec, setRec] = useState(''); const [useRec, setUseRec] = useState(false); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const go = async () => {
    setBusy(true);
    try {
      const r = await call<{ token: string; until: number; pinCleared: boolean }>('POST', '/me/private/unlock', useRec ? { recoveryCode: rec } : { pin });
      usePrivateUnlock.setState({ token: r.token, until: r.until });
      if (r.pinCleared) show('PIN removed — set a new one in Private chats');
      navigation.goBack();
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title="Locked chat" sub="Enter your private-chat PIN" />
        <Card>
          {useRec ? <Field label="Recovery code" value={rec} onChangeText={setRec} autoCapitalize="characters" placeholder="ABCD-1234-…" />
            : <Field label="PIN" value={pin} onChangeText={t => setPin(t.replace(/\D/g, '').slice(0, 8))} keyboardType="number-pad" secureTextEntry />}
          <Btn title={busy ? 'Checking…' : 'Unlock'} disabled={busy || (useRec ? rec.length < 8 : pin.length < 4)} onPress={go} />
          <Btn small kind="ghost" title={useRec ? 'Use my PIN' : 'Forgot PIN? Use recovery code'} onPress={() => setUseRec(!useRec)} style={{ marginTop: 8 }} />
        </Card>
      </Screen>
      {toast}
    </View>
  );
}

type Cfg = { enabled: boolean; timeoutMin: number; hideEntry: boolean; privateNotif: boolean; hasRecovery: boolean; audit: { at: number; action: string }[] };
export function PrivateChatSettings() {
  const [d, setD] = useState<Cfg | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const [pin, setPin] = useState(''); const [cur, setCur] = useState(''); const [code, setCode] = useState<string | null>(null);
  const load = useCallback(() => { call<Cfg>('GET', '/me/private').then(r => { setD(r); setErr(null); }).catch(e => setErr(e.message)); }, []);
  useFocusEffect(load);
  const put = async (b: any) => { try { const r = await call<any>('PUT', '/me/private', b); setD(r); if (r.recoveryCode) setCode(r.recoveryCode); setPin(''); setCur(''); } catch (e: any) { show(e.message, 'err'); } };
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title="Private chats" sub="Lock chats with a PIN the server checks" />
        {!d ? (err ? <LoadError msg={err} onRetry={load} /> : <ListLoading />) : (<>
          {code ? <Card style={{ borderColor: C.violet }}><Text style={T.h3}>Your recovery code</Text><Text style={[T.body, { marginVertical: 6, fontWeight: '800' }]}>{code}</Text><Text style={T.small}>Write it down now — it is shown only once. It removes the PIN if you forget it.</Text></Card> : null}
          <Card style={{ marginTop: 12 }}>
            <Text style={T.h3}>{d.enabled ? 'Change PIN' : 'Set a PIN'}</Text>
            <Text style={T.small}>Chats you lock then need this PIN to open, even on a new phone.</Text>
            {d.enabled ? <Field label="Current PIN" value={cur} onChangeText={t => setCur(t.replace(/\D/g, ''))} keyboardType="number-pad" secureTextEntry /> : null}
            <Field label="New PIN (4–8 digits)" value={pin} onChangeText={t => setPin(t.replace(/\D/g, '').slice(0, 8))} keyboardType="number-pad" secureTextEntry />
            <Btn title="Save PIN" disabled={pin.length < 4} onPress={() => put(d.enabled ? { pin, currentPin: cur } : { pin })} />
          </Card>
          {d.enabled ? (<Card style={{ marginTop: 12 }}>
            <ToggleRow label="Hide locked chats from the chat list" value={d.hideEntry} onChange={v => put({ hideEntry: v })} />
            <ToggleRow label="No message preview in notifications" value={d.privateNotif} onChange={v => put({ privateNotif: v })} />
            <Text style={[T.small, { marginTop: 8 }]}>Stay unlocked for</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
              {[[0, 'Lock right away'], [1, '1 min'], [5, '5 min'], [15, '15 min'], [60, '1 hour']].map(([m, l]) => <Chip key={m} label={l as string} active={d.timeoutMin === m} onPress={() => put({ timeoutMin: m })} />)}
            </View>
            <Btn small kind="ghost" title="Lock now" onPress={async () => { await call('POST', '/me/private/lock'); usePrivateUnlock.setState({ token: null, until: 0 }); show('Locked'); }} style={{ marginTop: 10 }} />
          </Card>) : null}
          {d.audit.length ? <Card style={{ marginTop: 12 }}><Text style={T.h3}>Recent activity</Text>{d.audit.slice().reverse().map((a, i) => <Text key={i} style={T.small}>{dateTime(new Date(a.at), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })} · {a.action.replace('_', ' ')}</Text>)}</Card> : null}
        </>)}
      </Screen>
      {toast}
    </View>
  );
}
