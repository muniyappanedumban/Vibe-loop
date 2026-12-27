// Two parts of "Grow my store": where buyers come from (growthView) and the 12 weeks of posts (contentPlan). Both OFF. Server: shop_doors.py, shop_plan12.py.
// Nothing is posted from here: "Use it in a post" opens the ordinary new-post page, and the person posts.
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { Btn, Card, Chip, Field, LoadState, Row, Section, Tag } from '../components/UI';
import { call, online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { confirm } from '../lib/dialog';
import { inr } from '../lib/locale';
import { showIsoDate } from '../lib/whenField';
import { C, S, T } from '../theme/tokens';
import { doorWord } from './StoreFrom';
import { PLAIN_MOST, bar, planOver, postWith, weekNow, type Door, type Growth, type Plan, type Topic, type Week } from './growRules';
import { Pic, failed, goTo, useLoad, wrap } from './storeKit';

const K = 'app.shop.grow.'; const enc = encodeURIComponent; type Show = (m: string, k?: any) => void;

function Bars({ rows }: { rows: { door: Door; people: number }[] }) {
  return <View>{rows.map(r => { const name = r.door === 'other' ? $t(K + 'rest', 'All others together') : doorWord(r.door), n = $t(K + 'about', 'about {n}').replace('{n}', String(r.people));
    return <View key={r.door} accessible accessibilityLabel={`${name}, ${n}`} style={{ marginTop: S.sm }}><View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm }}><Text style={[T.body, { flex: 1 }]}>{name}</Text><Text style={[T.body, { fontWeight: '700' }]}>{n}</Text></View>
      <View style={{ height: 8, borderRadius: 4, backgroundColor: C.line, marginTop: 4, overflow: 'hidden' }}><View style={{ height: 8, borderRadius: 4, width: `${bar(r.people, rows)}%`, backgroundColor: C.violet }} /></View></View>; })}</View>;
}
const signWord = (s: Growth['signs'][number]): string => s.key === 'top' ? $t(K + 'sg_top', 'Most buyers: {d}').replace('{d}', doorWord(s.door)) : ({ more: $t(K + 'sg_more', '{p}% more buyers than in the days before'), fewer: $t(K + 'sg_fewer', '{p}% fewer buyers than in the days before'), same: $t(K + 'sg_same', 'About as many buyers as in the days before'), back: $t(K + 'sg_back', '{p}% had bought from you before') }[s.key]).replace('{p}', String(s.percent));

export function GrowthView({ id }: { id: string }) {
  const on = useSwitch('growthView'); const [days, setDays] = useState(30); const l = useLoad<Growth>(on && id ? () => call('GET', `/shop/stores/${enc(id)}/growth?days=${days}`) : null, [on, id, days]); const v = l.v;
  if (!on) return null;
  const few = v ? $t(K + 'few', 'Not enough yet. A number is shown from {n} buyers.').replace('{n}', String(v.least)) : '';
  return <Section title={$t(K + 'from', 'Where your buyers come from')}><View style={[wrap, { marginBottom: S.sm }]}>{[7, 30, 90].map(d => <Chip key={d} label={$t(K + 'days', '{n} days').replace('{n}', String(d))} active={days === d} onPress={() => setDays(d)} />)}</View>
    <LoadState loading={!v && !l.err} err={l.err} onRetry={l.load} offline={!online()} />
    {v ? <Card>{v.buyers != null ? <Text style={T.h3}>{$t(K + 'buyers', 'About {n} buyers').replace('{n}', String(v.buyers))}</Text> : null}
      {v.doors.length ? <Bars rows={v.doors} /> : <Text style={T.body}>{few}</Text>}
      {v.itself != null ? <Text style={[T.body, { marginTop: S.md }]}>{$t(K + 'itself', 'About {p}% came by themselves: found you in the shop, heard of you, walked past or bought before.').replace('{p}', String(v.itself))}</Text> : null}
      {v.signs.map(s => <Row key={s.key} icon={s.key === 'fewer' ? 'flag' : 'chart'} title={signWord(s)} />)}
      <Text style={[T.small, { marginTop: S.sm }]}>{v.asks ? $t(K + 'note', 'Counted from orders where the door is known. Small groups are hidden, so nobody can be picked out.') : $t(K + 'note_off', 'New orders don’t get a door now, so nothing new is counted here.')}</Text></Card> : null}
    {v?.leads.length ? <Card style={{ marginTop: S.sm }}><Text style={T.h3}>{$t(K + 'leads', 'Answers to your forms')}</Text><Bars rows={v.leads} /></Card> : null}</Section>;
}

const TOPIC = (t: Topic): string => ({ product: $t(K + 't_product', 'Show a product'), people: $t(K + 't_people', 'Show who works with you'), ask: $t(K + 't_ask', 'Ask people something'), making: $t(K + 't_making', 'Show how you work'), thanks: $t(K + 't_thanks', 'Say thank you'), festival: $t(K + 't_festival', 'Festival wishes') }[t]);
const LANGS = [['en', 'English'], ['ta', 'தமிழ்'], ['ml', 'മലയാളം']] as const;

export function PlanTwelve({ id, navigation, show }: { id: string; navigation: any; show: Show }) {
  const on = useSwitch('contentPlan'), u = `/shop/stores/${enc(id)}/plan12`; const l = useLoad<Plan>(on && id ? () => call('GET', u) : null, [on, id]); const v = l.v;
  const [open, setOpen] = useState<number | null>(null), [lang, setLang] = useState<'en' | 'ta' | 'ml'>('en'), [text, setText] = useState(''), [busy, setBusy] = useState(false); const w = v?.weeks.find(x => x.n === open) ?? null;
  useEffect(() => { if (v && open === null) setOpen(weekNow(v)); }, [v]); useEffect(() => { setText(w?.text ?? ''); }, [w?.n, w?.text]);      // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return null;
  const run = async (f: () => Promise<Plan>, said?: string) => { if (busy) return; setBusy(true); try { l.set(await f()); if (said) show(said); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const begin = async (again: boolean) => { if (again && !(await confirm({ title: $t(K + 'again_t', 'Begin again?'), message: $t(K + 'again_m', 'A new plan starts this week. The texts of the old one go.'), ok: $t(K + 'again_ok', 'Begin again'), destructive: true }))) return; setOpen(null); await run(() => call('POST', u)); };
  const save = (x: Week, b: object, said?: string) => run(() => call('PUT', `${u}/${x.n}`, b), said);
  const use = async (x: Week) => { let y = x; if (text.trim() !== x.text) { setBusy(true); try { const p = await call<Plan>('PUT', `${u}/${x.n}`, { text: text.trim() }); l.set(p); y = p.weeks.find(z => z.n === x.n) ?? x; } catch (e) { show(failed(e), 'err'); return; } finally { setBusy(false); } } goTo(navigation, 'NewPost', postWith(y)); };
  return <Section title={$t(K + 'plan', '12 weeks of posts')}>{!v ? <LoadState loading={!l.err} err={l.err} onRetry={l.load} offline={!online()} /> : !v.from ? <Card><Text style={T.body}>{$t(K + 'plan_what', 'One idea for each week, made from your own products. RAJI writes a first text. You change it and post it yourself; nothing is posted by itself.')}</Text>
    <Btn style={{ marginTop: S.md }} icon="calendar" title={$t(K + 'begin', 'Make my plan')} disabled={busy} onPress={() => begin(false)} /></Card> : <>
    {planOver(v) ? <Text style={[T.body, { marginBottom: S.sm }]}>{$t(K + 'over', 'These 12 weeks are over.')}</Text> : null}
    {v.weeks.map(x => { const me = x.n === open; return <Card key={x.n} style={{ marginBottom: S.sm, ...(me ? { borderColor: C.violet } : {}) }}>
      <Pressable accessibilityRole="button" accessibilityState={{ expanded: me }} onPress={() => setOpen(me ? 0 : x.n)} style={{ minHeight: 48, flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
        <View style={{ flex: 1 }}><Text style={T.small}>{$t(K + 'week', 'Week {n}, from {d}').replace('{n}', String(x.n)).replace('{d}', showIsoDate(x.from))}</Text><Text style={T.h3}>{x.festival ? x.festival.name : x.product ? x.product.name : TOPIC(x.topic)}</Text></View>
        {x.done ? <Tag label={$t(K + 'done', 'Posted')} /> : x.changed ? <Tag label={$t(K + 'look', 'Look again')} /> : x.text ? <Tag label={$t(K + 'has_text', 'Text ready')} /> : null}</Pressable>
      {me ? <View style={{ marginTop: S.sm }}>{x.product ? <View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center', marginBottom: S.sm }}><Pic uri={x.product.picture} size={52} /><Text style={[T.body, { flex: 1 }]}>{TOPIC('product')}, {inr(x.product.price)}</Text></View> : <Text style={[T.body, { marginBottom: S.sm }]}>{x.festival ? $t(K + 'fest_on', '{f} is on {d}. Only wishes that day, nothing to sell.').replace('{f}', x.festival.name).replace('{d}', showIsoDate(x.festival.date)) : TOPIC(x.topic)}</Text>}
        {x.missing ? <Text style={T.body}>{$t(K + 'no_product', 'Add a product to your store first. Then this week gets one.')}</Text> : <>
          {x.changed ? <Text accessibilityRole="alert" style={[T.body, { color: C.danger, marginBottom: S.sm }]}>{$t(K + 'changed', 'The product or its price changed after this text was written.')}</Text> : null}
          <View style={wrap}>{LANGS.map(([k, n]) => <Chip key={k} label={n} active={lang === k} onPress={() => setLang(k)} />)}</View>
          <Btn small kind={x.text ? 'ghost' : 'prism'} icon="spark" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={x.text ? $t(K + 'write_new', 'Write a new text') : $t(K + 'write', 'Write a text')} disabled={busy} onPress={() => run(() => call('POST', `${u}/${x.n}/draft`, { lang }))} />
          {x.text || text ? <><Field label={$t(K + 'text', 'Text of the post')} value={text} onChangeText={setText} multiline maxLength={x.by === 'raji' && text === x.text ? 600 : PLAIN_MOST} />
            <Text style={T.small}>{x.by === 'raji' && text === x.text ? $t(K + 'by_raji', 'Written by RAJI from your own products. Read it before you use it.') : x.by === 'words' && text === x.text ? $t(K + 'by_words', 'A ready sentence with your own product and price.') : $t(K + 'by_you', 'Your own words.')}</Text>
            <View style={[wrap, { marginTop: S.sm }]}><Btn small icon="plus" title={$t(K + 'use', 'Use it in a post')} disabled={busy || !text.trim() || x.changed} onPress={() => use(x)} />{text.trim() !== x.text ? <Btn small kind="ghost" title={$t(K + 'save', 'Save')} disabled={busy} onPress={() => save(x, { text: text.trim() }, $t(K + 'saved', 'Saved'))} /> : null}</View></> : null}</>}
        <View style={{ alignItems: 'flex-start', marginTop: S.sm }}><Chip icon={x.done ? 'undo' : 'check'} label={x.done ? $t(K + 'not_done', 'Plan it again') : $t(K + 'mark', 'I posted it')} onPress={() => save(x, { done: !x.done })} /></View></View> : null}</Card>; })}
    <View style={{ alignItems: 'flex-start' }}><Chip icon="redo" label={$t(K + 'again_ok', 'Begin again')} onPress={() => begin(true)} /></View></>}</Section>;
}
