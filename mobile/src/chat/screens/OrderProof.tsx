// Packing photos of a chat order (server: backend/app/shop_proof.py; switch orderProof, OFF). The shop checks, photographs and tells the buyer in one tap;
// the buyer says if it is right, in the chat or here. Both see every step with its time.
import { vsp } from '../../theme/tokens';
import React, { useCallback, useEffect, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { CBtn, CCard, CChip, CHeader, CInput, CScreen, CToggleRow, ct, useCToast } from '../ui';
import { CC } from '../theme';
import { useMediaViewer } from '../media';
import { pickMany } from '../../lib/media';
import { mediaUri } from '../../lib/mediaUri';
import { S } from '../../theme/tokens';
import { call } from '../../lib/api';
import { t as $t, useConfig } from '../../lib/config';
import { uploadMedia } from '../../lib/uploads';
import { lastPhotos, nextStage, type Proof, type Stage } from '../../lib/orderProofRules';
import { dateTime } from '../../lib/locale';

const useProofOn = () => useConfig(x => (x.cfg.features as any).orderProof === true);
const failed = (e: any) => e?.message ?? $t('app.chat.BizShopKeep.failed', 'That didn’t work. Try again.');
const timeOf = (ms: number) => dateTime(new Date(ms), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' });
const stageWord = (s: Stage) => ({ before: $t('app.chat.Proof.before', 'Before packing'), packed: $t('app.chat.Proof.packed', 'Packed and closed'), pickup: $t('app.chat.Proof.pickup', 'Picked up'), delivered: $t('app.chat.Proof.delivered', 'At the door') })[s];
const checkWord = (c: string) => ({ product: $t('app.chat.Proof.c_product', 'Right product and size'), number: $t('app.chat.Proof.c_number', 'Right number'), undamaged: $t('app.chat.Proof.c_undamaged', 'Not damaged, the date is good'),
  inside: $t('app.chat.Proof.c_inside', 'Everything is inside'), sealed: $t('app.chat.Proof.c_sealed', 'Closed and sealed'), label: $t('app.chat.Proof.c_label', 'The label is on it') } as Record<string, string>)[c] ?? c;

function Photos({ urls, word, size = 84 }: { urls: (string | null)[]; word: string; size?: number }) {
  const { open, viewer } = useMediaViewer('hush'); const box = { width: size, height: size, borderRadius: 12 };
  return <><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{urls.map((u, i) => u
    ? <Pressable key={i} accessibilityRole="imagebutton" accessibilityLabel={$t('app.chat.Proof.photo', '{step}, photo {n}').replace('{step}', word).replace('{n}', String(i + 1))} onPress={() => open({ uri: mediaUri(u) ?? u, kind: 'image' } as any)}><Image source={{ uri: mediaUri(u) ?? u }} style={box} /></Pressable>
    : <View key={i} style={[box, { backgroundColor: CC.line, alignItems: 'center', justifyContent: 'center', padding: vsp(6) }]}><Text style={[ct.small, { textAlign: 'center' }]}>{$t('app.chat.Proof.checking', 'Being checked')}</Text></View>)}</View>{viewer}</>;
}

/** The buyer's answer: right, or not right and why. */
function Answer({ p, done, show }: { p: Proof; done: (p: Proof) => void; show: (m: string, err?: boolean) => void }) {
  const [no, setNo] = useState(false); const [text, setText] = useState(''); const [busy, setBusy] = useState(false);
  const send = async (right: boolean) => { if (busy) return; setBusy(true); try { done(await call<Proof>('POST', `/biz-orders/${p.orderId}/proof/answer`, { right, text: right ? '' : text.trim() })); setNo(false); } catch (e) { show(failed(e), true); } setBusy(false); };
  if (!p.canAnswer || p.answer) return p.answer ? <Text style={[ct.small, { color: CC.ink }]}>{p.answer.right ? (p.role === 'buyer' ? $t('app.chat.Proof.you_right', 'You said it is right') : $t('app.chat.Proof.said_right', 'The buyer says it is right')) : `${p.role === 'buyer' ? $t('app.chat.Proof.you_wrong', 'You said it is not right') : $t('app.chat.Proof.said_wrong', 'The buyer says it is not right')}: ${p.answer.text}`}</Text> : null;
  return <View style={{ gap: S.sm }}><Text style={ct.h3}>{$t('app.chat.Proof.is_right', 'Is this right?')}</Text>
    {no ? <CInput label={$t('app.chat.Proof.why', 'What is not right?')} value={text} maxLength={300} multiline onChangeText={setText} /> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      {no ? <><CBtn small title={$t('app.chat.Proof.send', 'Send')} disabled={busy || !text.trim()} onPress={() => send(false)} /><CBtn small kind="ghost" title={$t('app.chat.BizCatalogue.cancel', 'Cancel')} onPress={() => setNo(false)} /></>
        : <><CBtn small kind="ghost" title={$t('app.chat.Proof.not_right', 'Not right')} disabled={busy} onPress={() => setNo(true)} /><CBtn small title={$t('app.chat.Proof.right', 'Right')} disabled={busy} onPress={() => send(true)} /></>}</View></View>;
}

/** Under the newest message of an order in the chat: the last photos and the buyer's answer, or the shop's way to add them. */
export function ProofStrip({ oid, me, show }: { oid: string; me: boolean; show: (m: string, err?: boolean) => void }) {
  const on = useProofOn(); const nav = useNavigation<any>(); const [p, setP] = useState<Proof | null>(null);
  const load = useCallback(() => { if (on) call<Proof>('GET', `/biz-orders/${oid}/proof`).then(setP).catch(() => setP(null)); }, [on, oid]);
  useEffect(() => { load(); return nav.addListener('focus', load); }, [load, nav]);
  if (!on || !p || (!p.steps.length && !p.canAdd.length)) return null;
  const shown = lastPhotos(p);
  return <CCard style={{ gap: S.sm, marginTop: S.xs, alignSelf: me ? 'flex-end' : 'flex-start', width: 280, maxWidth: '100%' }}>
    {shown.map(s => <View key={s.stage} style={{ gap: 4 }}><Text style={ct.small}>{stageWord(s.stage)}</Text><Photos urls={s.photos} word={stageWord(s.stage)} size={72} /></View>)}
    <Answer p={p} done={setP} show={show} />
    <View style={{ flexDirection: 'row' }}><CChip icon="camera" label={p.canAdd.length ? $t('app.chat.Proof.open_shop', 'Packing photos') : $t('app.chat.Proof.open', 'All photos')} onPress={() => nav.navigate('OrderProof', { id: oid })} /></View>
  </CCard>;
}

/** The whole record of one order; for the shop also the next step. */
export function OrderProof({ route }: any) {
  const id = String(route?.params?.id ?? ''); const { toast, show } = useCToast(); const [p, setP] = useState<Proof | null>(null); const [no, setNo] = useState<string | null>(null);
  const [stage, setStage] = useState<Stage | null>(null); const [ticks, setTicks] = useState<string[]>([]); const [pics, setPics] = useState<{ uri: string; url: string }[]>([]); const [busy, setBusy] = useState(false);
  const take = useCallback((x: Proof) => { setP(x); setStage(nextStage(x)); setTicks([]); setPics([]); }, []);
  const load = useCallback(() => { setNo(null); call<Proof>('GET', `/biz-orders/${encodeURIComponent(id)}/proof`).then(take).catch(e => setNo(failed(e))); }, [id, take]);
  useEffect(load, [load]);
  const run = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), true); } setBusy(false); };
  const add = (from: 'camera' | 'gallery') => run(async () => { for (const m of await pickMany(from, { allow: 'images', max: 4 - pics.length })) { const url = (await uploadMedia(m.uri, m.mime, m.name)).url; setPics(x => [...x, { uri: m.uri, url }]); } });
  const send = () => run(async () => { take(await call<Proof>('POST', `/biz-orders/${encodeURIComponent(id)}/proof`, { stage, photos: pics.map(x => x.url), checks: ticks })); show(stage === 'packed' ? $t('app.chat.Proof.sent', 'Sent to the buyer’s chat') : $t('app.chat.BizChatTools.saved', 'Saved')); });
  const need = stage ? p?.checks[stage] ?? [] : [];
  return <View style={{ flex: 1 }}><CScreen><CHeader title={$t('app.chat.Proof.title', 'Photos of this order')} sub={$t('app.chat.Proof.sub', 'Only the buyer and the shop see them')} />
    {!p ? <><Text style={ct.small}>{no ?? $t('app.chat.BizChatTools.loading', 'Loading…')}</Text>{no ? <CBtn small kind="ghost" title={$t('app.chat.BizInbox.retry', 'Try again')} onPress={load} /> : null}</> : null}
    {p && stage ? <CCard style={{ gap: S.sm, marginBottom: S.md }}>
      {p.canAdd.length > 1 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{p.canAdd.map(s => <CChip key={s} label={stageWord(s)} active={s === stage} onPress={() => { setStage(s); setTicks([]); setPics([]); }} />)}</View> : <Text style={ct.h3}>{stageWord(stage)}</Text>}
      {need.map(c => <CToggleRow key={c} label={checkWord(c)} value={ticks.includes(c)} onChange={v => setTicks(x => v ? [...x, c] : x.filter(y => y !== c))} />)}
      {pics.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{pics.map((x, i) => <Pressable key={x.url} accessibilityRole="button" accessibilityLabel={$t('app.chat.Proof.remove', 'Remove photo {n}').replace('{n}', String(i + 1))} onPress={() => setPics(a => a.filter(y => y !== x))}><Image source={{ uri: x.uri }} style={{ width: 84, height: 84, borderRadius: 12 }} /></Pressable>)}</View> : null}
      {pics.length ? <Text style={ct.small}>{$t('app.chat.Proof.tap_remove', 'Tap a photo to take it out')}</Text> : null}
      {pics.length < 4 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><CBtn small kind="ghost" icon="camera" title={$t('app.chat.Proof.take', 'Take a photo')} disabled={busy} onPress={() => add('camera')} /><CBtn small kind="ghost" title={$t('app.chat.Proof.choose', 'Choose photos')} disabled={busy} onPress={() => add('gallery')} /></View> : null}
      <CBtn title={stage === 'packed' ? $t('app.chat.Proof.send_chat', 'Send to the buyer’s chat') : $t('app.chat.BizChatTools.save', 'Save')} disabled={busy || !pics.length || ticks.length < need.length} onPress={send} />
    </CCard> : null}
    {p && !p.steps.length && !stage ? <Text style={ct.small}>{p.role === 'shop' && p.status === 'new' ? $t('app.chat.Proof.accept_first', 'Accept the order first. Then add the photos here.') : $t('app.chat.Proof.none', 'No photos yet.')}</Text> : null}
    {p?.steps.map((s, i) => <CCard key={i} style={{ gap: S.sm, marginBottom: S.sm }}><View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm }}><Text style={[ct.h3, { flex: 1 }]}>{stageWord(s.stage)}</Text><Text style={ct.small}>{timeOf(s.at)}</Text></View>
      {s.checks.length ? <Text style={ct.small}>{s.checks.map(checkWord).join(', ')}</Text> : null}<Photos urls={s.photos} word={stageWord(s.stage)} /></CCard>)}
    {p ? <Answer p={p} done={take} show={show} /> : null}
  </CScreen>{toast}</View>;
}
