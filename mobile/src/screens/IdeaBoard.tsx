// CAT10K M082 idea board (vibeloop4): suggest a feature, vote, see what's planned, follow your own ideas.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { T, C } from '../theme/tokens';
import { Screen, Header, Card, Field, Btn, Segmented, Tag, Toggle, LoadError, useToast } from '../components/UI';
import * as DocumentPicker from 'expo-document-picker';
import { uploadMedia } from '../lib/uploads';
import { useCatalogOn, itemId } from '../lib/catalog10k';
import { FormErrors } from '../components/FormErrors';
import { call } from '../lib/api';

const ST: Record<string, string> = { open: 'Open', planned: 'Planned', in_progress: 'Being built', done: 'Live', declined: 'Not planned' };

export function IdeaBoard() {
  const { toast, show } = useToast();
  const [tab, setTab] = useState<'top' | 'new' | 'mine'>('top'); const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const [title, setTitle] = useState(''); const [body, setBody] = useState(''); const [open, setOpen] = useState(false);
  const [formErr, setFormErr] = useState<any>(null);
  const [shot, setShot] = useState<string | null>(null); const [consent, setConsent] = useState(false); const shotOn = useCatalogOn(itemId(82, 4, 1), 'glow');
  const pickShot = async () => { const r = await DocumentPicker.getDocumentAsync({ type: 'image/*', copyToCacheDirectory: true }); const a = !r.canceled ? r.assets[0] : null; if (!a) return;
    try { setShot((await uploadMedia(a.uri, a.mimeType ?? 'image/png', a.name)).url); } catch (e: any) { show(e.message, 'err'); } };
  const load = () => { setErr(null); call<any>('GET', tab === 'mine' ? '/me/ideas' : `/ideas?sort=${tab}`).then(r => setRows(r.items)).catch(e => setErr(e.message)); };
  useEffect(load, [tab]);
  const vote = (id: string) => call<any>('POST', `/ideas/${id}/vote`).then(v => setRows(rs => rs?.map(x => x.id === id ? v : x) ?? null)).catch(e => show(e.message, 'err'));
  const send = () => call('POST', '/ideas', { title, body, module: 'both', ...(shot ? { screenshotUrl: shot, screenshotConsent: consent } : {}) }).then(() => { setTitle(''); setBody(''); setShot(null); setConsent(false); setOpen(false); setFormErr(null); show('Thanks — idea posted'); setTab('new'); load(); }).catch(e => setFormErr(e));
  return <Screen>
    <Header title="Ideas" sub="Suggest features and vote" right={<Btn small title={open ? 'Close' : 'Suggest'} onPress={() => setOpen(!open)} />} />
    {open ? <Card style={{ marginBottom: 10 }}>
      <FormErrors error={formErr} />
      <Field label="Your idea" value={title} onChangeText={setTitle} maxLength={120} />
      <Field label="Details (optional)" value={body} onChangeText={setBody} multiline maxLength={2000} />
      {shotOn ? <><Btn small kind="ghost" title={shot ? 'Screenshot attached ✓' : 'Attach a screenshot (optional)'} onPress={pickShot} style={{ alignSelf: 'flex-start', marginVertical: 4 }} />
        {shot ? <Toggle label="Our team may see this screenshot (it may show personal details)" value={consent} onChange={setConsent} /> : null}</> : null}
      <Text style={T.small}>Others see your first name only. Screenshots are seen only by our team.</Text>
      <Btn title="Post idea" disabled={title.trim().length < 5 || (!!shot && !consent)} onPress={send} style={{ marginTop: 6 }} /></Card> : null}
    <Segmented options={[{ key: 'top', label: 'Top' }, { key: 'new', label: 'New' }, { key: 'mine', label: 'Mine' }]} value={tab} onChange={setTab as any} />
    {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <Text style={T.small}>Loading…</Text> : !rows.length ? <Text style={[T.small, { marginTop: 8 }]}>No ideas yet — be the first.</Text> :
      rows.map(i => <Card key={i.id} style={{ marginTop: 8, flexDirection: 'row', gap: 12 }}>
        <View style={{ alignItems: 'center', minWidth: 48 }}>
          <Btn small kind={i.voted ? 'prism' : 'ghost'} title={`▲ ${i.votes}`} onPress={() => vote(i.id)} disabled={['done', 'declined'].includes(i.status)} />
        </View>
        <View style={{ flex: 1 }}>
          <Text style={T.h3}>{i.title}</Text>
          {i.body ? <Text style={T.small} numberOfLines={3}>{i.body}</Text> : null}
          <View style={{ flexDirection: 'row', gap: 6, marginTop: 4, alignItems: 'center' }}><Tag label={ST[i.status] ?? i.status} /><Text style={[T.small, { color: C.inkSoft }]}>by {i.author}</Text></View>
          {i.note ? <Text style={[T.small, { marginTop: 4 }]}>Team: {i.note}</Text> : null}
        </View></Card>)}
    {toast}
  </Screen>;
}
