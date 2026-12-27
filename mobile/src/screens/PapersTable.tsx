// Many papers to one table (page 99 E083; server raji_paper.row and raji_save.papers_file; features.papersTable OFF). Up to ten photos at a time; each paper becomes a row that the person can put right.
// Nothing is saved on the server: the photos are deleted after the reading, and the table lives on this screen until the file is made.
import React, { useEffect, useRef, useState } from 'react';
import { View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { pickMany } from '../lib/media';
import { saveFile } from '../lib/savePng';
import { uploadMedia } from '../lib/uploads';
import { addRow, asTable, roomFor, type PaperRow, type What } from '../lib/papersTable';
import { Btn, Chip, Field, Header, Screen, ToggleRow } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card, Text } from './rjiKit';
import { C, S, T } from '../theme/tokens';

const K = 'app.screens.PapersTable.';
export function PapersTable() {
  const on = useConfig(x => ['rji', 'rjiScheduling', 'rajiPaper', 'papersTable'].every(k => (x.cfg.features as any)[k] === true)); const [what, setWhat] = useState<What>('bill'), [rows, setRows] = useState<PaperRow[]>([]), [open, setOpen] = useState<number | null>(null), [sure, setSure] = useState(false), [busy, setBusy] = useState(''), [err, setErr] = useState('');
  const live = useRef(true); const [left, setLeft] = useState<number | null>(null);      // papers RAJI still reads today; null: not known, or no limit
  useEffect(() => { live.current = true; if (on) call<{ left: number | null }>('GET', '/raji/papers/left').then(r => { if (live.current) setLeft(r.left); }).catch(() => {}); return () => { live.current = false; }; }, [on]); const failed = () => $t(K + 'failed', 'That did not work. Please try again.');
  const take = async (from: 'camera' | 'gallery') => { if (busy) return; setErr(''); setSure(false);
    try { const files = (await pickMany(from, { allow: 'images', max: from === 'camera' ? 1 : roomFor(rows.length, left), original: true })).slice(0, roomFor(rows.length, left));
      for (const [i, f] of files.entries()) { if (!live.current) return; setBusy($t(K + 'reading', 'Reading paper {n} of {m}').replace('{n}', String(i + 1)).replace('{m}', String(files.length)));
        const up = await uploadMedia(f.uri, f.mime, f.name); const r = await call<{ columns: string[]; cells: string[]; read: boolean; left?: number | null }>('POST', '/raji/papers/row', { url: up.url, what }, 60000); if (!live.current) return; setRows(x => addRow(x, r)); if (r.left !== undefined) setLeft(r.left); }
    } catch (e: any) { if (live.current) setErr(e?.message ?? failed()); } finally { if (live.current) setBusy(''); } };
  const table = asTable(rows, what); const change = (i: number, c: string, v: string) => { setSure(false); setRows(x => x.map((r, k) => k === i ? { ...r, cells: { ...r.cells, [c]: v } } : r)); };
  const save = async (as: 'xlsx' | 'csv') => { if (busy || !sure) return; setBusy($t(K + 'making', 'Making the file')); setErr(''); try { const r = await call<{ file: string; ext: string; mime: string }>('POST', '/raji/papers/file', { ...table, as, checked: true }, 30000); await saveFile(r.file, `papers-${Date.now()}`, r.ext, r.mime); } catch (e: any) { if (live.current) setErr(e?.message ?? failed()); } finally { if (live.current) setBusy(''); } };
  const title = $t(K + 'title', 'Papers to a table'); if (!on) return <Screen><Header title={title} /><OffNote text={$t('app.screens.RjiAi.off', 'RAJI is not available right now.')} of={['rji', 'rjiScheduling', 'rajiPaper', 'papersTable']} /></Screen>;
  return <Screen><Header title={title} sub={$t(K + 'sub', 'Photos of many bills or forms, one Excel file')} />
    {!rows.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}><Chip label={$t(K + 'bills', 'Bills')} active={what === 'bill'} onPress={() => setWhat('bill')} /><Chip label={$t(K + 'forms', 'Filled forms')} active={what === 'form'} onPress={() => setWhat('form')} /></View> : null}
    {!rows.length && !busy ? <Card><Text style={T.body}>{what === 'bill' ? $t(K + 'how_bill', 'One bill in each photo. RAJI looks for the shop, the day, the amount and the numbers on it.') : $t(K + 'how_form', 'One form in each photo. Every line like “Name: Ravi” becomes a column. Printed letters are read best.')}</Text></Card> : null}
    {rows.map((r, i) => <Card key={i}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text style={[T.h3, { flex: 1 }]}>{$t(K + 'row', 'Paper {n}').replace('{n}', String(i + 1))}{r.cells[table.columns[1]] || r.cells[table.columns[0]] ? `: ${r.cells[table.columns[1]] || r.cells[table.columns[0]]}` : ''}</Text>
        <Btn small kind="ghost" title={open === i ? $t(K + 'close', 'Close') : $t(K + 'check', 'Check')} onPress={() => setOpen(open === i ? null : i)} /></View>
      {!r.read ? <Text style={[T.small, { color: C.pink }]}>{$t(K + 'unread', 'Nothing could be read here. Type it yourself, or remove it.')}</Text> : null}
      {open === i ? <>{table.columns.map(c => <Field key={c} label={c} value={r.cells[c] ?? ''} maxLength={300} onChangeText={v => change(i, c, v)} />)}<Btn small kind="ghost" title={$t(K + 'remove', 'Remove this paper')} onPress={() => { setRows(rows.filter((_, k) => k !== i)); setOpen(null); setSure(false); }} /></>
        : <Text style={T.small}>{table.columns.filter(c => r.cells[c]).map(c => `${c}: ${r.cells[c]}`).join('\n')}</Text>}</Card>)}
    {rows.length ? <Card><ToggleRow label={$t(K + 'sure', 'I looked at every row and it is right')} value={sure} onChange={setSure} /><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}><Btn title={$t(K + 'excel', 'Save as Excel')} disabled={!sure || !!busy} onPress={() => save('xlsx')} /><Btn kind="ghost" title={$t(K + 'csv', 'Save as CSV')} disabled={!sure || !!busy} onPress={() => save('csv')} /></View></Card> : null}
    {busy || err ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginVertical: S.sm }, err ? { color: C.pink } : null]}>{busy || err}</Text> : null}
    {left !== null ? <Text style={[T.small, { marginTop: S.md }]}>{left ? $t(K + 'left', 'Papers RAJI can still read for you today: {n}').replace('{n}', String(left)) : $t(K + 'none_left', 'RAJI has read all of today\'s papers for you. Come back tomorrow.')}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}><Btn kind={rows.length ? 'ghost' : undefined} title={$t(K + 'choose', 'Choose photos')} disabled={!!busy || !online() || !roomFor(rows.length, left)} onPress={() => take('gallery')} /><Btn kind="ghost" title={$t(K + 'take', 'Take a photo')} disabled={!!busy || !online() || !roomFor(rows.length, left)} onPress={() => take('camera')} /></View>
    <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'note', 'The photos are deleted after the reading. The table stays only on this page until you save the file.')}</Text></Screen>;
}
