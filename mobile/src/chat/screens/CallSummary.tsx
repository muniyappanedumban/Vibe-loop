// Call summaries (owner, 15 Dec; callSummaryShare, OFF; API backend/app/call_summary.py): the list, and one summary with its ways out: a chat, PDF, Word, a picture, a link.
// Opened with {id} after a call, or without one from the call history. Only people who said yes on that call have it.
import { t as $t } from '../../lib/config';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Platform, Share, Text, View, useWindowDimensions } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { call } from '../../lib/api';
import { siteBase } from '../../lib/links';
import { asMessages, day, summaryCard, todoLine, type CallSummary as Sum } from '../../lib/callSummary';
import { CARD_W, cardPixels } from '../../lib/recipeCard';
import { LOOKS } from '../../lib/designKinds';
import { asFileName, saveFile, savePng } from '../../lib/savePng';
import { DesignSheet, type SheetRef } from '../../components/DesignSheet';
import { CBtn, CCard, CHeader, CNotReady, CRow, CScreen, ct, useCToast } from '../ui';
import { chat, useChat } from '../useChat';
import { useVaultView } from '../vault';
import { shownChat } from '../../lib/vaultRules';

const K = 'app.chat.CallSummary.';
const words = () => ({ said: $t(K + 'said', 'What was said'), todo: $t(K + 'todo', 'To do'), note: $t(K + 'note', 'Made by RAJI. A summary can have mistakes.') });

export function CallSummary({ navigation, route }: any) { return route?.params?.id ? <One key={route.params.id} id={route.params.id} navigation={navigation} /> : <List navigation={navigation} />; }

function List({ navigation }: any) {
  const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState('');
  const load = () => call<{ items: any[] }>('GET', '/me/call-summaries').then(r => { setRows(r.items); setErr(''); }).catch(e => setErr(e.message));
  useEffect(() => navigation.addListener?.('focus', load) ?? (load(), undefined), [navigation]); useEffect(() => { load(); }, []);
  return <CScreen><CHeader title={$t(K + 'title', 'Call summaries')} sub={$t(K + 'list_sub', 'Calls where everybody said yes to a summary')} />
    {err ? <><CNotReady what={$t(K + 'not_loaded', 'Summaries could not be loaded')} why={err} /><CBtn small kind="ghost" title={$t(K + 'again', 'Try again')} onPress={load} /></> : null}
    {rows?.length ? <CCard>{rows.map(r => <CRow key={r.id} icon={r.media === 'video' ? 'video' : 'phone'} title={r.title} sub={`${day(r.at)} · ${r.first}`} onPress={() => navigation.navigate('CallSummary', { id: r.id })} />)}</CCard>
      : rows ? <Text style={ct.small}>{$t(K + 'none', 'No summaries yet.')}</Text> : null}</CScreen>;
}

function One({ id, navigation }: any) {
  const [s, setS] = useState<Sum | null>(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false); const [pick, setPick] = useState(false); const [url, setUrl] = useState(''); const { toast, show } = useCToast();
  const sheet = useRef<SheetRef>(null); const { width } = useWindowDimensions(); const vault = useVaultView(); const convs = useChat(x => x.convs); const w = words();
  const load = () => call<Sum>('GET', `/me/call-summaries/${id}`).then(r => { setS(r); setErr(''); }).catch(e => setErr(e?.status === 404 ? $t(K + 'gone', 'This summary is not there any more.') : e.message));
  useEffect(() => { load(); chat.ensure(); }, [id]);
  const card = useMemo(() => s && summaryCard(s, w, LOOKS[0]), [s]);
  const run = async (f: () => Promise<any>) => { if (busy) return; setBusy(true); try { await f(); } catch (e: any) { show(e?.message ?? $t(K + 'failed', 'That did not work. Please try again.'), true); } finally { setBusy(false); } };
  if (!s || !card) return <CScreen><CHeader title={$t(K + 'one', 'Call summary')} />{err ? <CNotReady what={$t(K + 'one', 'Call summary')} why={err} /> : null}</CScreen>;
  const name = asFileName(s.title, 'call-summary'); const can = (x: Sum['ways'][number]) => s.ways.includes(x); const saved = (ok: boolean) => { if (ok) show($t(K + 'saved', 'Saved')); };
  const file = (f: 'pdf' | 'docx') => run(async () => { const r = await call<{ file: string; ext: string; mime: string }>('GET', `/me/call-summaries/${id}/file/${f}`, undefined, 30000); saved(await saveFile(r.file, name, r.ext, r.mime)); });
  const png = () => run(async () => { const p = cardPixels(card.h); saved(await savePng((await sheet.current!.png(p.width, p.height)).replace(/\s/g, ''), name)); });
  const link = () => run(async () => { const r = await call<{ path: string }>('POST', `/me/call-summaries/${id}/link`); setUrl(siteBase() + r.path); await load(); });
  const endLink = () => run(async () => { await call('DELETE', `/me/call-summaries/${id}/link`); setUrl(''); await load(); show($t(K + 'ended', 'The link is closed')); });
  const send = (c: any) => run(async () => { for (const t of asMessages(s, w)) await chat.sendWords(c.id, t); setPick(false); show(`${$t(K + 'sent', 'Sent to')} ${c.title}`); });
  const row = { flexDirection: 'row', flexWrap: 'wrap', gap: 8 } as const;
  return <View style={{ flex: 1 }}><CScreen>
    <CHeader title={s.title} sub={`${day(s.at)} · ${s.people.join(', ')}`} />
    <CCard style={{ padding: 0, overflow: 'hidden', alignSelf: 'center', marginBottom: 12 }}><View accessible accessibilityLabel={[s.title, ...s.points, ...s.todos.map(todoLine)].join('. ')}><DesignSheet ref={sheet} ops={card.ops} w={CARD_W} h={card.h} shown={Math.min(width - 32, 420)} /></View></CCard>
    <View style={row}>
      {can('chat') ? <CBtn small icon="chats" title={$t(K + 'to_chat', 'Send to a chat')} disabled={busy} onPress={() => setPick(!pick)} /> : null}
      {can('link') ? <CBtn small kind="ink" icon="link" title={s.link ? $t(K + 'new_link', 'New link') : $t(K + 'link', 'Share a link')} disabled={busy} onPress={link} /> : null}
      {can('pdf') ? <CBtn small kind="ghost" title={$t(K + 'pdf', 'PDF')} disabled={busy} onPress={() => file('pdf')} /> : null}
      {can('docx') ? <CBtn small kind="ghost" title={$t(K + 'word', 'Word')} disabled={busy} onPress={() => file('docx')} /> : null}
      {can('png') ? <CBtn small kind="ghost" title={$t(K + 'photo', 'Photo')} disabled={busy} onPress={png} /> : null}</View>
    {s.somebodySaidNo ? <Text style={[ct.small, { marginTop: 10 }]}>{$t(K + 'said_no', "Somebody on this call doesn't want its summary shared, so files and links are off.")}</Text> : null}
    {pick ? <CCard style={{ marginTop: 12 }}>{convs.filter(c => shownChat(vault, c.id) && !c.request && !c.archived).map(c => <CRow key={c.id} icon={c.group ? 'friends' : 'chats'} title={c.title} onPress={busy ? undefined : () => send(c)} />)}</CCard> : null}
    {s.link ? <CCard style={{ marginTop: 12, gap: 8 }}>
      <Text style={ct.small}>{`${$t(K + 'link_open', 'Anyone with the link can read this until')} ${day(s.link.until)}. ${s.link.mine ? '' : $t(K + 'link_other', 'Somebody else on the call made it.')}`.trim()}</Text>
      {url ? <Text selectable style={ct.small}>{url}</Text> : null}
      <View style={row}>{url ? <><CBtn small icon="share" title={$t(K + 'share', 'Share')} onPress={() => { Share.share(Platform.OS === 'ios' ? { url } : { message: url }).catch(() => {}); }} />
        <CBtn small kind="ghost" title={$t(K + 'copy', 'Copy')} onPress={() => { Clipboard.setStringAsync(url).then(() => show($t(K + 'copied', 'Copied'))).catch(() => {}); }} /></> : null}
        <CBtn small kind="ghost" title={$t(K + 'close_link', 'Close the link')} disabled={busy} onPress={endLink} /></View></CCard> : null}
    <Text style={[ct.small, { marginTop: 12 }]}>{`${$t(K + 'kept', 'Kept until')} ${day(s.keptUntil)}. ${$t(K + 'no_sound', 'Only these words are kept, no sound.')}`}</Text>
    <CBtn small kind="ghost" title={$t(K + 'remove', 'Remove from my list')} style={{ marginTop: 8, alignSelf: 'flex-start' }} disabled={busy} onPress={() => run(async () => { await call('DELETE', `/me/call-summaries/${id}`); navigation.goBack(); })} />
  </CScreen>{toast}</View>;
}
