// The town pages: Ask my town, Right now nearby, My cart is here, Is it only my house? and Blood help (ideas26 #1, #3, #18, #19, #20; all OFF).
// The town is the name in the profile. None of these pages asks the phone where it is; a street is typed by the person.
import React, { useState } from 'react';
import { Image, Linking, Pressable, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { call, useSession } from '../lib/api';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { showUrl } from '../lib/showUrl';
import { speakUp } from '../lib/speakUp';
import { ago } from '../lib/util';
import { PhoneField } from '../components/PhoneField';
import { clockTime, date } from '../lib/locale';
import { SpeakToSearch } from '../components/SpeakToSearch';
import { Btn, Card, Chip, Field, LoadState, Row, Segmented, Tag, ToggleRow } from '../components/UI';
import { C, R, S, T } from '../theme/tokens';
import { Head, line, Note, Page, Person, Sure, useDo, useRead, wrap, type Who } from './kit';

const K = 'app.ideas.Town.';
const uploadPhoto = async (): Promise<string | null> => { const f = await pickMedia('gallery', 'images'); return f ? (await uploadMedia(f.uri, f.mime, f.name)).url : null; };

// ---------------------------------------------------------------- 1 Ask my town
type Answer = { id: string; text: string; at: number; mine: boolean; by: Who; helpedBefore: number; helpful: number; iSaidHelpful: boolean };
type Question = { id: string; text: string; photo: string | null; at: number; open: boolean; mine: boolean; by: Who; answers: number; best: string | null; items?: Answer[]; asked?: number };

export function TownAsk({ route, navigation }: any) {
  const id: string | undefined = route?.params?.id; return id ? <OneQuestion id={id} navigation={navigation} /> : <Board navigation={navigation} />;
}

function Board({ navigation }: any) {
  const read = useRead<{ on: boolean; town: string; helped: number; items: Question[] }>('/town/ask'); const { run, busy, toast, show } = useDo(); const d = read.d;
  const [text, setText] = useState(''); const [photo, setPhoto] = useState<string | null>(null);
  const join = (on: boolean) => run(() => call('PUT', '/town/ask/me', { on }), on ? $t(K + 'joined', 'You joined. People of your town can ask you.') : $t(K + 'left', 'You left. Nobody asks you now.'), () => { void read.load(); });
  const ask = () => run(() => call<Question>('POST', '/town/ask', { text: text.trim(), ...(photo ? { photo } : {}) }), undefined, q => { setText(''); setPhoto(null); show($t(K + 'sent_to', 'Sent to {n} people in your town').replace('{n}', String(q.asked ?? 0))); void read.load(); });
  return <Page title={$t(K + 'ask_title', 'Ask my town')} sub={d?.town} read={read} toast={toast}>
    {!d ? null : !d.on ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'ask_join_head', 'Ask people who live here')}</Head>
      <Note>{$t(K + 'ask_join_words', 'Join, and you can ask and answer. Only the name of your town is used, never where you are. You can leave at any time.')}</Note><Btn title={$t(K + 'join', 'Join')} disabled={busy} onPress={() => join(true)} /></Card>
    : <><Card style={{ gap: S.sm }}>
        <Field label={$t(K + 'your_question', 'Your question')} value={text} onChangeText={setText} maxLength={300} multiline placeholder={$t(K + 'ask_hint', 'Which tiffin shop is open now?')} />
        <View style={[wrap, { alignItems: 'center' }]}><Btn small title={$t(K + 'ask', 'Ask')} icon="send" disabled={busy || text.trim().length < 5} onPress={ask} />
          <Btn small kind="ghost" icon="image" title={photo ? $t(K + 'photo_in', 'Photo added') : $t(K + 'photo', 'Add a photo')} disabled={busy} onPress={() => run(uploadPhoto, undefined, setPhoto)} />
          <SpeakToSearch say={{ label: $t(K + 'ask_voice', 'Hold and say your question'), max: 300 }} onWords={w => setText(x => `${x} ${w}`.trim().slice(0, 300))} /></View>
        <Note>{$t(K + 'ask_private', 'Do not write a home address or a phone number here.')}</Note></Card>
      {d.items.length ? d.items.map(q => <Card key={q.id} onPress={() => navigation.push('TownAsk', { id: q.id })} style={{ gap: S.xs }}><Person who={q.by} sub={ago(q.at)} /><Text style={T.body}>{q.text}</Text>
        <Note>{q.answers ? $t(K + 'n_answers', '{n} answers').replace('{n}', String(q.answers)) : $t(K + 'no_answer', 'No answer yet')}{q.open ? '' : ` · ${$t(K + 'closed', 'closed')}`}</Note></Card>)
        : <LoadState empty={$t(K + 'ask_empty', 'No questions in your town right now.')} />}
      <Card style={{ gap: S.sm }}><ToggleRow label={$t(K + 'may_ask_me', 'People of my town may ask me')} value onChange={() => join(false)} />
        {d.helped ? <Note>{$t(K + 'helped', '{n} people said your answers helped').replace('{n}', String(d.helped))}</Note> : null}</Card></>}
  </Page>;
}

function OneQuestion({ id, navigation }: { id: string; navigation: any }) {
  const read = useRead<Question>(`/town/ask/${encodeURIComponent(id)}`); const { run, busy, toast } = useDo(); const d = read.d; const me = useSession(s => s.activeId); const [text, setText] = useState(''); const [sure, setSure] = useState(false);
  const p = `/town/ask/${encodeURIComponent(id)}`; const report = (targetType: string, targetId: string, words: string) => run(() => speakUp(call, me, { category: 'harassment', targetType, targetId, details: words.slice(0, 500) }), $t(K + 'reported', 'Reported. Our team looks at it.'));
  return <Page title={$t(K + 'question', 'Question')} read={read} toast={toast}>{d ? <>
    <Card style={{ gap: S.sm }}><Person who={d.by} sub={ago(d.at)} /><Text style={T.h3}>{d.text}</Text>
      {d.photo ? <Image source={{ uri: showUrl(d.photo) ?? undefined }} accessibilityLabel={$t(K + 'q_photo', 'Photo with the question')} style={{ width: '100%', height: 200, borderRadius: R.md, backgroundColor: C.line }} /> : null}
      <View style={wrap}>{d.mine ? <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} disabled={busy} onPress={() => setSure(true)} /> : <Btn small kind="ghost" icon="flag" title={$t(K + 'report', 'Report')} disabled={busy} onPress={() => report('townask', d.id, d.text)} />}</View></Card>
    {sure ? <Sure words={$t(K + 'remove_sure', 'Remove your question and all its answers?')} yes={$t(K + 'remove', 'Remove')} busy={busy} onNo={() => setSure(false)} onYes={() => run(() => call('DELETE', p), undefined, () => navigation.goBack())} /> : null}
    {(d.items ?? []).map(a => <Card key={a.id} style={{ gap: S.sm }}>
      <Person who={a.by} sub={a.helpedBefore ? $t(K + 'helped_before', 'Lives here, {n} helpful answers').replace('{n}', String(a.helpedBefore)) : $t(K + 'lives', 'Lives here')} right={a.id === d.best ? <Tag label={$t(K + 'best', 'Best answer')} /> : undefined} />
      <Text style={T.body}>{a.text}</Text><Note>{ago(a.at)}{a.helpful ? ` · ${$t(K + 'n_helpful', '{n} found it helpful').replace('{n}', String(a.helpful))}` : ''}</Note>
      <View style={wrap}>{a.mine ? <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} disabled={busy} onPress={() => run(() => call('DELETE', `${p}/answers/${a.id}`), undefined, () => { void read.load(); })} />
        : <><Chip label={$t(K + 'helpful', 'Helpful')} active={a.iSaidHelpful} onPress={() => run(() => call<Question>('PUT', `${p}/answers/${a.id}/helpful`, { on: !a.iSaidHelpful }), undefined, read.setD)} />
          {d.mine ? <Chip label={$t(K + 'best', 'Best answer')} active={a.id === d.best} onPress={() => run(() => call<Question>('PUT', `${p}/best`, { answerId: a.id === d.best ? null : a.id }), undefined, read.setD)} /> : null}
          <Btn small kind="ghost" icon="flag" title={$t(K + 'report', 'Report')} disabled={busy} onPress={() => report('townaskr', a.id, a.text)} /></>}</View></Card>)}
    {!d.mine && d.open ? <Card style={{ gap: S.sm }}><Field label={$t(K + 'your_answer', 'Your answer')} value={text} onChangeText={setText} multiline maxLength={500} />
      <View style={[wrap, { alignItems: 'center' }]}><Btn small icon="send" title={$t(K + 'answer', 'Answer')} disabled={busy || !text.trim()} onPress={() => run(() => call<Question>('POST', `${p}/answers`, { text: text.trim() }), undefined, q => { setText(''); read.setD(q); })} />
        <SpeakToSearch say={{ label: $t(K + 'answer_voice', 'Hold and say your answer'), max: 500 }} onWords={w => setText(x => `${x} ${w}`.trim().slice(0, 500))} /></View></Card> : null}
    {!d.items?.length && d.mine ? <Note>{$t(K + 'wait', 'Your town was asked. You are told when somebody answers.')}</Note> : null}</> : null}</Page>;
}

// ---------------------------------------------------------------- 3 Right now nearby
type Spot = { place: string; count: number; newest: number; posts: { id: string; text: string; picture: string | null; video: boolean; at: number; by: Who }[] };
export function NearNow({ navigation }: any) {
  const read = useRead<{ town: string; hours: number; places: Spot[]; total: number }>('/near/now'); const d = read.d; const [open, setOpen] = useState<string | null>(null);
  return <Page title={$t(K + 'near_title', 'Right now nearby')} sub={d ? $t(K + 'near_sub', '{town}, posts from the last {n} hours').replace('{town}', d.town).replace('{n}', String(d.hours)) : undefined} read={read}>{d ? <>
    <Btn icon="plus" title={$t(K + 'near_show', 'Show what I see now')} onPress={() => navigation.navigate('NewPost')} />
    {d.places.length ? d.places.map(g => <Card key={g.place} style={{ gap: S.sm }}><Row icon="pin" title={g.place} sub={`${g.count === 1 ? $t(K + 'one_post', '1 post') : $t(K + 'n_posts', '{n} posts').replace('{n}', String(g.count))} · ${ago(g.newest)}`} onPress={() => setOpen(open === g.place ? null : g.place)} />
      {open === g.place ? g.posts.map(p => <Pressable key={p.id} accessibilityRole="button" accessibilityLabel={`${p.by?.name ?? ''}. ${p.text}`} onPress={() => navigation.navigate('PostDetail', { id: p.id })} style={line}>
        {p.picture ? <Image source={{ uri: showUrl(p.picture) ?? undefined }} style={{ width: 56, height: 56, borderRadius: R.sm, backgroundColor: C.line }} /> : null}
        <View style={{ flex: 1 }}><Text style={T.body} numberOfLines={2}>{p.text || (p.video ? $t(K + 'video', 'Video') : $t(K + 'photo_word', 'Photo'))}</Text><Text style={T.small}>{p.by?.name} · {ago(p.at)}</Text></View></Pressable>) : null}</Card>)
      : <LoadState empty={$t(K + 'near_empty', 'Nothing new in your town right now. Be the first to show what you see.')} />}
    <Note>{$t(K + 'near_note', 'Only the name of a public place is shown, never a home. A post counts here when its writer added the place.')}</Note></> : null}</Page>;
}

// ---------------------------------------------------------------- 18 My cart is here
type Cart = { id: string; by: Who; what: string; place: string; at: number; until: number; tell?: boolean };
type MyCart = { on: boolean; cart: Cart | null; last: { what: string } | null; waiting: number; maxMinutes: number };
export function CartHere({ navigation }: any) {
  const [tab, setTab] = useState<'near' | 'mine'>('near'); const near = useRead<{ town: string; items: Cart[]; following: number }>(tab === 'near' ? '/carts/near' : null), mine = useRead<MyCart>(tab === 'mine' ? '/me/cart' : null); const { run, busy, toast } = useDo();
  const [what, setWhat] = useState(''); const [place, setPlace] = useState(''); const [hours, setHours] = useState<'60' | '120' | '240'>('120'); const m = mine.d;
  return <Page title={$t(K + 'cart_title', 'My cart is here')} sub={near.d?.town} toast={toast}>
    <Segmented value={tab} onChange={setTab} options={[{ key: 'near', label: $t(K + 'cart_near', 'Near me') }, { key: 'mine', label: $t(K + 'cart_mine', 'I sell') }]} />
    {tab === 'near' ? (!near.d ? <LoadState loading={near.busy} err={near.err} onRetry={near.load} /> : <>{near.d.items.length ? near.d.items.map(c => <Card key={c.id} style={{ gap: S.sm }}><Person who={c.by} sub={c.what} /><Text style={T.h3}>{c.place}</Text>
        <Note>{$t(K + 'cart_said', 'Said {t}. Out until {u}').replace('{t}', ago(c.at)).replace('{u}', clockTime(c.until))}</Note>
        <ToggleRow label={$t(K + 'cart_tell', 'Tell me when they are out')} value={!!c.tell} onChange={on => run(() => call('PUT', `/carts/${c.id}/tell`, { on }), undefined, () => { void near.load(); })} />
        <View style={wrap}><Btn small kind="ghost" icon="user" title={$t(K + 'cart_profile', 'Open profile')} onPress={() => navigation.navigate('CreatorProfile', { id: c.id })} /></View></Card>)
      : <LoadState empty={$t(K + 'cart_empty', 'No carts are out in your town now.')} />}<Note>{$t(K + 'cart_note', 'Sellers never see where you are.')}</Note></>)
    : !m ? <LoadState loading={mine.busy} err={mine.err} onRetry={mine.load} /> : m.on && m.cart ? <Card style={{ gap: S.sm }}><Tag label={$t(K + 'cart_on', 'You are shown')} /><Text style={T.h3}>{m.cart.what}</Text><Text style={T.body}>{m.cart.place}</Text>
        <Note>{$t(K + 'cart_until', 'It ends by itself at {t}').replace('{t}', clockTime(m.cart.until))}</Note>
        <Field label={$t(K + 'cart_moved', 'I am now in')} value={place} onChangeText={setPlace} maxLength={80} placeholder={$t(K + 'cart_street', 'Street or public place')} />
        <Btn title={$t(K + 'cart_move', 'Change the street')} disabled={busy || place.trim().length < 2} onPress={() => run(() => call<MyCart>('PUT', '/me/cart/place', { place: place.trim() }), $t(K + 'cart_changed', 'Changed'), x => { setPlace(''); mine.setD(x); })} />
        <Btn kind="danger" title={$t(K + 'cart_stop', 'Stop now')} disabled={busy} onPress={() => run(() => call('POST', '/me/cart/off'), $t(K + 'cart_stopped', 'You are not shown any more'), () => { void mine.load(); })} /></Card>
      : <Card style={{ gap: S.sm }}><Field label={$t(K + 'cart_what', 'What do you sell today?')} value={what || m.last?.what || ''} onChangeText={setWhat} maxLength={60} placeholder={$t(K + 'cart_what_hint', 'Mango, papaya and guava')} />
        <Field label={$t(K + 'cart_where', 'Where are you now?')} value={place} onChangeText={setPlace} maxLength={80} placeholder={$t(K + 'cart_street', 'Street or public place')} />
        <Segmented value={hours} onChange={setHours} options={(['60', '120', '240'] as const).filter(h => Number(h) <= m.maxMinutes).map(h => ({ key: h, label: $t(K + 'hours_' + h, `${Number(h) / 60} h`) }))} />
        <Btn title={$t(K + 'cart_start', 'I am out now')} disabled={busy || (what || m.last?.what || '').trim().length < 2 || place.trim().length < 2} onPress={() => run(() => call<MyCart>('PUT', '/me/cart', { what: (what || m.last?.what || '').trim(), place: place.trim(), minutes: Math.min(Number(hours), m.maxMinutes) }), $t(K + 'cart_shown', 'People of your town can see you now'), x => { setPlace(''); mine.setD(x); })} />
        <Note>{$t(K + 'cart_waiting', '{n} people want to know when you are out.').replace('{n}', String(m.waiting))}</Note></Card>}
  </Page>;
}

// ---------------------------------------------------------------- 19 Is it only my house?
type Kind = 'power' | 'water' | 'network';
type Cut = { kind: Kind; area: string; mine: boolean; mineAt: number | null; mineBack: boolean; people: number | null; few: boolean; back: boolean; saidBack: number | null; backNeeds: number };
export function AreaCuts() {
  const read = useRead<{ town: string; items: Cut[] }>('/town/cuts'); const { run, busy, toast } = useDo(); const d = read.d; const [area, setArea] = useState(''); const known = area || d?.items.find(x => x.area)?.area || '';
  const NAME: Record<Kind, string> = { power: $t(K + 'power', 'Power'), water: $t(K + 'water', 'Water'), network: $t(K + 'network', 'Network') }; const ICON = { power: 'bolt', water: 'wave', network: 'globe' } as const;
  return <Page title={$t(K + 'cut_title', 'Is it only my house?')} sub={d?.town} read={read} toast={toast}>{d ? <>
    <Card><Field label={$t(K + 'cut_area', 'Your street or area')} value={known} onChangeText={setArea} maxLength={60} placeholder={$t(K + 'cut_area_hint', 'Without a house number')} /><Note>{$t(K + 'cut_private', 'Only numbers are shown to others, never who or which home.')}</Note></Card>
    {d.items.map(x => <Card key={x.kind} style={{ gap: S.sm }}><Row icon={ICON[x.kind]} title={NAME[x.kind]} sub={x.mine && x.mineAt ? $t(K + 'cut_you', 'You said it is gone, {t}').replace('{t}', ago(x.mineAt)) : $t(K + 'cut_none', 'You did not report it')} />
      {x.mine ? <Text accessibilityLiveRegion="polite" style={T.h3}>{x.back ? $t(K + 'cut_back', 'People say it is back. Check the switch in your house.') : x.people ? $t(K + 'cut_no', 'No. {n} homes in {a} say the same.').replace('{n}', String(x.people)).replace('{a}', x.area) : $t(K + 'cut_few', 'Too few people have said it. Look again in a few minutes.')}</Text> : null}
      <View style={wrap}>{x.mine && !x.mineBack ? <Btn small title={$t(K + 'cut_mine_back', 'Mine is back')} disabled={busy} onPress={() => run(() => call<any>('POST', '/town/cuts/back', { kind: x.kind, back: true }), $t(K + 'thanks', 'Thank you'), read.setD)} />
        : <Btn small kind={x.mine ? 'ghost' : undefined} title={$t(K + 'cut_gone', 'It is gone here')} disabled={busy || known.trim().length < 2} onPress={() => run(() => call<any>('PUT', '/town/cuts', { kind: x.kind, area: known.trim() }), undefined, read.setD)} />}</View></Card>)}
    <Note>{$t(K + 'cut_note', 'These are reports by people, not by the electricity, water or phone company. We ask more than one home before we say it is back.')}</Note></> : null}</Page>;
}

// ---------------------------------------------------------------- 20 Blood help
const GROUPS = ['O-', 'O+', 'A-', 'A+', 'B-', 'B+', 'AB-', 'AB+'];
type Blood = { id: string; group: string; units: number; hospital: string; when: string; state: string; at: number; until: number; mine: boolean; said: boolean | null; yes: number; phone?: string; note?: string | null; donors?: Who[] };
export function BloodHelp() {
  const read = useRead<{ donor: { group: string; lastGiven: string | null } | null; open: boolean; town: string; helpline: string }>('/me/blood'), list = useRead<{ items: Blood[] }>('/blood'); const { run, busy, toast } = useDo(); const d = read.d;
  const [need, setNeed] = useState(false); const [g, setG] = useState(''); const [last, setLast] = useState(''); const [f, setF] = useState({ group: '', units: '1', hospital: '', by: '', phone: '' }); const again = () => { void read.load(); void list.load(); };
  const STATE: Record<string, string> = { waiting: $t(K + 'b_waiting', 'Our team phones first'), open: $t(K + 'b_open', 'The request was checked'), refused: $t(K + 'b_refused', 'Not approved'), ended: $t(K + 'b_ended', 'Ended') };
  const ring = (n: string) => { Linking.openURL(`tel:${n}`).catch(() => {}); }; const group = g || d?.donor?.group || '', given = last || d?.donor?.lastGiven || '';
  return <Page title={$t(K + 'blood_title', 'Blood help')} sub={$t(K + 'blood_sub', 'Only for people who joined')} read={read} toast={toast}>{d ? <>
    <Btn kind="ghost" icon="live" title={$t(K + 'blood_line', 'Emergency? Call {n}').replace('{n}', d.helpline)} onPress={() => ring(d.helpline)} />
    {(list.d?.items ?? []).map(b => <Card key={b.id} style={{ gap: S.sm }}><View style={line}><Text style={[T.h2, { color: C.danger }]}>{b.group}</Text><View style={{ flex: 1 }}><Text style={T.body}>{$t(K + 'units', '{n} units, {t}').replace('{n}', String(b.units)).replace('{t}', b.when)}</Text><Text style={T.small}>{b.hospital}</Text></View><Tag label={STATE[b.state] ?? b.state} /></View>
      {b.mine ? <>{b.note ? <Note>{b.note}</Note> : null}{b.donors?.length ? b.donors.map(p => <Person key={p?.id} who={p} sub={$t(K + 'can_come', 'Can come')} />) : b.state === 'open' ? <Note>{$t(K + 'b_asked', 'Donors were asked. You are told when somebody can come.')}</Note> : null}
          <Btn small kind="ghost" title={$t(K + 'b_end', 'End this request')} disabled={busy} onPress={() => run(() => call('DELETE', `/blood/${b.id}`), undefined, again)} /></>
        : b.said ? <><Note>{$t(K + 'b_said', 'You said you can come. Call them, and take your ID with you.')}</Note>{b.phone ? <Btn title={$t(K + 'b_call', 'Call the family')} icon="live" onPress={() => ring(b.phone!)} /> : null}<Btn small kind="ghost" title={$t(K + 'b_cant', 'I can’t come after all')} disabled={busy} onPress={() => run(() => call('POST', `/blood/${b.id}/no`), undefined, again)} /></>
        : <><Note>{$t(K + 'b_hidden', 'Your number stays hidden until you say yes. The hospital decides who can give.')}</Note><View style={wrap}><Btn small title={$t(K + 'b_come', 'I can come')} disabled={busy} onPress={() => run(() => call('POST', `/blood/${b.id}/yes`), undefined, again)} />
            {b.said === false ? null : <Btn small kind="ghost" title={$t(K + 'b_not', 'Not today')} disabled={busy} onPress={() => run(() => call('POST', `/blood/${b.id}/no`), undefined, again)} />}</View></>}</Card>)}
    {need ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'b_need', 'We need blood')}</Head><View style={wrap}>{GROUPS.map(x => <Chip key={x} label={x} active={f.group === x} onPress={() => setF({ ...f, group: x })} />)}</View>
      <Field label={$t(K + 'b_units', 'How many units')} value={f.units} keyboardType="number-pad" maxLength={2} onChangeText={units => setF({ ...f, units })} /><Field label={$t(K + 'b_hospital', 'Hospital and area')} value={f.hospital} maxLength={120} onChangeText={hospital => setF({ ...f, hospital })} />
      <Field label={$t(K + 'b_by', 'By when')} value={f.by} maxLength={60} placeholder={$t(K + 'b_by_hint', 'Today before 8 pm')} onChangeText={by => setF({ ...f, by })} /><PhoneField label={$t(K + 'b_phone', 'Phone number of the family')} value={f.phone} onChange={phone => setF({ ...f, phone })} />
      <Note>{$t(K + 'b_check', 'Our team phones you and the hospital first. Only then donors are asked. Asking or paying money is not allowed.')}</Note>
      <View style={wrap}><Btn title={$t(K + 'b_send', 'Send the request')} disabled={busy || !f.group || f.hospital.trim().length < 4 || f.by.trim().length < 3 || f.phone.replace(/\D/g, '').length < 10 || !(Number(f.units) >= 1 && Number(f.units) <= 10)} onPress={() => run(() => call('POST', '/blood', { ...f, units: Number(f.units), hospital: f.hospital.trim(), by: f.by.trim(), phone: f.phone.trim() }), $t(K + 'b_sent', 'Sent. Keep your phone near.'), () => { setNeed(false); again(); })} />
        <Btn kind="ghost" title={$t(K + 'close', 'Close')} onPress={() => setNeed(false)} /></View></Card>
      : d.open ? <Btn icon="plus" title={$t(K + 'b_need', 'We need blood')} onPress={() => setNeed(true)} /> : <Note>{$t(K + 'b_closed', 'Requests can’t be sent yet: our team is not ready to check them. Please call the helpline or the hospital.')}</Note>}
    <Card style={{ gap: S.sm }}><Head>{$t(K + 'b_donor', 'I can give blood')}</Head><View style={wrap}>{GROUPS.map(x => <Chip key={x} label={x} active={group === x} onPress={() => setG(x)} />)}</View>
      <Field label={$t(K + 'b_last', 'Last time I gave (YYYY-MM-DD)')} value={given} maxLength={10} placeholder={$t(K + 'b_last_hint', 'Leave empty if never')} onChangeText={setLast} />{d.donor?.lastGiven ? <Note>{date(Date.parse(d.donor.lastGiven))}</Note> : null}
      <View style={wrap}><Btn small title={d.donor ? $t(K + 'save', 'Save') : $t(K + 'join', 'Join')} disabled={busy || !group || (!!given && !/^\d{4}-\d{2}-\d{2}$/.test(given))} onPress={() => run(() => call('PUT', '/me/blood', { group, lastGiven: given || null }), $t(K + 'saved', 'Saved'), again)} />
        {d.donor ? <Btn small kind="ghost" title={$t(K + 'leave', 'Leave')} disabled={busy} onPress={() => run(() => call('DELETE', '/me/blood'), $t(K + 'b_left', 'You left. Your blood group is deleted.'), () => { setG(''); setLast(''); again(); })} /> : null}</View>
      <Note>{$t(K + 'b_secret', 'Your blood group is shown to nobody, not even our team.')}</Note></Card>
    <Note>{$t(K + 'b_money', 'Never for money. Report anyone who asks to pay or be paid.')}</Note></> : null}</Page>;
}
