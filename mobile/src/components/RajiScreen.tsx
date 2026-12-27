// Show RAJI my screen (features.rajiScreen, OFF; server raji_trust.py). The person says yes each time. In a browser the screen they pick is shared with this page
// only; one picture of it goes to our server with each question, is read there and not kept. On a phone they pick a screenshot instead: the app cannot look at
// other apps. Nothing is taken by itself, and it ends on Stop, when the time is over and when the person leaves this page.
import React, { useEffect, useRef, useState } from 'react';
import { Platform, View } from 'react-native';
import * as Speech from 'expo-speech';
import { ApiError, call, online, useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { t as $t, useConfig } from '../lib/config';
import { confirm } from '../lib/dialog';
import { pickMany } from '../lib/media';
import { clock } from '../lib/rajiTalk';
import { sharingNow, shotSize, type Source } from '../lib/rajiTrust';
import { screenCapture } from '../lib/screenProtection';
import { Btn, Field } from './UI';
import { RajiSources } from './RajiSources';
import { Card, Text } from '../screens/rjiKit';
import { useSkyline } from '../theme/skylineHooks';
import { C, S, T } from '../theme/tokens';

type Answer = { say: string; sources?: Source[]; agree?: boolean; left?: number | null };
const K = 'app.components.RajiScreen.'; const WEB = Platform.OS === 'web';
const canShare = () => WEB && typeof (globalThis as any).navigator?.mediaDevices?.getDisplayMedia === 'function';

export function RajiScreen({ lang = 'en-IN', rate = 1, speak = true }: { lang?: string; rate?: number; speak?: boolean }) {
  const on = useConfig(x => ['rji', 'rjiChat', 'rajiScreen'].every(k => (x.cfg.features as any)[k] === true)); const shotOn = useConfig(x => (x.cfg.features as any).rajiScreenShot === true);      /* 28 Dec: the screenshot just taken is offered (phone only, OFF) */ const sky = useSkyline('glow'); const ink = sky?.c.ink ?? C.ink, soft = sky?.c.inkSoft ?? C.inkSoft;
  const stream = useRef<any>(null), video = useRef<any>(null), ses = useRef<{ id: string | null; until: number }>({ id: null, until: 0 }), turn = useRef(0);
  const [fresh, setFresh] = useState<{ uri: string; mime: string } | null>(null), [live, setLive] = useState(false), [since, setSince] = useState(0), [now, setNow] = useState(0), [muted, setMuted] = useState(false), [q, setQ] = useState(''), [busy, setBusy] = useState(false), [err, setErr] = useState(''), [a, setA] = useState<Answer | null>(null);
  const end = () => { turn.current++; const had = ses.current.id; ses.current = { id: null, until: 0 }; stream.current?.getTracks().forEach((t: any) => t.stop()); stream.current = null; video.current = null; Speech.stop(); if (had) call('POST', '/raji/screen/stop').catch(() => {}); };
  const stop = (why = '') => { end(); setLive(false); setBusy(false); setA(null); setQ(''); setFresh(null); setErr(why); };
  useEffect(() => {      // phone only: when the person takes a screenshot while sharing, the newest picture is offered; nothing is read until they press Ask
    if (!live || WEB || !shotOn) return; const mod = screenCapture(); if (!mod?.addScreenshotListener) return; let sub: any = null, gone = false;
    (async () => {
      try { const ML = require('expo-media-library'); const p = await ML.getPermissionsAsync().catch(() => null); if (!(p?.granted || (await ML.requestPermissionsAsync().catch(() => null))?.granted) || gone) return;
        sub = mod.addScreenshotListener(async () => { try { const r = await ML.getAssetsAsync({ first: 1, mediaType: 'photo', sortBy: 'creationTime' }); const x = r?.assets?.[0]; if (x?.uri && !gone) setFresh({ uri: x.uri, mime: 'image/png' }); } catch { /* the picker stays */ } });
      } catch { /* no library on this device: the picker stays */ } })();
    return () => { gone = true; sub?.remove(); };
  }, [live, shotOn]);
  useEffect(() => end, []);      // leaving the page ends it
  useEffect(() => { if (!on && live) stop(); }, [on]);      // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (!live) return; const i = setInterval(() => { const t = Date.now(); setNow(t); if (!sharingNow({ ...ses.current, alive: true }, t)) stop($t(K + 'over', 'Sharing has ended by itself. Start it again if you want.')); }, 1000); return () => clearInterval(i); }, [live]);      // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return null;
  const start = async () => {
    if (!(await confirm({ title: $t(K + 'ask', 'Show RAJI your screen?'), message: canShare() ? $t(K + 'ask_web', 'You choose which window RAJI may see. One picture of it goes to LoopVib with each question. Nothing is kept.') : $t(K + 'ask_phone', 'You pick a screenshot for each question. It is read by LoopVib and not kept.'), ok: $t(K + 'yes', 'Yes, show it') }))) return;
    const me = ++turn.current; setErr(''); setBusy(true); let s: any = null;
    try {
      if (canShare()) { s = await (globalThis as any).navigator.mediaDevices.getDisplayMedia({ video: true, audio: false }); const v = (globalThis as any).document.createElement('video'); v.muted = true; v.srcObject = s; await v.play(); video.current = v; stream.current = s; s.getVideoTracks()[0].onended = () => stop(); }
      const r = await call<{ id: string; until: number }>('POST', '/raji/screen/start', { yes: true });
      if (me !== turn.current) { s?.getTracks().forEach((t: any) => t.stop()); call('POST', '/raji/screen/stop').catch(() => {}); return; }      // left while it was starting
      ses.current = r; setSince(Date.now()); setNow(Date.now()); setLive(true);
    } catch (e: any) { s?.getTracks().forEach((t: any) => t.stop()); if (me !== turn.current) return; stream.current = null; video.current = null; if (e?.name !== 'NotAllowedError') setErr(e?.status ? e.message : $t(K + 'cannot', 'Your screen could not be shared. Please try again.')); }
    finally { if (me === turn.current) setBusy(false); } };
  const shot = async (): Promise<any | null> => {
    if (!WEB || !video.current) { const f = fresh ?? (await pickMany('gallery', { allow: 'images', max: 1 }))[0]; setFresh(null); if (!f) return null; return WEB ? await (await fetch(f.uri)).blob() : { name: 'screen', type: f.mime, bytes: () => new (require('expo-file-system').File)(f.uri).bytes() }; }
    const v = video.current, z = shotSize(v.videoWidth, v.videoHeight); if (!z) return null; const c = (globalThis as any).document.createElement('canvas'); c.width = z.w; c.height = z.h; c.getContext('2d').drawImage(v, 0, 0, z.w, z.h); return new Promise(ok => c.toBlob(ok, 'image/jpeg', 0.85)); };
  const send = async () => {
    const text = q.trim(); if (!text || busy) return; const me = ++turn.current, who = scope(); setBusy(true); setErr(''); setA(null); Speech.stop();
    const ctl = new AbortController(), wait = setTimeout(() => ctl.abort(), 60_000);
    try {
      const pic = await shot(); if (me !== turn.current) return; if (!pic) { setErr($t(K + 'nopic', 'RAJI has no picture of your screen yet. Please try again.')); return; }
      const body = new FormData(); body.append('text', text); body.append('id', ses.current.id ?? ''); if (WEB) body.append('file', pic, 'screen'); else body.append('file', pic);
      const { apiUrl, token } = useSession.getState(); const r = await fetch(apiUrl + '/raji/screen/ask', { method: 'POST', headers: { authorization: `Bearer ${token}` }, body, signal: ctl.signal }); const d = await r.json().catch(() => null);
      if (me !== turn.current || !same(who)) return; if (r.status === 409) { stop(d?.detail); return; } if (!r.ok || !d) throw new ApiError(r.status, typeof d?.detail === 'string' ? d.detail : $t(K + 'failed', 'That did not work. Please try again.'));
      setA(d); setQ(''); if (!muted && speak) Speech.speak(d.say, { language: lang, rate });
    } catch (e: any) { if (me === turn.current) setErr(e?.status ? e.message : $t(K + 'failed', 'That did not work. Please try again.')); } finally { clearTimeout(wait); if (me === turn.current) setBusy(false); } };
  return <Card>
    <Text style={[T.body, { color: ink, fontWeight: '800' }]}>{live ? $t(K + 'live', 'RAJI can see this screen') : $t(K + 'title', 'Show RAJI my screen')}</Text>
    <Text accessibilityLiveRegion={live ? 'none' : 'polite'} style={[T.small, { color: live ? C.pink : soft }]}>{live ? `● ${$t(K + 'for', 'Sharing for {t}').replace('{t}', clock(Math.max(0, Math.floor((now - since) / 1000))))} · ${$t(K + 'nothing', 'Nothing is saved')}` : $t(K + 'sub', 'Ask what to tap. RAJI looks only when you send a question, and it ends when you leave this page.')}</Text>
    {live ? <><Field label={$t(K + 'question', 'What do you want to know?')} value={q} onChangeText={setQ} maxLength={400} onSubmitEditing={send} returnKeyType="send" />
      {a ? <View accessibilityLiveRegion="polite" style={{ marginVertical: S.sm }}><Text style={[T.body, { color: ink }]}>{a.say}</Text><RajiSources items={a.sources} agree={a.agree} /></View> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}><Btn title={busy ? $t(K + 'looking', 'RAJI is looking…') : canShare() ? $t(K + 'send', 'Ask') : fresh ? $t(K + 'send_fresh', 'Ask about the screenshot you just took') : $t(K + 'send_phone', 'Pick a screenshot and ask')} disabled={busy || !q.trim() || !online()} onPress={send} />
        <Btn kind="danger" title={$t(K + 'stop', 'Stop sharing')} onPress={() => stop()} /><Btn kind="ghost" title={muted ? $t(K + 'unmute', 'Read answers aloud') : $t(K + 'mute', 'Mute')} onPress={() => { if (!muted) Speech.stop(); setMuted(!muted); }} /></View></>
      : <Btn kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={busy ? $t(K + 'starting', 'Starting…') : $t(K + 'start', 'Start')} disabled={busy || !online()} onPress={start} />}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.pink, marginTop: S.sm }]}>{err}</Text> : null}</Card>;
}
