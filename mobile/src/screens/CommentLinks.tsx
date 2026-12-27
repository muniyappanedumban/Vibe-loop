// Comment a word, get the link (owner's 37 parts, 27 and 28; features.commentLink and commentLinkAds, OFF). Server: word_link.py.
// The creator sets it for one own post; the reader gets one message and can stop such messages at any time.
import React, { useCallback, useEffect, useState } from 'react';
import { Image, Text, View } from 'react-native';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Section, StatStrip, ToggleRow, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { CBtn, CCard, CChip, ct } from '../chat/ui';
import { same, scope } from '../lib/accountScope';
import { call, online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import { confirm } from '../lib/dialog';
import { openLinkSafely } from '../lib/linkSafety';
import { showUrl } from '../lib/showUrl';
import { usePulled } from '../lib/usePulled';
import { R, S, T } from '../theme/tokens';

const K = 'app.screens.CommentLinks.';
type Counts = { words: number; sent: number; opened: number };
type WordSet = { on: boolean; word: string; answer: string; message: string; url: string; follow: boolean };
type Item = { post: { id: string; text: string; picture: string | null; at: number }; set: WordSet | null; counts: Counts | null };
export const wordStats = (c: Counts) => [{ label: $t(K + 'words', 'Word used'), value: String(c.words) }, { label: $t(K + 'sent', 'Link sent'), value: String(c.sent) }, { label: $t(K + 'opened', 'Opened'), value: String(c.opened) }];
const off = (title: string, of?: string[]) => <Screen><Header title={title} /><OffNote text={$t(K + 'off', 'This isn’t available right now.')} of={of} /></Screen>;

export function CommentLinks({ navigation, route }: any) {
  const on = useSwitch('commentLink'), title = $t(K + 'title', 'Comment a word'), { toast, show } = useToast(); const [items, setItems] = useState<Item[] | null>(null), [err, setErr] = useState<string | null>(null), [open, setOpen] = useState<string | null>(route?.params?.postId ?? null), [perDay, setPerDay] = useState(0);
  const load = useCallback(() => { if (!on || !online()) return; const me = scope(); setErr(null); call<{ items: Item[]; perDay: number }>('GET', '/me/word-links').then(r => { if (same(me)) { setItems(r.items); setPerDay(r.perDay); } }).catch(e => { if (same(me)) setErr(e.message); }); }, [on]); useEffect(load, [load]); usePulled(load);
  if (!on) return off(title, ['commentLink']); const one = items?.find(x => x.post.id === open);
  const put = (x: Item) => setItems(l => (l ?? []).map(y => (y.post.id === x.post.id ? x : y)));
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={$t(K + 'sub', 'Your link goes by private message')} onBack={one && !route?.params?.postId ? () => setOpen(null) : undefined} />
    <LoadState loading={!items && !err} err={err} onRetry={load} offline={!online()} empty={items && !items.length ? $t(K + 'empty', 'When you have posted something, you can set a word for it here.') : null} {...nextStep({ route: 'NewPost', params: { mode: 'post' }, title: $t('app.next.post', 'Make a post') })} />
    {one ? <Edit key={one.post.id} x={one} perDay={perDay} done={put} show={show} /> : items?.length ? <><Card>{items.map(x => <Row key={x.post.id} icon="comment" title={x.post.text || $t(K + 'no_words', 'A post without words')}
      sub={x.set ? `${x.set.on ? $t(K + 'on', 'On') : $t(K + 'is_off', 'Off')}: ${x.set.word} · ${$t(K + 'n_sent', '{n} sent').replace('{n}', String(x.counts?.sent ?? 0))}` : $t(K + 'not_set', 'No word set')} onPress={() => setOpen(x.post.id)} />)}</Card></> : null}
    <View style={{ alignItems: 'flex-start', marginTop: S.lg }}><Chip icon="bell" label={$t(K + 'mine', 'Messages I get')} onPress={() => navigation.navigate('WordMessages')} /></View></Screen>{toast}</View>;
}

function Edit({ x, perDay, done, show }: { x: Item; perDay: number; done: (x: Item) => void; show: (m: string, k?: 'ok' | 'err') => void }) {
  const [v, setV] = useState<WordSet>(x.set ?? { on: true, word: '', answer: $t(K + 'answer_first', 'Sent! Check your messages.'), message: '', url: '', follow: false }), [busy, setBusy] = useState(false); const set = (o: Partial<WordSet>) => setV(a => ({ ...a, ...o })); const at = `/posts/${encodeURIComponent(x.post.id)}/word-link`;
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const save = () => run(async () => { done(await call<Item>('PUT', at, { ...v, word: v.word.trim(), url: v.url.trim() })); show($t(K + 'saved', 'Saved. The link was checked.')); });
  const drop = () => run(async () => { if (!(await confirm({ title: $t(K + 'drop_q', 'Take the word off this post?'), message: $t(K + 'drop_m', 'Nobody gets the message any more.'), ok: $t(K + 'drop', 'Take it off'), destructive: true }))) return; await call('DELETE', at); done({ ...x, set: null, counts: null }); });
  return <><Card><View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}>{x.post.picture ? <Image source={{ uri: showUrl(x.post.picture) ?? x.post.picture }} style={{ width: 64, height: 64, borderRadius: R.sm }} accessible={false} /> : null}<Text style={[T.h3, { flex: 1 }]} numberOfLines={3}>{x.post.text || $t(K + 'no_words', 'A post without words')}</Text></View>
      <ToggleRow label={$t(K + 'this_post', 'On for this post')} value={v.on} onChange={on => set({ on })} /></Card>
    {x.counts ? <StatStrip style={{ marginTop: S.md }} items={wordStats(x.counts)} /> : null}
    <Card style={{ marginTop: S.md }}><Field label={$t(K + 'word', 'When someone comments')} value={v.word} onChangeText={word => set({ word })} maxLength={20} autoCapitalize="none" /><Field label={$t(K + 'message', 'Private message')} value={v.message} onChangeText={message => set({ message })} maxLength={500} multiline />
      <Field label={$t(K + 'link', 'The link')} value={v.url} onChangeText={url => set({ url })} maxLength={500} autoCapitalize="none" keyboardType="url" placeholder={$t("app.screens.CommentLinks.https", "https://")} /><Field label={$t(K + 'answer', 'Answer under the comment')} value={v.answer} onChangeText={answer => set({ answer })} maxLength={200} />
      <ToggleRow label={$t(K + 'follow', 'Ask them to follow me first')} value={v.follow} onChange={follow => set({ follow })} /></Card>
    <Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'rules', 'Each person gets one message. People can stop these messages at any time. Who blocked you gets nothing. {n} messages a day at most.').replace('{n}', String(perDay))}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}><Btn title={$t(K + 'save', 'Save')} disabled={busy || v.word.trim().length < 2 || v.message.trim().length < 2 || v.url.trim().length < 8} onPress={save} />{x.set ? <Btn kind="ghost" title={$t(K + 'drop', 'Take it off')} disabled={busy} onPress={drop} /> : null}</View></>;
}

/** Who may send me a link after I commented a word. Open whatever the switches say: stopping always works. */
export function WordMessages() {
  const { toast, show } = useToast(); const [v, setV] = useState<{ all: boolean; people: { id: string; name: string; handle: string }[] } | null>(null), [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (!online()) return; const me = scope(); setErr(null); call<any>('GET', '/me/word-messages').then(r => { if (same(me)) setV(r); }).catch(e => { if (same(me)) setErr(e.message); }); }, []); useEffect(load, [load]); usePulled(load);
  const put = (stop: boolean, from?: string) => call<any>('PUT', '/me/word-messages', { stop, ...(from ? { from } : null) }).then(setV).catch(e => show(e.message, 'err'));
  return <View style={{ flex: 1 }}><Screen><Header title={$t(K + 'mine', 'Messages I get')} sub={$t(K + 'mine_sub', 'Links after you commented a word')} /><LoadState loading={!v && !err} err={err} onRetry={load} offline={!online()} />
    {v ? <><Card><ToggleRow label={$t(K + 'may', 'Creators may send me their link')} value={!v.all} onChange={x => put(!x)} /></Card>
      {v.people.length ? <Section title={$t(K + 'stopped', 'Stopped')}><Card>{v.people.map(p => <Row key={p.id} icon="user" title={p.name} sub={`@${p.handle}`} right={<Btn small kind="ghost" title={$t(K + 'again', 'Allow again')} onPress={() => put(false, p.id)} />} />)}</Card></Section> : null}</> : null}</Screen>{toast}</View>;
}

/** Under the message in the chat: open the link, or stop such messages. */
export type WordLink = { post: string; by: string; url: string };
export function WordLinkBar({ w, show }: { w: WordLink; show: (m: string, bad?: boolean) => void }) {
  const [sure, setSure] = useState(false);
  const open = () => { call('POST', `/word-links/${encodeURIComponent(w.post)}/opened`).catch(() => {}); openLinkSafely(w.url); };
  const stop = (from?: string) => call('PUT', '/me/word-messages', { stop: true, ...(from ? { from } : null) }).then(() => { setSure(false); show($t(K + 'stop_ok', 'Stopped. You can allow it again on the page “Messages I get”.')); }).catch(e => show(e.message, true));
  return <View style={{ alignSelf: 'flex-start', maxWidth: '88%', marginBottom: 8 }}><View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6 }}><CBtn small title={$t(K + 'open', 'Open the link')} onPress={open} /><CChip icon={'bell' as any} label={$t(K + 'stop', 'Stop these messages')} active={sure} onPress={() => setSure(!sure)} /></View>
    {sure ? <CCard style={{ marginTop: 6 }}><Text style={ct.small}>{$t(K + 'stop_q', 'You get such a message only after you comment a word.')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}><CBtn small title={$t(K + 'stop_one', 'From this person')} onPress={() => stop(w.by)} /><CBtn small kind="ghost" title={$t(K + 'stop_all', 'From everybody')} onPress={() => stop()} /></View></CCard> : null}</View>;
}

/** On a campaign with this goal: counts of the people who saw the ad first. Never who. */
export function WordResults({ id }: { id: string }) {
  const [c, setC] = useState<Counts | null>(null); useEffect(() => { if (!online()) return; let live = true; call<any>('GET', `/business/campaigns/${encodeURIComponent(id)}/results`).then(r => { if (live) setC(r.words ?? null); }).catch(() => {}); return () => { live = false; }; }, [id]);
  return c ? <StatStrip style={{ marginTop: 8 }} items={wordStats(c)} /> : null;
}
