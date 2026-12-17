// "May others use my post?" (backend/app/content_licence.py, features.contentLicensing, OFF). The choices and their words are staff's (admin); a post keeps the words its author picked.
import { t as $t, useConfig } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field } from './UI';
import { paiseOf, rupees } from '../lib/earnTools';
import { askUse, DAYS, stateWords, wordsOf, type Ask, type Offer } from '../lib/postPrice';
import { call } from '../lib/api';
import { useGet } from '../lib/useGet';
import { dayText } from '../ads/readModel';

type Term = { term: string; name: string; text: string };
const K = 'app.components.PostTerms.';
const useOn = () => useConfig(s => (s.cfg.features as any).contentLicensing === true);
/** For the author, on Edit post: saved at once. */
export function PostTermsPick({ postId, say }: { postId: string; say: (m: string, kind?: 'err') => void }) {
  const on = useOn(); const now = useGet<Term>(on ? `/posts/${encodeURIComponent(postId)}/licence` : null); const list = useGet<{ id: string; name: string; text: string }[]>(on ? '/licence-terms' : null); const [busy, setBusy] = useState(false);
  if (!on) return null; if (!now.d || !list.d?.length) return <PostPrice postId={postId} say={say} />;
  const pick = async (term: string) => { if (busy) return; setBusy(true); try { now.setD(await call<Term>('PUT', `/posts/${encodeURIComponent(postId)}/licence`, { term })); say($t(K + 'saved', 'Saved')); } catch (e: any) { say(e?.message ?? $t(K + 'wrong', 'Something went wrong'), 'err'); } finally { setBusy(false); } };
  return <><Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'title', 'May others use this post?')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: S.sm }}>{list.d.map(x => <Chip key={x.id} label={x.name} active={now.d!.term === x.id} onPress={() => pick(x.id)} />)}</View>
    <Text style={T.small} accessibilityLiveRegion="polite">{now.d.text}</Text></Card><PostPrice postId={postId} say={say} /></>;
}
/** For everybody who sees the post: only when the author allows something. */
export function PostTermsLine({ postId }: { postId: string }) {
  const on = useOn(); const { d } = useGet<Term>(on && postId ? `/posts/${encodeURIComponent(postId)}/licence` : null);
  return !on ? null : <>{!d || d.term === 'all-rights' ? null : <Card style={{ marginTop: S.md }}><Text style={T.h3}>{d.name}</Text><Text style={T.small}>{d.text}</Text></Card>}{postId ? <PostPrice postId={postId} /> : null}</>;
}

type Price = { mine: boolean; offer: Offer | null; limits: { leastPaise: number; mostPaise: number } | null; myAsk: Ask | null; money: string };
const daysName = (n: number) => n === 0 ? $t(K + 'no_end', 'No end') : n === 30 ? $t(K + 'd30', '30 days') : n === 90 ? $t(K + 'd90', '90 days') : n === 365 ? $t(K + 'd365', '1 year') : $t(K + 'days_n', '{n} days').replace('{n}', String(n));
const priceName = (p: number) => p ? rupees(p) : $t(K + 'free', 'Free');

/** Permission to use this post, with the author's price (features.contentLicencePaid, OFF). One place for both: the author's words and who asked, the other person's yes and the written record. No money passes through LoopVib. */
function PostPrice({ postId, say }: { postId: string; say?: (m: string, kind?: 'err') => void }) {
  const on = useConfig(s => (s.cfg.features as any).contentLicencePaid === true); const base = `/posts/${encodeURIComponent(postId)}`;
  const d = useGet<Price>(on ? `${base}/licence-price` : null); const asks = useGet<{ items: Ask[] }>(on && d.d?.mine ? '/me/licence-asks?side=in&limit=100' : null);
  const [f, setF] = useState({ price: '', note: '', days: 365 }); const [open, setOpen] = useState(false); const [use, setUse] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const o = d.d?.offer ?? null;
  useEffect(() => { if (o) setF({ price: o.pricePaise ? String(o.pricePaise / 100) : '', note: o.note, days: o.days }); }, [o?.pricePaise, o?.note, o?.days]);
  if (!on || !d.d) return null;      // off, not for this person (under 18, own switch off), or not loaded: nothing is shown
  const tell = (m: string, bad = false) => { setMsg(m); say?.(m, bad ? 'err' : undefined); };
  const run = async (job: () => Promise<unknown>, done: string) => { if (busy) return; setBusy(true); setMsg(''); try { await job(); setOpen(false); tell(done); } catch (e: any) { tell(e?.message ?? $t(K + 'wrong', 'Something went wrong'), true); } finally { setBusy(false); d.load(); asks.load(); } };
  const step = (a: Ask, s: string) => run(() => call('POST', `/licence-asks/${encodeURIComponent(a.id)}/${s}`), $t(K + 'saved', 'Saved'));
  const saved = msg ? <Text style={[T.small, { marginTop: S.sm }]} accessibilityLiveRegion="polite">{msg}</Text> : null;
  const terms = (x: Offer) => <><Text style={T.body}>{priceName(x.pricePaise)}, {daysName(x.days)}</Text><Text style={T.small}>{x.note}</Text></>;
  const record = (a: Ask) => <View key={a.id} style={{ marginTop: S.md, gap: 4 }} accessibilityLiveRegion="polite">
    <Text style={T.h3}>{a.side === 'in' ? a.buyer.name : a.author.name}</Text><Text style={T.small}>{$t(K + 'for_use', 'Use: {use}').replace('{use}', a.use)}</Text>{terms(a)}
    <Text style={T.small}>{stateWords(a, $t)}{a.state === 'active' && a.until ? ` ${$t(K + 'until', 'Until {day}.').replace('{day}', dayText(a.until))}` : ''}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
      {a.can.includes('yes') ? <Btn small title={$t(K + 'say_yes', 'Say yes')} disabled={busy} onPress={() => step(a, 'yes')} /> : null}
      {a.can.includes('paid') ? <Btn small title={$t(K + 'got_money', 'I have the money')} disabled={busy} onPress={() => step(a, 'paid')} /> : null}
      {a.can.includes('no') ? <Btn small kind="ghost" title={$t(K + 'say_no', 'Say no')} disabled={busy} onPress={() => step(a, 'no')} /> : null}
      {a.can.includes('cancel') ? <Btn small kind="ghost" title={$t(K + 'take_back', 'Take it back')} disabled={busy} onPress={() => step(a, 'cancel')} /> : null}</View></View>;
  if (d.d.mine) {
    const l = d.d.limits, w = wordsOf(f.price, f.note, f.days, l, paiseOf), here = (asks.d?.items ?? []).filter(a => a.postId === postId);
    if (!say) return here.length ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'who_asked', 'Who asked to use this post')}</Text>{here.map(record)}{saved}</Card> : null;
    return <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'own_price', 'Your own permission')}</Text>
      <Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'own_price_sub', 'Others can ask to use this post with your words. You say yes or no to each person. LoopVib takes no money for this.')}</Text>
      {l?.mostPaise ? <Field label={$t(K + 'price', 'Price in rupees')} placeholder={$t(K + 'price_free', 'Empty means free')} value={f.price} onChangeText={price => setF({ ...f, price })} keyboardType="decimal-pad" maxLength={12} /> : null}
      <Field label={$t(K + 'note', 'What they may do')} value={f.note} onChangeText={note => setF({ ...f, note })} multiline maxLength={600} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.sm }}>{DAYS.map(n => <Chip key={n} label={daysName(n)} active={f.days === n} onPress={() => setF({ ...f, days: n })} />)}</View>
      {w === 'price' && l ? <Text style={T.small}>{$t(K + 'price_range', 'The price can be {a} to {b}.').replace('{a}', rupees(l.leastPaise)).replace('{b}', rupees(l.mostPaise))}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Btn small title={o ? $t(K + 'save', 'Save') : $t(K + 'offer', 'Offer it')} disabled={busy || typeof w === 'string'} onPress={() => run(() => call('PUT', `${base}/licence-price`, w), $t(K + 'saved', 'Saved'))} />
        {o ? <Btn small kind="ghost" title={$t(K + 'close', 'Stop offering')} disabled={busy} onPress={() => run(async () => { await call('DELETE', `${base}/licence-price`); setF({ price: '', note: '', days: 365 }); }, $t(K + 'closed', 'Closed. What you agreed before stays.'))} /> : null}</View>
      {here.map(record)}{saved}</Card>;
  }
  const a = d.d.myAsk; if (!a && !o) return null; const body = o ? askUse(o, use) : null;
  return <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'use_title', 'Use this post')}</Text>{a ? record(a) : null}
    {o && (!a || a.state === 'ended') ? <View style={{ marginTop: S.sm, gap: S.sm }}>{terms(o)}<Text style={T.small}>{$t(K + 'no_money', 'LoopVib takes no money for this. The two of you settle the payment yourselves.')}</Text>
      {open ? <><Field label={$t(K + 'use', 'What will you use it for?')} value={use} onChangeText={setUse} multiline maxLength={400} /><Btn small title={$t(K + 'agree_ask', 'I agree, ask the author')} disabled={busy || !body} onPress={() => run(() => call('POST', `${base}/licence-asks`, body), $t(K + 'asked', 'Asked. The author answers.'))} /></>
        : <Btn small title={$t(K + 'ask', 'Ask to use it')} onPress={() => setOpen(true)} />}</View> : null}{saved}</Card>;
}
