// By courier or post (server shop_send.py; shop, shopNormal, OFF). The store adds the slip; the buyer sees when it was sent, the number, the company's own page and the days.
// A place is only shown when the company itself said it. Post offices come from India Post's open list, without opening hours.
import { vsp } from '../theme/tokens';
import * as Clipboard from 'expo-clipboard';
import React, { useCallback, useEffect, useState } from 'react';
import { AppState, Image, Text, View } from 'react-native';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, useToast } from '../components/UI';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { openLink } from '../lib/guard';
import { pickMedia, uploadPicked } from '../lib/media';
import { openMapApp } from '../lib/openMapApp';
import { C, S, T } from '../theme/tokens';
import { far } from './driver';
import { aboutDays, choices, clean, fits, proofs, stops, type Counter, type Found, type Send } from './send';
import { date, dateTime } from '../lib/locale';

const K = 'app.shop.Send.';
const day = (t: number) => date(new Date(t), { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' });
const dayTime = (t: number) => dateTime(new Date(t), { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' });
const gap = { marginBottom: S.sm }, line = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm } as const;

export function ShopSend({ route }: any) {
  const id: string = route?.params?.id ?? '', url = `/shop/sends/${encodeURIComponent(id)}`; const [d, setD] = useState<Send | null>(null), [err, setErr] = useState<string | null>(null), [busy, setBusy] = useState(false), [fix, setFix] = useState(false); const { toast, show } = useToast();
  const load = useCallback(() => { if (AppState.currentState === 'active') call<Send>('GET', url).then(v => { setD(v); setErr(null); }).catch(e => setErr(e?.message ?? 'Try again')); }, [url]);
  useEffect(() => { setD(null); load(); const a = AppState.addEventListener('change', s => { if (s === 'active') load(); }); return () => a.remove(); }, [load]);
  const title = $t(K + 'title', 'By courier or post'); if (!d) return <Screen><Header title={title} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const act = async (path: string, body: object, said?: string) => { if (busy) return false; setBusy(true); try { setD(await call<Send>('POST', `${url}/${path}`, body)); if (said) show(said); return true; } catch (e: any) { show(e.message, 'err'); return false; } finally { setBusy(false); } };
  const store = !!d.companies, sent = !!d.sentAt, way = d.state === 'picked_up';
  const head = d.state === 'delivered' ? $t(K + 'here', 'It has arrived') : d.state === 'cancelled' ? $t(K + 'ended', 'This order ended') : !sent ? (d.sendBy ? (d.late ? $t(K + 'not_sent', 'Not sent yet') : $t(K + 'send_by', 'Will be sent by {t}').replace('{t}', dayTime(d.sendBy))) : $t(K + 'waits', 'The store answers first')) : d.late ? $t(K + 'late', 'It should be there by now') : $t(K + 'about', 'Arrives in about {d}').replace('{d}', aboutDays(d.days!));
  const sub = sent && d.from && d.until && way ? [`${day(d.from)}${day(d.from) === day(d.until) ? '' : ` ${$t(K + 'to', 'to')} ${day(d.until)}`}`, d.day ? $t(K + 'day', 'day {n} today').replace('{n}', String(d.day)) : $t(K + 'sent_today', 'sent today')].join(', ') : !sent && d.late && d.sendBy ? $t(K + 'was_due', 'It was to go by {t}').replace('{t}', dayTime(d.sendBy)) : '';
  return <Screen><Header title={title} sub={d.store} />
    <Card style={gap}><Text style={T.h2} accessibilityLiveRegion="polite">{head}</Text>{sub ? <Text style={T.small}>{sub}</Text> : null}
      {d.step ? <Row icon="pin" title={d.step.text} sub={[d.step.place, dayTime(d.step.at)].filter(Boolean).join(', ')} /> : null}
      {d.company ? <Row icon="layers" title={d.company} sub={d.number ?? $t(K + 'no_number', 'The store added a photo of the slip')} /> : null}
      {d.number || d.page ? <View style={line}>{d.page ? <Btn small title={$t(K + 'their_page', 'See where it is')} onPress={() => openLink(d.page)} /> : null}{d.number ? <Btn small kind="ghost" title={$t(K + 'copy', 'Copy the number')} onPress={() => { void Clipboard.setStringAsync(d.number!); show($t(K + 'copied', 'Copied')); }} /> : null}</View> : null}
      {d.page ? <Text style={[T.small, { marginTop: S.xs }]}>{$t(K + 'their_page_note', "Opens the company's own page.")}</Text> : null}
      {d.slip ? <Image source={{ uri: d.slip }} style={{ width: '100%', height: 180, borderRadius: 14, marginTop: S.sm }} resizeMode="contain" accessibilityLabel={$t(K + 'slip', 'Photo of the slip')} /> : null}</Card>
    {!store && d.late ? <Card style={gap}><Text style={T.h3}>{$t(K + 'sorry', 'Sorry that it is late')}</Text>
      <Text style={T.small}>{d.ticket || d.choice === 'person' ? $t(K + 'person_on_it', 'A person of LoopVib looks at it and writes to you.') : d.choice === 'money' ? $t(K + 'money_asked', 'You asked for your money back. A person decides and writes to you.') : d.choice === 'wait' ? $t(K + 'waiting', 'You are waiting. You can still change that.') : $t(K + 'asked_store', 'The store was asked why.')}</Text>
      {d.canChoose ? <View style={line}>{d.choice !== 'wait' ? <Btn small kind="ghost" title={$t(K + 'wait', 'I wait')} disabled={busy} onPress={() => act('choice', { choice: 'wait' })} /> : null}<Btn small title={$t(K + 'money', 'Money back')} disabled={busy} onPress={() => act('choice', { choice: 'money' })} /><Btn small kind="ghost" title={$t(K + 'person', 'Talk to a person')} disabled={busy} onPress={() => act('choice', { choice: 'person' })} /></View> : null}</Card> : null}
    {d.canGot ? <Btn title={$t(K + 'got', 'I have it')} disabled={busy} onPress={() => act('got', {})} /> : null}
    {store && (d.canSend || (way && fix)) ? <Slip d={d} url={url} busy={busy} show={show} send={async b => { if (await act('sent', b, way ? $t(K + 'saved', 'Saved') : $t(K + 'sent', 'Sent'))) setFix(false); }} /> : null}
    {store && way && !fix ? <Btn kind="ghost" title={d.number ? $t(K + 'fix', 'The number is wrong') : $t(K + 'add_number', 'Add the number')} onPress={() => setFix(true)} /> : null}
    {store && d.state === 'accepted' ? <Text style={T.small}>{$t(K + 'pack_first', 'Pack it first, with a photo. Then add the slip here.')}</Text> : null}{toast}</Screen>;
}

/** The slip: a photo or the number. A pasted message is read by the server; the store chooses and confirms. */
function Slip({ d, url, busy, show, send }: { d: Send; url: string; busy: boolean; show: (m: string, k?: 'err') => void; send: (b: object) => void }) {
  const list = d.companies ?? []; const [co, setCo] = useState(list.find(c => c.name === d.company)?.id ?? (list.length === 1 ? list[0].id : '')), [n, setN] = useState(d.number ?? ''), [photo, setPhoto] = useState<{ uri: string; url: string } | null>(null), [found, setFound] = useState<Found[] | null>(null), [say, setSay] = useState(''), [up, setUp] = useState(false), [sure, setSure] = useState(false);
  const c = list.find(x => x.id === co), why = stops(c, n, !!photo || (!!d.slip && d.state === 'picked_up'));
  const read = async (b: object) => { const r = await call<{ numbers: Found[]; say: string }>('POST', `/shop/stores/${encodeURIComponent(d.storeId!)}/slip/read`, b); setFound(r.numbers); setSay(r.say); const one = choices(r.numbers); if (one.length === 1) take(one[0]); };
  const shoot = async (from: 'camera' | 'gallery') => { if (up) return; setUp(true); try { const f = await pickMedia(from, 'images'); if (f) { const u = (await uploadPicked(f)).url; setPhoto({ uri: f.uri, url: u }); await read({ url: u }).catch(() => setSay('')); } } catch (e: any) { show(e.message, 'err'); } finally { setUp(false); } };
  const paste = async () => { const text = (await Clipboard.getStringAsync()).slice(0, 4000); if (!text.trim()) return show($t(K + 'nothing', 'Copy the message first.'), 'err'); try { await read({ text }); } catch (e: any) { show(e.message, 'err'); } };
  const take = (x: Found) => { setN(x.number); setSure(false); const fit = list.filter(c => c.form && fits(c.form, x.number)); if (fit.length === 1) setCo(fit[0].id); };
  if (!list.length) return <Card><Text style={T.body}>{$t(K + 'no_company', 'No company is open for your store yet. Ask LoopVib staff.')}</Text></Card>;
  const post = /^[A-Z]{2}\d{9}IN$/.test(clean(n));
  return <Card style={gap}><Text style={T.h3}>{$t(K + 'slip_title', 'Add the slip')}</Text><Text style={T.small}>{$t(K + 'slip_note', 'A photo or the number is enough.')}</Text>
    <View style={[line, { marginBottom: S.sm }]}>{list.map(x => <Chip key={x.id} label={x.name} active={x.id === co} onPress={() => setCo(x.id)} />)}</View>
    {c ? <Text style={T.small}>{$t(K + 'days', 'The buyer sees: about {d}').replace('{d}', aboutDays(c.days))}</Text> : null}
    <Field label={$t(K + 'number', 'Number on the slip')} value={n} onChangeText={v => { setN(v); setSure(false); }} autoCapitalize="characters" maxLength={40} />
    {why === 'form' ? <Text style={[T.small, { color: C.danger }]}>{$t(K + 'wrong_form', "That doesn't look like a number of {c}.").replace('{c}', c!.name)}</Text> : null}
    <View style={line}><Btn small kind="ghost" title={$t(K + 'photo', 'Photo of the slip')} disabled={up} onPress={() => shoot('camera')} /><Btn small kind="ghost" title={$t(K + 'gallery', 'From the gallery')} disabled={up} onPress={() => shoot('gallery')} /><Btn small kind="ghost" title={$t(K + 'paste', 'Paste a message')} onPress={paste} /></View>
    {photo ? <Image source={{ uri: photo.uri }} style={{ width: '100%', height: 160, borderRadius: 14, marginTop: S.sm }} resizeMode="contain" accessibilityLabel={$t(K + 'slip', 'Photo of the slip')} /> : null}
    {found ? <View style={{ marginTop: S.sm }}>{say ? <Text style={T.small} accessibilityLiveRegion="polite">{say}</Text> : null}{choices(found).length ? <><View style={line}>{choices(found).map(x => <Chip key={x.number} label={x.number} active={clean(n) === x.number} onPress={() => take(x)} />)}</View></> : null}
      {proofs(found).length ? <Text style={[T.small, { marginTop: S.xs }]}>{$t(K + 'proofs', 'These are receipts or payments: {n}').replace('{n}', proofs(found).join(', '))}</Text> : null}</View> : null}
    {post ? <View style={line}><Chip label={$t(K + 'sure', 'I looked again, it is right')} active={sure} onPress={() => setSure(!sure)} /></View> : null}
    <Btn style={{ marginTop: S.sm }} title={d.state === 'picked_up' ? $t(K + 'save', 'Save') : $t(K + 'send', 'Sent')} disabled={busy || up || !!why} onPress={() => send({ company: co, number: clean(n), photo: photo?.url ?? null, sure })} /></Card>;
}

/** Where to take it, and the store's own days. */
export function ShopSendSetup({ route }: any) {
  const id: string = route?.params?.id ?? '', base = `/shop/stores/${encodeURIComponent(id)}`; type Days = { most: number; items: { id: string; name: string; own: boolean; town: [number, number]; state: [number, number]; india: [number, number] }[] };
  const [d, setD] = useState<Days | null>(null), [near, setNear] = useState<{ items: Counter[]; why?: string } | null>(null), [err, setErr] = useState<string | null>(null), [edit, setEdit] = useState<{ id: string; v: Record<string, string> } | null>(null), [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const load = useCallback(() => { setErr(null); call<Days>('GET', `${base}/send-days`).then(setD).catch(e => setErr(e?.message ?? 'Try again')); call<{ items: Counter[]; why?: string }>('GET', `${base}/counters`).then(setNear).catch((e: any) => setNear({ items: [], why: e?.message ?? 'Try again' })); }, [base]); useEffect(load, [load]);
  const title = $t(K + 'setup', 'Courier and post'); if (!d) return <Screen><Header title={title} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const FAR: ['town' | 'state' | 'india', string][] = [['town', $t(K + 'town', 'Same town')], ['state', $t(K + 'state', 'Same state')], ['india', $t(K + 'india', 'All India')]];
  const put = async (b: object) => { if (busy) return; setBusy(true); try { setD(await call<Days>('PUT', `${base}/send-days`, b)); setEdit(null); show($t(K + 'saved', 'Saved')); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const save = () => { const out: Record<string, number[]> = {}; for (const [k, name] of FAR) { const m = edit!.v[k].trim().match(/^(\d{1,2})(?:\s*(?:-|to)\s*(\d{1,2}))?$/); if (!m || +(m[2] ?? m[1]) > d.most || +m[1] > +(m[2] ?? m[1])) return show($t(K + 'bad_days', '{f}: for example 3 to 4, at most {n}').replace('{f}', name).replace('{n}', String(d.most)), 'err'); out[k] = [+m[1], +(m[2] ?? m[1])]; } void put({ company: edit!.id, ...out }); };
  return <Screen><Header title={title} sub={$t(K + 'setup_sub', 'How many days, and where to take it')} />
    {d.items.length ? d.items.map(x => <Card key={x.id} style={gap}><Text style={T.h3}>{x.name}</Text>
      {edit?.id === x.id ? <>{FAR.map(([k, name]) => <Field key={k} label={name} value={edit.v[k]} onChangeText={v => setEdit({ ...edit, v: { ...edit.v, [k]: v } })} maxLength={10} />)}<View style={line}><Btn small title={$t(K + 'save', 'Save')} disabled={busy} onPress={save} />{x.own ? <Btn small kind="ghost" title={$t(K + 'usual', 'Usual days')} disabled={busy} onPress={() => put({ company: x.id })} /> : null}<Btn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={() => setEdit(null)} /></View></>
        : <>{FAR.map(([k, name]) => <View key={k} style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: vsp(4) }}><Text style={T.body}>{name}</Text><Text style={T.body}>{aboutDays(x[k])}</Text></View>)}<Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'change', 'Change')} onPress={() => setEdit({ id: x.id, v: { town: x.town.join(' to '), state: x.state.join(' to '), india: x.india.join(' to ') } })} /></>}</Card>) : <Card style={gap}><Text style={T.body}>{$t(K + 'no_company', 'No company is open for your store yet. Ask LoopVib staff.')}</Text></Card>}
    <Card><Text style={T.h3}>{$t(K + 'offices', 'Post offices near you')}</Text><Text style={T.small}>{near?.why ?? $t(K + 'offices_note', 'Opening hours are not known. Call or look before you go.')}</Text>
      {near?.items.map(o => <Row key={o.name + o.pin} icon="pin" title={o.name} sub={`${far(o.metres)}, ${o.pin}`} right={<Btn small kind="ghost" title={$t(K + 'way', 'Way there')} onPress={() => openMapApp(o)} />} />)}{near && !near.items.length && !near.why ? <Text style={T.body}>{$t(K + 'no_office', 'None found on our list.')}</Text> : null}</Card>{toast}</Screen>;
}
