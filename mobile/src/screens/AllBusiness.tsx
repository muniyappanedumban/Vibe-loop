// All kinds of business in one list (all_business.py; businessList, OFF): by district, PIN code or distance, "this is mine", taking a listing away, my lists.
import { ClaimSms, PlaceMore, TownStrip } from './PlaceMore';
import { AskRajiHere } from '../components/AskRajiHere';
import { vsp } from '../theme/tokens';
import * as Location from 'expo-location';
import React, { useEffect, useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Tag, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useNewest } from '../lib/newest';
import { t as $t, useSwitch } from '../lib/config';
import { confirm } from '../lib/dialog';
import { dateTime } from '../lib/locale';
import { MoModal } from '../lib/motion';
import { AddPlace, ReportPlace } from '../components/PlaceSuggest';
import { photosUp } from '../shop/storeKit';
import { placeNow } from '../lib/placeNow';
import { askPlace } from '../lib/placePerm';
import type { SuggestKind } from '../lib/cityMap';
import { failed, gap, head, useLoad, wrap } from './shop/bits';

type Item = { type: 'store' | 'company' | 'place'; id: string; name: string; kind: string; what: string; where: string; lat?: number; lng?: number; km: number | null; hours?: string; open?: boolean | null; claimed: { id: string; name: string } | null; source: string; sourceAt: number | null };
type Page = { items: Item[]; next: number | null; kinds: { key: string; name: string }[]; km: number | null; maxKm: number; where: string; mayClaim: boolean; why: { key: string; name: string }[]; note: string; tell?: boolean; add?: SuggestKind[] };
type Saved = { id: string; name: string; items: { type: Item['type']; id: string; name: string }[] };
type Named = { id: string; name: string };
const K = 'app.biz.', e = encodeURIComponent;
const distance = (km: number) => (km < 1 ? `${Math.max(50, Math.round(km * 20) * 50)} m` : `${km} km`);
export const listUrl = (at: string, kind: string, q: string, page: number, now = false) => `/business-list?${at}${now ? '&open=true' : ''}${kind ? `&kind=${e(kind)}` : ''}${q.trim() ? `&q=${e(q.trim())}` : ''}${page ? `&page=${page}` : ''}`;

export function AllBusiness({ navigation }: any) {
  const on = useSwitch('businessList'); const { toast, show } = useToast();
  const [at, setAt] = useState(''); const [place, setPlace] = useState(''); const [pin, setPin] = useState(''); const [km, setKm] = useState(5); const [here, setHere] = useState<{ lat: number; lng: number } | null>(null);
  const [now, setNow] = useState(false); const [kind, setKind] = useState(''), [q, setQ] = useState(''), [d, setD] = useState<Page | null>(null), [err, setErr] = useState<string | null>(null), [busy, setBusy] = useState(false), [open, setOpen] = useState<Item | null>(null);
  const saved = useLoad(() => (on ? call<{ items: Saved[] }>('GET', '/business-lists') : Promise.resolve({ items: [] as Saved[] })), [on]); const asked = useLoad(() => (on ? call<{ items: { id: string; name: string; what: string; state: string; at: number; answer: string }[] }>('GET', '/business-list/asked') : Promise.resolve({ items: [] })), [on]);
  const ask = useNewest(); const load = async (page = 0) => { if (!at) return; setBusy(true); setErr(null); await ask(call<Page>('GET', listUrl(at, kind, q, page, now)), r => setD(o => (page && o ? { ...r, items: [...o.items, ...r.items] } : r)), x => setErr(failed(x))); setBusy(false); };
  useEffect(() => { setD(null); const t = setTimeout(() => { load(); }, q ? 300 : 0); return () => clearTimeout(t); }, [at, kind, q, now]);   // eslint-disable-line react-hooks/exhaustive-deps
  const near = (p: { lat: number; lng: number }, k: number) => { setHere(p); setKm(k); setPlace(''); setAt(`lat=${p.lat}&lng=${p.lng}&km=${k}`); };
  const nearMe = async () => { try { const p = (await askPlace(Location)).granted ? await placeNow(Location as any) : null; if (!p) { show($t(K + 'no_place', 'LoopVib may not use your place. Choose a district or a PIN code.'), 'err'); return; } near(p, km); } catch (x) { show(failed(x), 'err'); } };
  const go = (i: Item) => { setOpen(null); navigation.navigate(i.type === 'store' ? 'ShopStorePage' : 'CompanyPage', { id: i.type === 'place' ? i.claimed?.id : i.id }); };
  const title = $t(K + 'title', 'All businesses');
  if (!on) return <Screen><Header title={title} /><LoadState empty={$t('app.shop.part_off', 'This part is turned off.')} /></Screen>;
  return <View style={{ flex: 1 }}><Screen onRefresh={() => load()}><Header title={title} sub={place || d?.where || $t(K + 'sub', 'Shops, food, stays, health and more')} />
    <Card><View style={wrap}><Btn small title={$t(K + 'near_me', 'Near me')} onPress={nearMe} />{here ? [1, 2, 5, 10, 25].map(k => <Chip key={k} label={`${k} km`} active={km === k && at.startsWith('lat')} onPress={() => near(here, k)} />) : null}</View>
      <View style={gap}><Field label={$t(K + 'pin', 'PIN code')} value={pin} onChangeText={v => { const x = v.replace(/\D/g, ''); setPin(x); if (x.length === 6) { setPlace(''); setHere(null); setAt(`pin=${x}`); } }} keyboardType="number-pad" maxLength={6} /></View>
      <District pick={(id, name) => { setPlace(name); setPin(''); setHere(null); setAt(`district=${e(id)}`); }} />{at.startsWith('district=') && place ? <TownStrip district={place} /> : null}<AskRajiHere about={$t('app.raji.about_places', 'Help me find a place or claim my business')} /></Card>
    {at ? <><View style={gap}><Field placeholder={$t(K + 'find', 'Search by name')} value={q} onChangeText={setQ} maxLength={60} returnKeyType="search" /></View>
      <View style={wrap}><Chip label={$t(K + 'open', 'Open now')} active={now} onPress={() => setNow(!now)} /><Chip label={$t(K + 'all', 'All')} active={!kind} onPress={() => setKind('')} />{(d?.kinds ?? []).map(k => <Chip key={k.key} label={k.name} active={kind === k.key} onPress={() => setKind(k.key)} />)}</View>
      {err || !d ? <LoadState loading={!err} err={err} onRetry={() => load()} /> : !d.items.length ? <LoadState empty={now ? $t(K + 'none_open', 'Nothing here tells us that it is open now. Many places don’t say their hours.') : $t(K + 'none', 'We know no business here. The open map can be missing some.')} /> : <Card style={{ paddingVertical: vsp(4), marginTop: S.md }}>
        {d.items.map(i => <Row key={`${i.type}:${i.id}`} title={i.name} sub={[i.what, i.where, i.km !== null ? distance(i.km) : '', i.claimed ? '' : $t(K + 'not_claimed', 'Not claimed')].filter(Boolean).join(' · ')} onPress={() => setOpen(i)} />)}</Card>}
      {d?.next ? <Btn kind="ghost" title={$t(K + 'more', 'Show more')} disabled={busy} onPress={() => load(d.next!)} /> : null}{d ? <Text style={[T.small, gap]}>{d.note}</Text> : null}{d?.tell && here ? <AddPlace side="glow" kinds={d.add ?? []} at={here} where={$t(K + 'add_here', 'Stand at the place, press “Near me”, then fill this in. Our team looks at it first.')} /> : null}</> : null}
    {saved.err ? <LoadState err={saved.err} onRetry={saved.load} /> : null}
    {saved.d?.items.length ? <><Text style={head()}>{$t(K + 'lists', 'My lists')}</Text>{saved.d.items.map(l => <Card key={l.id} style={{ marginBottom: S.sm }}><Text style={T.h3}>{l.name}</Text><Text style={T.small}>{l.items.map(x => x.name).join(', ') || $t(K + 'empty', 'Nothing in it yet')}</Text>
      <Btn small kind="ghost" title={$t(K + 'drop', 'Delete list')} onPress={async () => { if (await confirm({ title: $t(K + 'drop_ask', 'Delete this list?'), destructive: true })) { try { saved.put(await call('DELETE', `/business-lists/${e(l.id)}`)); } catch (x) { show(failed(x), 'err'); } } }} /></Card>)}</> : null}
    {asked.d?.items.length ? <><Text style={head()}>{$t(K + 'asked', 'What you asked us')}</Text><Card style={{ paddingVertical: vsp(4) }}>{asked.d.items.map(x => <Row key={x.what + x.id} title={x.name} sub={[x.what === 'mine' ? $t(K + 'mine', 'This is my business') : $t(K + 'away', 'Take it away'), x.state === 'new' ? $t(K + 'wait', 'We are looking at it') : x.answer].filter(Boolean).join(' · ')} />)}</Card></> : null}
  </Screen>
    {open ? <One i={open} page={d} lists={saved.d?.items ?? []} close={() => setOpen(null)} go={go} map={() => { const i = open; setOpen(null); navigation.navigate('CityMap', { side: 'glow', lat: i.lat, lng: i.lng, zoom: 16 }); }} kept={r => saved.put(r)} done={r => { asked.put(r); setOpen(null); show($t(K + 'sent', 'Sent. A person looks at it and you get an answer.')); }} /> : null}{toast}</View>;
}

/** Comes up from below; a touch beside it closes it. */
function Sheet({ onClose, children }: { onClose: () => void; children: React.ReactNode }) {
  return <MoModal visible transparent animationType="slide" onRequestClose={onClose}><Pressable style={{ flex: 1, backgroundColor: 'rgba(0,0,0,0.35)' }} onPress={onClose} accessibilityLabel={$t(K + 'close', 'Close')} />
    <View style={{ maxHeight: '80%', backgroundColor: C.surface, borderTopLeftRadius: 28, borderTopRightRadius: 28 }}><ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: vsp(20), paddingBottom: vsp(34) }}>{children}</ScrollView></View></MoModal>;
}

/** One listing: where it comes from, and what can be done with it. */
function One({ i, page, lists, close, go, map, kept, done }: { i: Item; page: Page | null; lists: Saved[]; close: () => void; go: (i: Item) => void; map: () => void; kept: (r: any) => void; done: (r: any) => void }) {
  const [photo, setPhoto] = useState<string | null>(null), [step, setStep] = useState<'' | 'mine' | 'away' | 'list'>(''), [text, setText] = useState(''), [why, setWhy] = useState(''), [err, setErr] = useState(''), [busy, setBusy] = useState(false); const { mayClaim = false, why: whys = [] } = page ?? {};
  const run = async (fn: () => Promise<void>) => { setBusy(true); setErr(''); try { await fn(); } catch (x) { setErr(failed(x)); } finally { setBusy(false); } };
  const put = (l: Saved | null) => run(async () => { const items = [...(l?.items ?? []), { type: i.type, id: i.id, name: i.name }]; kept(await call('PUT', `/business-lists/${l ? e(l.id) : 'new'}`, { name: l?.name ?? text.trim(), items })); close(); });
  return <Sheet onClose={close}><Text style={T.h2}>{i.name}</Text><Text style={T.body}>{[i.what, i.where, i.km !== null ? distance(i.km) : ''].filter(Boolean).join(' · ')}</Text>
    <View style={[wrap, gap]}><Tag label={i.claimed ? (i.type === 'place' ? i.claimed.name : $t(K + 'in', 'In LoopVib')) : $t(K + 'not_claimed', 'Not claimed')} />{i.open === true ? <Tag label={$t(K + 'open', 'Open now')} /> : i.open === false ? <Tag label={$t(K + 'shut', 'Closed now')} /> : null}</View>
    {i.hours ? <Text style={[T.small, gap]}>{i.hours}</Text> : null}<Text style={[T.small, gap]}>{$t(K + 'source', 'Source: {s}').replace('{s}', i.source)}{i.sourceAt ? ` · ${dateTime(i.sourceAt)}` : ''}</Text>
    {step === '' ? <View style={gap}>{i.claimed ? <Btn title={$t(K + 'page', 'Open its page')} onPress={() => go(i)} /> : null}{i.lat !== undefined ? <Btn kind="ghost" title={$t(K + 'map', 'Show on VibeMap')} onPress={map} /> : null}<Btn kind="ghost" title={$t(K + 'keep', 'Add to a list')} onPress={() => setStep('list')} />
      {i.type === 'place' && !i.claimed && mayClaim ? <Btn kind="ghost" title={$t(K + 'mine', 'This is my business')} onPress={() => setStep('mine')} /> : null}{i.type === 'place' ? <Btn kind="ghost" title={$t(K + 'away_ask', 'Ask to take it away')} onPress={() => setStep('away')} /> : null}</View>
    : step === 'list' ? <View style={gap}><View style={wrap}>{lists.map(l => <Chip key={l.id} label={l.name} onPress={() => { if (!busy) put(l); }} />)}</View><Field label={$t(K + 'new_list', 'Name of a new list')} value={text} onChangeText={setText} maxLength={40} /><Btn title={$t(K + 'make', 'Make it and add')} disabled={busy || !text.trim()} onPress={() => put(null)} /></View>
    : <View style={gap}>{step === 'away' ? <View style={wrap}>{whys.map(w => <Chip key={w.key} label={w.name} active={why === w.key} onPress={() => setWhy(w.key)} />)}</View> : null}
      <Field label={step === 'mine' ? $t(K + 'how', 'How can we see that it is yours?') : $t(K + 'else', 'Anything else? (optional)')} value={text} onChangeText={setText} maxLength={300} multiline />
      {step === 'mine' ? <ClaimSms pid={i.id} done={() => { call('GET', '/business-list/asked').then(done, () => close()); }} /> : null}{step === 'mine' ? <View style={gap}><Btn small kind="ghost" title={photo ? $t(K + 'photo_other', 'Photo added. Take another') : $t(K + 'photo', 'Add a photo, for example of the shop board')} disabled={busy} onPress={() => run(async () => { const p = await photosUp('gallery', 1); if (p[0]) setPhoto(p[0]); })} /><Text style={T.small}>{$t(K + 'photo_who', 'Optional. Only our team sees it, and it is taken away after the answer. No Aadhaar, please.')}</Text></View> : null}
      <Btn title={$t(K + 'send', 'Send')} disabled={busy || (step === 'mine' ? text.trim().length < 5 : !why)} onPress={() => run(async () => done(await call('POST', `/business-list/${e(i.id)}/${step === 'mine' ? 'mine' : 'remove'}`, step === 'mine' ? { note: text.trim(), photo } : { why, text: text.trim() })))} /></View>}
    {step === '' && i.type === 'place' ? <PlaceMore pid={i.id} /> : null}
    {step === '' && page?.tell && i.type === 'place' && i.lat !== undefined && i.lng !== undefined ? <ReportPlace side="glow" place={{ id: i.id, lat: i.lat, lng: i.lng }} /> : null}
    {err ? <Text accessibilityRole="alert" style={[T.body, gap]}>{err}</Text> : null}</Sheet>;
}

/** State, then district: from the open list of places the staff imported. */
function District({ pick }: { pick: (id: string, name: string) => void }) {
  const [show, setShow] = useState(false), [states, setStates] = useState<{ code: string; name: string }[]>([]), [st, setSt] = useState(''), [q, setQ] = useState(''), [ds, setDs] = useState<Named[]>([]);
  useEffect(() => { if (show && !states.length) call<{ code: string; name: string }[]>('GET', '/geo/states').then(setStates).catch(() => {}); }, [show, states.length]);
  useEffect(() => { if (!st) return; let live = true; const t = setTimeout(() => call<Named[]>('GET', `/geo/states/${e(st)}/districts?q=${e(q.trim())}`).then(r => { if (live) setDs(r); }).catch(() => {}), q ? 250 : 0); return () => { live = false; clearTimeout(t); }; }, [st, q]);
  if (!show) return <Btn kind="ghost" title={$t(K + 'district', 'Choose a district')} onPress={() => setShow(true)} />;
  return <View>{!st ? <View style={wrap}>{states.map(s => <Chip key={s.code} label={s.name} onPress={() => setSt(s.code)} />)}</View> : <><Field label={$t(K + 'find_district', 'Find a district')} value={q} onChangeText={setQ} maxLength={60} />
    <View style={wrap}><Chip label={$t(K + 'other_state', 'Another state')} onPress={() => { setSt(''); setDs([]); setQ(''); }} />{ds.slice(0, 40).map(x => <Chip key={x.id} label={x.name} onPress={() => { setShow(false); pick(x.id, x.name); }} />)}</View></>}</View>;
}
