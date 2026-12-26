// Help inside Glow (owner's yes, 26 Dec 2026; every one OFF): old news and answered questions on a post, a heated thread and the same question many times for the
// author, everybody's name on a remix, and a calm stop in Videos. Worked out on the phone from what is already on the page; only the names of a remix are asked for.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Tag } from '../../components/UI';
import { call, online } from '../../lib/api';
import { t as $t } from '../../lib/config';
import { date } from '../../lib/locale';
import { tabAlias } from '../../lib/tabs';
import { parseSticker } from '../../components/SuggestBar';
import { useSocial } from '../../store/useSocial';
import { C, S, T } from '../../theme/tokens';
import { goesOld, HOT, heat, isQuestion, restless, sameAsk, thankful } from '../lib/core';
import { handyNum, useHandy } from '../store';
import { Strip } from './Strip';

const K = 'app.handy.live.', TWO_DAYS = 172_800_000;
const fill = (s: string, v: Record<string, string | number>) => s.replace(/\{(\w+)\}/g, (_, k: string) => String(v[k] ?? ''));

/** On a post: "not current" when its words have expired, "Answered" when the person who asked said thank you. */
export function PostMarks({ p }: { p: { text: string; at: number; by: string; comments: { by: string; text: string }[] } }) {
  const x = p.text ?? '', old = Date.now() - p.at > TWO_DAYS && goesOld(x), done = isQuestion(x) && p.comments.some(c => c.by === p.by && thankful(c.text ?? '')); return old || done ? <Marks at={p.at} old={old} done={done} /> : null;
}
function Marks({ at, old, done }: { at: number; old: boolean; done: boolean }) {
  const a = useHandy('feed-old-news-stamp') && old, b = useHandy('feed-answered-mark') && done; if (!a && !b) return null;
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: 2 }}>{a ? <Tag label={fill($t(K + 'old', 'From {day}, not current'), { day: date(at) })} color={C.ink} bg={C.track} /> : null}{b ? <Tag label={$t(K + 'answered', 'Answered')} /> : null}</View>;
}

/** Under a post passed on from somebody who passed it on: everybody before this person, first to last. */
export function CreditLine({ p }: { p: { id: string; canvas?: any } }) { return p.canvas?.via?.length ? <Chain key={p.id} id={p.id} /> : null; }
function Chain({ id }: { id: string }) {
  const on = useHandy('make-credit-chain'); const [q, setQ] = useState<string[]>([]);
  useEffect(() => { if (!on || !online()) return; let live = true; call<{ names: string[] }>('GET', `/handy/chain/${encodeURIComponent(id)}`).then(r => { if (live) setQ(Array.isArray(r?.names) ? r.names : []); }).catch(() => {}); return () => { live = false; }; }, [on, id]);
  return on && q.length > 1 ? <Text style={[T.small, { marginTop: 2 }]}>{fill($t(K + 'first', 'First made by {who}'), { who: q[0] })}{q.length > 2 ? ` · ${q.slice(1).join(' › ')}` : ''}</Text> : null;
}

type Cm = { id: string; by: any; user?: any; text: string; at: number; mine?: boolean; replyTo?: string | null };
/** Over the comments: for the author a thread that is getting hot and the same question many times; for everybody the answer that helped. */
export function CommentHelp({ pid, items, isAuthor, controls, off, onReply, navigation, show }: { pid: string; items: Cm[]; isAuthor: boolean; controls: boolean; off: boolean; onReply: (text: string) => void; navigation: any; show: (m: string, k?: 'ok' | 'err') => void }) {
  const hotOn = useHandy('feed-thread-thermometer'), sameOn = useHandy('feed-same-question-fold'), doneOn = useHandy('feed-answered-mark'); const post = useSocial(s => s.posts.find(p => p.id === pid)); const [paused, setPaused] = useState(false);
  const said = useMemo(() => items.filter(c => c.text && !parseSticker(c.text)), [items]); const theirs = useMemo(() => said.filter(c => !c.mine), [said]);
  const warm = useMemo(() => { const last = [...theirs].sort((a, b) => b.at - a.at).slice(0, 12); return isAuthor && hotOn && last.length >= 4 ? heat(last.map(c => c.text)) : 0; }, [theirs, isAuthor, hotOn]);
  const asked = useMemo(() => (isAuthor && sameOn && theirs.length >= 3 ? sameAsk(theirs.map(c => c.text)).filter(g => g.at.length >= 3) : []), [theirs, isAuthor, sameOn]);
  const best = useMemo(() => { if (!doneOn || !post || !isQuestion(post.text ?? '')) return null; const asker = (c: Cm) => (isAuthor ? !!c.mine : (typeof c.by === 'string' ? c.by : c.by?.id) === post.by); const thanks = said.find(c => asker(c) && c.replyTo && thankful(c.text)); return thanks ? said.find(c => c.id === thanks.replyTo && !asker(c)) ?? null : null; }, [said, post, doneOn, isAuthor]);
  const pause = (v: boolean) => call('PATCH', `/posts/${pid}`, { commentsOff: v }).then(() => { useSocial.setState(x => ({ posts: x.posts.map(q => (q.id === pid ? { ...q, commentsOff: v } : q)) })); setPaused(v); }).catch(e => show(e?.message ?? $t(K + 'not_saved', 'Not saved. Try again.'), 'err'));
  const g = asked[0], who = g ? [...new Set(g.at.map(i => theirs[i].user?.handle as string | undefined).filter((h): h is string => !!h))].slice(0, 20) : [];
  if (paused && off) return <Strip key="paused" id="feed-thread-thermometer" navigation={navigation} big={$t(K + 'paused', 'Comments are paused')} sub={$t(K + 'paused_words', 'What was written stays. Nobody can add something new.')} acts={[{ label: $t(K + 'open_again', 'Open them again'), on: () => pause(false), main: true }]} />;
  if (warm > HOT) return <Strip key="hot" id="feed-thread-thermometer" icon="flame" navigation={navigation} big={$t(K + 'hot', 'This thread is getting hot')} sub={controls ? $t(K + 'hot_words', 'Only you see this. A short pause often helps.') : $t(K + 'hot_more', 'Only you see this. A calm answer often helps.')} acts={controls ? [{ label: $t(K + 'pause', 'Pause the comments'), on: () => pause(true), main: true }] : undefined} />;
  if (g && who.length) return <Strip key="same" id="feed-same-question-fold" icon="comment" navigation={navigation} big={fill($t(K + 'same', '{n} people ask the same'), { n: g.at.length })} sub={`“${g.x.slice(0, 90)}”`} acts={[{ label: $t(K + 'answer_once', 'Answer all of them once'), on: () => onReply(who.map(h => '@' + h.replace(/^@/, '')).join(' ') + ' '), main: true }]} />;
  if (best) return <View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'flex-start', marginBottom: S.md }}><Tag label={$t(K + 'answered', 'Answered')} /><Text style={[T.body, { flex: 1, minWidth: 0 }]} numberOfLines={3}>{best.text}</Text></View>;
  return null;
}

let told = 0;      // the admin says how many minutes lie between two questions
/** In Videos: many swipes and hardly any watching. One question, over the video, never in the way of the buttons. */
export function SwipeCare({ at, navigation }: { at: string | null; navigation: any }) {
  const on = useHandy('video-swipe-speed-care'); const seen = useRef<number[]>([]); const [ask, setAsk] = useState(false); const top = useSafeAreaInsets().top;
  useEffect(() => { if (!on || !at) return; const n = Date.now(), q = (seen.current = [...seen.current.filter(x => n - x < 60_000), n]); if (q.length < 12 || n - told < handyNum('video-swipe-speed-care', 20) * 60_000) return;
    const each = (q[q.length - 1] - q[0]) / (q.length - 1) / 1000; if (restless(Math.min(60, 60 / Math.max(0.2, each)), each) > 60) { told = n; seen.current = []; setAsk(true); } }, [at, on]);
  if (!on || !ask) return null; const done = (go?: () => void) => () => { setAsk(false); go?.(); };
  return <View pointerEvents="box-none" style={{ position: 'absolute', left: S.md, right: S.md, top: top + 60, zIndex: 4 }}><Strip dark id="video-swipe-speed-care" navigation={navigation} onClose={done()} big={$t(K + 'skim', 'You are only skimming')} sub={$t(K + 'skim_words', 'A good moment to stop, or to watch something you saved.')}
    acts={[{ label: $t(K + 'saved', 'What I saved'), on: done(() => navigation.navigate('SaveStack')), main: true }, { label: $t(K + 'stop', 'Stop for now'), on: done(() => navigation.navigate('Main', { screen: tabAlias('Home') })) }]} /></View>;
}
