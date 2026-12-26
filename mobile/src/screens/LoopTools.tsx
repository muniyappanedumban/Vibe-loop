// Everything behind features.loopExtras (OFF) for one Loop: what its creator sees, and what a member sees. Server: routes_loop_extras.py.
import React, { useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { Image, Pressable, Share, Text, View } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Section, Toggle, useToast } from '../components/UI';
import { useLoopExtras } from '../components/LoopOffers';
import { withParams } from '../components/RouteGuard';
import { VIBE_META, type VibeKind } from '../components/Vibe';
import { t as $t } from '../lib/config';
import { call, useSession } from '../lib/api';
import { uploadMedia } from '../lib/uploads';
import { useGet } from '../lib/useGet';
import { pullSync } from '../lib/sync';
import { busiest, EXIT, ownsLoop, reportText, type Report } from '../lib/loopTools';
import { mediaUri } from '../lib/mediaUri';
import { count } from '../lib/plural';

type Loop = { id: string; title: string; status: string; members: { id: string; name: string }[]; drafts: { version: string; title: string; hook: string; caption: string }[]; reactions: { id: string; version: string; kind: string; text: string; memberId: string; anonymous: boolean }[] };
type Q = { id: string; by: string | null; version: string; text: string; answer: string | null };
type Run = (go: () => Promise<any>, done?: string) => Promise<boolean>;
type P = { l: Loop; run: Run; busy: boolean; reload: () => void };
const word = (k: string) => VIBE_META[k as VibeKind]?.label ?? k;
const row = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm } as const;
const at = (l: Loop) => `/loops/${encodeURIComponent(l.id)}`;

export const LoopTools = withParams(LoopToolsScreen, ['id'], 'Loop');
function LoopToolsScreen({ navigation, route }: any) {
  const on = useLoopExtras(); const me = useSession(s => s.activeId); const { d: l, err, load } = useGet<Loop>(on ? `/loops/${encodeURIComponent(route.params.id)}` : null);
  const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const run: Run = async (go, done) => { if (busy) return false; setBusy(true); try { await go(); if (done) show(done); return true; } catch (e: any) { show(e.message, 'err'); return false; } finally { setBusy(false); } };
  const p = l ? { l, run, busy, reload: () => { load(); pullSync().catch(() => {}); } } : null;
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    <Header title={l?.title ?? $t("app.screens.LoopTools.title", "Loop tools")} />
    {!on ? <Text style={T.small}>{$t("app.screens.LoopTools.off", "This isn't switched on right now.")}</Text> : !p ? <LoadState loading={!err} err={err} onRetry={load} />
      : ownsLoop(p.l, me) ? <><Numbers {...p} /><Questions {...p} owner /><Notes {...p} /><People {...p} /><Joining {...p} /><Thumbs {...p} owner /><Better {...p} /></>
      : <><MyNote {...p} /><Questions {...p} /><Thumbs {...p} /><Leave {...p} onLeft={() => navigation.navigate('Main')} /></>}
  </Screen>{toast}</View>;
}

function Numbers({ l }: P) {
  const r = useGet<Report & { exits: Record<string, number> }>(`${at(l)}/report`); const h = useGet<{ days: string[]; grid: number[][] }>(`${at(l)}/heatmap`); const x = useGet<{ notes: string[] }>(`${at(l)}/exits`);
  const busy = h.d ? busiest(h.d.days, h.d.grid) : []; const left = Object.entries(r.d?.exits ?? {}).filter(([, n]) => n > 0);
  return <Section title={$t("app.screens.LoopTools.report", "Report")}>{!r.d ? <LoadState loading={!r.err} err={r.err} onRetry={r.load} /> : <Card>
    {Object.entries(r.d.versions).map(([v, y]) => <Row key={v} icon="layers" title={`Version ${v} · ${y.score ?? '—'}`} sub={Object.entries(y.reactions).map(([k, n]) => `${word(k)} ${n}`).join(' · ') || $t("app.screens.LoopTools.no_reactions", "No reactions yet")} />)}
    {busy.length ? <Row icon="clock" title={$t("app.screens.LoopTools.busy", "Busiest times (India)")} sub={busy.map(b => `${b.day} ${String(b.hour).padStart(2, '0')}:00`).join(' · ')} /> : h.err ? <LoadState err={h.err} onRetry={h.load} /> : null}
    {left.length ? <Row icon="undo" title={$t("app.screens.LoopTools.left", "Why people left")} sub={left.map(([k, n]) => `${EXIT[k] ?? k} ${n}`).join(' · ')} /> : null}
    {x.d?.notes.map((n, i) => <Text key={i} style={[T.small, { marginTop: 6 }]}>{n}</Text>)}
    <View style={row}><Btn small kind="ghost" icon="send" title={$t("app.screens.LoopTools.share", "Share the numbers")} onPress={() => { Share.share({ message: reportText(r.d!, word) }).catch(() => {}); }} /></View></Card>}</Section>;
}

function Questions({ l, run, busy, owner }: P & { owner?: boolean }) {
  const q = useGet<{ items: Q[] }>(`${at(l)}/questions`); const [text, setText] = useState(''); const [ver, setVer] = useState(l.drafts[0]?.version ?? 'A'); const [open, setOpen] = useState<string | null>(null);
  const name = (id: string | null) => (id === 'me' ? 'You' : l.members.find(m => m.id === id)?.name);
  const send = (path: string, body: object) => run(() => call('POST', path, body).then(() => { setText(''); setOpen(null); return q.load(); }));
  return <Section title={$t("app.screens.LoopTools.questions", "Questions")}><Card>
    {!owner ? <View><Text style={T.small}>{$t("app.screens.LoopTools.ask_how", "Only the creator sees your name. Once answered, other members can read it without your name.")}</Text>
      {l.drafts.length > 1 ? <View style={row}>{l.drafts.map(d => <Chip key={d.version} label={`Version ${d.version}`} active={ver === d.version} onPress={() => setVer(d.version)} />)}</View> : null}
      <Field label={$t("app.screens.LoopTools.your_question", "Your question")} value={text} onChangeText={setText} maxLength={500} multiline />
      <Btn small title={$t("app.screens.LoopTools.ask", "Ask")} disabled={busy || text.trim().length < 3} onPress={() => send(`${at(l)}/questions`, { version: ver, text })} /></View> : null}
    {q.d?.items.map(x => <View key={x.id} style={{ marginTop: S.md }}><Text style={T.body}>{x.text}</Text>
      <Text style={T.small}>{[name(x.by), `version ${x.version}`].filter(Boolean).join(' · ')}</Text>
      {x.answer ? <Text style={[T.body, { color: linkInk(), marginTop: 4 }]}>{x.answer}</Text> : !owner ? <Text style={T.small}>{$t("app.screens.LoopTools.waiting", "Not answered yet")}</Text>
        : open === x.id ? <View><Field label={$t("app.screens.LoopTools.answer", "Answer")} value={text} onChangeText={setText} maxLength={1000} multiline /><View style={row}><Btn small title={$t("app.screens.LoopTools.send", "Send")} disabled={busy || !text.trim()} onPress={() => send(`${at(l)}/questions/${x.id}/answer`, { text })} /><Btn small kind="ghost" title={$t("app.screens.LoopTools.cancel", "Cancel")} onPress={() => { setOpen(null); setText(''); }} /></View></View>
        : <View style={row}><Btn small kind="ghost" title={$t("app.screens.LoopTools.answer", "Answer")} onPress={() => { setOpen(x.id); setText(''); }} /></View>}</View>)}
    {!q.d ? <LoadState loading={!q.err} err={q.err} onRetry={q.load} /> : !q.d.items.length ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.LoopTools.no_questions", "No questions yet.")}</Text> : null}
  </Card></Section>;
}

function Notes({ l, run, busy }: P) {
  const [lang, setLang] = useState<string | null>(null); const [now, setGiven] = useState<string[]>([]); const best = useGet<{ kudos?: string[]; items: { version: string; kind: string; text: string; by: string | null }[] }>(`${at(l)}/highlights`);
  const given = [...now, ...(best.d?.kudos ?? [])]; const langs = useGet<{ counts: Record<string, number>; items: { version: string; kind: string; text: string; lang: string }[] }>(`${at(l)}/languages`); const all = l.reactions.filter(r => r.text.trim());
  const inLang = lang ? langs.d?.items.filter(x => x.lang === lang).map(x => `${x.version}|${x.kind}|${x.text}`) : null; const list = inLang ? all.filter(r => inLang.includes(`${r.version}|${r.kind}|${r.text}`)) : all;
  return <Section title={$t("app.screens.LoopTools.notes", "What members wrote")}><Card>
    {best.d?.items.length ? <View style={{ marginBottom: S.md }}><Text style={T.h3}>{$t("app.screens.LoopTools.best", "Best notes")}</Text>{best.d.items.slice(0, 5).map((x, i) => <Text key={i} style={[T.body, { marginTop: 4 }]}>{`“${x.text}” ${x.by ?? 'Anonymous'}`}</Text>)}</View> : null}
    {Object.keys(langs.d?.counts ?? {}).length > 1 ? <View style={row}><Chip label={$t("app.screens.LoopTools.all", "All")} active={!lang} onPress={() => setLang(null)} />{Object.entries(langs.d!.counts).map(([k, n]) => <Chip key={k} label={`${k} ${n}`} active={lang === k} onPress={() => setLang(k)} />)}</View> : null}
    {list.slice(0, 50).map(r => <View key={r.id} style={{ marginTop: S.md }}><Text style={T.body}>{r.text}</Text><Text style={T.small}>{`${r.anonymous ? 'Anonymous' : l.members.find(m => m.id === r.memberId)?.name ?? 'Member'} · ${word(r.kind)}`}</Text>
      <View style={row}><Chip icon="heart" label={given.includes(r.id) ? $t("app.screens.LoopTools.kudos_given", "Kudos given") : $t("app.screens.LoopTools.kudos", "Give kudos")} active={given.includes(r.id)} onPress={() => { if (!busy && !given.includes(r.id)) run(() => call('POST', `${at(l)}/kudos`, { reactionId: r.id }).then(() => setGiven(g => [...g, r.id]))); }} /></View></View>)}
    {!all.length ? <Text style={T.small}>{$t("app.screens.LoopTools.no_notes", "Nobody has written a note yet.")}</Text> : null}</Card></Section>;
}

function People({ l, run, busy }: P) {
  const p = useGet<{ items: { memberId: string; name: string; persona: string; because: string }[] }>(`${at(l)}/personas`); const [to, setTo] = useState<string[]>([]); const [msg, setMsg] = useState('');
  return <Section title={$t("app.screens.LoopTools.people", "Members")}><Card>
    {p.d?.items.map(m => <Row key={m.memberId} icon="user" title={`${m.name} · ${m.persona}`} sub={m.because} right={<Chip label={to.includes(m.memberId) ? $t("app.screens.LoopTools.picked", "Picked") : $t("app.screens.LoopTools.thank", "Thank")} active={to.includes(m.memberId)} onPress={() => setTo(x => x.includes(m.memberId) ? x.filter(i => i !== m.memberId) : [...x, m.memberId])} />} />)}
    {to.length ? <View><Field label={$t("app.screens.LoopTools.thanks", "Your thank-you message")} value={msg} onChangeText={setMsg} maxLength={300} multiline /><Btn small title={`Send to ${to.length}`} disabled={busy || msg.trim().length < 2} onPress={() => run(() => call('POST', `${at(l)}/thanks`, { memberIds: to, message: msg }).then(() => { setTo([]); setMsg(''); }), 'Sent')} /></View> : null}
    {!p.d ? <LoadState loading={!p.err} err={p.err} onRetry={p.load} /> : !p.d.items.length ? <Text style={T.small}>{$t("app.screens.LoopTools.no_people", "Nobody is in this Loop yet.")}</Text> : null}</Card></Section>;
}

function Joining({ l, run, busy, reload }: P) {
  const r = useGet<{ open: boolean; theme: string; items: { uid: string; name: string | null; handle: string | null; note: string; status: string }[] }>(`${at(l)}/join-requests`); const [theme, setTheme] = useState<string | null>(null);
  const [who, setWho] = useState(''); const [hours, setHours] = useState(24); const shownTheme = theme ?? r.d?.theme ?? ''; const wait = r.d?.items.filter(x => x.status === 'pending') ?? [];
  const save = (open: boolean) => run(() => call('PUT', `${at(l)}/join`, { open, theme: shownTheme }).then(() => r.load()));
  return <Section title={$t("app.screens.LoopTools.joining", "New members")}><Card>{!r.d ? <LoadState loading={!r.err} err={r.err} onRetry={r.load} /> : <>
    <Row icon="users" title={$t("app.screens.LoopTools.open", "People can ask to join")} sub={$t("app.screens.LoopTools.open_sub", "Your Loop's name and theme show in Open Loops")} right={<Toggle value={r.d.open} onChange={save} label={$t("app.screens.LoopTools.open", "People can ask to join")} />} />
    <Field label={$t("app.screens.LoopTools.theme", "Theme")} value={shownTheme} onChangeText={setTheme} maxLength={40} />{theme !== null && theme !== r.d.theme ? <Btn small kind="ghost" title={$t("app.screens.LoopTools.save", "Save theme")} disabled={busy} onPress={() => save(r.d!.open)} /> : null}
    {wait.map(x => <View key={x.uid} style={{ marginTop: S.md }}><Text style={T.body}>{`${x.name ?? 'Someone'} ${x.handle ?? ''}`}</Text>{x.note ? <Text style={T.small}>{x.note}</Text> : null}
      <View style={row}>{([[true, 'Let in'], [false, 'Decline']] as const).map(([ok, t]) => <Btn key={t} small kind={ok ? 'prism' : 'ghost'} title={t} disabled={busy} onPress={() => run(() => call('POST', `${at(l)}/join-requests/${encodeURIComponent(x.uid)}`, { approve: ok }).then(() => { r.load(); reload(); }))} />)}</View></View>)}
    <Text style={[T.h3, { marginTop: S.lg }]}>{$t("app.screens.LoopTools.gift", "Offer access for a short time")}</Text>
    <Field label={$t("app.screens.LoopTools.handle", "Their @ID")} value={who} onChangeText={setWho} autoCapitalize="none" maxLength={40} />
    <View style={row}>{([[24, '1 day'], [72, '3 days'], [168, '1 week']] as const).map(([h, t]) => <Chip key={h} label={t} active={hours === h} onPress={() => setHours(h)} />)}</View>
    <View style={row}><Btn small title={$t("app.screens.LoopTools.offer", "Offer")} disabled={busy || !who.trim()} onPress={() => run(() => call('POST', `${at(l)}/gift`, { handle: who.trim(), hours }).then(() => setWho('')), 'Offered. They can say yes or no.')} /></View></>}</Card></Section>;
}

function Thumbs({ l, run, busy, owner }: P & { owner?: boolean }) {
  const t = useGet<{ test: { urls: string[]; myVote: number | null; votes?: number[] } | null }>(`${at(l)}/thumbnails`); const x = t.d?.test;
  const pick = async () => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.85, preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Compatible, allowsMultipleSelection: true, selectionLimit: 3 }); if (r.canceled) return;
    await run(async () => {
      if (r.assets.length < 2 || r.assets.length > 3) throw new Error('Pick 2 or 3 pictures');
      const urls: string[] = []; for (const a of r.assets) urls.push((await uploadMedia(a.uri, a.mimeType ?? 'image/jpeg', a.fileName ?? 'cover.jpg')).url);
      await call('POST', `${at(l)}/thumbnails`, { urls }); await t.load();
    });
  };
  if (!owner && t.d && !x) return null;
  return <Section title={$t("app.screens.LoopTools.covers", "Which cover is best?")}><Card>{!t.d ? <LoadState loading={!t.err} err={t.err} onRetry={t.load} /> : <>
    {x ? <View style={{ flexDirection: 'row', gap: S.sm }}>{x.urls.map((u, i) => { const mine = x.myVote === i, can = !owner && x.myVote === null && !busy; return <Pressable key={u} style={{ flex: 1 }} disabled={!can} accessibilityRole="button" accessibilityLabel={`Cover ${i + 1}`} accessibilityState={{ selected: mine, disabled: !can }} onPress={() => run(() => call('POST', `${at(l)}/thumbnails/vote`, { index: i }).then(() => t.load()))}>
      <Image source={{ uri: mediaUri(u)! }} style={{ width: '100%', aspectRatio: 0.8, borderRadius: 12, borderWidth: mine ? 3 : 0, borderColor: C.violet }} />
      <Text style={[T.small, { textAlign: 'center', marginTop: 4 }]}>{x.votes ? count(x.votes[i], $t("app.screens.LoopTools.vote_one", "vote"), $t("app.screens.LoopTools.vote_other", "votes")) : mine ? 'Your pick' : `Cover ${i + 1}`}</Text></Pressable>; })}</View> : null}
    {owner ? <View><Text style={[T.small, { marginTop: S.sm }]}>{x ? $t("app.screens.LoopTools.covers_again", "New pictures start a new vote.") : $t("app.screens.LoopTools.covers_how", "Pick 2 or 3 pictures. Members vote once.")}</Text><View style={row}><Btn small kind="ghost" icon="image" title={$t("app.screens.LoopTools.pick", "Pick pictures")} disabled={busy} onPress={pick} /></View></View> : null}</>}</Card></Section>;
}

function Better({ l, run, busy, reload }: P) {
  const [v, setV] = useState<string | null>(null); const [f, setF] = useState({ title: '', hook: '', caption: '' }); const [note, setNote] = useState('');
  const open = (d: Loop['drafts'][number]) => { setV(d.version); setF({ title: d.title ?? '', hook: d.hook ?? '', caption: d.caption ?? '' }); setNote(''); };
  if (l.status !== 'testing') return null;
  return <Section title={$t("app.screens.LoopTools.better", "Send an improved version")}><Card>
    <View style={row}>{l.drafts.map(d => <Chip key={d.version} label={`Version ${d.version}`} active={v === d.version} onPress={() => open(d)} />)}</View>
    {v ? <View><Field label={$t("app.screens.LoopTools.f_title", "Title")} value={f.title} onChangeText={title => setF({ ...f, title })} maxLength={120} /><Field label={$t("app.screens.LoopTools.f_hook", "Hook")} value={f.hook} onChangeText={hook => setF({ ...f, hook })} maxLength={200} />
      <Field label={$t("app.screens.LoopTools.f_caption", "Caption")} value={f.caption} onChangeText={caption => setF({ ...f, caption })} maxLength={1000} multiline /><Field label={$t("app.screens.LoopTools.f_note", "What changed (members see this)")} value={note} onChangeText={setNote} maxLength={120} />
      <Text style={T.small}>{$t("app.screens.LoopTools.better_how", "Its reactions start again at zero, and everyone who reacted is told.")}</Text>
      <View style={row}><Btn small title={$t("app.screens.LoopTools.better_send", "Send and start again")} disabled={busy || !f.title.trim()} onPress={() => run(() => call('POST', `${at(l)}/resend`, { version: v, draft: f, note }).then(() => { setV(null); reload(); }), 'Sent')} /><Btn small kind="ghost" title={$t("app.screens.LoopTools.cancel", "Cancel")} onPress={() => setV(null)} /></View></View> : null}</Card></Section>;
}

function MyNote({ l, run, busy }: P) {
  const n = useGet<{ text: string }>(`${at(l)}/my-note`); const [text, setText] = useState<string | null>(null);
  return <Section title={$t("app.screens.LoopTools.my_note", "My private note")}><Card>{!n.d ? <LoadState loading={!n.err} err={n.err} onRetry={n.load} /> : <>
    <Text style={T.small}>{$t("app.screens.LoopTools.my_note_how", "Only you can read this, not the creator.")}</Text><Field value={text ?? n.d.text} onChangeText={setText} maxLength={2000} multiline accessibilityLabel={$t("app.screens.LoopTools.my_note", "My private note")} />
    <Btn small title={$t("app.screens.LoopTools.save_note", "Save note")} disabled={busy || text === null || text === n.d.text} onPress={() => run(() => call('PUT', `${at(l)}/my-note`, { text }).then(() => n.load()).then(() => setText(null)), 'Saved')} /></>}</Card></Section>;
}

function Leave({ l, run, busy, onLeft }: P & { onLeft: () => void }) {
  const [open, setOpen] = useState(false); const [why, setWhy] = useState<string | null>(null); const [note, setNote] = useState('');
  return <View style={{ marginTop: S.xl }}>{!open ? <Btn kind="ghost" title={$t("app.screens.LoopTools.leave", "Leave this Loop")} onPress={() => setOpen(true)} /> : <Card>
    <Text style={T.h3}>{$t("app.screens.LoopTools.why", "Why are you leaving? (optional)")}</Text><Text style={T.small}>{$t("app.screens.LoopTools.why_how", "The creator sees the reason without your name.")}</Text>
    <View style={row}>{Object.entries(EXIT).map(([k, t]) => <Chip key={k} label={t} active={why === k} onPress={() => setWhy(why === k ? null : k)} />)}</View>
    {why ? <Field label={$t("app.screens.LoopTools.why_note", "Anything to add?")} value={note} onChangeText={setNote} maxLength={300} multiline /> : null}
    <View style={row}><Btn small kind="danger" title={$t("app.screens.LoopTools.leave_now", "Leave")} disabled={busy} onPress={() => run(() => call('POST', `${at(l)}/leave`, { reason: why, note })).then(ok => { if (ok) onLeft(); })} /><Btn small kind="ghost" title={$t("app.screens.LoopTools.cancel", "Cancel")} onPress={() => setOpen(false)} /></View></Card>}</View>;
}
