// vl5 (owner yes 21 Dec, vl7's preview PROFILES + POSTING; server backend/app/profile_post_more.py). Each part shows only while its switch is on.
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Chip, Field, Row, Section } from './UI';
import { VideoClip } from './VideoClip';
import { RajiHelpRow } from './RajiHelpRow';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { C, S, T } from '../theme/tokens';
import { mediaUri } from '../lib/mediaUri';
import { pickMedia, uploadPicked } from '../lib/media';
import { play } from '../lib/playingNow';

const K = 'app.ppm.'; const gap = { marginTop: S.sm };
type More = { intro?: string; question?: { text: string; answers: { id: string; by: string; text: string; hidden?: boolean }[]; canAnswer: boolean };
  guestbook?: { id: string; by: string; text: string; ok: boolean }[]; verifiedPlace?: { name: string } };

/** On a profile: hello video link, checked place badge, pinned question with answers, guestbook. `mine` = the owner's own page. */
export function ProfileMore({ handle, mine, show }: { handle: string; mine?: boolean; show: (m: string, k?: any) => void }) {
  const on = { iv: useSwitch('introVideo'), gb: useSwitch('guestbook'), pq: useSwitch('pinnedQ'), vp: useSwitch('verifiedPlace') };
  const any = on.iv || on.gb || on.pq || on.vp; const [d, setD] = useState<More | null>(null); const [ans, setAns] = useState(''); const [note, setNote] = useState(''); const [q, setQ] = useState(''); const [busy, setBusy] = useState(false); const [inline, setInline] = useState(false);      // inline: the app's player is off
  const load = useCallback(() => { if (any && handle) call<More>('GET', `/people/${encodeURIComponent(handle)}/more`).then(setD).catch(() => setD(null)); }, [any, handle]);
  useEffect(load, [load]);
  if (!any || !d) return null;
  const run = (p: Promise<unknown>, ok: string) => p.then(() => { show(ok); load(); }).catch((e: any) => show(e?.message ?? 'Error', 'err'));
  /** null takes the hello video away; undefined: nothing was chosen. */
  const setIntro = async (get: () => Promise<string | null | undefined>) => { setBusy(true); try { const url = await get(); if (url !== undefined) await run(call('PUT', '/me/profile/more', { intro: url }), $t(K + 'saved', 'Saved')); } catch (e: any) { show(e?.message ?? 'Error', 'err'); } finally { setBusy(false); } };
  const decide = (what: 'guestbook' | 'answer', id: string, body: object) => run(call('POST', `/me/profile/more/${what}/${id}`, body), $t(K + 'saved', 'Saved'));
  return <Section title={$t(K + 'more', 'About')}>
    {d.verifiedPlace ? <Chip label={$t(K + 'checked_place', 'Checked place: {n}').replace('{n}', d.verifiedPlace.name)} icon="check" /> : null}
    {d.intro ? <Row icon="play" title={$t(K + 'hello', 'Hello video')} onPress={() => play({ key: `intro:${handle}`, uri: mediaUri(d.intro!)!, title: $t(K + 'hello', 'Hello video'), kind: 'video' }) || setInline(x => !x)}
      right={mine ? <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} disabled={busy} onPress={() => setIntro(async () => null)} /> : undefined} /> : null}
    {d.intro && inline ? <VideoClip uri={mediaUri(d.intro)!} h={320} fit="contain" sound seek /> : null}
    {mine && on.iv ? <Btn small kind="ghost" icon="film" title={busy ? $t(K + 'sending', 'Sending…') : $t(K + 'pick_hello', 'Choose a hello video')} disabled={busy} style={{ alignSelf: 'flex-start' }}
      onPress={() => setIntro(async () => { const f = await pickMedia('gallery', 'videos'); return f ? (await uploadPicked(f)).url : undefined; })} /> : null}
    {on.pq && (d.question || mine) ? <Card style={gap}>
      {mine ? <><Field label={$t(K + 'pin_q', 'Pinned question')} value={q} onChangeText={setQ} maxLength={140} placeholder={d.question?.text ?? ''} />
        <Btn small kind="ghost" title={$t(K + 'save', 'Save')} disabled={!q.trim()} style={{ alignSelf: 'flex-start' }} onPress={() => { run(call('PUT', '/me/profile/more', { question: q.trim() }), $t(K + 'saved', 'Saved')); setQ(''); }} /></> : <Text style={T.h3}>{d.question!.text}</Text>}
      {(d.question?.answers ?? []).map(a => <Row key={a.id} icon="chat" title={'@' + a.by} sub={a.text + (a.hidden ? ` · ${$t(K + 'hidden', 'hidden')}` : '')}
        right={mine ? <Btn small kind="ghost" title={a.hidden ? $t(K + 'show', 'Show') : $t(K + 'hide', 'Hide')} onPress={() => decide('answer', a.id, { hidden: !a.hidden })} /> : undefined} />)}
      {d.question?.canAnswer ? <><Field label={$t(K + 'your_answer', 'Your answer')} value={ans} onChangeText={setAns} maxLength={200} />
        <Btn small title={$t(K + 'answer', 'Answer')} disabled={!ans.trim()} style={{ alignSelf: 'flex-start' }} onPress={() => { run(call('POST', `/people/${encodeURIComponent(handle)}/question/answer`, { text: ans.trim() }), $t(K + 'sent', 'Sent')); setAns(''); }} /></> : null}
    </Card> : null}
    {on.gb && d.guestbook ? <Card style={gap}><Text style={T.h3}>{$t(K + 'guestbook', 'Guestbook')}</Text>
      {!d.guestbook.length ? <Text style={T.small}>{$t(K + 'gb_none', 'No notes yet.')}</Text> : d.guestbook.map(g => <Row key={g.id} icon="star" title={'@' + g.by} sub={g.text + (g.ok ? '' : ` · ${$t(K + 'waiting', 'waiting for you')}`)}
        right={mine ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{!g.ok ? <Btn small title={$t(K + 'approve', 'Show')} onPress={() => decide('guestbook', g.id, { ok: true })} /> : null}<Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={() => decide('guestbook', g.id, { remove: true })} /></View> : undefined} />)}
      {!mine ? <><Field label={$t(K + 'leave_note', 'Leave a note (one a day)')} value={note} onChangeText={setNote} maxLength={120} />
        <Btn small kind="ghost" title={$t(K + 'send', 'Send')} disabled={!note.trim()} style={{ alignSelf: 'flex-start' }} onPress={() => { run(call('POST', `/people/${encodeURIComponent(handle)}/guestbook`, { text: note.trim() }), $t(K + 'gb_sent', 'Sent. It shows once they approve it.')); setNote(''); }} /></> : null}
    </Card> : null}
  </Section>;
}

/** Under the caption while writing: plain tips and a two-draft vote for followers. */
export function DraftTools({ text, media, alts, show }: { text: string; media: number; alts: string[]; show: (m: string, k?: any) => void }) {
  const tipsOn = useSwitch('draftCheck'), voteOn = useSwitch('crowdVote'); const [tips, setTips] = useState<string[] | null>(null); const [b, setB] = useState(''); const [vid, setVid] = useState<string | null>(null);
  const [res, setRes] = useState<{ a: number; b: number } | null>(null);
  if (!tipsOn && !voteOn) return null;
  return <Card style={gap}>
    {tipsOn ? <><Btn small kind="ghost" title={$t(K + 'check', 'Check my draft')} disabled={!text.trim()} style={{ alignSelf: 'flex-start' }}
      onPress={() => call<{ tips: string[] }>('POST', '/me/draft-check', { text, media, alts }).then(r => setTips(r.tips)).catch((e: any) => show(e?.message ?? 'Error', 'err'))} />
      {tips ? (tips.length ? tips.map((t, i) => <Text key={i} style={[T.small, gap]}>{'• ' + t}</Text>) : <Text style={[T.small, gap]}>{$t(K + 'looks_good', 'Looks good.')}</Text>) : null}</> : null}
    {voteOn ? <View style={gap}><Field label={$t(K + 'other_draft', 'Another version, for followers to choose')} value={b} onChangeText={setB} maxLength={500} />
      {vid ? <Btn small kind="ghost" title={res ? `A ${res.a} · B ${res.b}` : $t(K + 'see_votes', 'See votes')} style={{ alignSelf: 'flex-start' }} onPress={() => call<any>('GET', `/draft-votes/${vid}`).then(r => setRes(r.count)).catch((e: any) => show(e?.message || $t("app.ux6.load_failed", "Couldn't load this. Try again."), 'err'))} />
        : <Btn small kind="ghost" title={$t(K + 'ask_vote', 'Ask followers to choose (24 h)')} disabled={!text.trim() || !b.trim()} style={{ alignSelf: 'flex-start' }}
          onPress={() => call<{ id: string }>('POST', '/me/draft-votes', { a: text, b }).then(r => { setVid(r.id); show($t(K + 'vote_open', 'Followers can choose for 24 hours')); }).catch((e: any) => show(e?.message ?? 'Error', 'err'))} />}</View> : null}
    <RajiHelpRow screen="Studio" />
  </Card>;
}

/** On the author's post tools: pick a VibeMap place for the card. */
export function PlaceCardPick({ post, show }: { post: any; show: (m: string, k?: any) => void }) {
  const on = useSwitch('placeCard'); const [q, setQ] = useState(''); const [found, setFound] = useState<{ id: string; name: string }[]>([]); const [cur, setCur] = useState<any>(post?.place ?? null);
  if (!on || !post) return null;
  const set = (place: string | null) => call<{ place: any }>('PUT', `/posts/${post.id}/place`, { place }).then(r => { setCur(r.place); setFound([]); show($t(K + 'saved', 'Saved')); }).catch((e: any) => show(e?.message ?? 'Error', 'err'));
  return <Card style={gap}><Text style={T.h3}>{$t(K + 'place', 'Place card')}</Text>
    {cur ? <Row icon="pin" title={cur.name} right={<Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={() => set(null)} />} /> : null}
    <Field label={$t(K + 'find_place', 'Find a place')} value={q} onChangeText={setQ} maxLength={80} />
    <Btn small kind="ghost" title={$t(K + 'search', 'Search')} disabled={q.trim().length < 2} style={{ alignSelf: 'flex-start' }}
      onPress={() => call<any>('GET', `/places/search?q=${encodeURIComponent(q.trim())}`).then(r => setFound((r.items ?? r.places ?? r ?? []).slice(0, 8))).catch((e: any) => show(e?.message ?? 'Error', 'err'))} />
    {found.map(p => <Row key={p.id} icon="pin" title={p.name} onPress={() => set(p.id)} />)}
    {!found.length && q.length > 1 ? null : null}
    <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'place_note', 'People see the place name and can open it on VibeMap.')}</Text>
  </Card>;
}
