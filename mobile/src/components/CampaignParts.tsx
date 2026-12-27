// Creator campaigns (features.brandCampaigns, OFF): what the Partnerships page gets on top of today's offers and applications.
// Server: marketplace.py, .coord/CAMPAIGN_API.md. It says in `can` which buttons this person may press; the app never guesses. No money moves here.
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Tag, ToggleRow } from './UI';
import { SkyStars } from './SkyGlyph';
import { call } from '../lib/api';
import { confirm } from '../lib/dialog';
import { parseWhen } from '../lib/whenField';
import { paiseOf, rupees } from '../lib/earnTools';
import { findQuery, joinPage, offerSlip, type Offer } from '../lib/deals';
import type { Brief, Deal } from '../screens/Marketplace';
import { date, dateTime } from '../lib/locale';
import { RateRing } from './RateRing';

type Say = (m: string, k?: 'err') => void; type Run = (go: () => Promise<any>, said?: string) => Promise<void>; type Side = 'creator' | 'business';
type Word = { key: string; label: string }; type Words = { budgets: Word[]; langs: Word[] };
export type Reach = { langs: string[]; places: string[]; budget?: string }; export const EMPTY_REACH: Reach = { langs: [], places: [] };
const gap = { marginTop: S.sm }, line = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: S.sm, marginTop: S.sm };
const day = (ms: number) => date(new Date(ms), { day: 'numeric', month: 'short', year: 'numeric' });
const when = (ms: number) => dateTime(new Date(ms), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const id64 = encodeURIComponent;

/** The admin's words for budgets and languages. Without them the choices are simply not drawn. */
function useWords(): Words { const [w, setW] = useState<Words>({ budgets: [], langs: [] });
  useEffect(() => { let on = true; call<Words>('GET', '/briefs/words').then(r => on && setW(r)).catch(() => {}); return () => { on = false; }; }, []); return w; }

/** New offer: which languages, places and budget it is for. All three can stay empty. */
export function CampaignFields({ value, onChange }: { value: Reach; onChange: (r: Reach) => void }) {
  const w = useWords(); const [places, setPlaces] = useState(value.places.join(', '));
  useEffect(() => { if (!value.places.length) setPlaces(''); }, [value.places.length]);
  return <View style={{ marginBottom: S.md }}>
    <Field label={$t('app.campaign.places', 'Places, with a comma between (you can leave it empty)')} value={places} maxLength={200}
      onChangeText={x => { setPlaces(x); onChange({ ...value, places: x.split(',').map(p => p.trim()).filter(Boolean).slice(0, 10) }); }} />
    {w.langs.length ? <><Text style={T.small}>{$t('app.campaign.langs', 'Languages (none chosen means all)')}</Text><View style={line}>{w.langs.map(l => { const is = value.langs.includes(l.key); return <Chip key={l.key} label={l.label} active={is} onPress={() => onChange({ ...value, langs: is ? value.langs.filter(k => k !== l.key) : [...value.langs, l.key] })} />; })}</View></> : null}
    {w.budgets.length ? <><Text style={[T.small, gap]}>{$t('app.campaign.budget', 'Budget for the whole campaign')}</Text><View style={line}>{w.budgets.map(b => <Chip key={b.key} label={b.label} active={value.budget === b.key} onPress={() => onChange({ ...value, budget: value.budget === b.key ? undefined : b.key })} />)}</View></> : null}
  </View>;
}

/** Find: search, filters and pages. */
export function CampaignFind({ facts, busy, run, say }: { facts: (b: Brief) => string; busy: boolean; run: Run; say: Say }) {
  const w = useWords(); const [q, setQ] = useState(''); const [place, setPlace] = useState(''); const [lang, setLang] = useState<string | null>(null); const [budget, setBudget] = useState<string | null>(null);
  const [items, setItems] = useState<Brief[] | null>(null); const [next, setNext] = useState<string | null>(null); const [err, setErr] = useState<string | null>(null); const [at, setAt] = useState<string | null>(null); const [pitch, setPitch] = useState('');
  const turn = useRef(0); const alive = useRef(true); useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  const load = async (after?: string) => { const mine = ++turn.current; setErr(null);       // only the newest question may answer
    try { const r = await call<{ items: Brief[]; next: string | null }>('GET', `/briefs/find${findQuery({ q, place, lang, budget, after })}`); if (!alive.current || mine !== turn.current) return; setItems(h => after && h ? joinPage(h, r.items) : r.items); setNext(r.next); }
    catch (x: any) { if (alive.current && mine === turn.current) setErr(x.message); } };
  useEffect(() => { const wait = setTimeout(() => load(), 350); return () => clearTimeout(wait); }, [q, place, lang, budget]);
  return <>
    <Field label={$t('app.campaign.search', 'Search campaigns')} value={q} onChangeText={setQ} maxLength={80} /><Field label={$t('app.campaign.place', 'Place')} value={place} onChangeText={setPlace} maxLength={60} />
    {w.langs.length ? <View style={line}>{w.langs.map(l => <Chip key={l.key} label={l.label} active={lang === l.key} onPress={() => setLang(lang === l.key ? null : l.key)} />)}</View> : null}
    {w.budgets.length ? <View style={line}>{w.budgets.map(b => <Chip key={b.key} label={b.label} active={budget === b.key} onPress={() => setBudget(budget === b.key ? null : b.key)} />)}</View> : null}
    <View style={gap}>{items?.map(b => <Card key={b.id} style={{ marginBottom: S.sm }}><Text style={T.h3}>{b.title}</Text><Text style={T.small}>{facts(b)}</Text><Text style={[T.body, { marginTop: S.xs }]}>{b.body}</Text>
      {b.can?.includes('apply') ? at === b.id ? <View style={gap}><Field label={$t('app.screens.Marketplace.why_you_20_letters_or_more', 'Why you (20 letters or more)')} value={pitch} onChangeText={setPitch} maxLength={1000} multiline />
        <Btn small title={$t('app.screens.Marketplace.apply', 'Apply')} disabled={busy || pitch.trim().length < 20} onPress={() => run(async () => { await call('POST', `/briefs/${id64(b.id)}/apply`, { pitch: pitch.trim() }); setAt(null); setPitch(''); await load(); }, $t('app.screens.Marketplace.sent', 'Sent'))} /></View>
        : <Btn small style={gap} title={$t('app.screens.Marketplace.i_want_to_do_this', 'I want to do this')} onPress={() => { setAt(b.id); setPitch(''); }} />
        : b.can && !b.mine ? <View style={gap}><Tag label={$t('app.campaign.in_my_work', 'See it under My work')} /></View> : null}</Card>)}</View>
    {err ? <><Text style={T.small}>{err}</Text><Btn small kind="ghost" style={gap} title={$t('app.campaign.again', 'Try again')} onPress={() => load()} /></> : !items ? <Text style={T.small}>{$t('app.campaign.loading', 'Loading…')}</Text> : !items.length ? <Text style={T.small}>{$t('app.campaign.none', 'No campaign fits. Try fewer filters.')}</Text> : null}
    {next && !err ? <Btn small kind="ghost" title={$t('app.campaign.more', 'Show more')} onPress={() => load(next)} /> : null}
  </>;
}

/** The people of one campaign: the first ones come with it, the rest page by page. */
export function CampaignPeople({ id, first, draw, say }: { id: string; first: Deal[]; draw: (x: Deal) => React.ReactNode; say: Say }) {
  const [more, setMore] = useState<Deal[]>([]); const [next, setNext] = useState<string | null | undefined>(undefined); const [busy, setBusy] = useState(false);
  useEffect(() => { setMore([]); setNext(undefined); }, [first]);        // after a step everything is read again
  const load = async () => { if (busy) return; setBusy(true); try { const r = await call<{ items: Deal[]; next: string | null }>('GET', `/briefs/${id64(id)}/people${findQuery({ after: next })}`); setMore(m => joinPage(m, r.items)); setNext(r.next); } catch (x: any) { say(x.message, 'err'); } finally { setBusy(false); } };
  const all = joinPage(first, more);
  return <>{all.map(draw)}{first.length >= 20 && next !== null ? <Btn small kind="ghost" style={gap} disabled={busy} title={$t('app.campaign.more', 'Show more')} onPress={load} /> : null}</>;
}

/** The brand asks one creator by username. */
export function InviteBox({ id, busy, run }: { id: string; busy: boolean; run: Run }) {
  const [open, setOpen] = useState(false); const [who, setWho] = useState(''); const [note, setNote] = useState(''); const handle = who.trim().replace(/^@/, '');
  if (!open) return <Btn small kind="ghost" style={gap} title={$t('app.campaign.invite', 'Invite a creator')} onPress={() => setOpen(true)} />;
  return <View style={gap}><Field label={$t('app.campaign.username', 'Username of the creator')} value={who} onChangeText={setWho} autoCapitalize="none" autoCorrect={false} maxLength={40} /><Field label={$t('app.campaign.invite_note', 'A few words to them')} value={note} onChangeText={setNote} maxLength={300} multiline />
    <View style={line}><Btn small title={$t('app.campaign.send_invite', 'Send the invitation')} disabled={busy || !handle} onPress={() => run(async () => { await call('POST', `/briefs/${id64(id)}/invite`, { handle, note: note.trim() }); setOpen(false); setWho(''); setNote(''); }, $t('app.campaign.invited', 'Invited'))} />
      <Btn small kind="ghost" title={$t('app.screens.Marketplace.back', 'Back')} onPress={() => setOpen(false)} /></View></View>;
}

/** The creator's own switch: may brands invite me? */
export function InviteSwitch({ say }: { say: Say }) {
  const [on, setOn] = useState<boolean | null>(null); useEffect(() => { let here = true; call<{ on: boolean }>('GET', '/me/brief-invites').then(r => here && setOn(r.on)).catch(() => {}); return () => { here = false; }; }, []);
  if (on === null) return null;                                           // not known: nothing is shown or saved
  const set = (v: boolean) => { setOn(v); call('PUT', '/me/brief-invites', { on: v }).catch(x => { setOn(!v); say(x.message, 'err'); }); };
  return <Card style={{ marginBottom: S.sm }}><ToggleRow label={$t('app.campaign.may_invite', 'Brands may invite me')} value={on} onChange={set} /><Text style={T.small}>{$t('app.campaign.may_invite_note', 'You can still find and apply for campaigns yourself.')}</Text></Card>;
}

type Full = Deal & { offers: Offer[]; ratings: { mine: { stars: number; words?: string } | null; theirs: { stars: number; words?: string } | null }; dispute: { id?: string; code?: string; mine: boolean; state: 'open' | 'closed'; answer?: string | null } | null };
const said = (by: Offer['by'], side: Side) => (by === 'brand') === (side === 'business') ? $t('app.campaign.you_offer', 'You offered') : $t('app.campaign.they_offer', 'They offered');

/** One piece of work: invitation, offers, agreement, rating and a problem. */
export function DealParts({ x, side, title, busy, run, say }: { x: Deal; side: Side; title: string; busy: boolean; run: Run; say: Say }) {
  const can = (s: string) => !!x.can?.includes(s); const [form, setForm] = useState<'offer' | 'rate' | 'dispute' | null>(null); const [full, setFull] = useState<Full | null>(null); const [show, setShow] = useState(false);
  const [fee, setFee] = useState(''); const [what, setWhat] = useState(''); const [until, setUntil] = useState(''); const [stars, setStars] = useState(0); const [words, setWords] = useState(''); const url = `/applications/${id64(x.id)}`;
  const fetched = useRef(0); useEffect(() => { if (!show) return; const mine = ++fetched.current; call<Full>('GET', url).then(r => mine === fetched.current && setFull(r)).catch(e => mine === fetched.current && say(e.message, 'err')); return () => { fetched.current++; }; }, [show, x]);   // x is new after every step
  const post = (path: string, body: any, ok: string) => run(async () => { await call('POST', url + path, body); setForm(null); setWords(''); setStars(0); }, ok);
  const o = x.offer, a = x.agreement;
  const start = () => { setFee(o ? String(o.amount / 100) : ''); setWhat(o?.what ?? ''); setUntil(''); setForm('offer'); };
  const send = () => { const p = paiseOf(fee), t = parseWhen(until, 23), bad = offerSlip(p, what, t, Date.now());
    if (bad) return say(bad === 'amount' ? $t('app.campaign.bad_amount', 'Write the amount in rupees, like 2500') : bad === 'what' ? $t('app.campaign.bad_what', 'Say what will be made') : $t('app.screens.Marketplace.write_the_last_day_like_24_12_2026', 'Write the last day like 24-12-2026'), 'err');
    post('/offers', { amount: p, what: what.trim(), until: t }, $t('app.campaign.offer_sent', 'Offer sent')); };
  const agree = async () => { if (!o) return; if (await confirm({ title: $t('app.campaign.agree_q', 'Agree to this offer?'), message: `${title}\n${rupees(o.amount)} · ${o.what} · ${$t('app.campaign.until', 'until {d}').replace('{d}', day(o.until))}`, ok: $t('app.campaign.agree', 'Agree'), cancel: $t('app.screens.Marketplace.back', 'Back') })) post('/agree', { offer: o.n }, $t('app.campaign.agreed', 'Agreed')); };
  const starRow = <RateRing value={stars} onPick={setStars}><View style={{ flexDirection: 'row', flexWrap: 'wrap' }}>{[1, 2, 3, 4, 5].map(i => <Pressable key={i} onPress={() => setStars(i)} accessibilityRole="button" accessibilityState={{ selected: stars === i }} accessibilityLabel={$t('app.shop.n_stars', '{n} stars').replace('{n}', String(i))} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><Text style={T.h3}><SkyStars n={i <= stars ? 1 : 0} of={1} size={28} /></Text></Pressable>)}</View></RateRing>;
  return <View style={gap}>
    {can('answer') ? <View style={line}><Btn small title={$t('app.campaign.yes', 'Yes, tell me more')} disabled={busy} onPress={() => post('/answer', { yes: true }, $t('app.campaign.said_yes', 'They know that you are interested'))} /><Btn small kind="ghost" title={$t('app.campaign.no', 'No, thank you')} disabled={busy} onPress={() => post('/answer', { yes: false }, $t('app.campaign.said_no', 'Answer sent'))} /></View> : null}
    {o && !a ? <View><Text style={T.body}>{said(o.by, side)} {rupees(o.amount)} · {o.what}</Text><Text style={T.small}>{$t('app.campaign.until', 'until {d}').replace('{d}', day(o.until))}</Text></View> : null}
    {a ? <View><Text style={T.body}>{$t('app.campaign.agreement', 'Agreement')}: {rupees(a.amount)} · {a.what}</Text><Text style={T.small}>{$t('app.campaign.until', 'until {d}').replace('{d}', day(a.until))} · {$t('app.campaign.both_yes', 'Brand said yes {b}, creator {c}').replace('{b}', when(a.brandAt)).replace('{c}', when(a.creatorAt))}</Text></View> : null}
    <View style={line}>
      {can('agree') && o ? <Btn small title={$t('app.campaign.agree', 'Agree')} disabled={busy} onPress={agree} /> : null}
      {can('offer') && form !== 'offer' ? <Btn small kind="ghost" title={o ? $t('app.campaign.other_offer', 'Make another offer') : $t('app.campaign.make_offer', 'Make an offer')} disabled={busy} onPress={start} /> : null}
      {can('rate') && form !== 'rate' ? <Btn small title={$t('app.campaign.rate', 'Give stars')} disabled={busy} onPress={() => { setWords(''); setForm('rate'); }} /> : null}
      {can('dispute') && form !== 'dispute' ? <Btn small kind="ghost" title={$t('app.campaign.dispute', 'We do not agree')} disabled={busy} onPress={() => { setWords(''); setForm('dispute'); }} /> : null}
      <Btn small kind="ghost" title={show ? $t('app.campaign.less', 'Less') : $t('app.campaign.details', 'Details')} onPress={() => setShow(!show)} /></View>
    {form === 'offer' ? <View style={gap}><Field label={$t('app.campaign.amount', 'Amount in rupees')} value={fee} onChangeText={setFee} keyboardType="decimal-pad" maxLength={10} /><Field label={$t('app.campaign.what', 'What will be made')} value={what} onChangeText={setWhat} maxLength={300} multiline /><Field label={$t('app.campaign.by_day', 'Ready by')} value={until} onChangeText={setUntil} placeholder="24-12-2026" maxLength={16} />
      <Text style={T.small}>{$t('app.campaign.no_money', 'This is only what you two agree. No money moves now.')}</Text><Btn small style={gap} title={$t('app.campaign.send_offer', 'Send the offer')} disabled={busy} onPress={send} /></View> : null}
    {form === 'rate' ? <View style={gap}>{starRow}<Field label={$t('app.campaign.rate_words', 'A few words, if you want. The other side can read them.')} value={words} onChangeText={setWords} maxLength={300} multiline /><Btn small title={$t('app.screens.Marketplace.send', 'Send')} disabled={busy || !stars} onPress={() => post('/rate', { stars, words: words.trim() }, $t('app.campaign.rated', 'Thank you'))} /></View> : null}
    {form === 'dispute' ? <View style={gap}><Field label={$t('app.campaign.dispute_text', 'What went wrong? Our team reads it and answers.')} value={words} onChangeText={setWords} maxLength={1000} multiline /><Btn small title={$t('app.screens.Marketplace.send', 'Send')} disabled={busy || words.trim().length < 10} onPress={() => post('/dispute', { text: words.trim() }, $t('app.campaign.dispute_sent', 'Sent to our team'))} /></View> : null}
    {show && !full ? <Text style={[T.small, gap]}>{$t('app.campaign.loading', 'Loading…')}</Text> : null}
    {show && full ? <View style={gap}>
      {full.agreement ? <Text style={T.body}>{full.agreement.text}</Text> : null}
      {full.offers.map(f => <Text key={f.n} style={[T.small, { marginTop: S.xs }]}>{f.n}. {said(f.by, side)} {rupees(f.amount)} · {f.what} · {when(f.at)}</Text>)}
      {!full.offers.length && !full.agreement ? <Text style={T.small}>{$t('app.campaign.no_offers', 'No offers yet.')}</Text> : null}
      {full.ratings.mine ? <Text style={[T.small, gap]}>{$t('app.campaign.my_stars', 'You gave {n} stars').replace('{n}', String(full.ratings.mine.stars))}</Text> : null}
      {full.ratings.theirs ? <Text style={T.small}>{$t('app.campaign.their_stars', 'They gave {n} stars').replace('{n}', String(full.ratings.theirs.stars))}{full.ratings.theirs.words ? `: ${full.ratings.theirs.words}` : ''}</Text> : null}
      {full.dispute ? <Text style={[T.small, gap]}>{full.dispute.state === 'closed' ? $t('app.campaign.ticket_closed', 'Our team has closed the problem.') : full.dispute.mine && full.dispute.code ? $t('app.campaign.ticket', 'Our team has it, number {c}').replace('{c}', full.dispute.code) : $t('app.campaign.ticket_theirs', 'The other side told our team about a problem.')}{full.dispute.answer ? ` ${full.dispute.answer}` : ''}</Text> : null}
    </View> : null}
  </View>;
}
