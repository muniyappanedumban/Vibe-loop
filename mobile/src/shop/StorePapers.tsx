// A store's papers: only what its kind needs, and what it may add (server: /shop/stores/{id}/papers, rules by kind from the admin; RAJI's reading: shop_reading.py).
import React from 'react';
import { Text, View } from 'react-native';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { useToast } from '../components/UI';
import { confirm } from '../lib/dialog';
import { inr } from '../lib/locale';
import { T } from '../theme/tokens';
import { PaperTiles, type Paper, type PaperSend, type PaperState } from './PaperTiles';
import { keep } from './storeApi';
import { Frame, Wait, useLoad, useStore } from './storeKit';
import { isoDay } from './storeRules';

const K = 'app.shop.store.';
const STATE: Record<string, PaperState> = { missing: 'add', looking: 'checking', again: 'wrong', ended: 'ended', right: 'right' }; const ENDS = ['fssai', 'drug_licence'];
export function ShopStorePapers({ route }: any) {
  const id = String(route?.params?.id ?? ''), raji = useSwitch('shopRaji'), vault = useSwitch('trustVault'), { store } = useStore(id); const l = useLoad(id ? () => keep.papers(id) : null, [id]), v = l.v;
  const { toast, show } = useToast();
  const items: Paper[] = (v?.papers ?? []).map(p => ({ what: p.paper, name: p.name, need: p.ask || p.due ? 'asked' : p.how === 'needed' ? 'must' : 'if_have', state: STATE[p.state], reason: p.why, note: p.ask, by: p.due ? isoDay(p.due) : null, canSay: !p.second, ends: p.until ? isoDay(p.until) : null,
    asks: [...(p.photo !== false ? ['photo' as const] : []), ...(p.number !== false ? ['number' as const] : []), ...(p.ends ?? ENDS.includes(p.paper) ? ['ends' as const] : [])] }));
  // One vault for every paper of a person. The server puts the new one in the place of the old one, and says when checking again costs an amount the admin set: nothing is taken before a clear yes.
  const send = async (b: PaperSend) => { const old = v?.papers.find(p => p.paper === b.what);
    const add = (payFee: boolean) => call('POST', '/me/trust/docs', { kind: b.what, number: b.number, files: b.files, fields: {}, replaces: old?.doc || undefined, payFee, validUntil: b.ends ? Date.parse(b.ends + 'T23:59:59+05:30') : null });
    try { await add(false); } catch (e: any) { const d = e?.body?.detail; if (e?.status !== 409 || d?.code !== 'fee') throw e;
      if (!(await confirm({ title: $t(K + 'pf_t', 'Check it again for {n}?').replace('{n}', inr(d.amount)), message: $t(K + 'pf_m', 'The free tries are used up. It is taken from your shop wallet.'), ok: $t(K + 'pf_ok', 'Yes, take it') }))) throw new Error($t(K + 'pf_no', 'Not sent. Nothing was taken.')); await add(true); }
    if (raji) try { const r = await keep.lookPaper(id, b.what); if (r.says?.length) show(r.says.join(' ')); } catch { /* a person looks at it */ }
    l.load(); };
  const right = async (what: string, why: string) => { const doc = v?.papers.find(p => p.paper === what)?.doc; if (!doc) return; await call('POST', `/me/trust/docs/${encodeURIComponent(doc)}/second`, { why }); l.load(); };
  return <View style={{ flex: 1 }}><Frame id={id} page="ShopStorePapers" store={store} title={$t(K + 'papers', 'Papers')} sub={store?.name}><Wait v={v} err={l.err} load={l.load} />{v ? <>{v.closed ? <Text style={T.body}>{$t(K + 'papers_closed', 'This kind of store can not open yet.')}</Text> : v.ok ? <Text style={T.body}>{$t(K + 'papers_none', 'Nothing more is needed now.')}</Text> : null}
    {vault ? <PaperTiles items={items} onSend={send} onRight={right} onRead={raji ? (what, file) => keep.readPaper(id, what, file) : undefined} /> : <Text style={T.body}>{$t(K + 'papers_off', 'Papers can not be added right now.')}</Text>}</> : null}</Frame>{toast}</View>;
}
