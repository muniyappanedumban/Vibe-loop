// R153 business profile (server business_page.py, switch businessPage): the business's own home, its page editor, and the card customers see.
// GST, Udyam and FSSAI are never asked for here.
import { sayWith } from '../lib/sayWith';
import { usePayShown } from '../lib/payShown';
import { OnMap } from '../components/OnMap';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { View, Text, Image, Linking, Platform } from 'react-native';
import { addressLink } from '../lib/raji';
import { useFocusEffect } from '@react-navigation/native';
import { T } from '../theme/tokens';
import { Screen, Header, Btn, Field, Row, ToggleRow, Tag, Avatar, LoadState, useToast, Chip } from '../components/UI';
import { Card } from '../components/CompactCard';
import { closedDays } from '../lib/businessSetup';
import { FriendOffer } from './BizGrowth';
import { BusinessReviewBlock } from './BusinessMore';
import { StampCardBlock } from './BusinessStamps';
import { useUnsavedGuard } from '../lib/unsaved';
import { call, online, useSession } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { usePages } from '../lib/businessPages';
import { readDay, showDay, type Day } from '../lib/openingHours';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { mediaUri } from '../lib/mediaUri';
import { useSkyline } from '../theme/skylineHooks';
import { SkylineProfileCard } from '../components/SkylineProfileCard';
import { date } from '../lib/locale';
export { usePages };

type Page = { live: boolean; handle: string; about: string; logo?: string | null; cover?: string | null; hours?: Day[] | null; showPhone?: boolean; showAddress?: boolean; category?: string; buttons?: Record<string, boolean> | null; closed?: string[] | null; removed?: { reason: string; hold?: boolean } | null };
type Mine = { orgId: string; name: string; myRole: string; verified: boolean; suspended: boolean; page: Page | null; handleFrom: number | null; category?: string; categories?: string[] };
const DAYS = () => [$t('app.screens.BusinessPage.mon', 'Monday'), $t('app.screens.BusinessPage.tue', 'Tuesday'), $t('app.screens.BusinessPage.wed', 'Wednesday'), $t('app.screens.BusinessPage.thu', 'Thursday'), $t('app.screens.BusinessPage.fri', 'Friday'), $t('app.screens.BusinessPage.sat', 'Saturday'), $t('app.screens.BusinessPage.sun', 'Sunday')];
const manages = (r: string) => r === 'owner' || r === 'admin';

/** The business this account works for, or null (no business, switch off, offline). */
export function useMyBusiness(): Mine | null {
  const on = usePages(); const me = useSession().activeId; const [b, setB] = useState<Mine | null>(null);
  useEffect(() => { let live = true; setB(null); if (on && online()) call<Mine>('GET', '/org/page').then(r => { if (live) setB(r); }).catch(() => {}); return () => { live = false; }; }, [on, me]);
  return on ? b : null;
}

/** Everything a business does, in one place. Each row is a screen that was there already. */
export function BusinessHome({ navigation }: any) {
  const planKind = usePayShown('subscription'); const plans = useConfig(x => (x.cfg.features as any).businessPlans === true) && planKind;
  const [b, setB] = useState<Mine | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { setErr(null); call<Mine>('GET', '/org/page').then(setB).catch(e => setErr(e.message)); }, []);
  useFocusEffect(load);
  const title = $t('app.screens.BusinessPage.my_business', 'My business');
  if (!b) return <Screen><Header title={title} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const boss = manages(b.myRole); const go = (r: string, p?: any) => () => navigation.navigate(r, p);
  return <Screen>
    <Header title={b.name} sub={$t('app.screens.BusinessPage.working_as', 'You are working for this business')} />
    <View style={{ flexDirection: 'row', gap: 6, marginBottom: 8 }}><Tag label={b.verified ? $t('app.screens.BusinessPage.verified', 'Verified') : $t('app.screens.BusinessPage.not_verified', 'Not verified')} />
      {b.suspended ? <Tag label={$t('app.screens.BusinessPage.suspended', 'Suspended')} /> : b.page ? <Tag label={b.page.live ? $t('app.screens.BusinessPage.page_on', 'Page is on') : $t('app.screens.BusinessPage.page_off', 'Page is off')} /> : null}</View>
    {b.page?.removed?.hold ? <Card style={{ marginBottom: 8 }}><Text style={T.h3}>{$t('app.screens.BusinessPage.taken_down', 'Our team took your page down')}</Text><Text style={T.body}>{b.page.removed.reason}</Text>
      <Btn small kind="ghost" title={$t('app.screens.BusinessPage.ask_about_it', 'Ask about it')} onPress={go('SpeakUp', { category: 'complaint' })} style={{ marginTop: 8, alignSelf: 'flex-start' }} /></Card> : null}
    <Card>
      {boss && !b.page?.removed?.hold ? <Row icon="text" title={b.page ? $t('app.screens.BusinessPage.edit_page', 'Edit your page') : $t('app.screens.BusinessPage.make_page', 'Make your page')} sub={b.page ? `@${b.page.handle}` : $t('app.screens.BusinessPage.make_page_sub', 'No GST or other papers needed')} onPress={go('BusinessPageEdit')} /> : null}
      {b.page?.live && !b.suspended ? <Row icon="eye" title={$t('app.screens.BusinessPage.see_page', 'See your page as customers do')} onPress={go('CompanyPage', { id: b.orgId })} /> : null}
      {boss && b.verified ? <Row icon="send" title={$t('app.screens.BusinessPage.updates', 'News, offers and events')} onPress={go('OrgUpdates')} /> : null}
      {boss && b.verified ? <Row icon="user" title={$t('app.screens.BusinessPage.enquiries', 'Customer enquiries')} onPress={go('OrgEnquiries')} /> : null}
      {boss && b.verified ? <Row icon="user" title={$t('app.screens.BusinessPage.jobs', 'Jobs')} onPress={go('EmployerJobs')} /> : null}
      {boss ? <Row icon="users" title={$t('app.screens.BusinessPage.team', 'Team')} sub={$t('app.screens.BusinessPage.team_sub', 'Invite people and choose what each can do')} onPress={go('BusinessTeam')} /> : null}
      {boss ? <Row icon="check" title={$t('app.screens.BusinessPage.legal', 'Legal details')} sub={$t('app.screens.BusinessPage.legal_sub', 'Legal name, address, GSTIN, CIN or Udyam (each optional)')} onPress={go('BusinessRegister')} /> : null}
      <Row icon="spark" title={$t('app.screens.BusinessPage.ads', 'Ads')} onPress={go('Business')} />
      {b.myRole === 'owner' && plans ? <Row icon="star" title={$t('app.screens.BusinessPage.plans', 'Business plans')} sub={$t('app.screens.BusinessPage.plans_sub', 'Optional. You can have one plan at a time, for you or your business.')} onPress={go('BackstagePass', { type: 'business' })} /> : null}
      {b.myRole === 'owner' && !b.verified ? <Row icon="check" title={$t('app.screens.BusinessPage.get_verified', 'Get verified (optional)')} sub={$t('app.screens.BusinessPage.get_verified_sub', 'Shows your phone and address, and opens enquiries and jobs')} onPress={go('BusinessRegister')} /> : null}
    </Card>
  </Screen>;
}

export function BusinessPageEdit({ navigation }: any) {
  const { toast, show } = useToast(); const [b, setB] = useState<Mine | null>(null); const [err, setErr] = useState<string | null>(null); const [f, setF] = useState<Page | null>(null);
  const [days, setDays] = useState<string[]>(Array(7).fill('')); const [busy, setBusy] = useState(false); const sending = useRef(false); const [closed, setClosed] = useState('');
  const load = () => { setErr(null); call<Mine>('GET', '/org/page').then(r => { setB(r); setF({ live: true, handle: '', about: '', ...Object.fromEntries(Object.entries(r.page ?? {}).filter(([, v]) => v != null)) } as Page); setDays(Array.from({ length: 7 }, (_, i) => showDay(r.page?.hours?.[i]))); setClosed((r.page?.closed ?? []).join(', ')); }).catch(e => setErr(e.message)); };
  useEffect(load, []);
  const sig = f ? JSON.stringify([f, days, closed]) : '', base = useRef(''); if (sig && !base.current) base.current = sig; const saved = useUnsavedGuard(navigation, !!sig && sig !== base.current);
  const title = $t('app.screens.BusinessPage.your_page', 'Your business page');
  if (!b || !f) return <Screen><Header title={title} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const locked = !!b.page && !!b.handleFrom && b.handleFrom > Date.now();
  const pick = (k: 'logo' | 'cover') => async () => { if (sending.current) return; sending.current = true; setBusy(true);
    try { const m = await pickMedia('gallery', 'images'); if (m) { const url = (await uploadMedia(m.uri, m.mime, m.name)).url; setF(x => x && { ...x, [k]: url }); } } catch (e: any) { show(e.message, 'err'); } finally { sending.current = false; setBusy(false); } };
  const save = async () => {
    const hours = days.map(readDay); const bad = hours.findIndex(x => x === undefined);
    if (bad >= 0) return show(`${DAYS()[bad]}: ${$t('app.screens.BusinessPage.hours_bad', 'write the hours like 9:00-18:00')}`, 'err');
    const shut = closedDays(closed); if (shut === null) return show($t('app.screens.BusinessPage.closed_bad', 'Write a closed day like 2026-12-25'), 'err');
    if (sending.current) return; sending.current = true; setBusy(true);
    try { await call('PUT', '/org/page', { category: f.category ?? b.category ?? 'other', closed: shut, buttons: { message: !!f.buttons?.message, call: !!f.buttons?.call && !!f.showPhone, directions: !!f.buttons?.directions && !!f.showAddress }, live: f.live, handle: f.handle, about: f.about, logo: f.logo ?? null, cover: f.cover ?? null, showPhone: !!f.showPhone, showAddress: !!f.showAddress, hours: hours.some(Boolean) ? hours : null }); saved(); navigation.goBack(); }
    catch (e: any) { show(e.message, 'err'); } finally { sending.current = false; setBusy(false); }
  };
  const pic = (k: 'logo' | 'cover', label: string) => <Card style={{ marginBottom: 8 }}><Text style={T.h3}>{label}</Text>
    {f[k] ? <Image source={{ uri: mediaUri(f[k]!) ?? f[k]! }} style={k === 'logo' ? { width: 72, height: 72, borderRadius: 36, marginVertical: 6 } : { width: '100%', height: 110, borderRadius: 12, marginVertical: 6 }} accessibilityLabel={label} /> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}><Btn small disabled={busy} title={f[k] ? $t('app.screens.BusinessPage.change', 'Change') : $t('app.screens.BusinessPage.add_picture', 'Add a picture')} onPress={pick(k)} />
      {f[k] ? <Btn small kind="ghost" disabled={busy} title={$t('app.screens.BusinessPage.remove', 'Remove')} onPress={() => setF({ ...f, [k]: null })} /> : null}</View></Card>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={title} sub={b.name} />
    <ToggleRow label={$t('app.screens.BusinessPage.show_page', 'People can see this page')} value={f.live} onChange={v => setF({ ...f, live: v })} />
    <Field label={$t('app.screens.BusinessPage.id', 'Business @ID')} value={f.handle} onChangeText={v => setF({ ...f, handle: v.replace(/^@/, '').toLowerCase() })} autoCapitalize="none" autoCorrect={false} maxLength={20} editable={!locked} />
    <Text style={[T.small, { marginBottom: 8 }]}>{locked ? sayWith($t('app.screens.BusinessPage.id_from', 'You can change it again on {x}'), date(new Date(b.handleFrom!), { day: 'numeric', month: 'numeric', year: 'numeric' })) : $t('app.screens.BusinessPage.id_once', 'After a change, you can change it again in 30 days.')}</Text>
    <Field label={$t('app.screens.BusinessPage.about', 'About')} value={f.about} onChangeText={v => setF({ ...f, about: v })} multiline maxLength={600} />
    {pic('logo', $t('app.screens.BusinessPage.logo', 'Logo'))}{pic('cover', $t('app.screens.BusinessPage.cover', 'Cover picture'))}
    <Text style={[T.h3, { marginTop: 4 }]}>{$t('app.screens.BusinessPage.hours', 'Opening hours')}</Text>
    <Text style={T.small}>{$t('app.screens.BusinessPage.hours_how', 'Like 9:00-18:00. Leave a day empty when you are closed.')}</Text>
    {DAYS().map((d, i) => <Field key={i} label={d} value={days[i]} onChangeText={v => setDays(x => x.map((y, j) => (j === i ? v : y)))} maxLength={15} />)}
    <Btn small kind="ghost" title={$t('app.screens.BusinessPage.copy_monday', 'Use Monday for every day')} onPress={() => setDays(Array(7).fill(days[0]))} style={{ alignSelf: 'flex-start', marginBottom: 8 }} />
    {b.myRole === 'owner' ? <ToggleRow label={$t('app.screens.BusinessPage.phone', 'Show the phone number of my account')} value={!!f.showPhone} onChange={v => setF({ ...f, showPhone: v })} /> : null}
    {b.myRole === 'owner' ? <ToggleRow label={$t('app.screens.BusinessPage.address', 'Show the address we verified')} value={!!f.showAddress} onChange={v => setF({ ...f, showAddress: v })} /> : null}
    <Field label={$t('app.screens.BusinessPage.closed', 'Closed days (holidays)')} value={closed} onChangeText={setClosed} placeholder="2026-12-25, 2027-01-26" maxLength={700} />
    <Text style={[T.h3, { marginTop: 4 }]}>{$t('app.screens.BusinessPage.kind', 'Kind of business')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 6 }}>{(b.categories ?? []).map(k => <Chip key={k} label={k.charAt(0).toUpperCase() + k.slice(1)} active={(f.category ?? b.category) === k} onPress={() => setF({ ...f, category: k })} />)}</View>
    <Text style={[T.h3, { marginTop: 4 }]}>{$t('app.screens.BusinessPage.buttons', 'Buttons on your page')}</Text>
    <ToggleRow label={$t('app.screens.BusinessPage.b_message', 'Message')} value={!!f.buttons?.message} onChange={v => setF({ ...f, buttons: { ...(f.buttons ?? {}), message: v } })} />
    {f.showPhone ? <ToggleRow label={$t('app.screens.BusinessPage.b_call', 'Call')} value={!!f.buttons?.call} onChange={v => setF({ ...f, buttons: { ...(f.buttons ?? {}), call: v } })} /> : null}
    {f.showAddress ? <ToggleRow label={$t('app.screens.BusinessPage.b_directions', 'Directions')} value={!!f.buttons?.directions} onChange={v => setF({ ...f, buttons: { ...(f.buttons ?? {}), directions: v } })} /> : null}
    {b.verified ? null : <Text style={T.small}>{$t('app.screens.BusinessPage.contact_later', 'Phone and address are shown to people once your business is verified.')}</Text>}
    <Btn title={$t('app.screens.BusinessPage.save', 'Save')} disabled={busy || f.handle.length < 3} onPress={save} style={{ marginTop: 10 }} />
  </Screen>{toast}</View>;
}

/** The top of a company's page, as customers see it. */
export function CompanyPageCard({ id, page: p, name, navigation, onChanged }: { id: string; page: any; name: string; navigation: any; onChanged: () => void }) {
  const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const follow = () => { if (busy) return; setBusy(true); call('PUT', `/companies/${id}/follow`, { on: !p.following }).then(onChanged).catch((e: any) => show(e.message, 'err')).finally(() => setBusy(false)); };
  const today = p.hours?.[(new Date(Date.now() + 5.5 * 3600_000).getUTCDay() + 6) % 7];
  const sky = useSkyline('glow');      // R190 Skyline: the company page top uses the profile card; null (switch OFF) = today's card
  // LoopVib Business step 1: the buttons the business chose. The server lists Call and Directions only with a shown number and address behind them.
  // Message opens the one chat of this person and the business's owner; the server refuses it unless the business switched the button on.
  const has = (k: string) => Array.isArray(p.buttons) && p.buttons.includes(k);
  const numbersOn = useConfig(x => (x.cfg.features as any).loopvibBusiness === true && (x.cfg.features as any).bizNumbers === true);
  const casesOn = useConfig(x => (x.cfg.features as any).loopvibBusiness === true && (x.cfg.features as any).bizCases === true);
  const tap = (what: string) => { if (numbersOn) call('POST', `/companies/${id}/tap`, { what }).catch(() => {}); };      // a count for the business; never who
  useEffect(() => { tap('visit'); }, [id, numbersOn]);
  const message = async () => { try { const r = await call<{ convId: string }>('POST', `/companies/${encodeURIComponent(id)}/message`); navigation.navigate('ChatRoom', { id: r.convId }); } catch (e: any) { show(e.message, 'err'); } };
  const buttons = has('message') || (has('call') && p.phone) || (has('directions') && p.address) ? <View style={{ flexDirection: 'row', gap: 8, marginTop: 8, flexWrap: 'wrap' }}>
    {has('message') ? <Btn small title={$t('app.screens.BusinessPage.b_message', 'Message')} onPress={message} /> : null}
    {has('call') && p.phone ? <Btn small title={$t('app.screens.BusinessPage.b_call', 'Call')} onPress={() => { tap('call'); Linking.openURL(`tel:${p.phone}`).catch(() => {}); }} /> : null}
    {has('directions') && p.address ? <Btn small kind="ghost" title={$t('app.screens.BusinessPage.b_directions', 'Directions')} onPress={() => { tap('directions'); Linking.openURL(addressLink(Platform.OS, p.address)).catch(() => {}); }} /> : null}</View> : null;
  const contact = <>{p.closedToday ? <Text style={[T.small, { marginTop: 4 }]}>{$t('app.screens.BusinessPage.closed_today', 'Closed today')}</Text> : null}{buttons}{p.phone ? <Row icon="bell" title={p.phone} onPress={() => { Linking.openURL(`tel:${p.phone}`).catch(() => {}); }} /> : null}
    {p.address ? <><Text style={[T.small, { marginTop: 4 }]}>{p.address}</Text><OnMap place={p.address} /></> : null}
    <Btn small kind="ghost" title={$t('app.screens.BusinessPage.report', 'Report this page')} onPress={() => navigation.navigate('SpeakUp', { target: { type: 'biz_prof', id } })} style={{ marginTop: 8, alignSelf: 'flex-start' }} />{casesOn ? <Btn small kind="ghost" title={$t('app.screens.BusinessPage.complain', 'Something went wrong here')} onPress={() => navigation.navigate('BusinessComplain', { id, name })} style={{ marginTop: 8, alignSelf: 'flex-start' }} /> : null}<StampCardBlock id={id} /><BusinessReviewBlock id={id} /></>;
  if (sky) return <View style={{ marginBottom: 8 }}>
    {p.cover ? <Image source={{ uri: mediaUri(p.cover) ?? p.cover }} style={{ width: '100%', height: 120, borderRadius: 20, marginBottom: 8 }} accessible={false} /> : null}
    <SkylineProfileCard sky={sky} name={name} handle={p.handle ?? ''} bio={p.about || undefined} avatar={p.logo ? mediaUri(p.logo) ?? p.logo : null}
      stats={[{ label: $t('app.screens.BusinessPage.followers', 'followers'), value: p.followers }, ...(p.openNow === null ? [] : [{ label: today ? showDay(today) : '', value: p.openNow ? $t('app.screens.BusinessPage.open_now', 'Open now') : $t('app.screens.BusinessPage.closed_now', 'Closed now') }])]}
      primary={p.following ? $t('app.screens.BusinessPage.following', 'Following') : $t('app.screens.BusinessPage.follow', 'Follow')} onPrimary={busy ? undefined : follow} />
    {contact}{toast}</View>;
  return <Card style={{ marginBottom: 8 }}>
    {p.cover ? <Image source={{ uri: mediaUri(p.cover) ?? p.cover }} style={{ width: '100%', height: 120, borderRadius: 12, marginBottom: 8 }} accessible={false} /> : null}
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}><Avatar name={name} size={56} uri={p.logo ? mediaUri(p.logo) ?? p.logo : null} />
      <View style={{ flex: 1 }}><Text style={T.small}>{p.followers} {$t('app.screens.BusinessPage.followers', 'followers')}</Text>
        {p.openNow === null ? null : <Text style={T.small}>{p.openNow ? $t('app.screens.BusinessPage.open_now', 'Open now') : $t('app.screens.BusinessPage.closed_now', 'Closed now')}{today ? ` · ${showDay(today)}` : ''}</Text>}</View>
      <Btn small kind={p.following ? 'ghost' : 'prism'} disabled={busy} title={p.following ? $t('app.screens.BusinessPage.following', 'Following') : $t('app.screens.BusinessPage.follow', 'Follow')} onPress={follow} /></View>
    {p.about ? <Text style={[T.body, { marginTop: 8 }]}>{p.about}</Text> : null}
    {contact}
    <FriendOffer oid={id} />
    {toast}
  </Card>;
}
