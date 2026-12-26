// "Nearby chat" (features.nearbyMesh, OFF; owner yes 26 Dec 2026): phones in the same Wi-Fi or on one phone's hotspot chat with no internet at all. Two people show each other a code, and the two phones are joined (nearLink.ts);
// messages hop on through the phones that are joined (nearRules.ts). No server has a part in it, so nothing is kept: when the page closes, the messages are gone. A picture from another phone is shown only after a tap.
import React, { useEffect, useRef, useState } from 'react';
import { Image, Platform, Pressable, Text, useWindowDimensions, View } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import QRCode from 'react-native-qrcode-svg';
import { useSession } from '../lib/api';
import { t as $t } from '../lib/config';
import { buzz } from '../lib/comfort';
import { linkInk } from '../lib/linkInk';
import { clockIn, num } from '../lib/locale';
import { shownLang, useConfig } from '../lib/config';
import { pickMedia } from '../lib/media';
import { stayAwake } from '../lib/stayAwake';
import { Btn, Card, Field, Row } from '../components/UI';
import { Head, Note, Page, useDo, wrap } from '../ideas/kit';
import { C, R, S, T, vfs } from '../theme/tokens';
import { useMost } from './choice';
import { canLink, makeLink, type Link } from './nearLink';
import { Circle, WORDS, type Said } from './nearRules';
import { asText } from './smallCopy';

const K = 'app.engines.Near.'; type Step = '' | 'show' | 'scan' | 'reply' | 'back';      // show = my code; back = scan their answer; scan = their code first; reply = my answer
const web = Platform.OS === 'web', cam = () => { if (web) return null; try { return require('expo-camera'); } catch { return null; } };

const Cam: any = cam(), useCamPermission: () => [any, () => Promise<any>] = Cam ? Cam.useCameraPermissions : () => [null, async () => null];
function Scan({ onCode }: { onCode: (c: string) => void }) {
  const [perm, ask] = useCamPermission(), [text, setText] = useState(''), took = useRef(''); const { width } = useWindowDimensions();
  const got = (c: string) => { if (took.current === c) return; took.current = c; onCode(c); };
  return <View style={{ gap: S.sm }}>
    {Cam && perm?.granted ? <View style={{ height: Math.min(width - 64, 300), borderRadius: R.lg, overflow: 'hidden' }}><Cam.CameraView style={{ flex: 1 }} facing="back" barcodeScannerSettings={{ barcodeTypes: ['qr'] }} onBarcodeScanned={({ data }: any) => got(String(data))} /></View>
      : Cam ? <Btn icon="camera" title={$t(K + 'allow', 'Allow the camera to scan')} onPress={() => ask()} /> : null}
    <Field label={$t(K + 'paste', 'Or paste the code here')} value={text} onChangeText={setText} autoCapitalize="none" autoCorrect={false} maxLength={400} /><Btn small kind="ghost" title={$t(K + 'use', 'Use this code')} disabled={!text.trim()} onPress={() => { took.current = ''; got(text); }} /></View>;
}
function Code({ code, onCopied }: { code: string; onCopied: () => void }) {
  const { width } = useWindowDimensions(); return <View style={{ alignItems: 'center', gap: S.sm }}><View accessible accessibilityRole="image" accessibilityLabel={$t(K + 'code_a', 'Your code for the other phone')} style={{ padding: 14, backgroundColor: '#fff', borderRadius: R.lg }}><QRCode value={code} size={Math.min(width - 120, 260)} ecl="L" /></View>
    <Btn small kind="ghost" icon="copy" title={$t(K + 'copy', 'Copy the code')} onPress={() => { void Clipboard.setStringAsync(code).then(onCopied).catch(() => {}); }} /></View>;
}
function Bubble({ s, lang }: { s: Said; lang: string }) {
  const [open, setOpen] = useState(s.mine), [shape, setShape] = useState(1), ink = s.mine ? '#fff' : C.ink;
  return <View style={{ alignSelf: s.mine ? 'flex-end' : 'flex-start', maxWidth: '86%', borderRadius: R.lg, padding: 10, gap: 4, backgroundColor: s.mine ? C.violet : C.track }}>
    {!s.mine ? <Text style={[T.small, { fontWeight: '700', color: C.ink }]}>{s.name}</Text> : null}
    {s.text ? <Text selectable style={{ fontSize: vfs(16), color: ink }}>{s.text}</Text> : null}
    {s.pic ? open ? <Image accessible accessibilityLabel={$t(K + 'pic_a', 'A picture from {name}').replace('{name}', s.name)} source={{ uri: `data:image/jpeg;base64,${s.pic}` }} onLoad={e => { const n = e.nativeEvent.source; if (n?.width && n.height) setShape(Math.max(0.5, Math.min(2, n.width / n.height))); }} resizeMode="contain" style={{ width: 230, height: 230 / shape, borderRadius: R.md }} />
      : <Pressable accessibilityRole="button" onPress={() => setOpen(true)} style={{ minHeight: 48, justifyContent: 'center' }}><Text style={{ fontSize: vfs(15), fontWeight: '700', color: linkInk(), textDecorationLine: 'underline' }}>{$t(K + 'pic', 'Show the picture')}</Text></Pressable> : null}
    <Text style={[T.small, { color: ink, opacity: 0.8 }]}>{clockIn(lang, s.at)}{s.hops ? ` · ${$t(K + 'over', 'over {n} phones').replace('{n}', num(s.hops))}` : ''}</Text></View>;
}

export function NearChat() {
  const name = useSession(s => s.accounts.find(a => a.id === s.activeId)?.name) || $t(K + 'me', 'A friend'), hops = useMost('nearbyHops', 3), most = useMost('nearbyLinks', 4), kb = useMost('nearbyKb', 300), lang = useConfig(c => shownLang(c.cfg)) || 'en', { run, busy, toast, show } = useDo();
  const [, tick] = useState(0), set = useRef({ hops, kb }), circle = useRef<Circle | null>(null), links = useRef(new Map<string, Link>()), here = useRef(true), wait = useRef<Link | null>(null), [step, setStep] = useState<Step>(''), [code, setCode] = useState(''), [words, setWords] = useState(''); set.current = { hops, kb };
  const c = circle.current ?? (circle.current = new Circle(name, () => set.current, () => { if (here.current) tick(x => x + 1); })); c.name = name; const joined = [...c.links], full = joined.length >= most;
  const drop = () => { wait.current?.close(); wait.current = null; setStep(''); setCode(''); };
  useEffect(() => { here.current = true; return () => { here.current = false; wait.current?.close(); for (const l of [...links.current.values()]) l.close(); }; }, []);
  useEffect(() => { if (!joined.length && !step) return; stayAwake(true, 'near'); return () => { stayAwake(false, 'near'); }; }, [!joined.length && !step]);
  const start = (from?: string) => run(async () => {
    wait.current?.close(); wait.current = null; const key = String(Date.now());
    try { const l = await makeLink({ open: l => { if (!here.current) return l.close(); if (wait.current === l) wait.current = null; links.current.set(key, l); buzz(); setStep(''); setCode(''); c.join(key, l.send); show($t(K + 'joined', 'You are joined')); }, heard: r => c.hear(key, r), gone: () => { links.current.delete(key); c.leave(key); } }, from);
      if (!here.current) return l.close(); wait.current = l; setCode(l.code); setStep(from === undefined ? 'show' : 'reply');
    } catch (e: any) { setStep(from === undefined ? '' : 'scan'); show(e?.message === 'code' ? $t(K + 'wrong', 'This is not a code for the nearby chat. Scan the first code of the other phone.') : e?.message === 'wifi' ? $t(K + 'wifi', 'This phone is in no Wi-Fi. Go into the same Wi-Fi as your friend, or use the hotspot of one phone.') : $t(K + 'no', 'That did not work. Start again.'), 'err'); }
  });
  const answer = (x: string) => run(async () => { const ok = await wait.current?.answer(x).catch(() => false); if (!ok) return show($t(K + 'wrong2', 'This is not the answer to your code. Let your friend scan yours first.'), 'err'); show($t(K + 'joining', 'Joining…')); });
  const say = () => { if (c.write(words)) setWords(''); };
  const photo = () => run(async () => { const p = await pickMedia('gallery', 'images'); if (!p) return; for (const side of [960, 640, 420]) { const d = await asText(p.uri, p.width ?? 0, p.height ?? 0, side); if (!d) break; if (c.show(d.slice(d.indexOf(',') + 1))) return; } show($t(K + 'big', 'This picture could not be sent.'), 'err'); });
  if (!canLink()) return <Page title={$t(K + 'title', 'Nearby chat')}><Card><Note>{$t(K + 'cannot', 'This phone cannot do this.')}</Note></Card></Page>;
  return <Page title={$t(K + 'title', 'Nearby chat')} sub={$t(K + 'sub', 'With people next to you, without internet')} toast={toast}>
    <Card style={{ gap: S.sm }}>
      {joined.map(([k, l]) => <Row key={k} icon="users" title={l.name || $t(K + 'other', 'Another phone')} sub={$t(K + 'line', 'Joined with your phone')} right={<Btn small kind="ghost" title={$t(K + 'leave', 'Part')} onPress={() => links.current.get(k)?.close()} />} />)}
      {!step ? <>{!joined.length ? <Note>{$t(K + 'how', 'Both phones go into the same Wi-Fi, or into the hotspot of one phone. It needs no internet. Then one of you shows a code and the other scans it.')}</Note> : null}
        {full ? <Note>{$t(K + 'full', 'Your phone is joined with as many as it can hold. Others can join through your friends.')}</Note> : <View style={wrap}><Btn small icon="link" title={$t(K + 'mine', 'Show my code')} disabled={busy} onPress={() => start()} /><Btn small kind="ghost" icon="camera" title={$t(K + 'scan', 'Scan a code')} disabled={busy} onPress={() => setStep('scan')} /></View>}</> : null}
      {step === 'show' ? <><Head>{$t(K + 's1', '1. Let your friend scan this')}</Head><Code code={code} onCopied={() => show($t(K + 'copied', 'Copied'))} /><Btn title={$t(K + 's1b', 'Done, now scan the answer')} icon="camera" onPress={() => setStep('back')} /></> : null}
      {step === 'back' ? <><Head>{$t(K + 's2', '2. Scan the answer on your friend’s phone')}</Head><Scan key="back" onCode={answer} /></> : null}
      {step === 'scan' ? <><Head>{$t(K + 'r1', '1. Scan the code of your friend')}</Head><Scan key="scan" onCode={x => start(x)} /></> : null}
      {step === 'reply' ? <><Head>{$t(K + 'r2', '2. Now let your friend scan this')}</Head><Code code={code} onCopied={() => show($t(K + 'copied', 'Copied'))} /><Note>{$t(K + 'waiting', 'As soon as it is scanned, you are joined.')}</Note></> : null}
      {step ? <Btn small kind="ghost" title={$t(K + 'stop', 'Stop')} onPress={drop} /> : null}</Card>
    {joined.length || c.said.length ? <Card style={{ gap: S.sm }}>
      <View accessibilityLiveRegion="polite" style={{ gap: S.sm }}>{c.said.length ? c.said.slice(-80).map(s => <Bubble key={s.id} s={s} lang={lang} />) : <Note>{$t(K + 'empty', 'Say hello.')}</Note>}</View>
      {joined.length ? <><Field label={$t(K + 'write', 'Message')} value={words} onChangeText={setWords} maxLength={WORDS} multiline /><View style={wrap}><Btn small icon="send" title={$t(K + 'send', 'Send')} disabled={!words.trim()} onPress={say} />{kb > 0 ? <Btn small kind="ghost" icon="image" title={$t(K + 'photo', 'A picture')} disabled={busy} onPress={photo} /> : null}</View></>
        : <Note>{$t(K + 'alone', 'Nobody is joined any more.')}</Note>}</Card> : null}
    <Card style={{ gap: S.sm }}><Note>{$t(K + 'own', 'Messages go straight from phone to phone and are locked on the way. Everybody in the circle can read them, like in a group, and the names are what each phone says. Nothing goes to our servers.')}</Note>
      <Note>{$t(K + 'gone', 'Keep this page open. When you close it, you leave the circle and the messages are gone.')}</Note></Card>
  </Page>;
}
