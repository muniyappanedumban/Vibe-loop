// Brand enquiry forms (EM-13-112): "Work with me" on a creator's profile. Brands send a structured enquiry that lands in
// the creator's Enquiries inbox, not their DMs. The creator switches it on/off here and marks each one replied / declined / spam.
import React, { useEffect, useState } from 'react';
import { View, Text, Linking } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Toggle, Chip, LoadError, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';
import { useRefreshable } from '../lib/refreshScope';

const BUDGET: Record<string, string> = { under_10k: 'Under ₹10k', '10k_50k': '₹10k–50k', '50k_2l': '₹50k–2L', '2l_plus': '₹2L+', not_sure: 'Not sure yet' };

/** Brand side: params { userId } */
export function WorkWithMe({ route, navigation }: any) {
  const uid = route?.params?.userId; const { toast, show } = useToast();
  const [f, setF] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  const [brand, setBrand] = useState(''); const [email, setEmail] = useState(''); const [budget, setBudget] = useState('not_sure'); const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);
  const load = () => { setErr(null); call<any>('GET', `/users/${uid}/enquiry-form`).then(setF).catch(e => setErr(e.message)); };
  useEffect(load, [uid]);
  const send = () => { setBusy(true); call('POST', `/users/${uid}/enquiries`, { brand, email, budget, message: msg })
    .then(() => { show('Enquiry sent'); setTimeout(() => navigation.goBack(), 800); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const pull = () => call<any>('GET', `/users/${uid}/enquiry-form`).then(r => { setF(r); setErr(null); });
  return (
    <View style={{ flex: 1 }}><Screen onRefresh={pull}>
      <Header title="Work with me" sub={f ? `Brand enquiry to ${f.name}` : 'Brand enquiry'} />
      {err ? <LoadError msg={err} onRetry={load} /> : !f ? <SkeletonCard media={false} /> : !f.open ? <Text style={T.small}>This creator isn't taking brand enquiries right now.</Text> : <>
        {f.note ? <Card style={{ marginBottom: 10 }}><Text style={T.small}>{f.note}</Text></Card> : null}
        <Field label="Brand or company" value={brand} onChangeText={setBrand} maxLength={80} />
        <Field label="Contact email (only the creator sees it)" value={email} onChangeText={setEmail} keyboardType="email-address" autoCapitalize="none" maxLength={254} />
        <Text style={[T.small, { marginTop: 8 }]}>Budget</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 6 }}>{f.budgets.map((b: string) => <Chip key={b} label={BUDGET[b] ?? b} active={budget === b} onPress={() => setBudget(b)} />)}</View>
        <Field label="What do you have in mind?" value={msg} onChangeText={setMsg} multiline maxLength={1500} />
        <Btn style={{ marginTop: 12 }} title="Send enquiry" disabled={busy || brand.trim().length < 2 || msg.trim().length < 10 || !email.includes('@')} onPress={send} />
      </>}
    </Screen>{toast}</View>
  );
}

/** Creator side: inbox + on/off. */
export function BrandEnquiries() {
  const { toast, show } = useToast(); const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const [on, setOn] = useState(false); const [note, setNote] = useState(''); 
  const fetchRows = () => call<any[]>('GET', '/me/enquiries').then(setRows);
  useRefreshable(() => fetchRows().then(() => setErr(null)), rows != null);   // not the note: someone may be typing it
  const load = () => {
    if (!online()) return setErr('Sign in to see brand enquiries.'); setErr(null);
    call<any>('GET', '/me').then(m => { return call<any>('GET', `/users/${m.id}/enquiry-form`); }).then(f => { setOn(f.open); setNote(f.note); }).catch(() => {});
    fetchRows().catch(e => setErr(e.message));
  };
  useEffect(load, []);
  const save = (v: boolean, n = note) => call('PUT', '/me/enquiry-form', { on: v, note: n }).then(() => { setOn(v); show(v ? 'Brands can now send enquiries' : 'Enquiries switched off'); }).catch(e => show(e.message, 'err'));
  const mark = (id: string, status: string) => call('POST', `/me/enquiries/${id}`, { status })
    .then(() => setRows(r => status === 'spam' ? (r ?? []).filter(x => x.id !== id) : (r ?? []).map(x => x.id === id ? { ...x, status } : x))).catch(e => show(e.message, 'err'));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Brand enquiries" sub="Work-with-me requests, kept out of your DMs" />
      <Card style={{ marginBottom: 10 }}>
        <Toggle label="Show “Work with me” on my profile" value={on} onChange={v => save(v)} />
        <Field label="Note for brands (optional)" value={note} onChangeText={setNote} onEndEditing={() => on && save(true, note)} maxLength={300} />
      </Card>
      {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <SkeletonCard media={false} /> : !rows.length ? <Text style={T.small}>No enquiries yet.</Text> :
        rows.map(r => <Card key={r.id} style={{ marginBottom: 8 }}>
          <Text style={T.h3}>{r.brand} · {BUDGET[r.budget] ?? r.budget}</Text>
          <Text style={T.small}>from {r.from.name} (@{String(r.from.handle).replace(/^@/, '')}) · {new Date(r.at).toLocaleDateString()} · {r.status}</Text>
          <Text style={[T.body, { marginVertical: 6 }]}>{r.message}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
            <Btn small title="Reply by email" onPress={() => { Linking.openURL(`mailto:${r.email}?subject=${encodeURIComponent('Re: ' + r.brand)}`); mark(r.id, 'replied'); }} />
            {r.status === 'new' ? <Btn small kind="ghost" title="Decline" onPress={() => mark(r.id, 'declined')} /> : null}
            <Btn small kind="ghost" title="Spam" onPress={() => mark(r.id, 'spam')} />
          </View>
        </Card>)}
    </Screen>{toast}</View>
  );
}
