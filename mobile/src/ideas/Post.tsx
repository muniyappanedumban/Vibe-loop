// The posting pages (ideas26 #11 to #17; all OFF): post once everywhere, one inbox, credit asks, a shop's word list, the WhatsApp button and the best time to post.
// LoopVib never asks for a password of another app: the person signs in on that app's own page. "Sent" is shown only after the other app gave its own number for the post.
import React, { useEffect, useState } from 'react';
import { Linking, Share, Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { call, useSession } from '../lib/api';
import { ago } from '../lib/util';
import { PhoneField } from '../components/PhoneField';
import { clockTime, dateTime } from '../lib/locale';
import { Btn, Card, Chip, Field, LoadState, Row, Segmented, Tag, ToggleRow } from '../components/UI';
import { C, S, T } from '../theme/tokens';
import { Accounts, Mentions, type Acc } from './CrossMore';
import { Head, line, Note, Page, Person, Sure, useDo, useRead, wrap, type Who } from './kit';

const K = 'app.ideas.Post.';
type App = { id: string; name: string; note: string; open: boolean; linked: boolean; again: boolean; account: string | null; choices: { id: string; name: string }[]; cant?: string | null; job?: { state: string; url?: string; why?: string } | null; accounts?: Acc[] };
type Cross = { apps: App[]; many?: boolean; business?: string | null; perDay: number; inbox: boolean; say: string; public?: boolean };
const go = (u: string) => { Linking.openURL(u).catch(() => {}); };

// ---------------------------------------------------------------- 11 post once everywhere
export function CrossPost({ route, navigation }: any) {
  const pid: string | undefined = route?.params?.postId; const read = useRead<Cross>(pid ? `/posts/${encodeURIComponent(pid)}/cross` : '/me/cross'); const { run, busy, toast } = useDo(); const d = read.d;
  const [to, setTo] = useState<string[]>([]); const [text, setText] = useState<string | null>(null); const [tg, setTg] = useState<{ code: string; bot: string; steps: string[]; more?: boolean } | null>(null); const [chan, setChan] = useState('@'); const [drop, setDrop] = useState<App | null>(null);
  const waits = !!d?.apps.some(a => [a.job, ...(a.accounts ?? []).map(x => x.job)].some(j => j && ['waiting', 'sending'].includes(j.state))); useEffect(() => { if (!waits) return; const t = setInterval(() => { void read.load(); }, 8000); return () => clearInterval(t); }, [waits, read.load]);
  const numbers = useSwitch('crossNumbers'), rivals = useSwitch('crossRivals');
  const link = (a: App, acc = '', more = false) => run(() => call<any>('GET', `/me/cross/${a.id}/start${more ? '?more=true' : acc ? `?acc=${acc}` : ''}`), undefined, r => { if (r.url) go(r.url); else setTg({ ...r, more: more || !!acc }); });
  const JOB: Record<string, string> = { waiting: $t(K + 'j_waiting', 'Waiting'), sending: $t(K + 'j_sending', 'Sending'), sent: $t(K + 'j_sent', 'Sent'), failed: $t(K + 'j_failed', 'Not sent') };
  return <Page title={pid ? $t(K + 'share_this', 'Share this post') : $t(K + 'apps', 'My other apps')} sub={pid ? $t(K + 'first_here', 'LoopVib first, then your other apps') : undefined} read={read} toast={toast}>{d ? <>
    {pid && d.public === false ? <Note>{$t(K + 'not_public', 'Only a post for everybody that is already out can go to other apps.')}</Note> : null}
    {!d.apps.length ? <LoadState empty={$t(K + 'no_apps', 'No other app is open here yet.')} /> : null}
    {d.apps.map(a => <Card key={a.id} style={{ gap: S.sm }}><Row icon="globe" title={a.name} sub={a.linked ? a.account ?? $t(K + 'linked', 'Linked') : a.note} right={a.job ? <Tag label={JOB[a.job.state] ?? a.job.state} color={a.job.state === 'failed' ? C.danger : undefined} /> : pid && a.linked && !a.cant && d.public ? <Chip label={to.includes(a.id) ? $t(K + 'picked', 'Chosen') : $t(K + 'pick', 'Choose')} active={to.includes(a.id)} onPress={() => setTo(to.includes(a.id) ? to.filter(x => x !== a.id) : [...to, a.id])} /> : undefined} />
      {pid && a.linked && a.cant ? <Note>{a.cant}</Note> : null}{a.job?.why ? <Note>{a.job.why}</Note> : null}
      <View style={wrap}>{a.job?.url ? <Btn small kind="ghost" title={$t(K + 'look', 'Look at it')} onPress={() => go(a.job!.url!)} /> : null}{a.job?.state === 'failed' ? <Btn small title={$t(K + 'retry', 'Try again')} disabled={busy} onPress={() => run(() => call<Cross>('POST', `/posts/${pid}/cross/${a.id}/again`), undefined, read.setD)} /> : null}
        {!a.open ? <Note>{$t(K + 'not_ready', 'Not ready yet. Our team is connecting it.')}</Note> : !a.linked && !a.choices.length ? <Btn small title={a.again ? $t(K + 'relink', 'Link again') : $t(K + 'link', 'Link')} disabled={busy} onPress={() => link(a)} /> : null}
        {!pid && (a.linked || a.again || a.choices.length) ? <Btn small kind="ghost" title={$t(K + 'unlink', 'Unlink')} onPress={() => setDrop(a)} /> : null}</View>
      {!a.linked && a.choices.length ? <><Note>{$t(K + 'which', 'Which one do you want to use?')}</Note><View style={wrap}>{a.choices.map(c => <Chip key={c.id} label={c.name} onPress={() => run(() => call('PUT', `/me/cross/${a.id}/place`, { id: c.id }), undefined, () => { void read.load(); })} />)}</View></> : null}
      {a.id === 'telegram' && tg && (!a.linked || tg.more) ? <><Text style={T.h3} selectable>{tg.code}</Text>{tg.bot ? <Note>{$t(K + 'bot', 'Our bot: @{b}').replace('{b}', tg.bot)}</Note> : null}{tg.steps.map((x, i) => <Note key={i}>{i + 1}. {x}</Note>)}<Field label={$t(K + 'channel', 'Your channel')} value={chan} maxLength={33} autoCapitalize="none" onChangeText={setChan} />
          <Btn small title={$t(K + 'check', 'Check')} disabled={busy || !/^@[A-Za-z]\w{3,31}$/.test(chan)} onPress={() => run(() => call('POST', '/me/cross/telegram/check', { channel: chan }), $t(K + 'linked', 'Linked'), () => { setTg(null); void read.load(); })} /></> : null}
      {drop?.id === a.id ? <Sure words={$t(K + 'unlink_sure', 'Unlink {a}? Posts that wait are stopped.').replace('{a}', a.name)} yes={$t(K + 'unlink', 'Unlink')} busy={busy} onNo={() => setDrop(null)} onYes={() => run(() => call('DELETE', `/me/cross/${a.id}`), undefined, () => { setDrop(null); void read.load(); })} /> : null}
      <Accounts a={a} pid={pid} canSend={d.public !== false} to={to} setTo={setTo} many={d.many === true} business={d.business ?? null} busy={busy} run={run} load={() => { void read.load(); }} link={(acc, more) => link(a, acc, more)} jobs={JOB} /></Card>)}
    {to.length ? <Card style={{ gap: S.sm }}>{text === null ? <Btn small kind="ghost" title={$t(K + 'other_words', 'Use other words there')} onPress={() => setText('')} /> : <Field label={$t(K + 'words', 'Words for the other apps')} value={text} multiline maxLength={5000} onChangeText={setText} />}
      <Btn icon="send" title={to.length === 1 ? $t(K + 'send_one', 'Send to 1 app') : $t(K + 'send_n', 'Send to {n} apps').replace('{n}', String(to.length))} disabled={busy} onPress={() => run(() => call<Cross>('POST', `/posts/${pid}/cross`, { to, ...(text?.trim() ? { text: text.trim() } : {}) }), undefined, x => { setTo([]); read.setD(x); })} /></Card> : null}
    <Note>{$t(K + 'per_day', 'At most {n} posts a day for each app. Your LoopVib link is added to each one.').replace('{n}', String(d.perDay))}</Note><Note>{d.say}</Note>{d.inbox && !pid ? <Btn kind="ghost" icon="chat" title={$t(K + 'inbox', 'One inbox')} onPress={() => navigation.navigate('CrossInbox')} /> : null}
    {numbers && !pid ? <Btn kind="ghost" icon="chart" title={$t(K + 'numbers', 'Numbers of my other apps')} onPress={() => navigation.navigate('CrossNumbers')} /> : null}{rivals && !pid ? <Btn kind="ghost" icon="people" title={$t(K + 'rivals', 'Compare with others')} onPress={() => navigation.navigate('CrossRivals')} /> : null}</> : null}</Page>;
}

// ---------------------------------------------------------------- 12 one inbox
type In = { id: string; app: string; kind: 'comment' | 'message'; by?: string; name?: string; text: string; at: number; acc?: string; account?: string; postId?: string; hidden?: boolean };
export function CrossInbox({ navigation }: any) {
  const read = useRead<{ items: In[]; notRead: { app: string; why: string }[]; apps: string[]; note: string; canHide?: boolean; mentions?: boolean }>('/me/cross/inbox'); const { run, busy, toast } = useDo(); const d = read.d; const [tab, setTab] = useState<'all' | 'message' | 'comment' | 'named'>('all'); const [hide, setHide] = useState<string | null>(null); const [open, setOpen] = useState<string | null>(null); const [text, setText] = useState(''); const [done, setDone] = useState<string[]>([]);
  const NAME: Record<string, string> = { instagram: 'Instagram', facebook: 'Facebook', threads: 'Threads', youtube: 'YouTube' }; const key = (x: In) => `${x.app}:${x.acc ?? ''}:${x.kind}:${x.id}`; const from = (x: In) => x.by || x.name || $t(K + 'someone', 'Somebody');
  return <Page title={$t(K + 'inbox', 'One inbox')} sub={$t(K + 'inbox_sub', 'Comments and messages of your linked apps')} read={read} toast={toast}>{d ? <>
    <Segmented value={tab} onChange={setTab} options={[{ key: 'all', label: $t(K + 'all', 'All') }, { key: 'message', label: $t(K + 'messages', 'Messages') }, { key: 'comment', label: $t(K + 'comments', 'Comments') }, ...(d.mentions ? [{ key: 'named' as const, label: $t(K + 'named', 'Named me') }] : [])]} />
    {tab === 'named' ? <Mentions /> : <>
    {d.notRead.map((x, i) => <Note key={i}>{NAME[x.app] ?? x.app}: {x.why}</Note>)}
    {!d.apps.length ? <><LoadState empty={$t(K + 'inbox_link', 'Link an app first.')} /><Btn title={$t(K + 'apps', 'My other apps')} onPress={() => navigation.navigate('CrossPost')} /></> : !d.items.filter(x => tab === 'all' || x.kind === tab).length ? <LoadState empty={$t(K + 'inbox_empty', 'Nothing to answer now.')} /> : null}
    {d.items.filter(x => tab === 'all' || x.kind === tab).map(x => <Card key={key(x)} style={{ gap: S.sm }}><View style={line}><View style={{ flex: 1 }}><Text style={[T.body, { fontWeight: '700', color: C.ink }]}>{from(x)}</Text><Note>{(x.kind === 'message' ? $t(K + 'app_message', '{a} message') : $t(K + 'app_comment', '{a} comment')).replace('{a}', NAME[x.app] ?? x.app)}{x.account ? ` · ${x.account}` : ''} · {ago(x.at)}</Note></View>{x.hidden ? <Tag label={$t(K + 'is_hidden', 'Hidden')} /> : null}{done.includes(key(x)) ? <Tag label={$t(K + 'answered', 'Answered')} /> : null}</View><Text style={T.body} selectable>{x.text}</Text>
      {open === key(x) ? <><Field label={$t(K + 'answer', 'Your answer')} value={text} multiline maxLength={1000} onChangeText={setText} /><View style={wrap}><Btn small icon="send" title={$t(K + 'send', 'Send')} disabled={busy || !text.trim()} onPress={() => run(() => call('POST', '/me/cross/inbox/reply', { svc: x.app, acc: x.acc ?? '', kind: x.kind, id: x.id, text: text.trim() }), $t(K + 'j_sent', 'Sent'), () => { setDone([...done, key(x)]); setOpen(null); setText(''); })} />
          <Btn small kind="ghost" icon="spark" title={$t(K + 'raji_words', 'Words from RAJI')} disabled={busy} onPress={() => run(() => call<{ text: string }>('POST', '/me/cross/inbox/draft', { text: x.text.slice(0, 1000), by: from(x).slice(0, 80) }), undefined, r => setText(r.text))} /><Btn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={() => setOpen(null)} /></View></>
        : <View style={wrap}><Btn small kind="ghost" title={$t(K + 'answer_btn', 'Answer')} onPress={() => { setOpen(key(x)); setText(''); }} />{d.canHide && x.kind === 'comment' && x.postId ? <Btn small kind="ghost" title={x.hidden ? $t(K + 'show', 'Show again') : $t(K + 'hide', 'Hide')} onPress={() => setHide(key(x))} /> : null}</View>}
      {hide === key(x) ? <Sure words={x.hidden ? $t(K + 'show_sure', 'Show this comment again? Everybody there sees it.') : $t(K + 'hide_sure', 'Hide this comment in the other app? Nobody else sees it there. You can show it again.')} yes={x.hidden ? $t(K + 'show', 'Show again') : $t(K + 'hide', 'Hide')} busy={busy} onNo={() => setHide(null)}
        onYes={() => run(() => call<{ hidden: boolean }>('POST', '/me/cross/inbox/hide', { svc: x.app, acc: x.acc ?? '', id: x.id, postId: x.postId, hide: !x.hidden, sure: true }), undefined, r => { setHide(null); read.setD({ ...d, items: d.items.map(y => key(y) === key(x) ? { ...y, hidden: r.hidden } : y) }); })} /> : null}</Card>)}
    <Note>{$t(K + 'you_send', 'Nothing is sent until you press Send.')} {d.note}</Note></>}</> : null}</Page>;
}

// ---------------------------------------------------------------- 16 our accounts ask first
type Ask = { postId: string; text: string; account: Who; line: string; state: 'asked' | 'yes' | 'no' | 'back'; at: number; repost: string | null };
export function CreditAsks({ navigation }: any) {
  const read = useRead<{ items: Ask[] }>('/me/credit-asks'); const { run, busy, toast } = useDo(); const say = (a: Ask, yes: boolean) => run(() => call('POST', `/me/credit-asks/${a.postId}`, { yes }), undefined, () => { void read.load(); });
  return <Page title={$t(K + 'credit', 'Repost with your name')} read={read} toast={toast}>{(read.d?.items ?? []).map(a => <Card key={a.postId} style={{ gap: S.sm }}><Person who={a.account} sub={ago(a.at)} /><Text style={T.body}>{$t(K + 'credit_asks', 'would like to repost: {t}').replace('{t}', a.text || $t(K + 'your_post', 'your post'))}</Text>{a.line ? <Note>{a.line}</Note> : null}
      <View style={wrap}>{a.state === 'asked' ? <><Btn small title={$t(K + 'credit_yes', 'Yes, with my name')} disabled={busy} onPress={() => say(a, true)} /><Btn small kind="ghost" title={$t(K + 'credit_no', 'No')} disabled={busy} onPress={() => say(a, false)} /></> : a.state === 'yes' ? <><Tag label={$t(K + 'credit_is', 'You said yes')} />{a.repost ? <Btn small kind="ghost" title={$t(K + 'look', 'Look at it')} onPress={() => navigation.navigate('PostDetail', { id: a.repost })} /> : null}<Btn small kind="ghost" title={$t(K + 'credit_back', 'Take it back')} disabled={busy} onPress={() => say(a, false)} /></> : <Tag label={a.state === 'no' ? $t(K + 'credit_said_no', 'You said no') : $t(K + 'credit_taken', 'You took it back')} />}</View></Card>)}
    {read.d && !read.d.items.length ? <LoadState empty={$t(K + 'credit_empty', 'Nobody asked yet.')} /> : null}<Note>{$t(K + 'credit_note', 'Your name can’t be taken off a repost, and you can take your yes back at any time.')}</Note></Page>;
}

// ---------------------------------------------------------------- 15 a word opens a chat
export function ShopWords() {
  const read = useRead<{ on: boolean; words: { word: string; answer: string }[]; opened: number; perDay: number; suggest: string[] }>('/me/shop-words'); const { run, busy, toast } = useDo(); const d = read.d; const [w, setW] = useState(''); const [a, setA] = useState('');
  const put = (words: { word: string; answer: string }[], on: boolean, then?: () => void) => run(() => call<any>('PUT', '/me/shop-words', { on, words }), $t(K + 'saved', 'Saved'), x => { read.setD(x); then?.(); });
  return <Page title={$t(K + 'words_title', 'Comment opens a chat')} sub={$t(K + 'words_sub', 'Your shop’s word list')} read={read} toast={toast}>{d ? <>
    <Card style={{ gap: S.sm }}><ToggleRow label={$t(K + 'words_on', 'Answer these words in Hush')} value={d.on} onChange={on => put(d.words, on)} /><Note>{$t(K + 'words_opened', '{n} chats opened. At most {m} a day.').replace('{n}', String(d.opened)).replace('{m}', String(d.perDay))}</Note></Card>
    {d.words.map(x => <Card key={x.word} style={{ gap: S.sm }}><Text style={T.h3}>{x.word}</Text><Text style={T.body}>{x.answer}</Text><Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} disabled={busy} onPress={() => put(d.words.filter(y => y.word !== x.word), d.on)} /></Card>)}
    {d.words.length < 20 ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'words_new', 'New word')}</Head><View style={wrap}>{d.suggest.filter(s => !d.words.some(x => x.word.toLowerCase() === s.toLowerCase())).map(s => <Chip key={s} label={s} active={w === s} onPress={() => setW(s)} />)}</View><Field label={$t(K + 'word', 'Word')} value={w} maxLength={20} onChangeText={setW} /><Field label={$t(K + 'word_answer', 'What we answer')} value={a} multiline maxLength={500} onChangeText={setA} />
      <Btn title={$t(K + 'add', 'Add')} disabled={busy || w.trim().length < 2 || a.trim().length < 2} onPress={() => put([...d.words, { word: w.trim(), answer: a.trim() }], d.on || !d.words.length, () => { setW(''); setA(''); })} /></Card> : null}
    <Note>{$t(K + 'words_note', 'One message for each person, post and word. They can stop it with one tap.')}</Note></> : null}</Page>;
}

// ---------------------------------------------------------------- 17 the WhatsApp button
export function WaButton() {
  const read = useRead<{ button: { path: string; text: string; taps: number; days: Record<string, number>; last4: string } | null; note: string }>('/me/wa-button'); const { run, busy, toast } = useDo(); const b = read.d?.button; const [phone, setPhone] = useState(''); const [text, setText] = useState<string | null>(null); const [edit, setEdit] = useState(false); const base = useSession(s => s.apiUrl);
  const days = Object.entries(b?.days ?? {}).sort().slice(-7); const most = Math.max(1, ...days.map(x => x[1]));
  return <Page title={$t(K + 'wa', 'My WhatsApp button')} read={read} toast={toast}>{read.d ? <>{b ? <Card style={{ gap: S.sm }}><Text style={T.h1}>{b.taps}</Text><Note>{$t(K + 'wa_taps', 'taps in all, number ending {n}').replace('{n}', b.last4)}</Note>
        {days.map(([k, n]) => <View key={k} style={line} accessible accessibilityLabel={`${k}: ${n}`}><Text style={[T.small, { width: 52 }]}>{k.slice(5)}</Text><View style={{ height: 10, borderRadius: 5, backgroundColor: C.violet, width: `${Math.max(3, (n / most) * 65)}%` }} /><Text style={T.small}>{n}</Text></View>)}
        <View style={wrap}><Btn small title={$t(K + 'wa_try', 'Try the link')} onPress={() => go(base + b.path)} /><Btn small kind="ghost" title={$t(K + 'wa_share', 'Share')} onPress={() => { Share.share({ message: base + b.path }).catch(() => {}); }} /><Btn small kind="ghost" title={$t(K + 'wa_change', 'Change')} onPress={() => setEdit(true)} /><Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} disabled={busy} onPress={() => run(() => call<any>('DELETE', '/me/wa-button'), undefined, () => { void read.load(); })} /></View></Card> : null}
    {!b || edit ? <Card style={{ gap: S.sm }}><PhoneField label={$t(K + 'wa_phone', 'WhatsApp number')} value={phone} onChange={setPhone} /><Field label={$t(K + 'wa_first', 'First message, if you like')} value={text ?? b?.text ?? ''} maxLength={200} onChangeText={setText} />
      <Btn title={$t(K + 'save', 'Save')} disabled={busy || phone.replace(/\D/g, '').length < 10} onPress={() => run(() => call<any>('PUT', '/me/wa-button', { phone: phone.trim(), text: (text ?? b?.text ?? '').trim() }), $t(K + 'saved', 'Saved'), x => { read.setD(x); setEdit(false); setPhone(''); })} /><Note>{$t(K + 'wa_public', 'The button is on your profile. Whoever taps it can see your number in WhatsApp.')}</Note></Card> : null}<Note>{read.d.note}</Note></> : null}</Page>;
}

// ---------------------------------------------------------------- 14 the best time
export function PostTimes({ navigation }: any) {
  const [by, setBy] = useState<'town' | 'lang'>('town'); const read = useRead<{ of: string; enough: boolean; hours: { hour: number; level: number; next: number }[]; note?: string; perDay: number }>(`/me/post-times?by=${by}`); const d = read.d;
  return <Page title={$t(K + 'best', 'Best time to post')} sub={$t(K + 'best_sub', 'Learned from when people react')}><Segmented value={by} onChange={setBy} options={[{ key: 'town', label: $t(K + 'my_town', 'My town') }, { key: 'lang', label: $t(K + 'my_lang', 'My language') }]} />
    {!d ? <LoadState loading={read.busy} err={read.err} onRetry={read.load} /> : !d.enough ? <LoadState empty={$t(K + 'best_few', 'Too few people to say yet. Pick a time yourself.')} /> : d.hours.map((h, i) => <Card key={h.hour} style={{ gap: S.sm }}><View style={line}><Text style={[T.h2, { flex: 1 }]}>{clockTime(h.next)}</Text>{i === 0 ? <Tag label={$t(K + 'best_tag', 'Best')} /> : null}</View><View style={{ height: 8, borderRadius: 4, backgroundColor: C.line }}><View style={{ height: 8, borderRadius: 4, backgroundColor: C.violet, width: `${h.level * 100}%` }} /></View><Note>{$t(K + 'next', 'Next: {t}').replace('{t}', dateTime(h.next))}</Note></Card>)}
    <Btn icon="plus" title={$t(K + 'write', 'Write a post')} onPress={() => navigation.navigate('NewPost')} /><Note>{$t(K + 'best_note', 'Counts of a whole town or language only, never one person’s hours. Choose the time under Schedule when you post.')}</Note></Page>;
}
/** Whether any page of this file may be opened from a post of mine. */
export const useCrossOn = () => useSwitch('crossPost');
