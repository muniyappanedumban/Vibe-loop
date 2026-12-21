// Next-phase parts for a business (backend next_ads.py, lead_plus.py, savings_goal.py). Every part hides unless its switch is on:
// weatherAds, regionalAdPacks, districtAds, budgetGuard, festivalBooster, footfallAds, webAds, leadPlus, festivalSavings (all OFF).
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Chip, Field } from '../components/UI';
import { Card } from '../components/CompactCard';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';

const K = 'app.ads.next.'; const enc = encodeURIComponent;
const said = (e: unknown) => (e instanceof Error ? e.message : $t(K + 'error', 'Something went wrong. Try again.'));
const SLOTS: [string, string][] = [['web_watch', 'Watch'], ['web_trending', 'Trending'], ['web_categories', 'Categories'], ['web_communities', 'Communities'], ['web_landing', 'Home page']];

type Next = { weather?: string; pack?: string; districts?: string[]; guardPct?: number; festivalBoost?: boolean; webSlots?: string[]; on: Record<string, boolean>; webOpen: Record<string, boolean> };

/** Under a campaign: weather, audience pack, districts, budget guard, festival boost, website places, and what came of it. */
export function CampaignNext({ cid }: { cid: string }) {
  const [d, setD] = useState<Next | null>(null); const [packs, setPacks] = useState<{ id: string; name: string }[]>([]); const [dist, setDist] = useState('');
  const [foot, setFoot] = useState<{ clicked: number; ordered: number } | null>(null); const [web, setWeb] = useState<{ slot: string; impressions: number; clicks: number }[]>([]);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const path = `/business/campaigns/${enc(cid)}`;
  const load = () => call<Next>('GET', `${path}/next`).then(x => { setD(x); setDist((x.districts ?? []).join(', ')); }).catch(() => setD(null));
  useEffect(() => { load(); }, [cid]);
  useEffect(() => { if (!d) return;
    if (d.on.regionalAdPacks) call<{ packs: { id: string; name: string }[] }>('GET', '/ads/packs').then(x => setPacks(x.packs ?? [])).catch(() => {});
    if (d.on.footfallAds) call<any>('GET', `${path}/footfall`).then(setFoot).catch(() => {});
    if (d.on.webAds) call<any>('GET', `${path}/web`).then(x => setWeb(x.slots ?? [])).catch(() => {}); }, [!!d]);
  if (!d || !Object.values(d.on).some(Boolean)) return null;
  const save = async (patch: Partial<Next>) => { setBusy(true); setMsg(null);
    const body = { weather: d.weather ?? null, pack: d.pack ?? null, districts: d.districts ?? [], guardPct: d.guardPct ?? null, festivalBoost: !!d.festivalBoost, webSlots: d.webSlots ?? [], ...patch };
    try { const x = await call<Next>('PUT', `${path}/next`, body); setD(x); setMsg($t(K + 'saved', 'Saved.')); } catch (e) { setMsg(said(e)); } finally { setBusy(false); } };
  const pick = (k: keyof Next, v: any) => save({ [k]: (d as any)[k] === v ? null : v } as any);
  return <Card style={{ marginTop: S.md, gap: S.sm }}>
    <Text style={T.h3}>{$t(K + 'title', 'When and where it shows')}</Text>
    {d.on.weatherAds ? <><Text style={T.small}>{$t(K + 'weather', 'Show only in this weather')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      {[['rain', $t(K + 'rain', 'Rain')], ['hot', $t(K + 'hot', 'Hot')], ['cold', $t(K + 'cold', 'Cold')]].map(([k, l]) => <Chip key={k} label={l} active={d.weather === k} onPress={() => void pick('weather', k)} />)}</View></> : null}
    {d.on.regionalAdPacks && packs.length ? <><Text style={T.small}>{$t(K + 'pack', 'Audience pack')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      {packs.map(p => <Chip key={p.id} label={p.name} active={d.pack === p.id} onPress={() => void pick('pack', p.id)} />)}</View></> : null}
    {d.on.districtAds ? <><Field label={$t(K + 'districts', 'Districts, with a comma between them')} value={dist} onChangeText={setDist} />
      <Btn small kind="ghost" title={$t(K + 'save_districts', 'Save districts')} disabled={busy} onPress={() => void save({ districts: dist.split(',').map(x => x.trim()).filter(Boolean) })} /></> : null}
    {d.on.budgetGuard ? <><Text style={T.small}>{$t(K + 'guard', 'Pause for the day when this share of the budget is spent')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      {[10, 20, 30, 50].map(n => <Chip key={n} label={`${n}%`} active={d.guardPct === n} onPress={() => void pick('guardPct', n)} />)}</View></> : null}
    {d.on.festivalBooster ? <Chip label={$t(K + 'festival', 'Show more on festival days')} active={!!d.festivalBoost} onPress={() => void save({ festivalBoost: !d.festivalBoost })} /> : null}
    {d.on.webAds && Object.values(d.webOpen).some(Boolean) ? <><Text style={T.small}>{$t(K + 'web', 'Also show on the LoopVib website (marked Sponsored, not charged)')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      {SLOTS.filter(([k]) => d.webOpen[k]).map(([k, l]) => { const has = (d.webSlots ?? []).includes(k); return <Chip key={k} label={l} active={has} onPress={() => void save({ webSlots: has ? (d.webSlots ?? []).filter(x => x !== k) : [...(d.webSlots ?? []), k] })} />; })}</View>
      {web.some(w => w.impressions) ? <Text style={T.small}>{web.filter(w => w.impressions).map(w => `${w.slot.replace('web_', '')}: ${w.impressions} views, ${w.clicks} clicks`).join(' · ')}</Text> : null}</> : null}
    {foot ? <Text style={T.small}>{$t(K + 'footfall', '{c} people clicked; {o} of them ordered from your stores within 7 days').replace('{c}', String(foot.clicked)).replace('{o}', String(foot.ordered))}</Text> : null}
    {msg ? <Text accessibilityLiveRegion="polite" style={T.small}>{msg}</Text> : null}
  </Card>;
}

/** Under the leads list: for each form, who gets new leads in turn, the Hush welcome, lead quality, and find by phone. */
export function LeadPlusPart() {
  const [forms, setForms] = useState<{ id: string; name: string }[] | null>(null); const [open, setOpen] = useState<string | null>(null);
  useEffect(() => { call<any[]>('GET', '/lead-forms').then(x => setForms((x ?? []).map(f => ({ id: f.id, name: f.name ?? f.title ?? f.id })))).catch(() => setForms(null)); }, []);
  if (!forms?.length) return null;
  return <Card style={{ marginTop: S.md, gap: S.sm }}><Text style={T.h3}>{$t(K + 'lead_title', 'Lead team and welcome')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{forms.map(f => <Chip key={f.id} label={f.name} active={open === f.id} onPress={() => setOpen(open === f.id ? null : f.id)} />)}</View>
    {open ? <LeadForm key={open} fid={open} /> : null}</Card>;
}

function LeadForm({ fid }: { fid: string }) {
  const p = `/lead-forms/${enc(fid)}`; const [team, setTeam] = useState(''); const [welcome, setWelcome] = useState(''); const [off, setOff] = useState(false);
  const [q, setQ] = useState<{ average: number | null } | null>(null); const [phone, setPhone] = useState(''); const [hits, setHits] = useState<any[] | null>(null); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { call<{ team: string[]; welcome: string }>('GET', `${p}/plus`).then(x => { setTeam(x.team.join(', ')); setWelcome(x.welcome); }).catch(() => setOff(true));
    call<any>('GET', `${p}/quality`).then(setQ).catch(() => {}); }, [fid]);
  if (off) return null;
  return <View style={{ gap: S.sm }}>
    <Field label={$t(K + 'team', 'Team, by @name, with commas (new leads go to each in turn)')} value={team} onChangeText={setTeam} autoCapitalize="none" />
    <Field label={$t(K + 'welcome', 'Welcome message in Hush (sent only to people who agreed)')} value={welcome} onChangeText={setWelcome} maxLength={300} multiline />
    <Btn small title={$t(K + 'save', 'Save')} onPress={() => call('PUT', `${p}/plus`, { team: team.split(',').map(x => x.trim()).filter(Boolean), welcome }).then(() => setMsg($t(K + 'saved', 'Saved.')), e => setMsg(said(e)))} />
    {q?.average != null ? <Text style={T.small}>{$t(K + 'quality', 'Lead quality: {n} out of 100').replace('{n}', String(q.average))}</Text> : null}
    <Field label={$t(K + 'find', 'Find a lead by phone')} value={phone} onChangeText={setPhone} keyboardType="phone-pad" />
    <Btn small kind="ghost" title={$t(K + 'search', 'Search')} disabled={phone.replace(/\D/g, '').length < 10} onPress={() => call<any>('GET', `${p}/search?phone=${enc(phone)}`).then(x => setHits(x.items ?? []), e => setMsg(said(e)))} />
    {hits ? hits.length ? hits.map(h => <Text key={h.id} style={T.small}>{h.status}{h.assignee ? ` · ${h.assignee}` : ''} · {new Date(h.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })}</Text>) : <Text style={T.small}>{$t(K + 'none', 'No lead with that number.')}</Text> : null}
    {msg ? <Text accessibilityLiveRegion="polite" style={T.small}>{msg}</Text> : null}
  </View>;
}

type Goal = { id: string; name: string; festival: string; target: number; saved: number; by: string; left: number; pct: number };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN')}`;
/** Festival savings goals (festivalSavings, OFF): the person's own record; the money stays in their bank. */
export function SavingsGoals() {
  const [d, setD] = useState<{ items: Goal[]; note: string } | null>(null); const [name, setName] = useState(''); const [amt, setAmt] = useState(''); const [add, setAdd] = useState<Record<string, string>>({}); const [msg, setMsg] = useState<string | null>(null);
  const load = () => call<any>('GET', '/me/savings-goals').then(setD).catch(() => setD(null)); useEffect(() => { load(); }, []);
  if (!d) return null;
  const run = (x: Promise<any>) => x.then(() => { setMsg(null); load(); }, e => setMsg(said(e)));
  return <Card style={{ marginTop: S.md, gap: S.sm }}><Text style={T.h3}>{$t(K + 'goals', 'Festival savings')}</Text><Text style={T.small}>{d.note}</Text>
    {d.items.map(g => <View key={g.id} style={{ gap: S.xs }}><Text style={T.body}>{g.name}{g.festival ? ` · ${g.festival}` : ''}</Text>
      <Text style={T.small}>{rs(g.saved)} / {rs(g.target)} · {g.pct}%</Text>
      <View style={{ height: 6, borderRadius: 3, backgroundColor: '#8884' }}><View style={{ width: `${g.pct}%`, height: 6, borderRadius: 3, backgroundColor: '#3a8' }} /></View>
      <View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'center' }}><View style={{ flex: 1 }}><Field label={$t(K + 'saved_now', 'Saved so far, in rupees')} keyboardType="decimal-pad" value={add[g.id] ?? ''} onChangeText={v => setAdd({ ...add, [g.id]: v })} /></View>
        <Btn small title={$t(K + 'update', 'Update')} disabled={!Number(add[g.id])} onPress={() => run(call('PUT', `/me/savings-goals/${enc(g.id)}`, { saved: Math.round(Number(add[g.id]) * 100) }))} />
        <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={() => run(call('DELETE', `/me/savings-goals/${enc(g.id)}`))} /></View></View>)}
    <Field label={$t(K + 'goal_name', 'What are you saving for?')} value={name} onChangeText={setName} maxLength={60} />
    <Field label={$t(K + 'goal_amt', 'Amount in rupees')} keyboardType="decimal-pad" value={amt} onChangeText={setAmt} />
    <Btn small title={$t(K + 'add_goal', 'Add goal')} disabled={name.trim().length < 2 || !(Number(amt) >= 1)} onPress={() => run(call('POST', '/me/savings-goals', { name: name.trim(), target: Math.round(Number(amt) * 100) }).then(() => { setName(''); setAmt(''); }))} />
    {msg ? <Text accessibilityLiveRegion="polite" style={T.small}>{msg}</Text> : null}
  </Card>;
}
