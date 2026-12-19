import { vfs, vsp } from '../../theme/tokens';
import { t as $t } from '../../lib/config';
import { dateTime } from '../../lib/locale';
// Hush · Send files (register row N12; server routes_transfers, switch fileTransfers, OFF). Choose files, watch them go up, copy a link.
// A link opens for a few minutes only (the server says how long) and a new one is made each time. Nothing here says a file was received by anyone.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { View, Text } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import * as Clipboard from 'expo-clipboard';
import { CScreen, CHeader, CCard, CBtn, CNotReady, useCToast } from '../ui';
import { CC } from '../theme';
import { call, useSession } from '../../lib/api';
import { useFeature } from '../../lib/config';
import { uploadResumable } from '../../lib/uploads';
import { TransferRow, Picked, sizeText, percent, stateOf, viewText, nameFor, problem } from '../../lib/transfers';

const K = 'app.chat.screens.FileTransfer.';
type Limits = { fileCap: number; available: number };
type Detail = TransferRow & { viewSec: number; files: { path: string; size: number; done: boolean; view?: string }[] };

export function FileTransfer() {
  const on = useFeature('fileTransfers'); const { toast, show } = useCToast();
  const [items, setItems] = useState<TransferRow[] | null>(null); const [lim, setLim] = useState<Limits | null>(null); const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false); const [going, setGoing] = useState<{ id: string; name: string; pct: number } | null>(null); const [open, setOpen] = useState<Detail | null>(null);
  const alive = useRef(true); useEffect(() => () => { alive.current = false; }, []);
  const load = useCallback(async () => {
    setErr(null);
    try { const [a, b] = await Promise.all([call<{ items: TransferRow[] }>('GET', '/transfers'), call<Limits>('GET', '/me/transfer-limits')]); if (alive.current) { setItems(a.items); setLim(b); } }
    catch (e: any) { if (alive.current) setErr(e.message); }
  }, []);
  useEffect(() => { if (on) load(); }, [on, load]);
  if (!on) return <CScreen><CHeader title={$t(K + 'title', 'Send files')} /><CNotReady what="Sending files is switched off" why="LoopVib hasn't turned this on yet." featureKey="fileTransfers" /></CScreen>;

  const choose = async () => {
    if (busy || !lim) return;
    const r = await DocumentPicker.getDocumentAsync({ multiple: true, copyToCacheDirectory: true }).catch(() => null);
    const files: Picked[] = (r?.assets ?? []).map(a => ({ uri: a.uri, name: a.name, size: a.size ?? 0, mime: a.mimeType ?? 'application/octet-stream' }));
    if (!r || r.canceled || !files.length) return;
    const why = problem(files, lim.fileCap, lim.available); if (why) { show(why, true); return; }
    setBusy(true);
    try {
      const t = await call<{ id: string; name: string; files: { path: string; uploadId: string; size: number }[] }>('POST', '/transfers', { name: nameFor(files), files: files.map(f => ({ path: f.name, size: f.size })) });
      const total = files.reduce((n, f) => n + f.size, 0); let before = 0;
      for (const f of files) {
        const slot = t.files.find(x => x.path === f.name); if (!slot) continue;
        await uploadResumable(f, { uploadId: slot.uploadId, received: 0 }, () => {}, p => { if (alive.current) setGoing({ id: t.id, name: t.name, pct: percent(before + p * f.size, total) }); });
        before += f.size;
      }
      show($t(K + 'sent', 'Uploaded. Open it to copy a link.'));
    } catch (e: any) { show(e.message || $t(K + 'failed', 'That did not go through. What arrived is kept; choose the files again to go on.'), true); }
    finally { if (alive.current) { setBusy(false); setGoing(null); load(); } }
  };
  const look = async (id: string) => { try { setOpen(await call<Detail>('GET', `/transfers/${id}`)); } catch (e: any) { show(e.message, true); } };
  const copy = async (view?: string) => {
    if (!view || !open) return;
    const fresh = await call<Detail>('GET', `/transfers/${open.id}`).catch(() => null); const now = fresh?.files.find(x => x.view && x.view.split('?')[0] === view.split('?')[0])?.view ?? view;
    await Clipboard.setStringAsync(useSession.getState().apiUrl + now).catch(() => {});
    show($t(K + 'copied', 'Link copied. It opens for {t}.').replace('{t}', viewText(open.viewSec)));
  };
  const stop = async (id: string) => { if (busy) return; setBusy(true); try { await call('DELETE', `/transfers/${id}`); setOpen(null); await load(); } catch (e: any) { show(e.message, true); } finally { if (alive.current) setBusy(false); } };
  const word = (r: TransferRow) => { const s = stateOf(r); return s === 'done' ? $t(K + 'done', 'Uploaded') : s === 'stopped' ? $t(K + 'stopped', 'Stopped') : `${percent(r.receivedBytes, r.totalBytes)}%`; };

  return <CScreen onRefresh={load}>
    <CHeader title={$t(K + 'title', 'Send files')} sub={$t(K + 'sub', 'Upload, then share a link that opens for a short time')} onBack={open ? () => setOpen(null) : undefined} />
    {toast}
    {err ? <CCard><Text style={{ color: CC.ink }}>{err}</Text><CBtn small kind="ghost" title={$t(K + 'retry', 'Try again')} onPress={load} style={{ marginTop: 8, alignSelf: 'flex-start' }} /></CCard> : null}
    {open ? <CCard>
      <Text style={{ color: CC.ink, fontWeight: '700', fontSize: vfs(16) }}>{open.name}</Text>
      <Text style={{ color: CC.inkSoft, marginTop: 2 }}>{[word(open), sizeText(open.totalBytes), open.at ? dateTime(open.at) : null].filter(Boolean).join(' · ')}</Text>
      {open.files.map(f => <View key={f.path} style={{ marginTop: 10, paddingTop: vsp(10), borderTopWidth: 1, borderTopColor: CC.line }}>
        <Text style={{ color: CC.ink }}>{f.path}</Text><Text style={{ color: CC.inkSoft, fontSize: vfs(12) }}>{sizeText(f.size)}{f.done ? '' : ` · ${$t(K + 'not_up', 'not uploaded')}`}</Text>
        {f.view ? <CBtn small kind="ghost" icon="link" title={$t(K + 'copy', 'Copy link')} onPress={() => copy(f.view)} style={{ marginTop: 6, alignSelf: 'flex-start' }} /> : null}</View>)}
      <Text style={{ color: CC.inkSoft, fontSize: vfs(12), marginTop: 10 }}>{$t(K + 'lives', 'A link opens for {t}, for anyone who has it. Copy a new one whenever you need it.').replace('{t}', viewText(open.viewSec))}</Text>
      {open.complete || open.cancelled ? null : <CBtn small kind="coral" icon="trash" disabled={busy} title={$t(K + 'stop', 'Stop and remove what is unfinished')} onPress={() => stop(open.id)} style={{ marginTop: 10, alignSelf: 'flex-start' }} />}
    </CCard> : <>
      <CCard>
        <CBtn icon="clip" disabled={busy || !lim} title={busy ? $t(K + 'sending', 'Uploading…') : $t(K + 'choose', 'Choose files')} onPress={choose} />
        {going ? <View style={{ marginTop: 10 }}><Text style={{ color: CC.ink }}>{going.name} · {going.pct}%</Text>
          <View style={{ height: 6, borderRadius: 3, backgroundColor: CC.line, marginTop: 6, overflow: 'hidden' }}><View style={{ height: 6, width: `${going.pct}%`, backgroundColor: CC.aqua }} /></View></View> : null}
        {lim ? <Text style={{ color: CC.inkSoft, fontSize: vfs(12), marginTop: 10 }}>{$t(K + 'limits', 'One file up to {a}. You have {b} left.').replace('{a}', sizeText(lim.fileCap)).replace('{b}', sizeText(lim.available))}</Text> : null}
      </CCard>
      {items && !items.length ? <CCard><Text style={{ color: CC.inkSoft }}>{$t(K + 'none', 'Nothing sent yet.')}</Text></CCard> : null}
      {(items ?? []).map(r => <CCard key={r.id} onPress={() => look(r.id)} hint={$t(K + 'open_hint', 'Opens the files and links')}>
        <Text style={{ color: CC.ink, fontWeight: '600' }}>{r.name}</Text>
        <Text style={{ color: CC.inkSoft, fontSize: vfs(12), marginTop: 2 }}>{[word(r), `${r.doneFiles}/${r.totalFiles}`, sizeText(r.totalBytes), r.at ? dateTime(r.at) : null].filter(Boolean).join(' · ')}</Text></CCard>)}
    </>}
  </CScreen>;
}
