// Local Business Buzz (SOC-125; API vibeloop4 routes_business_buzz.py, switch businessBuzz): news, offers and events from
// verified businesses in your state, and a composer for your own organisation's updates. Area = the company's state.
import React, { useEffect, useState } from 'react';
import { View, Text, Image, Linking } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Btn, Chip, Field, LoadError, LoadState, Tag, Segmented, ToggleRow, useToast } from '../components/UI';
import { Card } from '../components/CompactCard';
import { usePages } from '../lib/businessPages';
import { t as $t, useSwitch } from '../lib/config';
import { When } from './Lift';
import { call } from '../lib/api';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { mediaUri } from '../lib/mediaUri';
import { linkKey } from '../lib/linkKey';
import { date, dateTime } from '../lib/locale';
const openLink = (l?: string | null) => { if (l && /^https:\/\//.test(l)) Linking.openURL(l).catch(() => {}); };

type Upd = { id: string; kind: 'news' | 'offer' | 'event'; text: string; validUntil?: number | null; imageUrl?: string | null; link?: string | null; at: number; live?: boolean; startAt?: number; place?: string | null; coming?: number; iAmComing?: boolean; company?: { id: string; name: string; category?: string } };
const off = (e: any) => (e?.status === 403 ? 'Local business updates are turned off.' : e?.message ?? 'Something went wrong');
const day = (t: number) => date(new Date(t), { day: 'numeric', month: 'short' });

const B = 'app.screens.BusinessBuzz.';
const start = (t: number) => dateTime(new Date(t), { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
/** When and where an event is, how many come, and my own yes (bizEvents). The business sees the number, never who. */
function Coming({ u }: { u: Upd }) {
  const [x, setX] = useState({ n: u.coming ?? 0, me: !!u.iAmComing }); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const tap = () => { if (busy || !u.company) return; setBusy(true); setErr(null); call<any>('PUT', `/companies/${u.company.id}/updates/${u.id}/coming`, { yes: !x.me }).then(r => setX({ n: r.coming, me: r.iAmComing })).catch(e => setErr(e?.message ?? $t(B + 'failed', 'Not done. Try again.'))).finally(() => setBusy(false)); };
  return <View style={{ marginTop: 6, gap: 6 }}><Text style={[T.body, { fontWeight: '700' }]}>{[start(u.startAt!), u.place].filter(Boolean).join(' · ')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}><Text style={T.small} accessibilityLiveRegion="polite">{(x.n === 1 ? $t(B + 'one', '1 person is coming') : $t(B + 'many', '{n} people are coming')).replace('{n}', String(x.n))}</Text>
      {u.company && u.live !== false ? <Btn small kind={x.me ? 'ghost' : undefined} title={x.me ? $t(B + 'not', 'I can’t come') : $t(B + 'yes', 'I am coming')} disabled={busy} onPress={tap} /> : null}</View>
    {err ? <Text style={T.small}>{err}</Text> : u.company ? <Text style={T.small}>{$t(B + 'count_only', 'The business sees how many come, not who.')}</Text> : null}</View>;
}

export function UpdateCard({ u, onCompany }: { u: Upd; onCompany?: (id: string) => void }) {
  return (<Card style={{ marginBottom: 8 }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginBottom: 4 }}><Tag label={u.kind.toUpperCase()} />{u.live === false ? <Tag label={$t("app.screens.BusinessBuzz.ended", "ENDED")} /> : null}
      {u.company ? <Text style={[T.small, { fontWeight: '700' }]} onPress={() => onCompany?.(u.company!.id)}>{u.company.name}</Text> : null}</View>
    <Text style={T.body}>{u.text}</Text>
    {u.startAt ? <Coming u={u} /> : null}
    {u.imageUrl ? <Image source={{ uri: mediaUri(u.imageUrl) ?? u.imageUrl }} style={{ width: '100%', height: 160, borderRadius: 12, marginTop: 6 }} accessibilityLabel={`${u.company?.name ?? ''} ${u.kind}`} /> : null}
    <Text style={[T.small, { marginTop: 4 }]}>{day(u.at)}{u.validUntil ? ` · until ${day(u.validUntil)}` : ''}</Text>
    {u.link ? <Text style={[T.small, { marginTop: 4, fontWeight: '700' }]} {...linkKey(() => openLink(u.link))} onPress={() => openLink(u.link)} accessibilityRole="link">{$t("app.screens.BusinessBuzz.open_link", "Open link")}</Text> : null}
  </Card>);
}

/** "Near you": updates from verified businesses in your state. */
export function LocalBuzz({ navigation }: any) {
  const [d, setD] = useState<{ needsRegion: boolean; state?: string; items: Upd[] } | null>(null); const [err, setErr] = useState<string | null>(null);
  const pages = usePages(); const [tab, setTab] = useState<'near' | 'following'>('near'); const [again, setAgain] = useState(0);
  useEffect(() => { let live = true; setD(null); setErr(null); call<any>('GET', `/local/business-updates${tab === 'following' ? '?following=true' : ''}`).then(r => { if (live) setD(r); }).catch(e => { if (live) setErr(off(e)); }); return () => { live = false; }; }, [tab, again]);
  return (<View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.BusinessBuzz.local_business", "Local business")} sub={d?.state ? `Updates from verified businesses in ${d.state}` : 'Updates from verified businesses near you'} />
    {pages ? <Segmented options={[{ key: 'near', label: $t('app.screens.BusinessPage.near_you', 'Near you') }, { key: 'following', label: $t('app.screens.BusinessPage.following', 'Following') }]} value={tab} onChange={setTab} style={{ marginBottom: 8 }} /> : null}
    {err ? <LoadError msg={err} onRetry={() => setAgain(n => n + 1)} /> : d?.needsRegion ? <Card><Text style={T.body}>{$t("app.screens.BusinessBuzz.add_your_state_to_see_businesses_near_yo", "Add your state to see businesses near you.")}</Text>
      <Btn small title={$t("app.screens.BusinessBuzz.set_my_state", "Set my state")} onPress={() => navigation.navigate('EditProfile')} style={{ marginTop: 8, alignSelf: 'flex-start' }} /></Card>
    : d ? (d.items.length ? d.items.map(u => <UpdateCard key={u.id} u={u} onCompany={id => navigation.navigate('CompanyPage', { id })} />) : <Text style={T.small}>{tab === 'following' ? $t('app.screens.BusinessPage.no_followed', 'No updates from businesses you follow yet.') : 'No updates near you yet.'}</Text>) : <LoadState loading />}
  </Screen></View>);
}

/** Your organisation's updates: post news, an offer or an event (owner/admin of a verified org). */
export function OrgUpdates() {
  const [rows, setRows] = useState<Upd[] | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const [kind, setKind] = useState<Upd['kind']>('news'); const [text, setText] = useState(''); const [days, setDays] = useState('7'); const [link, setLink] = useState(''); const [img, setImg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const events = useSwitch('bizEvents'); const [at, setAt] = useState<number | null>(null); const [place, setPlace] = useState('');
  const load = () => { setErr(null); return call<any>('GET', '/org/updates').then(r => setRows(r.items)).catch(e => setErr(off(e))); };
  useEffect(() => { load(); }, []);
  const pick = async () => { try { const m = await pickMedia('gallery', 'images'); if (!m) return; setBusy(true); setImg((await uploadMedia(m.uri, m.mime, m.name)).url); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const post = () => {
    const d = Math.round(Number(days) || 0);
    if (kind !== 'news' && !(d >= 1 && d <= 90)) return show('Offers and events need an end date within 90 days', 'err');
    if (link && !/^https:\/\//.test(link)) return show('Links must start with https://', 'err');
    setBusy(true);
    call('POST', '/org/updates', { kind, text: text.trim(), ...(d > 0 ? { validUntil: Date.now() + d * 86_400_000 } : {}), ...(img ? { imageUrl: img } : {}), ...(link ? { link } : {}), ...(events && kind === 'event' && at ? { startAt: at, ...(place.trim() ? { place: place.trim() } : {}) } : {}) })
      .then(() => { setText(''); setImg(null); setLink(''); setAt(null); setPlace(''); show('Posted'); load(); }).catch(e => show(e?.status === 429 ? 'You can post 5 updates a day' : off(e), 'err')).finally(() => setBusy(false));
  };
  const del = (id: string) => call('DELETE', `/org/updates/${id}`).then(load).catch(e => show(off(e), 'err'));
  return (<View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.BusinessBuzz.business_updates", "Business updates")} sub={$t("app.screens.BusinessBuzz.shown_to_people_in_your_state", "Shown to people in your state")} />
    {err ? <LoadError msg={err} onRetry={load} /> : <>
      <Card style={{ marginBottom: 10 }}>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 6 }}>{(['news', 'offer', 'event'] as const).map(k => <Chip key={k} label={k} active={kind === k} onPress={() => setKind(k)} />)}</View>
        <Field value={text} onChangeText={setText} placeholder={$t("app.screens.BusinessBuzz.what_s_new_5_500_characters", "What's new? (5–500 characters)")} maxLength={500} multiline />
        <Field value={days} onChangeText={setDays} placeholder={kind === 'news' ? 'Show for days (optional)' : 'Ends in days (1–90)'} keyboardType="number-pad" maxLength={2} />
        {events && kind === 'event' ? <><ToggleRow label={$t(B + 'has_start', 'Say when and where (people can say “I am coming”)')} value={at !== null} onChange={v => setAt(v ? (Math.floor(Date.now() / 1_800_000) + 2) * 1_800_000 : null)} />
          {at !== null ? <><When at={at} set={setAt} /><Field value={place} onChangeText={setPlace} placeholder={$t(B + 'place', 'Where (optional)')} maxLength={120} /></> : null}</> : null}
        <Field value={link} onChangeText={setLink} placeholder={$t("app.screens.BusinessBuzz.https_link_optional", "https:// link (optional)")} autoCapitalize="none" />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}><Btn small kind="ghost" title={img ? 'Change photo' : 'Add photo'} onPress={pick} /><Btn small title={busy ? '…' : 'Post update'} disabled={busy || text.trim().length < 5} onPress={post} /></View>
      </Card>
      {rows?.map(u => <View key={u.id}><UpdateCard u={u} /><Btn small kind="ghost" title={$t("app.screens.BusinessBuzz.delete", "Delete")} onPress={() => del(u.id)} style={{ alignSelf: 'flex-end', marginTop: -4, marginBottom: 8 }} /></View>)}
    </>}
  </Screen>{toast}</View>);
}

/** Card for a company page: that company's live updates (GET /companies/{oid}/updates). Renders nothing if none. */
export function CompanyUpdates({ companyId }: { companyId: string }) {
  const [items, setItems] = useState<Upd[]>([]);
  useEffect(() => { call<any>('GET', `/companies/${companyId}/updates`).then(r => setItems(r.items ?? [])).catch(() => setItems([])); }, [companyId]);
  if (!items.length) return null;
  return <View style={{ marginTop: 10 }}><Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.BusinessBuzz.updates", "Updates")}</Text>{items.map(u => <UpdateCard key={u.id} u={u} />)}</View>;
}
