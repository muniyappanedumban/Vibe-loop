// The campaign's ad groups, what worked with ideas, and choosing how an ad looks: the website's Levels page in the app, on the same server switches (adGroups, adsDayReports, adsFormatPage; all OFF).
import React, { useCallback, useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { S, T, C } from '../theme/tokens';
import { Btn, Chip, Field, LoadState, Row, Segmented, Toggle } from '../components/UI';
import { Card } from '../components/CompactCard';
import { Icon, type IconName } from '../components/Icon';
import { LocationPicker } from '../components/LocationPicker';
import { RadiusPick } from '../components/RadiusMap';
import { moduleCall } from '../lib/api';
import { LANG_NAMES, t as $t } from '../lib/config';
import { rupees } from '../lib/billPreview';
import { AD_LANGS, WEEK } from '../lib/shopAd';
import { aim, dayLetter, groupsProblem, LOOKS, LOOK_NAMES, MAX_GROUPS, nextGroup, putAd, share, type Group, type Look, type Parts, type PartRow } from '../lib/adLevels';
import { useAdOptions } from './shopAd';

const call = moduleCall('ads'); const K = 'app.ads.levels.'; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const; const lookName = (f: string) => LOOK_NAMES[f] ?? f.replace(/_/g, ' ');
const LIKES = ['Food', 'Travel', 'Comedy', 'Music', 'Art', 'Finance', 'Tech', 'Sports', 'Fitness', 'Fashion', 'Gaming', 'Movies', 'Books', 'Education', 'Nature', 'Life'];

/** Both parts of one campaign, each only while it is open here. */
export function CampaignLevels({ id, budget, ended }: { id: string; budget: number; ended: boolean }) {
  const o = useAdOptions(); if (!o) return null;
  return <>{o.on.parts ? <WhatWorked id={id} /> : null}{o.on.groups ? <Groups id={id} budget={budget} ended={ended} /> : null}</>;
}

// ---------------- what worked ----------------
function Bars({ title, rows }: { title: string; rows: { name: string; value: string; part: number }[] }) {
  if (!rows.length) return null;
  return <View style={{ marginTop: S.md }}><Text style={T.h3}>{title}</Text>{rows.map((r, i) => <View key={i} accessible accessibilityLabel={`${r.name}: ${r.value}`} style={{ marginTop: S.sm }}>
    <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm }}><Text style={[T.body, { flexShrink: 1 }]}>{r.name}</Text><Text style={T.small}>{r.value}</Text></View>
    <View style={{ height: 6, borderRadius: 3, backgroundColor: C.line, marginTop: 4, overflow: 'hidden' }}><View style={{ height: 6, borderRadius: 3, width: `${r.part}%`, backgroundColor: C.violet }} /></View></View>)}</View>;
}
function WhatWorked({ id }: { id: string }) {
  const [days, setDays] = useState<'7' | '30'>('7'), [p, setP] = useState<Parts | null>(null), [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { let live = true; setErr(null); call<Parts>('GET', `/business/campaigns/${encodeURIComponent(id)}/parts?days=${days}`).then(r => { if (live) setP(r); }, (e: any) => { if (live) setErr(e.message); }); return () => { live = false; }; }, [id, days]);
  useEffect(load, [load]);
  const taps = (r: PartRow) => r.few ? $t(K + 'few', 'Too few people') : $t(K + 'taps_of', '{a} taps of {b}').replace('{a}', String(r.clicks ?? 0)).replace('{b}', (r.impressions ?? 0).toLocaleString('en-IN'));
  const rows = (l: PartRow[], name: (r: PartRow) => string) => l.map(r => ({ name: name(r), value: taps(r), part: share(r.clicks, l.map(x => x.clicks)) })); const top = (p?.days ?? []).map(d => d.clicks);
  return <Card style={{ marginTop: S.md }}><Text style={T.h2}>{$t(K + 'worked', 'What worked')}</Text>
    <Segmented options={[{ key: '7', label: $t(K + 'd7', '7 days') }, { key: '30', label: $t(K + 'd30', '30 days') }]} value={days} onChange={setDays} style={{ marginTop: S.sm }} />
    {!p ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
      {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text> : null}
      <Text style={[T.h3, { marginTop: S.md }]}>{$t(K + 'each_day', 'Taps each day')}</Text>
      <View accessible accessibilityLabel={p.days.map(d => `${d.day}: ${d.none ? $t(K + 'not_shown', 'not shown') : taps(d)}`).join(', ')} style={{ flexDirection: 'row', alignItems: 'flex-end', gap: p.days.length > 7 ? 2 : 8, height: 116, marginTop: S.sm }}>
        {p.days.map(d => <View key={d.day} style={{ flex: 1, alignItems: 'center' }}>{p.days.length <= 7 ? <Text style={T.tiny}>{d.clicks ?? ''}</Text> : null}<View style={{ width: '100%', maxWidth: 30, height: d.clicks == null ? 2 : Math.max(3, share(d.clicks, top) * 0.76), borderRadius: 4, backgroundColor: d.clicks == null ? C.line : C.violet }} />{p.days.length <= 7 ? <Text style={[T.tiny, { marginTop: 4 }]}>{dayLetter(d.day!)}</Text> : null}</View>)}</View>
      <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'spent_note', '{s} spent. A day or part with fewer than {n} people shows no numbers.').replace('{s}', rupees(p.spent)).replace('{n}', String(p.fewUnder))}</Text>
      {p.leads ? <Text style={T.small}>{$t(K + 'leads', 'Forms and messages sent: {n}').replace('{n}', String(p.leads))}</Text> : null}
      <Bars title={$t(K + 'area', 'Which area worked')} rows={p.areas.map(a => ({ name: a.name || $t(K + 'other_places', 'Other places'), value: a.clicked == null ? $t(K + 'few_taps', '{n} people, few taps').replace('{n}', a.people.toLocaleString('en-IN')) : $t(K + 'tapped', '{a} of {b} tapped').replace('{a}', a.clicked.toLocaleString('en-IN')).replace('{b}', a.people.toLocaleString('en-IN')), part: share(a.clicked, p.areas.map(x => x.clicked)) }))} />
      <Bars title={$t(K + 'look', 'Which look worked')} rows={rows(p.formats, r => lookName(r.name))} />
      <Bars title={$t(K + 'ad', 'Which ad worked')} rows={p.ads.length > 1 ? rows(p.ads, r => lookName(r.name)) : []} />
      <Bars title={$t(K + 'group', 'Which ad group worked')} rows={rows(p.groups, r => r.name)} />
      <Text style={[T.h3, { marginTop: S.md }]}>{$t(K + 'ideas', 'Ideas')}</Text>
      {p.ideas.length ? p.ideas.map(i => <View key={i.title} style={{ marginTop: S.sm }}><Text style={T.body}>{i.title}</Text><Text style={T.small}>{i.why}</Text></View>) : <Text style={T.small}>{$t(K + 'no_ideas', 'No ideas yet. They come once enough people have seen the ad.')}</Text>}
      {p.ideas.length ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'ideas_note', 'Nothing changes until you change it.')}</Text> : null}</>}</Card>;
}

// ---------------- ad groups ----------------
type Ad = { id: string; title?: string; format: string }; type Limits = { enabled?: boolean; minKm: number; maxKm: number; map?: { url: string; credit?: string } | null };
function Groups({ id, budget, ended }: { id: string; budget: number; ended: boolean }) {
  const [gs, setGs] = useState<Group[] | null>(null), [was, setWas] = useState(''), [ads, setAds] = useState<Ad[]>([]), [rad, setRad] = useState<Limits | null>(null), [at, setAt] = useState<number | null>(null), [pick, setPick] = useState(false), [err, setErr] = useState<string | null>(null), [busy, setBusy] = useState(false);
  const load = useCallback(() => { let live = true; setErr(null); const base = `/business/campaigns/${encodeURIComponent(id)}`;
    Promise.all([call<{ groups: Group[] }>('GET', `${base}/groups`), call<{ creatives: Ad[] }>('GET', `${base}/creatives`), call<any>('GET', '/business/account')]).then(([g, c, a]) => { if (!live) return; setGs(g.groups); setWas(JSON.stringify(g.groups)); setAds(c.creatives ?? []); setRad(a?.policy?.radius ?? null); }, (e: any) => { if (live) setErr(e.message); }); return () => { live = false; }; }, [id]);
  useEffect(load, [load]);
  if (!gs) return <Card style={{ marginTop: S.md }}><Text style={T.h2}>{$t(K + 'groups', 'Ad groups')}</Text><LoadState loading={!err} err={err} onRetry={load} /></Card>;
  const no = groupsProblem(gs, budget), dirty = JSON.stringify(gs) !== was, g = at == null ? null : gs[at], put = (x: Group) => setGs(gs.map((y, i) => i === at ? x : y)), flip = (l: string[] | undefined, v: string) => (l ?? []).includes(v) ? l!.filter(x => x !== v) : [...(l ?? []), v];
  const save = async () => { if (busy) return; setBusy(true); setErr(null); try { const r = await call<{ groups: Group[] }>('PUT', `/business/campaigns/${encodeURIComponent(id)}/groups`, { groups: gs }); setGs(r.groups); setWas(JSON.stringify(r.groups)); } catch (e: any) { setErr(e.message); } finally { setBusy(false); } };
  const line = (x: Group) => [x.on ? '' : $t(K + 'off', 'Off'), x.targeting.radius ? $t(K + 'km_around', '{n} km around {place}').replace('{n}', String(x.targeting.radius.km)).replace('{place}', x.targeting.radius.label || $t(K + 'the_place', 'the place you chose')) : $t(K + 'same_place', 'Same place as the campaign'), x.dayCap ? $t(K + 'a_day', '{s} a day').replace('{s}', rupees(x.dayCap)) : '', x.creatives.length === 1 ? $t(K + 'one_ad', '1 ad') : $t(K + 'n_ads', '{n} ads').replace('{n}', String(x.creatives.length))].filter(Boolean).join(' · ');
  const r = g?.targeting.radius, h = g?.targeting.hours;
  return <Card style={{ marginTop: S.md }}><Text style={T.h2}>{$t(K + 'groups', 'Ad groups')}</Text><Text style={T.small}>{$t(K + 'groups_sub', 'A part of this campaign with its own place, people, hours and budget for a day.')}</Text>
    {gs.map((x, i) => <View key={x.id ?? i}><Row icon={at === i ? 'check' : 'layers'} title={x.name || $t(K + 'no_name', 'No name yet')} sub={line(x)} onPress={() => setAt(at === i ? null : i)} />
      {at !== i || !g ? null : <View pointerEvents={ended ? 'none' : 'auto'} style={{ paddingBottom: S.md, opacity: ended ? 0.6 : 1 }}>
        <Field label={$t(K + 'name', 'Name')} value={g.name} onChangeText={name => put({ ...g, name })} maxLength={60} />
        <Field label={$t(K + 'day_cap', 'Most for one day (₹, optional)')} value={g.dayCap ? String(Math.round(g.dayCap / 100)) : ''} onChangeText={v => { const n = Number(v.replace(/\D/g, '')); put({ ...g, dayCap: n ? n * 100 : undefined }); }} keyboardType="number-pad" maxLength={7} />
        <Row title={$t(K + 'is_on', 'This group is on')} right={<Toggle value={g.on} onChange={on => put({ ...g, on })} label={$t(K + 'is_on', 'This group is on')} />} />
        <Text style={T.h3}>{$t(K + 'where', 'Where')}</Text>
        {rad?.enabled ? <><Row icon="pin" title={r ? r.label || $t(K + 'the_place', 'the place you chose') : $t(K + 'same_place', 'Same place as the campaign')} sub={$t(K + 'tap_place', 'Tap to choose a place')} onPress={() => setPick(true)} right={r ? <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={() => put(aim(g, { radius: undefined }))} /> : undefined} />
          {r ? <RadiusPick at={r} km={r.km} bg={rad.map} limits={rad} onKm={km => put(aim(g, { radius: { ...r, km } }))} targeting={{ countries: ['IN'] }} /> : null}
          <LocationPicker visible={pick} onClose={() => setPick(false)} onPick={p => { setPick(false); if (p && p.lat != null && p.lng != null) put(aim(g, { radius: { lat: p.lat, lng: p.lng, km: Math.min(Math.max(5, rad.minKm), rad.maxKm), label: p.place } })); else if (p) setErr($t(K + 'from_list', 'Choose a place from the list, so we know where it is')); }} /></> : <Text style={T.small}>{$t(K + 'same_place', 'Same place as the campaign')}</Text>}
        <Text style={[T.h3, { marginTop: S.md }]}>{$t(K + 'langs', 'Languages')}</Text><Text style={T.small}>{$t(K + 'all_langs', 'Nothing chosen: every language.')}</Text><View style={wrap}>{AD_LANGS.map(k => <Chip key={k} label={(LANG_NAMES as Record<string, string>)[k] ?? k} active={!!g.targeting.langs?.includes(k)} onPress={() => put(aim(g, { langs: flip(g.targeting.langs, k) }))} />)}</View>
        <Text style={[T.h3, { marginTop: S.md }]}>{$t(K + 'likes', 'Likes')}</Text><Text style={T.small}>{$t(K + 'likes_sub', 'Only people who allow personal ads.')}</Text><View style={wrap}>{LIKES.map(k => <Chip key={k} label={k} active={!!g.targeting.interests?.includes(k)} onPress={() => put(aim(g, { interests: flip(g.targeting.interests, k) }))} />)}</View>
        <Text style={[T.h3, { marginTop: S.md }]}>{$t(K + 'when', 'When')}</Text><View style={wrap}><Chip label={$t(K + 'all_day', 'All day')} active={!h} onPress={() => put(aim(g, { hours: undefined }))} /><Chip label={$t(K + 'hours', 'Choose hours')} active={!!h} onPress={() => { if (!h) put(aim(g, { hours: { days: [...WEEK], from: '17:00', to: '21:00' } })); }} /></View>
        {h ? <><View style={{ flexDirection: 'row', gap: S.md, marginTop: S.sm, alignItems: 'flex-end' }}><View style={{ flex: 1 }}><Field label={$t(K + 'from', 'From')} value={h.from} onChangeText={from => put(aim(g, { hours: { ...h, from } }))} keyboardType="numbers-and-punctuation" maxLength={5} /></View><View style={{ flex: 1 }}><Field label={$t(K + 'until', 'Until')} value={h.to} onChangeText={to => put(aim(g, { hours: { ...h, to } }))} keyboardType="numbers-and-punctuation" maxLength={5} /></View></View>
          <View style={wrap}>{WEEK.map(d => { const now = h.days ?? [...WEEK]; return <Chip key={d} label={d[0].toUpperCase() + d.slice(1)} active={now.includes(d)} onPress={() => { const next = WEEK.filter(x => x === d ? !now.includes(d) : now.includes(x)); if (next.length) put(aim(g, { hours: { ...h, days: next } })); }} />; })}</View></> : null}
        <Text style={[T.h3, { marginTop: S.md }]}>{$t(K + 'ads_in', 'Ads in this group')}</Text>{ads.length ? <View style={wrap}>{ads.map(a => <Chip key={a.id} label={a.title ? `${a.title} (${lookName(a.format)})` : lookName(a.format)} active={g.creatives.includes(a.id)} onPress={() => setGs(putAd(gs, i, a.id, !g.creatives.includes(a.id)))} />)}</View> : <Text style={T.small}>{$t(K + 'no_ads', 'This campaign has no separate ads yet.')}</Text>}
        <Btn small kind="danger" style={{ alignSelf: 'flex-start', marginTop: S.md }} title={$t(K + 'remove_group', 'Remove this group')} onPress={() => { setGs(gs.filter((_, k) => k !== i)); setAt(null); }} /></View>}</View>)}
    {no || err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: S.sm }]}>{no ?? err}</Text> : null}
    {ended ? null : <View style={wrap}>{gs.length < MAX_GROUPS ? <Btn small kind="ghost" icon="plus" title={$t(K + 'add', 'Add an ad group')} onPress={() => { setAt(gs.length); setGs([...gs, nextGroup(gs)]); }} /> : null}{dirty ? <Btn small title={busy ? '…' : $t(K + 'save', 'Save')} disabled={busy || !!no} onPress={save} /> : null}</View>}</Card>;
}

// ---------------- how it looks ----------------
export function LookPick({ open, look, onLook, problem }: { /** what the admin opened for this business */ open: string[]; look: Look | null; onLook: (k: Look | null) => void; problem: string | null }) {
  const more = open.some(k => !LOOKS.some(([x]) => x === k));
  const tile = (k: Look | null, name: string, line: string, icon: IconName) => <Pressable key={k ?? '-'} onPress={() => onLook(k)} accessibilityRole="radio" accessibilityState={{ checked: look === k }} accessibilityLabel={`${name}. ${line}`} style={{ width: '48%', flexGrow: 1, padding: S.md, borderRadius: 16, borderWidth: look === k ? 2 : 1, borderColor: look === k ? C.violet : C.line, gap: 4 }}><Icon name={icon} size={20} color={look === k ? C.violet : C.inkSoft} /><Text style={T.h3}>{name}</Text><Text style={T.small}>{line}</Text></Pressable>;
  return <View style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'how_look', 'How should it look?')}</Text>
    <View accessibilityRole="radiogroup" style={wrap}>{tile(null, $t(K + 'as_it_is', 'As it is'), $t(K + 'as_it_is_sub', 'Your post or profile, with your words'), 'user')}{LOOKS.filter(([k]) => open.includes(k)).map(([k, n, l, i]) => tile(k, n, l, i))}</View>
    {more ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'more_web', 'Ads for items, jobs, events and forms are made on the Ads Manager website.')}</Text> : null}
    {problem ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: S.sm }]}>{problem}</Text> : null}</View>;
}
