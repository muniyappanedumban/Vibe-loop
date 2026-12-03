// Local Business Buzz (SOC-125; API vibeloop4 routes_business_buzz.py, switch businessBuzz): news, offers and events from
// verified businesses in your state, and a composer for your own organisation's updates. Area = the company's GSTIN state.
import React, { useEffect, useState } from 'react';
import { View, Text, Image, Linking } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Tag, Segmented, useToast } from '../components/UI';
import { usePages } from '../lib/businessPages';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { mediaUri } from './Studio';
import { linkKey } from '../lib/linkKey';
const openLink = (l?: string | null) => { if (l && /^https:\/\//.test(l)) Linking.openURL(l).catch(() => {}); };

type Upd = { id: string; kind: 'news' | 'offer' | 'event'; text: string; validUntil?: number | null; imageUrl?: string | null; link?: string | null; at: number; live?: boolean; company?: { id: string; name: string; category?: string } };
const off = (e: any) => (e?.status === 403 ? 'Local business updates aren’t switched on yet.' : e?.message ?? 'Something went wrong');
const day = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short' });

export function UpdateCard({ u, onCompany }: { u: Upd; onCompany?: (id: string) => void }) {
  return (<Card style={{ marginBottom: 8 }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginBottom: 4 }}><Tag label={u.kind.toUpperCase()} />{u.live === false ? <Tag label="ENDED" /> : null}
      {u.company ? <Text style={[T.small, { fontWeight: '700' }]} onPress={() => onCompany?.(u.company!.id)}>{u.company.name}</Text> : null}</View>
    <Text style={T.body}>{u.text}</Text>
    {u.imageUrl ? <Image source={{ uri: mediaUri(u.imageUrl) ?? u.imageUrl }} style={{ width: '100%', height: 160, borderRadius: 12, marginTop: 6 }} accessibilityLabel={`${u.company?.name ?? ''} ${u.kind}`} /> : null}
    <Text style={[T.small, { marginTop: 4 }]}>{day(u.at)}{u.validUntil ? ` · until ${day(u.validUntil)}` : ''}</Text>
    {u.link ? <Text style={[T.small, { marginTop: 4, fontWeight: '700' }]} {...linkKey(() => openLink(u.link))} onPress={() => openLink(u.link)} accessibilityRole="link">Open link</Text> : null}
  </Card>);
}

/** "Near you": updates from verified businesses in your state. */
export function LocalBuzz({ navigation }: any) {
  const [d, setD] = useState<{ needsRegion: boolean; state?: string; items: Upd[] } | null>(null); const [err, setErr] = useState<string | null>(null);
  const pages = usePages(); const [tab, setTab] = useState<'near' | 'following'>('near');
  useEffect(() => { let live = true; setD(null); setErr(null); call<any>('GET', `/local/business-updates${tab === 'following' ? '?following=true' : ''}`).then(r => { if (live) setD(r); }).catch(e => { if (live) setErr(off(e)); }); return () => { live = false; }; }, [tab]);
  return (<View style={{ flex: 1 }}><Screen>
    <Header title="Local business" sub={d?.state ? `Updates from verified businesses in ${d.state}` : 'Updates from verified businesses near you'} />
    {pages ? <Segmented options={[{ key: 'near', label: $t('app.screens.BusinessPage.near_you', 'Near you') }, { key: 'following', label: $t('app.screens.BusinessPage.following', 'Following') }]} value={tab} onChange={setTab} style={{ marginBottom: 8 }} /> : null}
    {err ? <Card><Text style={T.small}>{err}</Text></Card> : d?.needsRegion ? <Card><Text style={T.body}>Add your state to see businesses near you.</Text>
      <Btn small title="Set my state" onPress={() => navigation.navigate('EditProfile')} style={{ marginTop: 8, alignSelf: 'flex-start' }} /></Card>
    : d ? (d.items.length ? d.items.map(u => <UpdateCard key={u.id} u={u} onCompany={id => navigation.navigate('CompanyPage', { id })} />) : <Text style={T.small}>{tab === 'following' ? $t('app.screens.BusinessPage.no_followed', 'No updates from businesses you follow yet.') : 'No updates near you yet.'}</Text>) : null}
  </Screen></View>);
}

/** Your organisation's updates: post news, an offer or an event (owner/admin of a verified org). */
export function OrgUpdates() {
  const [rows, setRows] = useState<Upd[] | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const [kind, setKind] = useState<Upd['kind']>('news'); const [text, setText] = useState(''); const [days, setDays] = useState('7'); const [link, setLink] = useState(''); const [img, setImg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = () => call<any>('GET', '/org/updates').then(r => setRows(r.items)).catch(e => setErr(off(e)));
  useEffect(() => { load(); }, []);
  const pick = async () => { try { const m = await pickMedia('gallery', 'images'); if (!m) return; setBusy(true); setImg((await uploadMedia(m.uri, m.mime, m.name)).url); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const post = () => {
    const d = Math.round(Number(days) || 0);
    if (kind !== 'news' && !(d >= 1 && d <= 90)) return show('Offers and events need an end date within 90 days', 'err');
    if (link && !/^https:\/\//.test(link)) return show('Links must start with https://', 'err');
    setBusy(true);
    call('POST', '/org/updates', { kind, text: text.trim(), ...(d > 0 ? { validUntil: Date.now() + d * 86_400_000 } : {}), ...(img ? { imageUrl: img } : {}), ...(link ? { link } : {}) })
      .then(() => { setText(''); setImg(null); setLink(''); show('Posted'); load(); }).catch(e => show(e?.status === 429 ? 'You can post 5 updates a day' : off(e), 'err')).finally(() => setBusy(false));
  };
  const del = (id: string) => call('DELETE', `/org/updates/${id}`).then(load).catch(e => show(off(e), 'err'));
  return (<View style={{ flex: 1 }}><Screen>
    <Header title="Business updates" sub="Shown to people in your state" />
    {err ? <Card><Text style={T.small}>{err}</Text></Card> : <>
      <Card style={{ marginBottom: 10 }}>
        <View style={{ flexDirection: 'row', gap: 8, marginBottom: 6 }}>{(['news', 'offer', 'event'] as const).map(k => <Chip key={k} label={k} active={kind === k} onPress={() => setKind(k)} />)}</View>
        <Field value={text} onChangeText={setText} placeholder="What's new? (5–500 characters)" maxLength={500} multiline />
        <Field value={days} onChangeText={setDays} placeholder={kind === 'news' ? 'Show for days (optional)' : 'Ends in days (1–90)'} keyboardType="number-pad" maxLength={2} />
        <Field value={link} onChangeText={setLink} placeholder="https:// link (optional)" autoCapitalize="none" />
        <View style={{ flexDirection: 'row', gap: 8, marginTop: 6 }}><Btn small kind="ghost" title={img ? 'Change photo' : 'Add photo'} onPress={pick} /><Btn small title={busy ? '…' : 'Post update'} disabled={busy || text.trim().length < 5} onPress={post} /></View>
      </Card>
      {rows?.map(u => <View key={u.id}><UpdateCard u={u} /><Btn small kind="ghost" title="Delete" onPress={() => del(u.id)} style={{ alignSelf: 'flex-end', marginTop: -4, marginBottom: 8 }} /></View>)}
    </>}
  </Screen>{toast}</View>);
}

/** Card for a company page: that company's live updates (GET /companies/{oid}/updates). Renders nothing if none. */
export function CompanyUpdates({ companyId }: { companyId: string }) {
  const [items, setItems] = useState<Upd[]>([]);
  useEffect(() => { call<any>('GET', `/companies/${companyId}/updates`).then(r => setItems(r.items ?? [])).catch(() => setItems([])); }, [companyId]);
  if (!items.length) return null;
  return <View style={{ marginTop: 10 }}><Text style={[T.h3, { marginBottom: 6 }]}>Updates</Text>{items.map(u => <UpdateCard key={u.id} u={u} />)}</View>;
}
