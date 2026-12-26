// More of the person's own linked apps (page 99; server cross_more.py; each part has its own switch, all OFF): several accounts of one app, their numbers, other accounts beside them, and who named them.
// A number the other app does not give is a line, never a zero. Every name of an app comes from the server.
import React, { useState } from 'react';
import { Linking, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { ago } from '../lib/util';
import { num } from '../lib/locale';
import { Btn, Card, Chip, Field, LoadState, Tag } from '../components/UI';
import { S, T } from '../theme/tokens';
import { Head, line, Note, Page, Sure, useDo, useRead, wrap } from './kit';

const K = 'app.ideas.CrossMore.';
const open = (u: string) => { Linking.openURL(u).catch(() => {}); };
const n = (x: number | null | undefined) => x == null ? '–' : num(x);
/** One number with its name; a screen reader hears "not given" for the line. */
const Num = ({ label, v }: { label: string; v: number | null }) => <View accessible accessibilityLabel={`${label}: ${v == null ? $t(K + 'not_given', 'not given') : num(v)}`} style={{ minWidth: 76 }}><Text style={T.h3}>{n(v)}</Text><Text style={T.small}>{label}</Text></View>;

export type Acc = { acc: string; account: string | null; linked: boolean; again: boolean; business: string | null; choices: { id: string; name: string }[]; job?: { state: string; url?: string; why?: string } | null };
type Part = { id: string; name: string; open: boolean; cant?: string | null; accounts?: Acc[] };
/** Under one app: its other accounts, whose each one is, and one more. `many` false (switched off): what is linked can still be unlinked. */
export function Accounts({ a, pid, canSend, to, setTo, many, business, busy, run, load, link, jobs }: { a: Part; pid?: string; canSend: boolean; to: string[]; setTo: (x: string[]) => void; many: boolean; business: string | null; busy: boolean; run: ReturnType<typeof useDo>['run']; load: () => void; link: (acc: string, more?: boolean) => void; jobs: Record<string, string> }) {
  const [drop, setDrop] = useState<Acc | null>(null); const all = a.accounts ?? []; const more = all.filter(x => x.acc); const first = all.find(x => !x.acc);
  const who = (x: Acc) => many && business && !pid && x.linked ? <Chip label={x.business ? $t(K + 'of', 'For {b}').replace('{b}', x.business) : $t(K + 'mine', 'For me')} active={!!x.business} onPress={() => run(() => call('PUT', `/me/cross/${a.id}/for`, { acc: x.acc, business: !x.business }), undefined, load)} /> : x.business ? <Tag label={x.business} /> : null;
  if (!all.length) return null;
  return <View style={{ gap: S.sm }}>{first ? <View style={wrap}>{who(first)}</View> : null}
    {more.map(x => { const tail = `${a.id}:${x.acc}`, on = to.includes(tail), name = x.account ?? $t(K + 'account', 'Account'); return <View key={x.acc} style={{ gap: S.xs }}><View style={line}><Text style={[T.body, { flex: 1 }]}>{name}</Text>
        {x.job ? <Tag label={jobs[x.job.state] ?? x.job.state} /> : pid && many && x.linked && !a.cant && canSend ? <Chip label={on ? $t(K + 'picked', 'Chosen') : $t(K + 'pick', 'Choose')} active={on} onPress={() => setTo(on ? to.filter(y => y !== tail) : [...to, tail])} /> : null}</View>
      {x.job?.why ? <Note>{x.job.why}</Note> : null}
      <View style={wrap}>{who(x)}{x.job?.url ? <Btn small kind="ghost" title={$t(K + 'look', 'Look at it')} onPress={() => open(x.job!.url!)} /> : null}{x.job?.state === 'failed' ? <Btn small title={$t(K + 'retry', 'Try again')} disabled={busy} onPress={() => run(() => call('POST', `/posts/${pid}/cross/${a.id}/again?acc=${x.acc}`), undefined, load)} /> : null}
        {many && x.again ? <Btn small title={$t(K + 'relink', 'Link again')} disabled={busy} onPress={() => link(x.acc)} /> : null}{!pid ? <Btn small kind="ghost" title={$t(K + 'unlink_a', 'Unlink {a}').replace('{a}', name)} onPress={() => setDrop(x)} /> : null}</View>
      {!x.linked && many && x.choices.length ? <><Note>{$t(K + 'which', 'Which one do you want to use?')}</Note><View style={wrap}>{x.choices.map(c => <Chip key={c.id} label={c.name} onPress={() => run(() => call('PUT', `/me/cross/${a.id}/place`, { id: c.id, acc: x.acc }), undefined, load)} />)}</View></> : null}
      {drop?.acc === x.acc ? <Sure words={$t(K + 'unlink_sure', 'Unlink {a}? Posts that wait for it are stopped.').replace('{a}', name)} yes={$t(K + 'unlink', 'Unlink')} busy={busy} onNo={() => setDrop(null)} onYes={() => run(() => call('DELETE', `/me/cross/${a.id}?acc=${x.acc}`), undefined, () => { setDrop(null); load(); })} /> : null}</View>; })}
    {many && !pid && a.open && first ? <Btn small kind="ghost" icon="plus" title={$t(K + 'add', 'Add another account')} disabled={busy} onPress={() => link('', true)} /> : null}</View>;
}

type Bad = { app: string; appName: string; why: string; account?: string }[];
const NotRead = ({ x }: { x: Bad }) => <>{x.map((b, i) => <Note key={i}>{b.appName}{b.account ? ` (${b.account})` : ''}: {b.why}</Note>)}</>;

// ---------------------------------------------------------------- the numbers
type Kinds = 'views' | 'likes' | 'comments' | 'shares' | 'saves'; type Post = { postId: string; text: string } & Record<Kinds, number | null>;
type Numbers = { accounts: { app: string; appName: string; acc: string; account: string | null; followers: number | null; posts: Post[]; why: string | null; gives: boolean }[]; total: Record<Kinds, number | null>; notRead: Bad; at: number; note: string };
export function CrossNumbers({ navigation }: any) {
  const read = useRead<Numbers>('/me/cross/numbers'); const d = read.d; const L: [Kinds, string][] = [['views', $t(K + 'views', 'Views')], ['likes', $t(K + 'likes', 'Likes')], ['comments', $t(K + 'comments', 'Comments')], ['shares', $t(K + 'shares', 'Shares')], ['saves', $t(K + 'saves', 'Saves')]];
  return <Page title={$t(K + 'numbers', 'Numbers of my other apps')} sub={d ? $t(K + 'read', 'Read {t}').replace('{t}', ago(d.at)) : undefined} read={read}>{d ? <>
    <NotRead x={d.notRead} />
    {!d.accounts.length ? <><LoadState empty={$t(K + 'link_first', 'Link an app first.')} /><Btn title={$t(K + 'my_apps', 'My other apps')} onPress={() => navigation.navigate('CrossPost')} /></> : null}
    {d.accounts.some(a => a.posts.length) ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'together', 'All together')}</Head><View style={wrap}>{L.map(([k, l]) => <Num key={k} label={l} v={d.total[k]} />)}</View></Card> : null}
    {d.accounts.map(a => <Card key={`${a.app}:${a.acc}`} style={{ gap: S.sm }}><View style={line}><View style={{ flex: 1 }}><Head>{a.appName}</Head>{a.account ? <Note>{a.account}</Note> : null}</View><Num label={$t(K + 'followers', 'Followers')} v={a.followers} /></View>
      {!a.gives ? <Note>{$t(K + 'none_here', 'This app gives no numbers of single posts.')}</Note> : !a.posts.length ? <Note>{a.why ?? $t(K + 'no_posts', 'No post from LoopVib went there yet.')}</Note> : a.posts.map(p => <View key={p.postId} style={{ gap: S.xs }}><Text style={T.body} numberOfLines={2}>{p.text || $t(K + 'no_words', 'A post without words')}</Text><View style={wrap}>{L.map(([k, l]) => <Num key={k} label={l} v={p[k]} />)}</View></View>)}</Card>)}
    <Note>{d.note}</Note></> : null}</Page>;
}

// ---------------------------------------------------------------- other accounts
type Name = { svc: string; name: string }; type Rival = Name & { appName: string; asked: string; followers: number | null; posts: number | null; likes: number | null; comments: number | null; why: string | null };
type Rivals = { items: Rival[]; names: Name[]; apps: { id: string; name: string }[]; most: number; notRead: Bad; note: string };
export function CrossRivals({ navigation }: any) {
  const read = useRead<Rivals>('/me/cross/rivals'); const { run, busy, toast } = useDo(); const d = read.d; const [svc, setSvc] = useState(''), [name, setName] = useState(''); const app = svc || d?.apps[0]?.id || ''; const ok = /^@?[A-Za-z0-9_.-]{2,60}$/.test(name.trim());
  const put = (items: Name[]) => run(() => call('PUT', '/me/cross/rivals', { items }), undefined, () => { setName(''); void read.load(); });
  return <Page title={$t(K + 'rivals', 'Compare with others')} read={read} toast={toast}>{d ? <><NotRead x={d.notRead} />
    {!d.apps.length ? <><LoadState empty={$t(K + 'rivals_link', 'First link an app that gives public numbers.')} /><Btn title={$t(K + 'my_apps', 'My other apps')} onPress={() => navigation.navigate('CrossPost')} /></> : <>
      {!d.items.length ? <LoadState empty={$t(K + 'rivals_none', 'Add the name of a business account or channel.')} /> : null}
      {d.items.map(r => <Card key={`${r.svc}:${r.asked}`} style={{ gap: S.sm }}><Head>{r.name}</Head><Note>{r.appName}</Note>{r.why ? <Note>{r.why}</Note> : <View style={wrap}><Num label={$t(K + 'followers', 'Followers')} v={r.followers} /><Num label={$t(K + 'posts', 'Posts')} v={r.posts} /><Num label={$t(K + 'usual_likes', 'Usual likes')} v={r.likes} /><Num label={$t(K + 'usual_comments', 'Usual comments')} v={r.comments} /></View>}
        <Btn small kind="ghost" title={$t(K + 'remove_a', 'Remove {a}').replace('{a}', r.name)} disabled={busy} onPress={() => put(d.names.filter(x => !(x.svc === r.svc && x.name === r.asked)))} /></Card>)}
      {d.names.length < d.most ? <Card style={{ gap: S.sm }}>{d.apps.length > 1 ? <View style={wrap}>{d.apps.map(a => <Chip key={a.id} label={a.name} active={app === a.id} onPress={() => setSvc(a.id)} />)}</View> : null}<Field label={$t(K + 'name', 'Its @name')} value={name} maxLength={61} autoCapitalize="none" onChangeText={setName} /><Btn title={$t(K + 'add_name', 'Add')} disabled={busy || !ok} onPress={() => put([...d.names, { svc: app, name: name.trim() }])} /></Card> : null}</>}
    <Note>{d.note}</Note></> : null}</Page>;
}

// ---------------------------------------------------------------- who named me
type Mention = { id: string; by: string; text: string; at: number; url: string | null; appName: string; account?: string };
/** The third part of the inbox page: asked only when it is opened. */
export function Mentions() {
  const read = useRead<{ items: Mention[]; notRead: Bad; apps: string[]; note: string }>('/me/cross/mentions'); const d = read.d;
  if (!d) return <LoadState loading={read.busy} err={read.err} onRetry={read.load} />;
  return <><NotRead x={d.notRead} />{!d.items.length ? <LoadState empty={d.apps.length ? $t(K + 'no_mentions', 'Nobody named you there yet.') : $t(K + 'link_first', 'Link an app first.')} /> : null}
    {d.items.map(x => <Card key={`${x.appName}:${x.id}`} style={{ gap: S.sm }}><Head>{x.by}</Head><Note>{x.appName}{x.account ? ` · ${x.account}` : ''} · {ago(x.at)}</Note>{x.text ? <Text style={T.body} selectable>{x.text}</Text> : null}{x.url ? <Btn small kind="ghost" title={$t(K + 'look', 'Look at it')} onPress={() => open(x.url!)} /> : null}</Card>)}<Note>{d.note}</Note></>;
}
