// RAJI website helper (owner 16 Dec, sample 8; features.rjiSites, OFF): reads a page or fills boxes on a website from the admin's list. Every step is
// shown and "Stop now" is always there. The window is the person's own: RAJI types after their yes, and the website's button, sign-in and payment are theirs.
import { vsp } from '../theme/tokens';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Linking, Platform, View } from 'react-native';
import { MoModal } from '../lib/motion';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Screen, Header, Btn, Chip, Field, Row, Tag, ToggleRow, LoadState } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card, Text } from './rjiKit';
import { C, T } from '../theme/tokens';
import { call } from '../lib/api';
import { useConfig, t as $t } from '../lib/config';
import { useSkyline } from '../theme/skylineHooks';
import { fillScript, filledOf, mayOpen, type Box } from '../lib/rajiSites';
import { clockTime, dateTime } from '../lib/locale';

const K = 'app.screens.RjiSites.';
type Site = { host: string; name: string; read: boolean; fill: boolean };
type Step = { at: number; what: string; n?: number };
type Task = { id: string; host: string; path: string; title?: string; want: 'read' | 'fill'; state: string; why?: string; at: number; until?: number; filled?: number; left?: number; steps: Step[] };
type Home = { mine: boolean; sites: Site[]; perDay: number | null; used: number; tasks: Task[] };
type FieldRow = { name: string; label: string; kind: string; needed: boolean; mine: boolean };
type Opened = { task: Task; address: string; whole: boolean; orders: boolean; lines?: string[]; fits?: boolean; fields?: FieldRow[]; know?: { name: string; email: string; phone: string } };
type Going = { url: string; host: string; fill: Box[]; task: Task };

const stepWords = (s: Step): string => {
  const n = String(s.n ?? 0);
  switch (s.what) {
    case 'open': return $t(K + 'st_open', 'Opened the page');
    case 'read': return $t(K + 'st_read', 'Read the page');
    case 'form': return $t(K + 'st_form', 'Found {n} boxes it may fill').replace('{n}', n);
    case 'yes': return $t(K + 'st_yes', 'You said yes to {n} boxes').replace('{n}', n);
    case 'hand': return $t(K + 'st_hand', 'Opened the website on your phone');
    case 'filled': return $t(K + 'st_filled', 'Filled {n} boxes. Nothing was sent.').replace('{n}', n);
    case 'stopped': return $t(K + 'st_stopped', 'Stopped');
    case 'failed': return $t(K + 'st_failed', 'Did not work');
    default: return $t(K + 'st_done', 'Finished');
  }
};
const firstValue = (f: FieldRow, know: Opened['know']): string => {
  const w = `${f.name} ${f.label}`.toLowerCase(); if (!know) return '';
  if (f.kind === 'email' || /e-?mail/.test(w)) return know.email;
  if (f.kind === 'tel' || /phone|mobile/.test(w)) return know.phone;
  return /\b(your|full|first)?[ _-]?name\b/.test(w) && !/company|user|shop|father|mother|school/.test(w) ? know.name : '';
};

/** The website itself, in a window of the person. Filled once, when it has loaded the first time. */
function SiteWindow({ go, onClose, onFilled }: { go: Going; onClose: () => void; onFilled: (n: number) => void }) {
  const sky = useSkyline('glow'); const web = useRef<any>(null); const typed = useRef(false); const [n, setN] = useState<number | null>(null); const [away, setAway] = useState<string | null>(null); const [bad, setBad] = useState(false);
  const { WebView } = require('react-native-webview');
  const ink = sky?.c.ink ?? C.ink;
  return <MoModal visible typed animationType="slide" onRequestClose={onClose}><SafeAreaView style={{ flex: 1, backgroundColor: sky?.c.bg ?? C.bg }}>
    <View style={{ padding: vsp(12), gap: 8 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><Text style={[T.h3, { color: ink, flex: 1 }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{go.host}</Text>
        <Btn small kind={n === null ? 'danger' : 'ghost'} title={n === null ? $t(K + 'stop', 'Stop now') : $t(K + 'close', 'Close')} onPress={onClose} /></View>
      <Text style={[T.small, { color: ink }]} accessibilityLiveRegion="polite">{bad ? $t(K + 'noload', 'The website did not open. Close this and try again.') : n === null ? $t(K + 'typing', 'RAJI is filling the boxes…')
        : $t(K + 'yours', '{n} of {m} boxes are filled. Check them. You press the button on the website yourself, also for sign-in, codes and payment.').replace('{n}', String(n)).replace('{m}', String(go.fill.length))}</Text>
      {away ? <Btn small kind="ghost" title={$t(K + 'away', 'Go on in my browser')} onPress={() => { Linking.openURL(away).catch(() => {}); }} /> : null}
    </View>
    <WebView ref={web} source={{ uri: go.url }} originWhitelist={['https://*']} incognito thirdPartyCookiesEnabled={false} sharedCookiesEnabled={false} allowFileAccess={false} allowFileAccessFromFileURLs={false} allowUniversalAccessFromFileURLs={false}
      setSupportMultipleWindows={false} allowsLinkPreview={false} mixedContentMode="never" geolocationEnabled={false} javaScriptEnabled style={{ flex: 1 }}
      onShouldStartLoadWithRequest={(r: { url: string; isTopFrame?: boolean }) => { const ok = mayOpen(r.url, go.host, r.isTopFrame !== false); if (!ok && /^https:\/\//i.test(r.url)) setAway(r.url); return ok; }}
      onError={() => { if (!typed.current) setBad(true); }}
      onLoadEnd={(e: { nativeEvent: { url: string } }) => { if (typed.current || bad || !mayOpen(e.nativeEvent.url, go.host) || e.nativeEvent.url === 'about:blank') return; typed.current = true; web.current?.injectJavaScript(fillScript(go.host, go.fill)); }}
      onMessage={(e: { nativeEvent: { data: string } }) => { if (!typed.current || n !== null) return; const x = filledOf(e.nativeEvent.data, go.fill.length); if (x !== null) { setN(x); onFilled(x); } }} />
  </SafeAreaView></MoModal>;
}

export function RjiSites({ route }: any) {
  const on = useConfig(x => { const f = x.cfg.features as any; return f.rji === true && f.rjiIntegrations === true && f.rjiSites === true; });
  const sky = useSkyline('glow'); const ink = sky?.c.ink ?? C.ink; const soft = sky?.c.inkSoft ?? C.inkSoft; const accent = sky?.c.accent ?? C.violet; const surface = sky?.c.surface ?? C.surface;
  const [h, setH] = useState<Home | null>(null); const [err, setErr] = useState<string | null>(null); const [bad, setBad] = useState<string | null>(null);
  const [url, setUrl] = useState(String(route?.params?.url ?? '')); const [want, setWant] = useState<'read' | 'fill'>('read'); const [ask, setAsk] = useState(''); const [busy, setBusy] = useState(false);
  const [got, setGot] = useState<Opened | null>(null); const [vals, setVals] = useState<Record<string, string>>({}); const [agreed, setAgreed] = useState<Record<string, string> | null>(null); const [go, setGo] = useState<Going | null>(null);
  const turn = useRef(0);      // Stop now: an answer that comes after it is not shown
  const load = useCallback(() => call<Home>('GET', '/rji/sites').then(r => { setH(r); setErr(null); }).catch(e => setErr(e?.message ?? $t(K + 'noread', 'Could not load'))), []);
  useEffect(() => { if (on) load(); }, [on, load]);
  if (!on) return <Screen><Header title={$t(K + 'title', 'Help with websites')} /><OffNote text={$t('app.screens.RjiMore.off', 'This is not available right now.')} of={['rji', 'rjiIntegrations', 'rjiSites']} /></Screen>;
  const phone = Platform.OS !== 'web';
  const run = async (fn: () => Promise<void>) => { setBusy(true); setBad(null); try { await fn(); } catch (e: any) { setBad(e?.message ?? $t(K + 'nodo', 'That did not work')); } finally { setBusy(false); load(); } };
  const mine = (v: boolean) => run(async () => { await call('PUT', '/rji/settings', { switches: { sites: v } }); });
  const clear = () => { setGot(null); setVals({}); setAgreed(null); };
  const open = () => { const me = ++turn.current; clear(); run(async () => {
    const r = await call<Opened>('POST', '/rji/sites/open', { url: url.trim(), want, ask: ask.trim() }); if (me !== turn.current) return;
    setGot(r); setVals(Object.fromEntries((r.fields ?? []).filter(f => f.mine).map(f => [f.name, firstValue(f, r.know)]))); }); };
  const stop = (id?: string) => { turn.current++; setGo(null); clear(); setBusy(false);
    const tid = id ?? h?.tasks.find(t => ['reading', 'ready', 'yes', 'handed'].includes(t.state))?.id;
    if (tid) call('POST', `/rji/sites/${tid}/stop`).catch(e => setBad(e?.message ?? $t(K + 'nodo', 'That did not work'))).finally(load);
    else call<Home>('GET', '/rji/sites').then(r => { const t = r.tasks.find(x => x.state === 'reading'); return t ? call('POST', `/rji/sites/${t.id}/stop`) : null; }).catch(() => {}).finally(load); };
  const filled = (v: Record<string, string>) => Object.fromEntries(Object.entries(v).filter(([, x]) => x.trim()));
  const yes = () => run(async () => { if (!got) return; const v = filled(vals); const r = await call<{ task: Task }>('POST', `/rji/sites/${got.task.id}/yes`, { values: v }); setAgreed(v); setGot({ ...got, task: r.task }); });
  const fill = () => run(async () => { if (!got || !agreed) return; const me = turn.current; const r = await call<Going>('POST', `/rji/sites/${got.task.id}/go`, { values: agreed }); if (me === turn.current) setGo(r); });
  const site = (s: Site) => { setUrl(`https://${s.host}/`); if (!s.read || (want === 'fill' && !s.fill)) setWant(s.read ? 'read' : 'fill'); };
  const label = (name: string) => got?.fields?.find(f => f.name === name)?.label ?? name;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t(K + 'title', 'Help with websites')} sub={$t(K + 'sub', 'RAJI reads a page or fills boxes for you. You sign in, send and pay yourself.')} />
    <LoadState loading={!h && !err} err={err} onRetry={() => { setErr(null); load(); }} />
    {h ? <>
      <Card><ToggleRow label={$t(K + 'mine', 'RAJI may help me with websites')} value={h.mine} onChange={mine} /></Card>
      {h.mine && !h.sites.length ? <Card><Text style={[T.body, { color: ink }]}>{$t(K + 'none', 'No website is on the list yet.')}</Text></Card> : null}
      {h.mine && h.sites.length ? <Card>
        <Text style={[T.small, { color: soft }]}>{$t(K + 'which', 'Websites RAJI may open')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6, marginBottom: 10 }}>{h.sites.map(s => <Chip key={s.host} label={s.name} active={url.includes(`//${s.host}`)} color={accent} onPress={() => site(s)} />)}</View>
        <Field label={$t(K + 'page', 'Page address')} value={url} onChangeText={setUrl} autoCapitalize="none" autoCorrect={false} keyboardType="url" placeholder={$t("app.screens.RjiSites.https", "https://")} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}><Chip label={$t(K + 'read', 'Read the page')} active={want === 'read'} color={accent} onPress={() => { setWant('read'); clear(); }} />
          <Chip label={$t(K + 'fill', 'Fill a form')} active={want === 'fill'} color={accent} onPress={() => { setWant('fill'); clear(); }} /></View>
        {want === 'read' ? <Field label={$t(K + 'ask', 'What do you want to know? (optional)')} value={ask} onChangeText={setAsk} maxLength={200} /> : null}
        {want === 'fill' && !phone ? <Text style={[T.small, { color: ink }]}>{$t(K + 'phoneonly', 'Filling a form works in the phone app.')}</Text>
          : busy && !got ? <Btn title={$t(K + 'stop', 'Stop now')} kind="danger" onPress={() => stop()} />
          : <Btn title={want === 'read' ? $t(K + 'read', 'Read the page') : $t(K + 'find', 'Find the boxes')} disabled={busy || url.trim().length < 4} onPress={open} />}
        {h.perDay ? <Text style={[T.small, { color: soft, marginTop: 8 }]}>{$t(K + 'today', '{n} of {m} pages used today').replace('{n}', String(h.used)).replace('{m}', String(h.perDay))}</Text> : null}
      </Card> : null}
      {bad ? <Card><Text style={[T.body, { color: C.danger }]} accessibilityRole="alert">{bad}</Text></Card> : null}
      {got?.orders ? <Card><Text style={[T.small, { color: ink }]}>{$t(K + 'orders', 'This page has words that try to give RAJI orders. RAJI did not follow them.')}</Text></Card> : null}
      {got?.lines ? <Card><Text style={[T.h3, { color: ink }]}>{got.task.title}</Text>
        {got.fits ? null : <Text style={[T.small, { color: soft, marginTop: 4 }]}>{$t(K + 'nofit', 'RAJI did not find your answer. The page starts like this:')}</Text>}
        {got.lines.length ? got.lines.map((l, i) => <Text key={i} style={[T.body, { color: ink, marginTop: 8 }]}>{l}</Text>) : <Text style={[T.body, { color: ink, marginTop: 8 }]}>{$t(K + 'empty', 'There are no words on this page that RAJI can read.')}</Text>}
        <Text style={[T.small, { color: soft, marginTop: 10 }]}>{$t(K + 'from', 'Lines from {u}').replace('{u}', got.address)}{got.whole ? '' : ` ${$t(K + 'part', 'Only the first part was read.')}`}</Text>
        <Btn small kind="ghost" title={$t(K + 'see', 'Open the page')} style={{ marginTop: 8 }} onPress={() => { Linking.openURL(got.address).catch(() => {}); }} /></Card> : null}
      {got?.fields && !agreed ? <Card><Text style={[T.h3, { color: ink, marginBottom: 8 }]}>{got.task.title}</Text>
        {got.fields.filter(f => f.mine).map(f => <Field key={f.name} label={f.needed ? `${f.label} *` : f.label} value={vals[f.name] ?? ''} multiline={f.kind === 'textarea'} maxLength={1000} onChangeText={x => setVals(v => ({ ...v, [f.name]: x }))} />)}
        {got.fields.some(f => !f.mine) ? <Text style={[T.small, { color: soft, marginVertical: 8 }]}>{$t(K + 'alone', 'You fill these yourself: {x}').replace('{x}', got.fields.filter(f => !f.mine).map(f => f.label).join(', '))}</Text> : null}
        <Btn title={$t(K + 'check', 'Check what RAJI will fill')} disabled={busy || !Object.keys(filled(vals)).length} onPress={yes} /><View style={{ height: 8 }} /><Btn kind="danger" title={$t(K + 'stop', 'Stop now')} onPress={() => stop(got.task.id)} /></Card> : null}
      {got && agreed ? <Card><Text style={[T.h3, { color: ink }]}>{$t(K + 'sure', 'RAJI fills this on {h}').replace('{h}', got.task.host)}</Text>
        {Object.entries(agreed).map(([k, x]) => <View key={k} style={{ marginTop: 8 }}><Text style={[T.small, { color: soft }]}>{label(k)}</Text><Text style={[T.body, { color: ink }]}>{x}</Text></View>)}
        <Text style={[T.small, { color: soft, marginVertical: 10 }]}>{got.task.until ? $t(K + 'until', 'Your yes counts once, until {t}.').replace('{t}', clockTime(new Date(got.task.until))) : ''}</Text>
        <Btn title={$t(K + 'yes', 'Yes, fill these boxes')} disabled={busy} onPress={fill} /><View style={{ height: 8 }} /><Btn kind="danger" title={$t(K + 'stop', 'Stop now')} onPress={() => stop(got.task.id)} /></Card> : null}
      {h.tasks.length ? <Card><Text style={[T.h3, { color: ink }]}>{$t(K + 'before', 'What RAJI did')}</Text>
        {h.tasks.slice(0, 10).map(t => <View key={t.id} style={{ marginTop: 12 }}><Row title={t.title ?? t.host} sub={`${t.host} · ${dateTime(new Date(t.at), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })}`}
          right={['reading', 'ready', 'yes', 'handed'].includes(t.state) ? <Chip label={$t(K + 'stop', 'Stop now')} color={accent} onPress={() => stop(t.id)} /> : <Tag label={t.state === 'done' ? $t(K + 'st_done', 'Finished') : t.state === 'stopped' ? $t(K + 'st_stopped', 'Stopped') : $t(K + 'st_failed', 'Did not work')} color={soft} bg={surface} />} />
          {t.steps.filter(s => !['done', 'stopped', 'failed'].includes(s.what)).map((s, i) => <Text key={i} style={[T.small, { color: soft }]}>{stepWords(s)}</Text>)}
          {t.why ? <Text style={[T.small, { color: ink }]}>{t.why}</Text> : null}</View>)}
        <Btn small kind="ghost" title={$t(K + 'clear', 'Clear this list')} style={{ marginTop: 12 }} onPress={() => run(async () => { clear(); await call('DELETE', '/rji/sites'); })} /></Card> : null}
    </> : null}
  </Screen>
    {go ? <SiteWindow go={go} onFilled={n => { call('POST', `/rji/sites/${go.task.id}/done`, { filled: n, left: go.fill.length - n }).catch(() => {}).finally(load); clear(); }} onClose={() => { stop(go.task.id); }} /> : null}
  </View>;
}
