// One campaign, the parts the website had alone (features.adsSamePages, OFF): behind "More" on the campaign page, each with its own switch of the website. Nothing is asked of the server before it is opened.
import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Chip, Field, LoadState, Row } from '../components/UI';
import { Card } from '../components/CompactCard';
import { ApiError, moduleCall } from '../lib/api';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { rupees } from '../lib/billPreview';
import { useFiles } from '../components/useFiles';
import { adProblems, type AdProblem } from '../lib/adProblems';
import { ageRows, bodyOf, canCopy, canEdit, changesOf, copyBody, deliveryRows, editOf, editProblem, lastAppeal, refused, type AdCamp, type Appeal, type Delivery, type Earned, type Seen, type Step } from '../lib/adMore';
import { num, dateTime } from '../lib/locale';

const call = moduleCall('ads'); const K = 'app.ads.more.'; const path = (id: string) => `/business/campaigns/${encodeURIComponent(id)}`;
const said = (e: unknown) => e instanceof ApiError ? e.message : $t(K + 'net', 'That didn’t go through. Check your connection and try again.');
function useGet<X>(url: string | null) {
  const [d, setD] = useState<X | null>(null), [err, setErr] = useState<string | null>(null), [n, setN] = useState(0);
  useEffect(() => { setErr(null); if (!url) return; let live = true; call<X>('GET', url).then(x => { if (live) setD(x); }, e => { if (live) setErr(said(e)); }); return () => { live = false; }; }, [url, n]);
  return { d, err, again: () => setN(x => x + 1) };
}
const Line = ({ a, b }: { a: string; b: string }) => <View accessible accessibilityLabel={`${a}: ${b}`} style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md, paddingVertical: vsp(4) }}><Text style={[T.body, { flexShrink: 1 }]}>{a}</Text><Text style={T.body}>{b}</Text></View>;
const Part = ({ title, children }: { title: string; children: React.ReactNode }) => <Card style={{ marginTop: S.md }}><Text style={T.h3}>{title}</Text><View style={{ marginTop: S.xs }}>{children}</View></Card>;
const Wait = ({ q }: { q: { err: string | null; again: () => void } }) => <LoadState loading={!q.err} err={q.err} onRetry={q.again} />;

function Sales({ id }: { id: string }) {
  const q = useGet<Earned>(`${path(id)}/earnings`), d = q.d;
  return <Part title={$t(K + 'sales', 'Sales against cost')}>{!d ? <Wait q={q} /> : <><Line a={$t(K + 'cost', 'What this ad cost')} b={rupees(d.cost)} />
    <Line a={$t(K + 'reported', 'Sales reported')} b={d.state === 'known' ? rupees(d.value ?? 0) : d.state === 'few' ? $t(K + 'hidden', 'Hidden') : $t(K + 'none', 'None yet')} />
    {d.state === 'known' && d.perRupee != null ? <Line a={$t(K + 'back', 'For every ₹1 spent')} b={`₹${d.perRupee}`} /> : null}<Text style={T.small}>{d.note}</Text></>}</Part>;
}
function Why({ id }: { id: string }) {
  const q = useGet<Delivery>(`${path(id)}/delivery?days=7`), d = q.d;
  const name: Record<string, string> = { tried: $t(K + 'tried', 'Chances to be shown'), won: $t(K + 'won', 'Shown'), outranked: $t(K + 'outranked', 'Another ad offered more'), paced: $t(K + 'paced', 'Saved for later in the day'), often: $t(K + 'often', 'Person saw it often enough'), low: $t(K + 'low', 'Price under the lowest allowed'), money: $t(K + 'money', 'Not enough money left') };
  return <Part title={$t(K + 'why', 'Why it did or didn’t show (7 days)')}>{!d ? <Wait q={q} /> : <>{deliveryRows(d).map(([k, v]) => <Line key={k} a={name[k]} b={v} />)}
    {d.tips.map(x => <Text key={x} style={[T.body, { marginTop: 4 }]}>{x}</Text>)}<Text style={[T.small, { marginTop: 4 }]}>{d.note}</Text></>}</Part>;
}
function Who({ c }: { c: AdCamp }) {
  const q = useGet<Seen>(`${path(c.id)}/audience`), d = q.d, no = refused(c);
  const why: Record<string, string> = { token: $t(K + 'r_token', 'No valid view'), inactive: $t(K + 'r_inactive', 'Campaign wasn’t running'), session_cap: $t(K + 'r_cap', 'Shown too often in one visit'), no_impression: $t(K + 'r_seen', 'Ad wasn’t seen first') };
  return <Part title={$t(K + 'who', 'Who saw your ad')}>{!d ? <Wait q={q} /> : <><Line a={$t(K + 'people', 'People')} b={typeof d.reach === 'number' ? num(d.reach, 3) : d.reach} />
    {ageRows(d).map(([k, v]) => <Line key={k} a={$t(K + 'age', 'Age {x}').replace('{x}', k)} b={v} />)}<Text style={T.small}>{d.note}</Text></>}
    {no.length ? <View style={{ marginTop: S.sm }}><Text style={T.h3}>{$t(K + 'free', 'Not counted or charged')}</Text>{no.map(([k, v]) => <Line key={k} a={why[k] ?? $t(K + 'r_other', 'Other')} b={v} />)}</View> : null}</Part>;
}
function AppealPart({ id }: { id: string }) {
  const q = useGet<{ appealsOn: boolean; appeals: Appeal[] }>('/me/standing'); const [why, setWhy] = useState(''), [busy, setBusy] = useState(false), [err, setErr] = useState<string | null>(null);
  if (q.d && !q.d.appealsOn && !lastAppeal(q.d.appeals, 'campaign', id)) return null;
  const last = q.d ? lastAppeal(q.d.appeals, 'campaign', id) : null;
  const send = async () => { setBusy(true); setErr(null); try { await call('POST', '/appeals', { kind: 'campaign', target: id, reason: why.trim() }); setWhy(''); q.again(); } catch (e) { setErr(said(e)); } finally { setBusy(false); } };
  return <Part title={$t(K + 'mistake', 'Think this was a mistake?')}>{!q.d ? <Wait q={q} /> : <>
    {last ? <Text style={T.body}>{last.status === 'open' ? $t(K + 'checking', 'Your appeal is being checked.') : $t(K + 'decided', 'Your last appeal was decided.')}{last.note ? ` ${last.note}` : ''}</Text> : null}
    {last?.status === 'open' || !q.d.appealsOn ? null : <><Field label={$t(K + 'tell', 'Tell us why it should be allowed')} value={why} onChangeText={setWhy} multiline maxLength={1000} />
      <Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'tell_sub', 'At least 10 letters. A person reads it.')}</Text><Btn small title={$t(K + 'send', 'Send appeal')} disabled={busy || why.trim().length < 10} onPress={send} /></>}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: S.xs }]}>{err}</Text> : null}</>}</Part>;
}
function History({ id }: { id: string }) {
  const q = useGet<Step[]>(`${path(id)}/versions`);
  const name: Record<string, string> = { name: $t(K + 'f_name', 'name'), objective: $t(K + 'f_goal', 'goal'), pricing: $t(K + 'f_price', 'kind of price'), budget: $t(K + 'f_budget', 'budget'), dailyCap: $t(K + 'f_daily', 'most in a day'), startAt: $t(K + 'f_start', 'start'), endAt: $t(K + 'f_end', 'end'), targeting: $t(K + 'f_people', 'people and places'), placements: $t(K + 'f_where', 'where it shows'), creative: $t(K + 'f_ad', 'the ad') };
  return <Part title={$t(K + 'history', 'What changed')}>{!q.d ? <Wait q={q} /> : !q.d.length ? <Text style={T.small}>{$t(K + 'no_history', 'Nothing has changed yet.')}</Text> : changesOf(q.d).slice(0, 20).map((v, i) => <View key={i} style={{ paddingVertical: vsp(6) }}>
    <Text style={T.body}>{v.action.replace(/_/g, ' ').replace(/^./, x => x.toUpperCase())}{v.changed?.length ? `: ${v.changed.map(k => name[k] ?? k).join(', ')}` : ''}</Text>
    <Text style={T.small}>{v.by}, {dateTime(new Date(v.at), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })}{v.note ? `. ${v.note}` : ''}</Text></View>)}</Part>;
}
function EditPart({ c, done, close }: { c: AdCamp; done: () => void; close: () => void }) {
  const [e, setE] = useState(() => editOf(c)), [busy, setBusy] = useState(false), [err, setErr] = useState<string | null>(null); const no = editProblem(e);
  const say = { name: $t(K + 'no_name', 'Give it a name of at least 2 letters.'), budget: $t(K + 'no_budget', 'Write the budget in rupees, like 500.'), daily: $t(K + 'no_daily', 'The most in a day can’t be more than the budget.'), days: $t(K + 'no_days', 'Choose 1 to 90 days.') };
  const save = async () => { if (no) return setErr(say[no]); setBusy(true); setErr(null); try { await call('PUT', path(c.id), bodyOf(c, e, Date.now())); done(); } catch (x) { setErr(said(x)); } finally { setBusy(false); } };
  return <Part title={$t(K + 'edit_title', 'Change this campaign')}>
    <Field label={$t(K + 'name', 'Name')} value={e.name} onChangeText={name => setE({ ...e, name })} maxLength={120} />
    <Field label={$t(K + 'budget', 'Budget in rupees')} value={e.budget} onChangeText={budget => setE({ ...e, budget })} keyboardType="decimal-pad" maxLength={11} />
    <Field label={$t(K + 'daily', 'Most in a day, in rupees (you can leave it empty)')} value={e.daily} onChangeText={daily => setE({ ...e, daily })} keyboardType="decimal-pad" maxLength={11} />
    <Field label={$t(K + 'days', 'How many days')} value={e.days} onChangeText={days => setE({ ...e, days })} keyboardType="number-pad" maxLength={2} />
    <Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'edit_sub', 'People, places and the ad itself stay as they are. It is a draft again until you send it for review.')}</Text>
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{err}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small title={$t(K + 'save', 'Save')} disabled={busy} onPress={save} /><Btn small kind="ghost" title={$t(K + 'cancel', 'Cancel')} disabled={busy} onPress={close} /></View></Part>;
}

type Draft = { name: string; fields: { name: string; value: string; letters?: number; most?: number | null }[]; checks: { ok: boolean; level: 'stop' | 'hint'; say: string }[]; ready: boolean; waits: string[]; note: string };
/** How this campaign would look in another ad service (adsOutsideDraft, OFF). Only a draft to copy: nothing is sent and nothing is paid. */
function Outside({ id }: { id: string }) {
  const [to, setTo] = useState<string | null>(null); const q = useGet<Draft>(to ? `${path(id)}/outside-draft?to=${to}` : null), d = q.d;
  return <Part title={$t(K + 'outside', 'Draft for other apps')}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}>{[['meta', $t(K + 'outside_social', 'Social apps')], ['google', $t(K + 'outside_search', 'Search')], ['work', $t(K + 'outside_work', 'Work network')]].map(([k, l]) => <Chip key={k} label={l} active={to === k} onPress={() => setTo(k)} />)}</View>
    {!to ? <Text style={T.small}>{$t(K + 'outside_sub', 'See how this campaign would look there. Nothing is sent.')}</Text> : !d || q.err ? <Wait q={q} /> : <><Text style={T.h3}>{d.name}</Text>
      {d.fields.map(f => <View key={f.name} style={{ paddingVertical: vsp(4) }}><Text style={T.small}>{f.name}{f.letters != null && f.most ? ` (${f.letters}/${f.most})` : ''}</Text><Text style={T.body} selectable>{f.value || '–'}</Text></View>)}
      {d.checks.filter(x => !x.ok).map(x => <Text key={x.say} style={[T.small, x.level === 'stop' ? { color: C.danger } : null]}>{x.level === 'stop' ? $t(K + 'outside_fix', 'To put right: {t}').replace('{t}', x.say) : x.say}</Text>)}
      <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'outside_waits', 'Sending is not possible. It would need: {t}').replace('{t}', d.waits.join('; '))}</Text><Text style={T.small}>{d.note}</Text></>}</Part>;
}

export function CampaignMore({ c, navigation, onChanged }: { c: AdCamp; navigation: any; onChanged: () => void }) {
  const on = useSwitch('adsSamePages'), sales = useSwitch('adsEarnings'), why = useSwitch('adsDelivery'), who = useSwitch('adworks.audienceReport'), appeals = useSwitch('adworks.appeals'), pdf = useSwitch('adsReportPdf'), outside = useSwitch('adsOutsideDraft');
  const [open, setOpen] = useState(c.status === 'rejected'), [edit, setEdit] = useState(false), [busy, setBusy] = useState(false), [msg, setMsg] = useState<string | null>(null); const files = useFiles(setMsg);
  const run = async (f: () => Promise<string | null>) => { setBusy(true); setMsg(null); try { setMsg(await f()); } catch (e) { setMsg(e instanceof Error ? e.message : said(e)); } finally { setBusy(false); } };
  const copy = () => run(async () => {      // the ads of the first one come along; one that can't is said, the copy itself stays
    const now = await call<AdCamp>('POST', '/business/campaigns', copyBody(c, Date.now())); let left = 0, games = 0;
    const ads = await call<{ creatives: { id: string }[] }>('GET', `${path(c.id)}/creatives`).then(r => r.creatives, () => []);
    for (const a of ads) await call<{ gameLeftOut?: boolean }>('POST', `/business/creatives/${encodeURIComponent(a.id)}/copy`, { campaignId: now.id }).then(r => { if (r?.gameLeftOut) games++; }, () => { left++; });
    navigation.push('BusinessCampaign', { id: now.id, ...(left || games ? { note: [left ? $t(K + 'copied_part', '{n} of the ads could not be copied. Add them again.').replace('{n}', String(left)) : '', games ? $t(K + 'copied_no_game', 'The small game could not come along. The ads are copied without it.') : ''].filter(Boolean).join(' ') } : {}) }); return null; });
  const ran = !['draft', 'pending', 'changes', 'rejected'].includes(c.status);
  const problems = <AdProblems c={c} navigation={navigation} copy={on && canCopy(c) && !busy ? copy : undefined} again={onChanged} />;      // adProblemCards (OFF): also while the More part is off
  if (!on) return problems;
  return <View style={{ marginTop: S.md }}>{problems}
    <Card><Row icon="chart" title={$t(K + 'more', 'More about this campaign')} sub={open ? undefined : !ran ? $t(K + 'more_sub_new', 'Change it, copy it, see what changed') : $t(K + 'more_sub', 'Sales, who saw it, history, copy and the report')} onPress={() => setOpen(!open)} /></Card>
    {!open ? null : <>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>
        {canEdit(c) && !edit ? <Btn small title={$t(K + 'edit', 'Change it')} icon="text" disabled={busy} onPress={() => setEdit(true)} /> : null}
        {canCopy(c) ? <Btn small kind="ghost" title={$t(K + 'copy', 'Make a copy')} icon="copy" disabled={busy} onPress={copy} /> : null}
        {ran ? <Btn small kind="ghost" title={$t(K + 'report', 'Save the report')} icon="download" disabled={busy || files.busy} onPress={() => { setMsg(null); void files.get(`${path(c.id)}/report.csv`, `campaign-${c.id}-report.csv`); }} /> : null}
        {ran && pdf ? <Btn small kind="ghost" title={$t(K + 'report_pdf', 'Report as a PDF')} icon="download" disabled={busy || files.busy} onPress={() => { setMsg(null); void files.get(`${path(c.id)}/report.pdf`, `campaign-${c.id}-report.pdf`); }} /> : null}
      </View>{files.note}
      {msg ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: S.sm }]}>{msg}</Text> : null}
      {edit && canEdit(c) ? <EditPart c={c} close={() => setEdit(false)} done={() => { setEdit(false); onChanged(); }} /> : null}
      {appeals && c.status === 'rejected' ? <AppealPart id={c.id} /> : null}
      {ran && sales ? <Sales id={c.id} /> : null}{ran && why ? <Why id={c.id} /> : null}{ran && who ? <Who c={c} /> : null}
      {outside ? <Outside id={c.id} /> : null}<History id={c.id} /></>}
  </View>;
}

/** adProblemCards (OFF): budget used up, not enough money in the ad wallet, numbers held back: each with what to do next. Only from the campaign's own state. */
function AdProblems({ c, navigation, copy, again }: { c: AdCamp; navigation: any; copy?: () => void; again: () => void }) {
  const on = useSwitch('adProblemCards'); if (!on) return null;
  const list = adProblems(c as any); if (!list.length) return null;
  const SAY: Record<AdProblem, [string, string]> = {
    budget: [$t("app.ads.problems.budget", "The budget is used up"), $t("app.ads.problems.budget_next", "It stops showing. Make a copy with a new budget to keep going.")],
    money: [$t("app.ads.problems.money", "Not enough money in the ad wallet"), $t("app.ads.problems.money_next", "It is on hold. Add money, then run it again.")],
    numbers: [$t("app.ads.problems.numbers", "Numbers aren't shown yet"), $t("app.ads.problems.numbers_next", "They show once enough people have seen it. Check again later.")] };
  return <View style={{ marginBottom: S.md, gap: S.sm }}>{list.map(k => <Card key={k} style={{ borderLeftWidth: 4, borderLeftColor: k === 'numbers' ? C.inkSoft : C.danger }}>
    <Text style={T.h3} accessibilityRole="header">{SAY[k][0]}</Text><Text style={[T.small, { marginTop: 2 }]}>{SAY[k][1]}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
      {k === 'budget' && copy ? <Btn small title={$t("app.ads.problems.copy", "Make a copy")} icon="copy" onPress={copy} /> : null}
      {k === 'money' ? <Btn small title={$t("app.ads.problems.add_money", "Add money")} icon="wallet" onPress={() => navigation.navigate('BusinessBilling')} /> : null}
      {k === 'numbers' ? <Btn small kind="ghost" title={$t("app.ads.problems.check_again", "Check again")} onPress={again} /> : null}
    </View></Card>)}</View>;
}

/** In the ad form: saved audiences to choose from, and saving the people chosen now. As on the website it carries the interests and the adults-only switch. */
export function SavedPeople({ interests, adultsOnly, onPick }: { interests: string[]; adultsOnly: boolean; onPick: (interests: string[], adultsOnly: boolean) => void }) {
  const on = useSwitch('adsSamePages'), closed = useConfig(x => (x.cfg.features as any)?.['adworks.audiences'] === false); const q = useGet<{ id: string; name: string; targeting: Record<string, any> }[]>(on && !closed ? '/business/audiences' : null);
  const [name, setName] = useState<string | null>(null), [busy, setBusy] = useState(false), [msg, setMsg] = useState<string | null>(null); if (!on || closed || !q.d) return null;
  const save = async () => { setBusy(true); setMsg(null); try { await call('POST', '/business/audiences', { name: name!.trim(), targeting: { countries: ['IN'], interests, adultsOnly } }); setName(null); q.again(); } catch (e) { setMsg(said(e)); } finally { setBusy(false); } };
  return <View style={{ marginTop: S.md }}>{q.d.length ? <><Text style={[T.h3, { marginBottom: 8 }]}>{$t(K + 'saved', 'Saved audiences')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{q.d.map(a => <Chip key={a.id} label={a.name} onPress={() => onPick(Array.isArray(a.targeting.interests) ? a.targeting.interests : [], !!a.targeting.adultsOnly)} />)}</View></> : null}
    {name === null ? interests.length || adultsOnly ? <Btn small kind="ghost" title={$t(K + 'save_people', 'Save these people')} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={() => setName('')} /> : null
      : <View style={{ marginTop: S.sm }}><Field label={$t(K + 'audience_name', 'Name of this audience')} value={name} onChangeText={setName} maxLength={60} /><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small title={$t(K + 'save', 'Save')} disabled={busy || name.trim().length < 2} onPress={save} /><Btn small kind="ghost" title={$t(K + 'cancel', 'Cancel')} onPress={() => setName(null)} /></View></View>}
    {msg ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{msg}</Text> : null}</View>;
}
