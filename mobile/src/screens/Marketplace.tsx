// Paid partnerships between a business and creators: offer, apply, accept, hand in, check, pay (server: marketplace.py). The notices lead here.
import { t as $t, useConfig, useSwitch } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { C, R, S, T } from '../theme/tokens';
import { Icon } from '../components/Icon';
import { Bar, Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Section, Segmented, Tag, useToast } from '../components/UI';
import { call } from '../lib/api';
import { confirm } from '../lib/dialog';
import { parseWhen } from '../lib/whenField';
import { briefSteps, dealSays, readyToOpen, saysItIsPaid, stepsNow, type Agreement, type BriefProgress, type DealStatus, type Offer, type ReadyCheck, type Step } from '../lib/deals';
import { CampaignFields, CampaignFind, CampaignPeople, DealParts, EMPTY_REACH, InviteBox, InviteSwitch, type Reach } from '../components/CampaignParts';
import { paiseOf, rupees } from '../lib/earnTools';
import { checkout, useMoney } from './Money2';
import { date } from '../lib/locale';

export type Deal = { id: string; briefId: string; creator: { id: string; handle: string | null; name?: string | null }; pitch: string; status: DealStatus; postId: string | null; note: string; invited?: boolean; offer?: Offer | null; agreement?: Agreement | null; can?: string[] };
export type Brief = { id: string; title: string; body: string; deliverable: string; fee: number; slots: number; taken: number; deadline: number; status: string; business: string | null; mine?: boolean; applications?: Deal[]; myApplication?: Deal | null; can?: string[]; reviewNote?: string | null; /** briefProgress (OFF): the business's own view */ progress?: BriefProgress; ready?: ReadyCheck[]; why?: string };
type Work = Deal & { brief: Brief | null };
const day = (ms: number) => date(new Date(ms), { day: 'numeric', month: 'short', year: 'numeric' });
const DO: Record<Step, string> = { withdraw: 'Pull out', deliver: 'Hand in my post', accept: 'Accept', reject: 'Not this time', verify: 'Work is right', request_fix: 'Ask for a change', pay: 'Pay' };
const EMPTY = { title: '', body: '', fee: '', slots: '1', until: '' };

export function Marketplace({ navigation, route }: any) {
  const { toast, show } = useToast(); const money = useMoney(undefined, 'brief'); const on = useConfig(x => x.cfg.features.adsManager === true && x.cfg.features.partnerships === true); const alive = useRef(true);
  const more = useConfig(x => x.cfg.features.brandCampaigns === true) && on; const prog = useSwitch('briefProgress'); const [reach, setReach] = useState<Reach>(EMPTY_REACH);   // creator campaigns: search, invite, offers, agreement, rating
  const [tab, setTab] = useState<'find' | 'work' | 'offers'>(route?.params?.tab ?? (on ? 'find' : 'work')); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<Brief[] | null>(null); const [work, setWork] = useState<Work[]>([]); const [mine, setMine] = useState<Brief[]>([]); const [posts, setPosts] = useState<any[] | null>(null);
  const [at, setAt] = useState<{ id: string; what: 'apply' | 'deliver' | 'request_fix' } | null>(null); const [text, setText] = useState(''); const [f, setF] = useState(() => { const b = route?.params?.brief; return b && typeof b === 'object' ? { ...EMPTY, title: String(b.title ?? '').slice(0, 120), body: String(b.body ?? '').slice(0, 400) } : EMPTY; }); const [kind, setKind] = useState('post');
  const load = async () => { setErr(null); try { const [a, b, c] = await Promise.all([on ? call<Brief[]>('GET', '/briefs') : [], call<Work[]>('GET', '/me/applications'), call<Brief[]>('GET', '/briefs/mine')]); if (alive.current) { setOpen(a); setWork(b); setMine(c); } } catch (e: any) { if (alive.current) setErr(e.message); } };
  useEffect(() => { alive.current = true; load(); const off = navigation.addListener?.('focus', load); return () => { alive.current = false; off?.(); }; }, []);
  const run = async (go: () => Promise<any>, said?: string) => { if (busy) return; setBusy(true); try { await go(); if (said) show(said); if (alive.current) { setAt(null); setText(''); } await load(); } catch (e: any) { show(e.message, 'err'); } finally { if (alive.current) setBusy(false); } };
  const step = async (x: Deal, s: Step, b: Brief | null) => {
    if (s === 'deliver') { setAt({ id: x.id, what: 'deliver' }); setPosts(null); call<any>('GET', '/users/me/posts').then(r => alive.current && setPosts((r.items ?? []).filter(saysItIsPaid))).catch(e => show(e.message, 'err')); return; }
    if (s === 'request_fix') { setAt({ id: x.id, what: 'request_fix' }); setText(''); return; }
    if (s === 'pay') return run(() => checkout(`/applications/${x.id}/pay`, {}, show));
    if ((s === 'withdraw' || s === 'reject') && !await confirm({ title: s === 'withdraw' ? $t("app.screens.Marketplace.pull_out_of_this_partnership", "Pull out of this partnership?") : $t("app.screens.Marketplace.say_no_to_this_creator", "Say no to this creator?"), ok: $t(`app.screens.Marketplace.do_${s}`, DO[s]), cancel: $t("app.screens.Marketplace.back", "Back"), destructive: true })) return;
    await run(() => call('POST', `/applications/${x.id}/${s}`, s === 'withdraw' ? undefined : { note: '' }), s === 'accept' ? `Accepted: ${b?.title ?? ''}` : 'Done');
  };
  const help = <Btn small kind="ghost" title={$t("app.screens.Marketplace.there_is_a_problem", "There is a problem")} onPress={() => navigation.navigate('ContactSupport', { module: 'glow' })} />;
  const deal = (x: Deal, b: Brief | null, side: 'creator' | 'business') => <View key={x.id} style={{ marginTop: S.sm }}>
    <Tag label={$t(`app.screens.Marketplace.${side}_${x.status}`, dealSays(x.status, side))} />{side === 'business' ? <Text style={[T.small, { marginTop: S.xs }]}>{x.creator.name ? `${x.creator.name} · ` : ''}{x.creator.handle}{x.pitch ? ` · ${x.pitch}` : ''}</Text> : null}
    {prog && x.status === 'fix' && x.note ? <View style={{ marginTop: S.sm, padding: S.sm, borderRadius: R.sm, backgroundColor: C.violetSoft }} accessible accessibilityLabel={`${side === 'creator' ? $t("app.screens.Marketplace.what_to_change", "What to change") : $t("app.screens.Marketplace.you_asked", "You asked for")}: ${x.note}`}>
      <Text style={[T.small, { fontWeight: '700', color: C.ink }]}>{side === 'creator' ? $t("app.screens.Marketplace.what_to_change", "What to change") : $t("app.screens.Marketplace.you_asked", "You asked for")}</Text><Text style={T.body}>{x.note}</Text></View>
      : x.note ? <Text style={[T.small, { marginTop: S.xs }]}>{x.note}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
      {x.postId ? <Btn small kind="ghost" title={$t("app.screens.Marketplace.see_the_post", "See the post")} onPress={() => navigation.navigate('PostDetail', { id: x.postId })} /> : null}
      {stepsNow(x, side).filter(s => s !== 'pay' || money).map(s => <Btn key={s} small kind={s === 'withdraw' || s === 'reject' || s === 'request_fix' ? 'ghost' : 'prism'} title={$t(`app.screens.Marketplace.do_${s}`, DO[s])} disabled={busy} onPress={() => step(x, s, b)} />)}
      {['accepted', 'delivered', 'fix', 'verified'].includes(x.status) ? help : null}</View>
    {x.can ? <DealParts x={x} side={side} title={b?.title ?? ''} busy={busy} run={run} say={show} /> : null}
    {at?.id === x.id && at.what === 'deliver' ? <View style={{ marginTop: S.sm }}><Text style={T.small}>{$t("app.screens.Marketplace.choose_the_public_post_you_made_for_this", "Choose the public post you made for this. It must say #ad or #paidpartnership.")}</Text>
      {posts?.map(p => <Row key={p.id} icon="image" title={(p.text || 'Post').slice(0, 60)} onPress={() => run(() => call('POST', `/applications/${x.id}/deliver`, { postId: p.id }), $t("app.screens.Marketplace.handed_in", "Handed in"))} />)}
      {posts && !posts.length ? <Text style={[T.small, { marginTop: S.xs }]}>{$t("app.screens.Marketplace.none_of_your_posts_says_it_yet", "None of your posts says it yet.")}</Text> : null}</View> : null}
    {at?.id === x.id && at.what === 'request_fix' ? <View style={{ marginTop: S.sm }}><Field label={$t("app.screens.Marketplace.what_needs_to_change", "What needs to change")} value={text} onChangeText={setText} maxLength={300} multiline />
      <Btn small title={$t("app.screens.Marketplace.send", "Send")} disabled={busy || text.trim().length < 5} onPress={() => run(() => call('POST', `/applications/${x.id}/request_fix`, { note: text.trim() }), $t("app.screens.Marketplace.sent", "Sent"))} /></View> : null}
  </View>;
  const facts = (b: Brief) => `${b.business ?? 'A business'} · ${rupees(b.fee)} for a ${b.deliverable} · until ${day(b.deadline)} · ${b.taken} of ${b.slots} taken`;
  const create = () => { const fee = paiseOf(f.fee), until = parseWhen(f.until, 23), slots = Number(f.slots);
    if (fee === null || fee < 10_000 || fee > 10_000_000) return show($t("app.screens.Marketplace.the_fee_is_100_to_1_00_000", "The fee is ₹100 to ₹1,00,000"), 'err'); if (isNaN(until) || until <= Date.now()) return show($t("app.screens.Marketplace.write_the_last_day_like_24_12_2026", "Write the last day like 24-12-2026"), 'err');
    if (!Number.isInteger(slots) || slots < 1 || slots > 100) return show($t("app.screens.Marketplace.1_to_100_creators", "1 to 100 creators"), 'err'); if (f.title.trim().length < 5 || f.body.trim().length < 20) return show($t("app.screens.Marketplace.say_a_little_more_about_it", "Say a little more about it"), 'err');
    return run(async () => { await call('POST', '/briefs', { title: f.title.trim(), body: f.body.trim(), deliverable: kind, fee, slots, deadline: until, ...(more ? reach : {}) }); setF(EMPTY); setReach(EMPTY_REACH); }, 'Saved. Open it when it is ready.'); };
  const turn = async (b: Brief, a: 'open' | 'close' | 'cancel') => { if (a === 'cancel' && !await confirm({ title: $t("app.screens.Marketplace.cancel_this_offer", "Cancel this offer?"), message: $t("app.screens.Marketplace.everybody_who_applied_is_told", "Everybody who applied is told."), ok: $t("app.screens.Marketplace.cancel_offer", "Cancel offer"), cancel: $t("app.screens.Marketplace.keep_it", "Keep it"), destructive: true })) return; run(() => call('POST', `/briefs/${b.id}/${a}`), a === 'open' ? (more ? $t('app.campaign.sent_open', 'Done. If our team checks offers first, creators see it after that.') : $t("app.screens.Marketplace.creators_can_see_it_now", "Creators can see it now")) : $t("app.screens.Marketplace.done", "Done")); };
  if (!open) return <Screen><Header title={$t("app.screens.Marketplace.partnerships", "Partnerships")} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const applied = new Set(work.map(w => w.briefId));
  return <View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.Marketplace.partnerships", "Partnerships")} sub={$t("app.screens.Marketplace.paid_work_between_businesses_and_creator", "Paid work between businesses and creators")} />
    <Segmented value={tab} onChange={setTab} options={[...(on ? [{ key: 'find' as const, label: $t("app.screens.Marketplace.find", "Find") }] : []), { key: 'work' as const, label: $t("app.screens.Marketplace.my_work", "My work") }, { key: 'offers' as const, label: $t("app.screens.Marketplace.my_offers", "My offers") }]} style={{ marginBottom: S.md }} />
    {tab === 'find' && more ? <CampaignFind facts={facts} busy={busy} run={run} say={show} /> : tab === 'find' ? <>{open.filter(b => !b.mine).map(b => <Card key={b.id} style={{ marginBottom: S.sm }}><Text style={T.h3}>{b.title}</Text><Text style={T.small}>{facts(b)}</Text><Text style={[T.body, { marginTop: S.xs }]}>{b.body}</Text>
      {applied.has(b.id) ? <Tag label={$t("app.screens.Marketplace.you_applied", "You applied")} /> : at?.id === b.id ? <View style={{ marginTop: S.sm }}><Field label={$t("app.screens.Marketplace.why_you_20_letters_or_more", "Why you (20 letters or more)")} value={text} onChangeText={setText} maxLength={1000} multiline />
        <Btn small title={$t("app.screens.Marketplace.apply", "Apply")} disabled={busy || text.trim().length < 20} onPress={() => run(() => call('POST', `/briefs/${b.id}/apply`, { pitch: text.trim() }), $t("app.screens.Marketplace.sent", "Sent"))} /></View>
        : <Btn small title={$t("app.screens.Marketplace.i_want_to_do_this", "I want to do this")} onPress={() => { setAt({ id: b.id, what: 'apply' }); setText(''); }} style={{ marginTop: S.sm }} />}</Card>)}
      {!open.some(b => !b.mine) ? <Text style={T.small}>{$t("app.screens.Marketplace.no_open_offers_right_now", "No open offers right now.")}</Text> : null}</> : null}
    {tab === 'work' ? <>{more ? <InviteSwitch say={show} /> : null}{work.map(w => <Card key={w.id} style={{ marginBottom: S.sm }}><Text style={T.h3}>{w.brief?.title ?? 'Offer'}</Text>{w.brief ? <Text style={T.small}>{facts(w.brief)}</Text> : null}{deal(w, w.brief, 'creator')}</Card>)}
      {!work.length ? <Text style={T.small}>{$t("app.screens.Marketplace.you_haven_t_applied_for_anything", "You haven’t applied for anything.")}</Text> : null}</> : null}
    {tab === 'offers' ? <>{mine.map(b => <Card key={b.id} style={{ marginBottom: S.sm }}><Text style={T.h3}>{b.title}</Text><Text style={T.small}>{facts(b)} · {b.status === 'review' ? $t('app.campaign.in_review', 'Our team is looking at it') : b.status}</Text>{b.reviewNote ? <Text style={[T.small, { marginTop: S.xs }]}>{b.reviewNote}</Text> : null}{prog ? <BriefView b={b} /> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{(b.can ? b.can.includes('open') : b.status === 'draft') ? <Btn small title={$t("app.screens.Marketplace.open_it", "Open it")} disabled={busy || (prog && !readyToOpen(b.ready))} onPress={() => turn(b, 'open')} /> : null}{(b.can ? b.can.includes('close') : b.status === 'open') ? <Btn small kind="ghost" title={$t("app.screens.Marketplace.no_more_applications", "No more applications")} disabled={busy} onPress={() => turn(b, 'close')} /> : null}
        {(b.can ? b.can.includes('cancel') : ['draft', 'open', 'closed'].includes(b.status)) ? <Btn small kind="ghost" title={$t("app.screens.Marketplace.cancel_offer", "Cancel offer")} disabled={busy} onPress={() => turn(b, 'cancel')} /> : null}</View>
      {b.can?.includes('invite') ? <InviteBox id={b.id} busy={busy} run={run} /> : null}
      {more ? <CampaignPeople id={b.id} first={b.applications ?? []} draw={x => deal(x, b, 'business')} say={show} /> : (b.applications ?? []).map(x => deal(x, b, 'business'))}</Card>)}
      {!on ? null : <Section title={$t("app.screens.Marketplace.new_offer", "New offer")}><Text style={[T.small, { marginBottom: S.sm }]}>{$t("app.screens.Marketplace.for_the_owner_of_a_verified_business", "For the owner of a verified business.")}</Text>
        <Field label={$t("app.screens.Marketplace.title", "Title")} value={f.title} onChangeText={title => setF({ ...f, title })} maxLength={120} /><Field label={$t("app.screens.Marketplace.what_you_want", "What you want")} value={f.body} onChangeText={body => setF({ ...f, body })} maxLength={4000} multiline />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>{[['post', $t("app.screens.Marketplace.post", "Post")], ['photo', $t("app.screens.Marketplace.photo", "Photo")], ['reel', $t("app.screens.Marketplace.reel", "Flick")], ['carousel', $t("app.screens.Marketplace.several_photos", "Several photos")]].map(([k, l]) => <Chip key={k} label={l} active={kind === k} onPress={() => setKind(k)} />)}</View>
        <Field label={$t("app.screens.Marketplace.fee_for_each_creator_in_rupees", "Fee for each creator, in rupees")} value={f.fee} onChangeText={fee => setF({ ...f, fee })} keyboardType="decimal-pad" maxLength={9} /><Field label={$t("app.screens.Marketplace.how_many_creators", "How many creators")} value={f.slots} onChangeText={slots => setF({ ...f, slots })} keyboardType="number-pad" maxLength={3} />
        <Field label={$t("app.screens.Marketplace.last_day", "Last day")} value={f.until} onChangeText={until => setF({ ...f, until })} placeholder="24-12-2026" maxLength={16} />{more ? <CampaignFields value={reach} onChange={setReach} /> : null}<Btn title={busy ? $t("app.screens.Marketplace.saving", "Saving…") : $t("app.screens.Marketplace.save_the_offer", "Save the offer")} disabled={busy} onPress={create} /></Section>}</> : null}
  </Screen>{toast}</View>;
}

/** briefProgress (OFF): before a draft goes live, what must be right; once live, who hasn't answered and how far the work is; a removed brief's reason. */
function BriefView({ b }: { b: Brief }) {
  const READY: Record<ReadyCheck['key'], string> = { deadline: $t("app.screens.Marketplace.ready_deadline", "The last day is still ahead"), verified: $t("app.screens.Marketplace.ready_verified", "Your business is verified"),
    allowed: $t("app.screens.Marketplace.ready_allowed", "Creator partnerships are on in your business settings"), room: $t("app.screens.Marketplace.ready_room", "You can have one more open offer") };
  if (b.why) return <Text style={[T.small, { marginTop: S.xs, color: C.danger }]}>{$t("app.screens.Marketplace.removed_why", "Removed by LoopVib: {why}").replace('{why}', b.why)}</Text>;
  if (b.ready) return <View style={{ marginTop: S.sm }} accessibilityLiveRegion="polite"><Text style={[T.small, { fontWeight: '700', color: C.ink }]}>{readyToOpen(b.ready) ? $t("app.screens.Marketplace.ready_yes", "Ready to go live") : $t("app.screens.Marketplace.ready_no", "Before it can go live")}</Text>
    {b.ready.map(c => <View key={c.key} style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}><Icon name={c.ok ? 'check' : 'close'} size={14} color={c.ok ? C.inkSoft : C.danger} /><Text style={[T.small, { flex: 1, color: c.ok ? C.inkSoft : C.danger }]}>{READY[c.key] ?? c.key}</Text></View>)}</View>;
  const p = briefSteps(b.progress); if (!b.progress) return null;
  return <View style={{ marginTop: S.sm, gap: 2 }}>
    {p.notAnswered ? <Text style={T.small}>{$t("app.screens.Marketplace.not_answered", "{n} invited creators haven't answered").replace('{n}', String(p.notAnswered))}</Text> : null}
    {p.waitingForYou ? <Text style={[T.small, { color: C.ink, fontWeight: '700' }]}>{$t("app.screens.Marketplace.waiting_you", "{n} creators wait for your answer").replace('{n}', String(p.waitingForYou))}</Text> : null}
    {p.taken ? <><Text style={T.small}>{$t("app.screens.Marketplace.handed_in_n", "Handed in: {a} of {b}").replace('{a}', String(p.handedIn)).replace('{b}', String(p.taken))}{p.toCheck ? ` · ${$t("app.screens.Marketplace.to_check_n", "{n} to check").replace('{n}', String(p.toCheck))}` : ''}{p.sentBack ? ` · ${$t("app.screens.Marketplace.sent_back_n", "{n} sent back for a change").replace('{n}', String(p.sentBack))}` : ''}{p.paid ? ` · ${$t("app.screens.Marketplace.paid_n", "{n} paid").replace('{n}', String(p.paid))}` : ''}</Text>
      <Bar pct={(p.handedIn / p.taken) * 100} color={C.violet} /></> : null}
  </View>;
}
