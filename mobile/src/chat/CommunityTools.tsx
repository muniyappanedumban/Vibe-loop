// Tools of a local group, each behind its own switch (all OFF): Community Spark (communitySpark), inviting several friends at once (circleBridge),
// finding a group by topic and its welcome (hoodFind). Also a private room in one tap (oneTapRoom). The server decides who may do what.
import { inviteMessage } from '../lib/inviteLink';
import React, { useEffect, useRef, useState } from 'react';
import { Share, Text, View } from 'react-native';
import { CBtn, CCard, CChip, CInput, CRow, CToggleRow, ct } from './ui';
import { CC } from './theme';
import { chat, useChat } from './useChat';
import { PartEnd } from './PartEnd';
import { call } from '../lib/api';
import { MoreRows } from '../components/ShowMore';
import { confirm } from '../lib/dialog';
import { t as $t, useConfig } from '../lib/config';
import { S } from '../theme/tokens';
import { topicsOf } from '../lib/chatToolRules';
import { openLinkSafely } from '../lib/linkSafety';

type Show = (m: string, err?: boolean) => void;
const useOn = (k: string) => useConfig(x => (x.cfg.features as any)[k] === true);
const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm } as const;

type Spark = { every: 'off' | 'day' | 'week'; canManage: boolean; canMeet: boolean; question: string | null; endsAt?: number; mine: { text: string; meet: boolean } | null; count: number; meet: number;
  answers: { by: { id: string; name: string; hue: number }; text: string; meet: boolean; at: number }[]; saidFor?: 'now' | 'next' | null };
export function SparkCard({ tid, role, show, navigation }: { tid: string; role: string; show: Show; navigation: any }) {
  const on = useOn('communitySpark'); const eventsOn = useOn('hoodPlus');
  const [d, setD] = useState<Spark | null>(null); const [no, setNo] = useState<string | null>(null); const [text, setText] = useState(''); const [meet, setMeet] = useState(false);
  const [edit, setEdit] = useState(false); const [own, setOwn] = useState(''); const [busy, setBusy] = useState(false); const now = useRef(tid); now.current = tid;
  const take = (r: Spark) => { if (now.current !== tid) return; setD(r); setNo(null); };
  const load = () => { setNo(null); call<Spark>('GET', `/towns/${tid}/spark`).then(take).catch(e => { if (now.current === tid) setNo(e.message); }); };
  useEffect(() => { setD(null); setEdit(false); setText(''); if (on) load(); }, [on, tid]);
  if (!on) return null;
  if (!d) return no ? <CCard style={{ marginBottom: S.md, gap: S.sm }}><Text style={ct.small}>{no}</Text><CBtn small kind="ghost" title={$t('app.components.UI.try_again', 'Try again')} onPress={load} /></CCard> : null;
  if (d.every === 'off' && !d.canManage) return null;
  const run = (p: Promise<Spark>, then?: (r: Spark) => void) => { if (busy) return; setBusy(true); p.then(r => { take(r); then?.(r); }).catch(e => show(e.message, true)).finally(() => setBusy(false)); };
  const save = () => run(call('PUT', `/towns/${tid}/spark/answer`, { text: text.trim(), meet }), () => setEdit(false));
  const remove = async (id: string) => { if (await confirm({ title: $t('app.chat.Spark.remove_ask', 'Remove this answer?'), ok: $t('app.chat.Spark.remove', 'Remove'), destructive: true })) run(call('DELETE', `/towns/${tid}/spark/answers/${id}`), () => setText('')); };
  const often = (every: Spark['every']) => run(call('PUT', `/towns/${tid}/spark/settings`, { every }));
  const ask = () => run(call('PUT', `/towns/${tid}/spark/settings`, { every: d.every, question: own.trim() }), r => { setOwn(''); show(r.saidFor === 'next' ? $t('app.chat.Spark.for_next', 'Saved. It comes next, because people have already answered this one.') : $t('app.chat.Spark.for_now', 'Your question is up now')); });
  const keeps = d.canManage || role === 'moderator'; const writing = d.question && (!d.mine || edit);
  return (
    <CCard style={{ marginBottom: S.md, gap: S.sm }}>
      <Text style={ct.small}>{d.every === 'week' ? $t('app.chat.Spark.this_week', 'Question of the week') : $t('app.chat.Spark.today', 'Question of the day')}</Text>
      {d.question ? <Text style={ct.h3}>{d.question}</Text> : <Text style={ct.small}>{$t('app.chat.Spark.start_why', 'Start a short question every day or week, so people here get to know each other.')}</Text>}
      {writing ? <>
        <CInput label={$t('app.chat.Spark.answer', 'Your answer')} value={text} onChangeText={setText} maxLength={280} multiline />
        {d.canMeet ? <CToggleRow value={meet} onChange={setMeet} label={$t('app.chat.Spark.meet', 'I’d join a meet-up')} /> : null}
        <CBtn small title={$t('app.chat.Spark.send', 'Share answer')} disabled={busy || !text.trim()} onPress={save} />
        {!d.mine ? <Text style={ct.small}>{d.count ? $t('app.chat.Spark.count', '{n} answered. You see the answers after yours.').replace('{n}', String(d.count)) : $t('app.chat.Spark.first', 'Be the first to answer.')}</Text> : null}
      </> : d.mine ? <View style={{ gap: S.xs }}>
        <Text style={{ color: CC.ink }}><Text style={{ fontWeight: '700', color: CC.ink }}>{$t('app.chat.Spark.you', 'You')}</Text>  {d.mine.text}</Text>
        <View style={wrap}><CChip label={$t('app.chat.Spark.change', 'Change')} onPress={() => { setText(d.mine!.text); setMeet(d.mine!.meet); setEdit(true); }} /></View>
      </View> : null}
      {d.answers.map(a => <View key={a.by.id} style={{ flexDirection: 'row', alignItems: 'flex-start', gap: S.sm }}>
        <View style={{ flex: 1 }}><Text style={{ color: CC.ink }}><Text style={{ fontWeight: '700', color: CC.ink }}>{a.by.name}</Text>  {a.text}</Text>{a.meet ? <Text style={ct.small}>{$t('app.chat.Spark.meet_yes', 'Would join a meet-up')}</Text> : null}</View>
        {keeps ? <CChip label={$t('app.chat.Spark.remove', 'Remove')} onPress={() => remove(a.by.id)} />
          : <CChip label={$t('app.chat.Spark.report', 'Report')} onPress={() => call('POST', '/reports', { target: `town:${tid}`, reason: `Question answer by ${a.by.id}: ${a.text}`.slice(0, 280) }).then(() => show($t('app.chat.Spark.reported', 'Reported. Our team will look at it.'))).catch(e => show(e.message, true))} />}
      </View>)}
      {d.meet ? <Text style={ct.small}>{$t('app.chat.Spark.meet_n', '{n} would join a meet-up').replace('{n}', String(d.meet))}</Text> : null}
      {eventsOn && d.canManage && d.meet > 1 ? <CBtn small kind="ghost" title={$t('app.chat.Spark.plan', 'Plan the meet-up')} onPress={() => navigation.navigate('HoodEvents', { id: tid })} /> : null}
      {d.canManage ? <View style={{ gap: S.sm }}>
        <View style={wrap}>{([['off', $t('app.chat.Spark.off', 'Off')], ['day', $t('app.chat.Spark.day', 'Every day')], ['week', $t('app.chat.Spark.week', 'Every week')]] as const).map(([k, l]) => <CChip key={k} label={l} active={d.every === k} onPress={() => often(k)} />)}</View>
        {d.every !== 'off' ? <><CInput label={$t('app.chat.Spark.own', 'Ask your own question')} value={own} onChangeText={setOwn} maxLength={160} /><CBtn small kind="ghost" title={$t('app.chat.Spark.own_save', 'Use this question')} disabled={busy || own.trim().length < 5} onPress={ask} /></> : null}
      </View> : null}
    </CCard>);
}

type Shelf = { items: { id: string; title: string; url: string; note: string }[]; max: number };
/** Useful links the group keeps (features.townLibrary, OFF). Every member reads and opens them after the link check; owner, admins and moderators add and remove. */
export function GroupLibrary({ tid, role, show }: { tid: string; role: string; show: Show }) {
  const on = useOn('townLibrary'); const keeper = ['owner', 'admin', 'moderator'].includes(role); const [d, setD] = useState<Shelf | null>(null); const [add, setAdd] = useState(false); const [all, setAll] = useState(false);
  const [title, setTitle] = useState(''); const [url, setUrl] = useState(''); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false); const now = useRef(tid); now.current = tid;
  useEffect(() => { setD(null); setAdd(false); setAll(false); if (on) call<Shelf>('GET', `/towns/${tid}/library`).then(r => { if (now.current === tid) setD(r); }).catch(() => {}); }, [on, tid]);
  if (!on || !d || (!d.items.length && !keeper)) return null;
  const run = (p: Promise<Shelf>, after?: () => void) => { if (busy) return; setBusy(true); p.then(r => { if (now.current === tid) setD(r); after?.(); }).catch(e => show(e.message, true)).finally(() => setBusy(false)); };
  const save = () => run(call<Shelf>('POST', `/towns/${tid}/library`, { title: title.trim(), url: url.trim(), note: note.trim() || null }), () => { setTitle(''); setUrl(''); setNote(''); setAdd(false); });
  const remove = async (id: string) => { if (await confirm({ title: $t('app.chat.GroupLibrary.remove_ask', 'Remove this link from the library?'), ok: $t('app.chat.GroupLibrary.remove', 'Remove'), destructive: true })) run(call<Shelf>('DELETE', `/towns/${tid}/library/${id}`)); };
  return <CCard>
    <Text style={ct.h3}>{$t('app.chat.GroupLibrary.title', 'Group library')}</Text>
    {d.items.length ? (all ? d.items : d.items.slice(0, 4)).map(x => <CRow key={x.id} icon="link" title={x.title} sub={x.note || x.url.replace(/^https?:\/\//, '')} onPress={() => { void openLinkSafely(x.url); }}
      right={keeper ? <CChip label={$t('app.chat.GroupLibrary.remove', 'Remove')} onPress={() => { void remove(x.id); }} /> : undefined} />)
      : <Text style={ct.small}>{$t('app.chat.GroupLibrary.none', 'Add links your group needs often: rules, forms, maps.')}</Text>}
    {!all && d.items.length > 4 ? <CBtn small kind="ghost" title={$t('app.chat.GroupLibrary.all', 'Show all {n}').replace('{n}', String(d.items.length))} onPress={() => setAll(true)} /> : null}
    {!keeper || d.items.length >= d.max ? null : !add ? <CBtn small kind="ghost" icon="plus" title={$t('app.chat.GroupLibrary.add', 'Add a link')} onPress={() => setAdd(true)} /> : <View style={{ gap: S.sm, marginTop: S.sm }}>
      <CInput label={$t('app.chat.GroupLibrary.name', 'Name')} value={title} onChangeText={setTitle} maxLength={80} />
      <CInput label={$t('app.chat.GroupLibrary.link', 'Link (https)')} value={url} onChangeText={setUrl} maxLength={500} autoCapitalize="none" autoCorrect={false} keyboardType="url" />
      <CInput label={$t('app.chat.GroupLibrary.note', 'What it is for (optional)')} value={note} onChangeText={setNote} maxLength={300} />
      <View style={wrap}><CBtn small title={$t('app.chat.GroupLibrary.save', 'Save')} disabled={busy || !title.trim() || !/^https:\/\/\S+\.\S+/i.test(url.trim())} onPress={save} /><CBtn small kind="ghost" title={$t('app.chat.GroupLibrary.cancel', 'Cancel')} onPress={() => setAdd(false)} /></View></View>}
  </CCard>;
}

/** Owner and admins: ask several friends in at once. Each gets the ordinary invitation. */
export function InviteFriends({ tid, show, member }: { tid: string; show: Show; /** a member the Hood lets invite: shown without circleBridge too, one invitation per friend */ member?: boolean }) {
  const on = useOn('circleBridge'); const friends = useChat(s => s.friends); const [open, setOpen] = useState(false); const [ids, setIds] = useState<string[]>([]); const [busy, setBusy] = useState(false);
  if (!on && !member) return null;
  type Sent = { invited: string[]; refused: { id: string; why: string }[] };
  const each = async () => { const r: Sent = { invited: [], refused: [] }; for (const to of ids) await call('POST', `/towns/${tid}/invite`, { to }).then(() => r.invited.push(to), e => r.refused.push({ id: to, why: e.message })); return r; };
  const send = () => { if (busy) return; setBusy(true); (on ? call<Sent>('POST', `/towns/${tid}/invite-friends`, { to: ids }) : each()).then(r => { setIds(r.refused.map(x => x.id));
    show(r.refused.length ? $t('app.chat.InviteFriends.some', '{n} invited. Not invited: {who}').replace('{n}', String(r.invited.length)).replace('{who}', r.refused.map(x => `${friends.find(f => f.id === x.id)?.name ?? ''} (${x.why})`).join(', ')) : $t('app.chat.InviteFriends.done', '{n} invited').replace('{n}', String(r.invited.length)), !r.invited.length); if (!r.refused.length) setOpen(false); })
    .catch(e => show(e.message, true)).finally(() => setBusy(false)); };
  return <><CRow icon="friends" title={$t('app.chat.InviteFriends.title', 'Invite friends')} sub={$t('app.chat.InviteFriends.sub', 'Pick up to 20 friends at once')} onPress={() => setOpen(!open)} />
    {open ? <View style={{ gap: S.sm, marginBottom: S.sm }}>
      {friends.length ? <View style={wrap}>{friends.map(f => { const on1 = ids.includes(f.id); return <CChip key={f.id} icon={on1 ? 'check' : 'user'} label={f.name} active={on1} onPress={() => on1 ? setIds(ids.filter(x => x !== f.id)) : ids.length < 20 ? setIds([...ids, f.id]) : show($t('app.chat.InviteFriends.most', 'Up to 20 at a time'), true)} />; })}</View>
        : <PartEnd part="friends" none={<Text style={ct.small}>{$t('app.chat.InviteFriends.none', 'You have no friends to invite yet.')}</Text>} />}
      <CBtn small title={$t('app.chat.InviteFriends.send', 'Send invitations')} disabled={busy || !ids.length} onPress={send} />
    </View> : null}</>;
}

const LANGS: [string, string][] = [['en', 'English'], ['hi', 'हिन्दी'], ['ta', 'தமிழ்'], ['te', 'తెలుగు'], ['kn', 'ಕನ್ನಡ'], ['ml', 'മലയാളം'], ['mr', 'मराठी'], ['bn', 'বাংলা'], ['gu', 'ગુજરાતી'], ['pa', 'ਪੰਜਾਬੀ'], ['or', 'ଓଡ଼ିଆ'], ['as', 'অসমীয়া'], ['ur', 'اردو']];
type Found = { id: string; name: string; about: string; open: boolean; members: number; joined: boolean; saved: boolean; tags: string[]; language: string | null };

/** Owner and admins: what the group is about, so people find it, and a welcome for who joins. */
export function GroupTopics({ tid, name, show }: { tid: string; name: string; show: Show }) {
  const on = useOn('hoodFind'); const [open, setOpen] = useState(false); const [ready, setReady] = useState(false); const [tags, setTags] = useState(''); const [lang, setLang] = useState(''); const [hi, setHi] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => { if (!on || !open || ready) return; let live = true;
    Promise.all([call<{ items: Found[] }>('GET', `/towns/find?q=${encodeURIComponent(name.slice(0, 60))}&limit=50`), call<{ welcome: string }>('GET', `/towns/${tid}/welcome`)])
      .then(([f, w]) => { if (!live) return; const me = f.items.find(x => x.id === tid); setTags((me?.tags ?? []).join(', ')); setLang(me?.language ?? ''); setHi(w.welcome); setReady(true); }).catch(e => { if (live) { setOpen(false); show(e.message, true); } });
    return () => { live = false; }; }, [on, open, tid]);
  if (!on) return null;
  const save = () => { if (busy) return; setBusy(true); call('PUT', `/towns/${tid}/meta`, { tags: topicsOf(tags), language: lang, welcome: hi }).then(() => { setOpen(false); show($t('app.chat.GroupTopics.saved', 'Saved')); }).catch(e => show(e.message, true)).finally(() => setBusy(false)); };
  return <><CRow icon="hash" title={$t('app.chat.GroupTopics.title', 'Topics and welcome')} sub={$t('app.chat.GroupTopics.sub', 'Helps people find this group')} onPress={() => setOpen(!open)} />
    {open && ready ? <View style={{ gap: S.sm, marginBottom: S.sm }}>
      <CInput label={$t('app.chat.GroupTopics.topics', 'Topics, with a comma between them')} placeholder={$t('app.chat.GroupTopics.topics_eg', 'cricket, farming, music')} value={tags} onChangeText={setTags} maxLength={200} />
      <Text style={ct.small}>{$t('app.chat.GroupTopics.language', 'Language')}</Text><View style={wrap}>{LANGS.map(([k, l]) => <CChip key={k} label={l} active={lang === k} onPress={() => setLang(lang === k ? '' : k)} />)}</View>
      <CInput label={$t('app.chat.GroupTopics.welcome', 'Welcome for new members')} value={hi} onChangeText={setHi} maxLength={2000} multiline />
      <CBtn small title={$t('app.chat.GroupTopics.save', 'Save')} disabled={busy} onPress={save} />
    </View> : null}</>;
}

/** The group's welcome, for its members. */
export function GroupWelcome({ tid }: { tid: string }) {
  const on = useOn('hoodFind'); const [w, setW] = useState('');
  useEffect(() => { let live = true; setW(''); if (on) call<{ welcome: string }>('GET', `/towns/${tid}/welcome`).then(r => { if (live) setW(r.welcome); }).catch(() => {}); return () => { live = false; }; }, [on, tid]);
  return w ? <CCard style={{ marginBottom: S.md }}><Text style={{ color: CC.ink }}>{w}</Text></CCard> : null;
}

/** On the local groups page: find one by words, topic or language; keep some for later. */
export function FindGroups({ navigation, show }: { navigation: any; show: Show }) {
  const on = useOn('hoodFind'); const [q, setQ] = useState(''); const [tag, setTag] = useState(''); const [lang, setLang] = useState(''); const [found, setFound] = useState<{ path: string; r: any } | null>(null); const items: Found[] | null = found?.r.items ?? null; const [kept, setKept] = useState<Found[]>([]); const [no, setNo] = useState<string | null>(null); const [nth, setNth] = useState(0);
  const asking = !!(q.trim() || tag || lang);
  const loadKept = () => call<{ items: Found[] }>('GET', '/me/saved-hoods').then(r => setKept(r.items)).catch(() => {});
  useEffect(() => { if (on) loadKept(); }, [on]);
  useEffect(() => { if (!on || !asking) { setFound(null); setNo(null); return; } let live = true; setNo(null); const path = `/towns/find?q=${encodeURIComponent(q.trim())}&tag=${encodeURIComponent(tag)}${lang ? `&lang=${lang}` : ''}`;
    const h = setTimeout(() => call<any>('GET', path).then(r => { if (live) setFound({ path, r }); }).catch(e => { if (live) setNo(e.message); }), 300);
    return () => { live = false; clearTimeout(h); }; }, [on, q, tag, lang, nth]);
  if (!on) return null;
  const keep = (g: Found) => call(g.saved ? 'DELETE' : 'POST', `/me/saved-hoods/${g.id}`).then(() => { setFound(f => f && { ...f, r: { ...f.r, items: f.r.items.map((x: Found) => x.id === g.id ? { ...x, saved: !g.saved } : x) } }); loadKept(); }).catch(e => show(e.message, true));
  const row = (g: Found) => <CCard key={g.id} holds style={{ marginBottom: S.sm, gap: S.xs }} onPress={() => navigation.navigate('TownRoom', { id: g.id })}>
    <Text style={ct.h3}>{g.name}</Text><Text style={ct.small}>{[g.about, $t('app.chat.FindGroups.members', '{n} members').replace('{n}', String(g.members)), LANGS.find(l => l[0] === g.language)?.[1]].filter(Boolean).join(' · ')}</Text>
    <View style={wrap}>{g.tags.map(x => <CChip key={x} label={x} active={tag === x} onPress={() => setTag(tag === x ? '' : x)} />)}<CChip icon="star" label={g.saved ? $t('app.chat.FindGroups.kept', 'Saved') : $t('app.chat.FindGroups.keep', 'Save for later')} active={g.saved} onPress={() => keep(g)} /></View>
  </CCard>;
  return <View style={{ marginBottom: S.md, gap: S.sm }}>
    <CInput label={$t('app.chat.FindGroups.title', 'Find a local group')} placeholder={$t('app.chat.FindGroups.hint', 'Name or what it is about')} value={q} onChangeText={setQ} maxLength={60} />
    {asking ? <View style={wrap}>{tag ? <CChip icon="close" label={tag} active onPress={() => setTag('')} /> : null}{LANGS.map(([k, l]) => <CChip key={k} label={l} active={lang === k} onPress={() => setLang(lang === k ? '' : k)} />)}</View> : null}
    {no ? <View style={{ gap: S.sm }}><Text style={ct.small}>{no}</Text><CBtn small kind="ghost" title={$t('app.components.UI.try_again', 'Try again')} onPress={() => setNth(nth + 1)} /></View> : items ? items.length ? <>{items.map(row)}<MoreRows path={found!.path} first={found!.r} by="offset" row={row} button={CBtn} /></> : <Text style={ct.small}>{$t('app.chat.FindGroups.none', 'No group found. Try another word.')}</Text> : null}
    {!asking && kept.length ? <><Text style={ct.small}>{$t('app.chat.FindGroups.saved_title', 'Saved groups')}</Text>{kept.map(row)}</> : null}
  </View>;
}

/** New chat: a private room with a link, in one tap. People who open the link ask to come in. */
export function StartRoom({ navigation, show }: { navigation: any; show: Show }) {
  const on = useConfig(x => (x.cfg.features as any).oneTapRoom === true && (x.cfg.features as any).qrTokens === true); const [busy, setBusy] = useState(false);
  if (!on) return null;
  const go = () => { if (busy) return; setBusy(true); call<{ conv: { id: string }; invite: { link: string; token: string } }>('POST', '/rooms/one-tap', {}).then(async r => { await chat.refreshConvs(); await Share.share({ message: inviteMessage(r.invite.token) }).catch(() => {}); navigation.replace('ChatRoom', { id: r.conv.id }); }).catch(e => { show(e.message, true); setBusy(false); }); };
  return <CRow icon="link" title={$t('app.chat.StartRoom.title', 'Start a room with a link')} sub={$t('app.chat.StartRoom.sub', 'You let in who asks. The link works for a day.')} onPress={go} />;
}
