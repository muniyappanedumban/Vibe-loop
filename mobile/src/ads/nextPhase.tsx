// Next-phase parts for a business (backend next_ads.py, lead_plus.py, savings_goal.py). Every part hides unless its switch is on:
// weatherAds, regionalAdPacks, districtAds, budgetGuard, festivalBooster, footfallAds, webAds, leadPlus, festivalSavings (all OFF).
import { plainState } from '../lib/plainState';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Chip, Field } from '../components/UI';
import { Card } from '../components/CompactCard';
import { FieldRow } from '../components/FieldRow';
import { PhoneField } from '../components/PhoneField';
import { AskRajiHere } from '../components/AskRajiHere';
import { moduleCall } from '../lib/api';
import { useNewest } from '../lib/newest';
import { t as $t, useSwitch } from '../lib/config';
import { date, dateTime, rupees } from '../lib/locale';

const call = moduleCall('ads'); const K = 'app.ads.next.'; const enc = encodeURIComponent;
const said = (e: unknown) => (e instanceof Error ? e.message : $t(K + 'error', 'Something went wrong. Try again.'));
const SLOTS: [string, string][] = [['web_watch', 'Watch'], ['web_trending', 'Trending'], ['web_categories', 'Categories'], ['web_communities', 'Communities'], ['web_landing', 'Home page']];

type Next = { pincodes?: string[]; matchMode?: string | null; salaryWeek?: boolean; shelfStore?: string | null; stockProduct?: string | null; rivals?: string[]; weather?: string; pack?: string; districts?: string[]; guardPct?: number; festivalBoost?: boolean; webSlots?: string[]; on: Record<string, boolean>; webOpen: Record<string, boolean>; webFits?: boolean };

/** Under a campaign: weather, audience pack, districts, budget guard, festival boost, website places, and what came of it. */
export function CampaignNext({ cid }: { cid: string }) {
  const [d, setD] = useState<Next | null>(null); const [packs, setPacks] = useState<{ id: string; name: string }[]>([]); const [dist, setDist] = useState('');
  const [foot, setFoot] = useState<{ clicked: number | null; ordered: number | null } | null>(null); const [web, setWeb] = useState<{ slot: string; impressions: number; clicks: number }[]>([]);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [pins, setPins] = useState<string | null>(null); const [kw, setKw] = useState<string | null>(null); const [ng, setNg] = useState<string | null>(null);
  const [rq, setRq] = useState(''); const [rl, setRl] = useState<{ id: string; name: string }[]>([]); const [health, setHealth] = useState<{ score: number; fixes: { text: string }[] } | null>(null);
  const path = `/business/campaigns/${enc(cid)}`;
  useEffect(() => { call<any>('GET', `${path}/health`).then(setHealth).catch(() => setHealth(null)); }, [cid]);
  const load = () => call<Next>('GET', `${path}/next`).then(x => { setD(x); setDist((x.districts ?? []).join(', ')); }).catch(() => setD(null));
  useEffect(() => { load(); }, [cid]);
  useEffect(() => { if (!d) return;
    if (d.on.regionalAdPacks) call<{ items: { id: string; name: string }[] }>('GET', '/ads/packs').then(x => setPacks(x.items ?? [])).catch(() => {});
    if (d.on.footfallAds) call<any>('GET', `${path}/footfall`).then(setFoot).catch(() => {});
    if (d.on.webAds) call<any>('GET', `${path}/web`).then(x => setWeb(x.slots ?? [])).catch(() => {}); }, [!!d]);
  if (!d || !Object.values(d.on).some(Boolean)) return null;
  const save = async (patch: Partial<Next>) => { setBusy(true); setMsg(null);
    const body = { keywords: (d as any).keywords ?? [], negatives: (d as any).negatives ?? [], holdoutPct: (d as any).holdoutPct ?? null, repeatOnly: !!(d as any).repeatOnly, pincodes: d.pincodes ?? [], matchMode: d.matchMode ?? null, salaryWeek: !!d.salaryWeek, shelfStore: d.shelfStore ?? null, stockProduct: d.stockProduct ?? null, rivals: d.rivals ?? [], weather: d.weather ?? null, pack: d.pack ?? null, districts: d.districts ?? [], guardPct: d.guardPct ?? null, stopCpc: (d as any).stopCpc ?? null, festivalBoost: !!d.festivalBoost, webSlots: d.webSlots ?? [], ...patch };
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
      {web.some(w => w.impressions) ? <Text style={T.small}>{web.filter(w => w.impressions).map(w => `${w.slot.replace('web_', '')}: ${w.impressions} views, ${w.clicks} clicks`).join(' · ')}</Text> : null}
      {d.webFits === false && (d.webSlots ?? []).length ? <Text style={T.small}>{$t(K + 'web_fits', 'This ad is for some people or places only. The website does not know who is reading, so the ad is not shown there.')}</Text> : null}</> : null}
    {d.on.pincodeAds ? <><Field label={$t(K + 'pins', 'Pincodes, with a comma between them')} value={pins ?? (d.pincodes ?? []).join(', ')} onChangeText={setPins} keyboardType="number-pad" />
      <Btn small kind="ghost" title={$t(K + 'save_pins', 'Save pincodes')} disabled={busy || pins === null} onPress={() => void save({ pincodes: (pins ?? '').split(',').map(x => x.trim()).filter(Boolean) }).then(() => setPins(null))} /></> : null}
    {d.on.matchMode ? <><Text style={T.small}>{$t(K + 'match', 'While a big match is on')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      {[['pause', $t(K + 'm_pause', 'Pause')], ['boost', $t(K + 'm_boost', 'Show more')]].map(([k, l]) => <Chip key={k} label={l} active={d.matchMode === k} onPress={() => void pick('matchMode', k)} />)}</View></> : null}
    {d.on.salaryWeek ? <Chip label={$t(K + 'salary', 'Show more in salary week (1st to 7th)')} active={!!d.salaryWeek} onPress={() => void save({ salaryWeek: !d.salaryWeek })} /> : null}
    {d.on.rivalBlock ? <><Field label={$t(K + 'rival', 'Not right after a rival: search a business')} value={rq} onChangeText={v => { setRq(v); if (v.trim().length >= 2) call<any>('GET', `/ads/rivals?q=${enc(v.trim())}`).then(x => setRl(x.items ?? []), () => setRl([])); }} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{rl.map(x => { const has = (d.rivals ?? []).includes(x.id); return <Chip key={x.id} label={x.name} active={has} onPress={() => void save({ rivals: has ? (d.rivals ?? []).filter(y => y !== x.id) : [...(d.rivals ?? []), x.id] })} />; })}</View>
      {(d.rivals ?? []).length ? <Text style={T.small}>{$t(K + 'rivals_n', '{n} rivals named').replace('{n}', String((d.rivals ?? []).length))}</Text> : null}</> : null}
    {health ? <Text style={T.small}>{$t(K + 'health', 'Health {n}/100').replace('{n}', String(health.score))}{health.fixes.map(f => `\n• ${f.text}`).join('')}</Text> : null}
    {d.on.mkAttribution ? <><Text style={T.small}>{$t(K + 'holdout', 'Keep this share from seeing the ad, to measure lift')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      {[10, 20, 30].map(n => <Chip key={n} label={`${n}%`} active={(d as any).holdoutPct === n} onPress={() => void save({ holdoutPct: (d as any).holdoutPct === n ? null : n } as any)} />)}</View></> : null}
    {d.on.adKeywords ? <><Field label={$t(K + 'kw', 'Search words that show this ad, with commas')} value={kw ?? ((d as any).keywords ?? []).join(', ')} onChangeText={setKw} autoCapitalize="none" />
      <Field label={$t(K + 'neg', 'Words that never show it, with commas')} value={ng ?? ((d as any).negatives ?? []).join(', ')} onChangeText={setNg} autoCapitalize="none" />
      <Btn small kind="ghost" title={$t(K + 'save', 'Save')} disabled={busy || (kw === null && ng === null)} onPress={() => { const sp = (x: string | null, was: string[]) => x === null ? was : x.split(',').map(w => w.trim()).filter(Boolean); void save({ keywords: sp(kw, (d as any).keywords ?? []), negatives: sp(ng, (d as any).negatives ?? []) } as any).then(() => { setKw(null); setNg(null); }); }} /></> : null}
    {d.on.mkRetention ? <Chip label={$t(K + 'repeat_only', 'Only people who bought twice from me')} active={!!(d as any).repeatOnly} onPress={() => void save({ repeatOnly: !(d as any).repeatOnly } as any)} /> : null}
    {foot ? <Text style={T.small}>{$t(K + 'footfall', '{c} people clicked; {o} of them ordered from your stores within 7 days').replace('{c}', String(foot.clicked ?? $t(K + 'few', 'fewer than 50'))).replace('{o}', String(foot.ordered ?? $t(K + 'few', 'fewer than 50')))}</Text> : null}
    {msg ? <Text accessibilityLiveRegion="polite" style={T.small}>{msg}</Text> : null}
  </Card>;
}

/** Under the leads list: for each form, who gets new leads in turn, the Hush welcome, lead quality, and find by phone. */
export function LeadPlusPart() {
  const [forms, setForms] = useState<{ id: string; name: string }[] | null>(null); const [open, setOpen] = useState<string | null>(null);
  useEffect(() => { call<any[]>('GET', '/lead-forms').then(x => setForms((x ?? []).map(f => ({ id: f.id, name: f.name ?? f.title ?? f.id })))).catch(() => setForms(null)); }, []);
  if (!forms?.length) return null;
  return <Card style={{ marginTop: S.md, gap: S.sm }}><Text style={T.h3}>{$t(K + 'lead_title', 'Lead team and welcome')}</Text><LeadsTop /><AskRajiHere about={$t(K + 'raji_leads', 'Help me answer and follow up my leads')} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{forms.map(f => <Chip key={f.id} label={f.name} active={open === f.id} onPress={() => setOpen(open === f.id ? null : f.id)} />)}</View>
    {open ? <LeadForm key={open} fid={open} /> : null}</Card>;
}

function LeadForm({ fid }: { fid: string }) {
  const p = `/lead-forms/${enc(fid)}`; const [team, setTeam] = useState(''); const [welcome, setWelcome] = useState(''); const [off, setOff] = useState(false);
  const [q, setQ] = useState<{ average: number | null; items?: { band?: string }[] } | null>(null); const [phone, setPhone] = useState(''); const [hits, setHits] = useState<any[] | null>(null); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { call<{ team: string[]; welcome: string }>('GET', `${p}/plus`).then(x => { setTeam(x.team.join(', ')); setWelcome(x.welcome); }).catch(() => setOff(true));
    call<any>('GET', `${p}/quality`).then(setQ).catch(() => {}); }, [fid]);
  if (off) return <LeadNext fid={fid} />;
  return <View style={{ gap: S.sm }}>
    <Field label={$t(K + 'team', 'Team, by @name, with commas (new leads go to each in turn)')} value={team} onChangeText={setTeam} autoCapitalize="none" />
    <Field label={$t(K + 'welcome', 'Welcome message in Hush (sent only to people who agreed)')} value={welcome} onChangeText={setWelcome} maxLength={300} multiline />
    <Btn small title={$t(K + 'save', 'Save')} onPress={() => call('PUT', `${p}/plus`, { team: team.split(',').map(x => x.trim()).filter(Boolean), welcome }).then(() => setMsg($t(K + 'saved', 'Saved.')), e => setMsg(said(e)))} />
    {q?.average != null ? <Text style={T.small}>{$t(K + 'quality', 'Lead quality: {n} out of 100').replace('{n}', String(q.average))}{' · '}{['hot', 'warm', 'cold'].map(b => `${(q.items ?? []).filter(i => i.band === b).length} ${b}`).join(', ')}</Text> : null}
    <PhoneField label={$t(K + 'find', 'Find a lead by phone')} value={phone} onChange={setPhone} />
    <Btn small kind="ghost" title={$t(K + 'search', 'Search')} disabled={phone.replace(/\D/g, '').length < 10} onPress={() => call<any>('GET', `${p}/search?phone=${enc(phone)}`).then(x => setHits(x.items ?? []), e => setMsg(said(e)))} />
    {hits ? hits.length ? hits.map(h => <Text key={h.id} style={T.small}>{plainState(h.status, $t)}{h.assignee ? ` · ${h.assignee}` : ''} · {date(new Date(h.at), { day: 'numeric', month: 'numeric', year: 'numeric' })}</Text>) : <Text style={T.small}>{$t(K + 'none', 'No lead with that number.')}</Text> : null}
    <LeadNext fid={fid} />
    {msg ? <Text accessibilityLiveRegion="polite" style={T.small}>{msg}</Text> : null}
  </View>;
}

/** leads_next.py parts of one form: call-back times, board, cost per lead. Each hides when its switch is OFF. */
function LeadNext({ fid }: { fid: string }) {
  const p = `/lead-forms/${enc(fid)}`; const [slots, setSlots] = useState<string | null>(null); const [has, setHas] = useState(false);
  const [board, setBoard] = useState<{ step: string; count: number; items: { id: string; callback?: string }[] }[] | null>(null); const [cost, setCost] = useState<{ perLead: number; maxPaise: number; over: boolean; leads: number } | null>(null);
  const [max, setMax] = useState(''); const [pick, setPick] = useState<string | null>(null); const [quote, setQuote] = useState<string | null>(null); const [qi, setQi] = useState({ name: '', qty: '1', price: '', gst: '0' });
  const [told, setTold] = useState<string | null>(null); const [cons, setCons] = useState<{ canMessage: boolean; events: { what: string; at: number }[] } | null>(null);
  useEffect(() => { call<{ slots: string[] }>('GET', `${p}/callback`).then(x => { setHas(true); setSlots(x.slots.join(', ')); }).catch(() => setHas(false));
    call<any>('GET', `${p}/board`).then(x => setBoard(x.columns)).catch(() => setBoard(null)); call<any>('GET', `${p}/cost-alert`).then(setCost).catch(() => setCost(null)); }, [fid]);
  useEffect(() => { setCons(null); setQuote(null); if (pick) call<any>('GET', `${p}/responses/${enc(pick)}/consent`).then(setCons).catch(() => setCons(null)); }, [pick]);
  const when = (ms: number) => dateTime(new Date(ms), { dateStyle: 'medium', timeStyle: 'short' });
  return <View style={{ gap: S.sm }}>
    {has ? <><Field label={$t(K + 'slots', 'Call-back times people can pick, with commas')} value={slots ?? ''} onChangeText={setSlots} />
      <Btn small kind="ghost" title={$t(K + 'save', 'Save')} onPress={() => call('PUT', `${p}/callback`, { slots: (slots ?? '').split(',').map(x => x.trim()).filter(Boolean) }).then(() => setTold($t(K + 'saved', 'Saved.')), e => setTold(said(e)))} />{told ? <Text accessibilityLiveRegion="polite" style={T.small}>{told}</Text> : null}</> : null}
    {board ? <><Text style={T.h3}>{$t(K + 'board', 'Lead board')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      {board.filter(c => c.count).map(c => <Chip key={c.step} label={`${c.step.replace('_', ' ')} ${c.count}`} active={c.items.some(i => i.id === pick)} onPress={() => setPick(c.items[0]?.id ?? null)} />)}</View>
      {pick ? <Text style={T.small}>{$t(K + 'lead_open', 'Lead {id}').replace('{id}', pick)}{board.flatMap(c => c.items).find(i => i.id === pick)?.callback ? ` · ${$t(K + 'callback', 'call back')}: ${board.flatMap(c => c.items).find(i => i.id === pick)?.callback}` : ''}</Text> : null}</> : null}
    {cons ? <View>{cons.events.map((e, i) => <Text key={i} style={T.small}>{when(e.at)} · {e.what}</Text>)}<Text style={T.small}>{cons.canMessage ? $t(K + 'may_msg', 'You may message them.') : $t(K + 'no_msg', 'They did not agree to messages.')}</Text></View> : null}
    {pick ? <><Text style={T.small}>{$t(K + 'quote', 'Make a quote for this lead')}</Text>
      <View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'flex-end' }}><View style={{ flex: 2 }}><Field label={$t(K + 'q_item', 'Item')} value={qi.name} onChangeText={v => setQi({ ...qi, name: v })} /></View>
        <View style={{ flex: 1 }}><Field label={$t(K + 'q_qty', 'Qty')} keyboardType="number-pad" value={qi.qty} onChangeText={v => setQi({ ...qi, qty: v })} /></View>
        <View style={{ flex: 1 }}><Field label={$t(K + 'q_price', 'Price ₹')} keyboardType="decimal-pad" value={qi.price} onChangeText={v => setQi({ ...qi, price: v })} /></View>
        <View style={{ flex: 1 }}><Field label={$t("app.ads.nextPhase.gst", "GST %")} keyboardType="decimal-pad" value={qi.gst} onChangeText={v => setQi({ ...qi, gst: v })} /></View></View>
      <Btn small kind="ghost" title={$t(K + 'q_make', 'Make quote')} disabled={!qi.name.trim() || !(Number(qi.price) >= 0) || !(Number(qi.qty) >= 1)} onPress={() => call<any>('POST', `${p}/responses/${enc(pick)}/quote`, { items: [{ name: qi.name.trim(), qty: Number(qi.qty), price: Math.round(Number(qi.price) * 100) }], gstPct: Number(qi.gst) || 0 }).then(x => setQuote(x.text), e => setQuote(said(e)))} />
      {quote ? <Text selectable style={T.small}>{quote}</Text> : null}</> : null}
    {cost ? <><Text style={[T.small, cost.over ? { fontWeight: '700' } : null]}>{$t(K + 'cpl', 'Cost per lead: {n}').replace('{n}', rs(cost.perLead))}{cost.over ? ' · ' + $t(K + 'cpl_over', 'above your limit') : ''}</Text>
      <FieldRow style={{ gap: S.sm }}><Field label={$t(K + 'cpl_max', 'Most per lead, rupees')} keyboardType="decimal-pad" value={max} onChangeText={setMax} />
        <Btn small kind="ghost" title={$t(K + 'save', 'Save')} disabled={!max} onPress={() => call<any>('PUT', `${p}/cost-alert`, { maxPaise: Math.round(Number(max) * 100) }).then(x => { setCost(x); setMax(''); setTold($t(K + 'saved', 'Saved.')); }, e => setTold(said(e)))} /></FieldRow></> : null}
  </View>;
}

/** Above the forms: leads waiting too long (with a first reply to copy), the team's league, festival words. Each hides when OFF. */
function LeadsTop() {
  const [w, setW] = useState<{ hours: number; items: { id: string; waitingHours: number }[]; draft: string } | null>(null); const [lg, setLg] = useState<{ member: string; won: number }[] | null>(null); const [fest, setFest] = useState<{ id: string; name: string; purpose: string; thanks: string }[] | null>(null); const [f, setF] = useState<string | null>(null);
  useEffect(() => { call<any>('GET', '/business/leads/waiting').then(setW).catch(() => setW(null)); call<any>('GET', '/business/leads/league').then(x => setLg(x.items)).catch(() => setLg(null)); call<any>('GET', '/lead-templates/festival').then(x => setFest(x.items)).catch(() => setFest(null)); }, []);
  const one = fest?.find(x => x.id === f);
  return <View style={{ gap: S.sm }}>
    {w?.items.length ? <><Text style={T.body}>{$t(K + 'waiting', '{n} leads waiting more than {h} hours').replace('{n}', String(w.items.length)).replace('{h}', String(w.hours))}</Text><Text selectable style={T.small}>{w.draft}</Text></> : null}
    {lg?.length ? <Text style={T.small}>{$t(K + 'league', 'Won this week')}: {lg.map(x => `@${x.member} ${x.won}`).join(' · ')}</Text> : null}
    {fest ? <><Text style={T.small}>{$t(K + 'festival_words', 'Festival form words')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{fest.map(x => <Chip key={x.id} label={x.name} active={f === x.id} onPress={() => setF(f === x.id ? null : x.id)} />)}</View>
      {one ? <Text selectable style={T.small}>{one.purpose}{'\n'}{one.thanks}</Text> : null}</> : null}
  </View>;
}

type Goal = { id: string; name: string; festival: string; target: number; saved: number; by: string; left: number; pct: number };
const rs = (p: number) => rupees(p);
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
      <FieldRow style={{ gap: S.sm }}><Field label={$t(K + 'saved_now', 'Saved so far, in rupees')} keyboardType="decimal-pad" value={add[g.id] ?? ''} onChangeText={v => setAdd({ ...add, [g.id]: v })} />
        <Btn small title={$t(K + 'update', 'Update')} disabled={!Number(add[g.id])} onPress={() => run(call('PUT', `/me/savings-goals/${enc(g.id)}`, { saved: Math.round(Number(add[g.id]) * 100) }))} />
        <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={() => run(call('DELETE', `/me/savings-goals/${enc(g.id)}`))} /></FieldRow></View>)}
    <Field label={$t(K + 'goal_name', 'What are you saving for?')} value={name} onChangeText={setName} maxLength={60} />
    <Field label={$t(K + 'goal_amt', 'Amount in rupees')} keyboardType="decimal-pad" value={amt} onChangeText={setAmt} />
    <Btn small title={$t(K + 'add_goal', 'Add goal')} disabled={name.trim().length < 2 || !(Number(amt) >= 1)} onPress={() => run(call('POST', '/me/savings-goals', { name: name.trim(), target: Math.round(Number(amt) * 100) }).then(() => { setName(''); setAmt(''); }))} />
    {msg ? <Text accessibilityLiveRegion="polite" style={T.small}>{msg}</Text> : null}
  </Card>;
}

/** On the Ads home: yesterday's numbers to Hush (adDailyHush) and giving ad balance to a partner (adCreditGift). Hidden when OFF. */
export function AdsExtras() {
  const on = { adDailyHush: useSwitch('adDailyHush'), adCreditGift: useSwitch('adCreditGift') };
  const [daily, setDaily] = useState<boolean | null>(null);
  useEffect(() => { if (on.adDailyHush) call<{ on: boolean }>('GET', '/business/ads/yesterday/daily').then(x => setDaily(x.on), () => setDaily(null)); }, [on.adDailyHush]);
  const [msg, setMsg] = useState<string | null>(null); const [to, setTo] = useState(''); const [amt, setAmt] = useState(''); const [hits, setHits] = useState<{ id: string; name: string }[]>([]);
  if (!on.adDailyHush && !on.adCreditGift) return null;
  return <Card style={{ marginTop: S.md, gap: S.sm }}>
    {on.adDailyHush ? <Btn small kind="ghost" title={$t(K + 'to_hush', "Send yesterday's numbers to Hush")} onPress={() => call<any>('POST', '/business/ads/yesterday/hush').then(x => setMsg(x.text), e => setMsg(said(e)))} /> : null}
    {on.adDailyHush && daily !== null ? <Chip label={$t(K + 'daily', 'Send it every morning at 9')} active={daily} onPress={() => call<{ on: boolean }>('PUT', '/business/ads/yesterday/daily', { on: !daily }).then(x => setDaily(x.on), e => setMsg(said(e)))} /> : null}
    {on.adCreditGift ? <><Text style={T.h3}>{$t(K + 'gift', 'Give ad balance to a partner')}</Text>
      <Field label={$t(K + 'gift_to', 'Search the business')} value={to} onChangeText={v => { setTo(v); if (v.trim().length >= 2) call<any>('GET', `/ads/rivals?q=${enc(v.trim())}`).then(x => setHits(x.items ?? []), () => setHits([])); }} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{hits.map(h => <Chip key={h.id} label={h.name} active={to === h.id} onPress={() => setTo(h.id)} />)}</View>
      <Field label={$t(K + 'goal_amt', 'Amount in rupees')} keyboardType="decimal-pad" value={amt} onChangeText={setAmt} />
      <Btn small title={$t(K + 'gift_ask', 'Ask to give (staff approve)')} disabled={!hits.some(h => h.id === to) || !(Number(amt) >= 1)} onPress={() => call('POST', '/business/ads/gifts', { to, amount: Math.round(Number(amt) * 100) }).then(() => setMsg($t(K + 'gift_sent', 'Sent to staff for approval.')), e => setMsg(said(e)))} /></> : null}
    {msg ? <Text accessibilityLiveRegion="polite" style={T.small}>{msg}</Text> : null}
  </Card>;
}

/** Performance marketing for one campaign (marketing_plus.py). Each block hides while its switch is OFF (the server answers 404). */
export function CampaignMarketing({ cid }: { cid: string }) {
  const p = `/business/campaigns/${enc(cid)}`;
  const [opt, setOpt] = useState<any>(null); const [ap, setAp] = useState<any>(null); const [fun, setFun] = useState<any>(null); const [fat, setFat] = useState<any>(null);
  const [land, setLand] = useState<any>(undefined); const [lift, setLift] = useState<any>(null); const [tgt, setTgt] = useState(''); const [url, setUrl] = useState(''); const [utm, setUtm] = useState<string | null>(null);
  const [lt, setLt] = useState({ title: '', body: '', formId: '' }); const [msg, setMsg] = useState<string | null>(null);
  const [fee, setFee] = useState<any>(null);
  const load = () => { call<any>('GET', `${p}/optimise`).then(setOpt, () => setOpt(null)); call<any>('GET', `${p}/auto-places`).then(setAp, () => setAp(null)); call<any>('GET', `${p}/funnel`).then(setFun, () => setFun(null));
    call<any>('GET', `${p}/fatigue`).then(setFat, () => setFat(null)); call<any>('GET', `${p}/lift`).then(setLift, () => setLift(null)); call<any>('GET', `${p}/fees`).then(x => setFee(x?.lines?.length ? x : null), () => setFee(null));
    call<any>('GET', `${p}/landing-page`).then(x => { setLand(x ?? null); if (x) setLt({ title: x.title, body: x.body, formId: x.formId ?? '' }); }, () => setLand(undefined)); };
  useEffect(load, [cid]);
  const run = (x: Promise<any>) => x.then(() => { setMsg($t(K + 'saved', 'Saved.')); load(); }, er => setMsg(said(er)));
  if (!opt && !ap && !fun && !fat && land === undefined && !lift) return null;
  const pct = (n: number | null) => (n == null ? '-' : `${n}%`);
  return <Card style={{ marginTop: S.md, gap: S.sm }}><Text style={T.h3}>{$t(K + 'mk', 'Results')}</Text>
    {fee ? <Text style={T.small}>{$t(K + 'fee_test', 'Fees for these extras (test only, nothing is charged): {n}').replace('{n}', rs(fee.totalPaise))}</Text> : null}
    {opt ? <><Text style={T.small}>{$t(K + 'cpr', 'Cost per result ({what}): {n}').replace('{what}', opt.resultIs).replace('{n}', opt.costPerResult != null ? rs(opt.costPerResult) : '-')} · {$t(K + 'target', 'target')} {opt.target ? rs(opt.target) : '-'}</Text>
      <FieldRow style={{ gap: S.sm }}><Field label={$t(K + 'target_in', 'Target cost per result, rupees')} keyboardType="decimal-pad" value={tgt} onChangeText={setTgt} />
        <Btn small kind="ghost" title={$t(K + 'apply', 'Apply')} disabled={!(Number(tgt) >= 1)} onPress={() => run(call('POST', `${p}/optimise/set`, { targetPaise: Math.round(Number(tgt) * 100), apply: true }))} /></FieldRow>
      <Text style={T.small}>{opt.note}</Text></> : null}
    {ap ? <><Text style={T.small}>{ap.places.map((x: any) => x.impressions == null ? `${x.placement}: -` : `${x.placement}: ${x.impressions} views, CTR ${pct(x.ctr)}`).join(' · ')}</Text>
      {ap.keep.length < ap.places.length ? <Btn small kind="ghost" title={$t(K + 'keep_places', 'Keep only {p}').replace('{p}', ap.keep.join(', '))} onPress={() => run(call('POST', `${p}/auto-places/apply`))} /> : <Text style={T.small}>{ap.note}</Text>}</> : null}
    {fun ? <View>{fun.steps.map((s: any) => <Text key={s.step} style={T.small}>{s.step}: {s.people ?? $t(K + 'few', 'fewer than 50')}</Text>)}</View> : null}
    {fat ? <Text style={T.small}>{fat.byTimesSeen.map((r: any) => `${$t(K + 'seen', 'seen')} ${r.seen}: ${pct(r.tapRate)}`).join(' · ')}{fat.advice ? `\n${fat.advice}` : ''}</Text> : null}
    {lift && lift.holdoutPct ? <Text style={T.small}>{$t(K + 'lift', 'Lift')}: {lift.lift != null ? `${Math.round(lift.lift * 100)}%` : '-'} · {lift.note}</Text> : null}
    {opt || ap ? <><Field label={$t(K + 'utm', 'Your website link, for a tracked link')} value={url} onChangeText={setUrl} autoCapitalize="none" />
      <Btn small kind="ghost" title={$t(K + 'utm_make', 'Make link')} disabled={url.length < 8} onPress={() => call<any>('GET', `${p}/utm?url=${enc(url)}`).then(x => setUtm(x.url), er => setUtm(said(er)))} />
      {utm ? <Text selectable style={T.small}>{utm}</Text> : null}</> : null}
    {land !== undefined ? <><Text style={T.body}>{$t(K + 'landing', 'Simple page for this ad')}</Text>
      <Field label={$t(K + 'l_title', 'Title')} value={lt.title} onChangeText={v => setLt({ ...lt, title: v })} maxLength={80} />
      <Field label={$t(K + 'l_body', 'Words')} value={lt.body} onChangeText={v => setLt({ ...lt, body: v })} maxLength={1000} multiline />
      <Field label={$t(K + 'l_form', 'Lead form id (optional)')} value={lt.formId} onChangeText={v => setLt({ ...lt, formId: v })} autoCapitalize="none" />
      <Btn small kind="ghost" title={$t(K + 'save', 'Save')} disabled={lt.title.trim().length < 3} onPress={() => run(call('PUT', `${p}/landing-page`, { title: lt.title.trim(), body: lt.body, formId: lt.formId.trim() || null }))} /></> : null}
    {msg ? <Text accessibilityLiveRegion="polite" style={T.small}>{msg}</Text> : null}
  </Card>;
}

/** Business-wide marketing: metrics to ROAS/CAC/LTV, attribution models, own analytics, events without code, RAJI suggestions, returning buyers. */
export function BusinessMarketing() {
  const [m, setM] = useState<any>(null); const [at, setAt] = useState<any>(null); const [model, setModel] = useState('last'); const [an, setAn] = useState<any>(null);
  const [ev, setEv] = useState<any>(null); const [adv, setAdv] = useState<any>(null); const [rep, setRep] = useState<any>(null); const [nn, setNn] = useState(''); const [nv, setNv] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { call<any>('GET', '/business/ads/metrics').then(setM, () => setM(null)); call<any>('GET', '/business/measure/analytics').then(setAn, () => setAn(null)); call<any>('GET', '/business/measure/events').then(setEv, () => setEv(null));
    call<any>('GET', '/business/ads/advice').then(setAdv, () => setAdv(null)); call<any>('GET', '/business/ads/repeat').then(setRep, () => setRep(null)); }, []);
  const askModel = useNewest(); useEffect(() => { askModel(call<any>('GET', `/business/measure/attribution?model=${model}`), setAt, () => setAt(null)); }, [model]);
  if (!m && !at && !an && !ev && !adv && !rep) return null;
  const n = (x: number | null, f: (y: number) => string = String) => (x == null ? '-' : f(x));
  return <Card style={{ marginTop: S.md, gap: S.sm }}><Text style={T.h3}>{$t(K + 'mk_biz', 'Marketing results')}</Text>
    {adv ? adv.items.map((x: any, i: number) => <Text key={i} style={T.small}>{$t("app.ads.nextPhase.raji", "RAJI:")} {x.text}</Text>) : null}
    {m ? <><Text style={T.small}>{$t(K + 'last_days', 'Last {d} days').replace('{d}', String(m.days))}: {$t(K + 'spend', 'spent')} {rs(m.spend)} · CTR {n(m.ctr, x => `${x}%`)} · CPC {n(m.cpc, rs)} · CPM {n(m.cpm, rs)} · CPA {n(m.cpa, rs)}</Text>
      <Text style={T.body}>{$t("app.ads.nextPhase.roas", "ROAS")} {n(m.roas, x => `${x}x`)} · CAC {n(m.cac, rs)} · LTV {n(m.ltv, rs)}</Text><Text style={T.small}>{m.ltvNote}</Text></> : null}
    {at ? <><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{[['first', $t(K + 'm_first', 'First tap')], ['last', $t(K + 'm_last', 'Last tap')], ['linear', $t(K + 'm_even', 'Even')], ['decay', $t(K + 'm_recent', 'Recent counts more')]].map(([k, l]) => <Chip key={k} label={l} active={model === k} onPress={() => setModel(k)} />)}</View>
      {at.campaigns.map((c: any) => <Text key={c.campaignId} style={T.small}>{c.name}: {c.conversions ?? $t(K + 'few', 'fewer than 50')}</Text>)}<Text style={T.small}>{$t(K + 'not_matched', 'Not matched to a tap: {n}').replace('{n}', String(at.notMatched))}</Text></> : null}
    {an ? <Text style={T.small}>{Object.entries(an.byEvent).map(([k, v]) => `${k} ${v}`).join(' · ') || $t(K + 'no_events', 'No events yet')}</Text> : null}
    {rep ? <Text style={T.small}>{$t(K + 'repeat', 'Returning buyers: {n}').replace('{n}', String(rep.repeatBuyers))}</Text> : null}
    {ev ? <><Text style={T.body}>{$t(K + 'events', 'Your events')}</Text>{ev.items.map((x: any) => <Text key={x.name} style={T.small}>{x.name} · {rs(x.value)}</Text>)}
      <View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'flex-end' }}><View style={{ flex: 2 }}><Field label={$t(K + 'ev_name', 'Name (a-z, _)')} value={nn} onChangeText={v => setNn(v.toLowerCase())} autoCapitalize="none" maxLength={14} /></View>
        <View style={{ flex: 1 }}><Field label={$t(K + 'q_price', 'Price ₹')} keyboardType="decimal-pad" value={nv} onChangeText={setNv} /></View></View>
      <Btn small kind="ghost" title={$t(K + 'ev_add', 'Add event')} disabled={!/^[a-z][a-z0-9_]{1,13}$/.test(nn)} onPress={() => call<any>('PUT', '/business/measure/events', { items: [...ev.items, { name: nn, value: Math.round((Number(nv) || 0) * 100) }] }).then(x => { setEv(x); setNn(''); setNv(''); }, er => setMsg(said(er)))} />
      <Text selectable style={T.small}>{ev.snippet}</Text><Text style={T.small}>{ev.note}</Text></> : null}
    {msg ? <Text style={T.small}>{msg}</Text> : null}
  </Card>;
}
