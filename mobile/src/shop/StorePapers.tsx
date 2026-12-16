// A store's papers: only what its kind needs, and what it may add (server: /shop/stores/{id}/papers, rules by kind from the admin; RAJI's reading: shop_reading.py).
import React from 'react';
import { Text } from 'react-native';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { T } from '../theme/tokens';
import { PaperTiles, type Paper, type PaperSend, type PaperState } from './PaperTiles';
import { keep } from './storeApi';
import { Frame, Wait, useLoad, useStore } from './storeKit';
import { isoDay } from './storeRules';

const K = 'app.shop.store.';
const STATE: Record<string, PaperState> = { missing: 'add', looking: 'checking', again: 'wrong', ended: 'ended', right: 'right' }; const ENDS = ['fssai', 'drug_licence'];
export function ShopStorePapers({ route }: any) {
  const id = String(route?.params?.id ?? ''), raji = useSwitch('shopRaji'), vault = useSwitch('trustVault'), { store } = useStore(id); const l = useLoad(id ? () => keep.papers(id) : null, [id]), v = l.v;
  const items: Paper[] = (v?.papers ?? []).map(p => ({ what: p.paper, name: p.name, need: p.how === 'needed' ? 'must' : 'if_have', state: STATE[p.state], reason: p.why, ends: p.until ? isoDay(p.until) : null, asks: ['photo', 'number', ...(ENDS.includes(p.paper) ? ['ends' as const] : [])] }));
  // One vault for every paper of a person: the new one takes the place of the one that was not right.
  const send = async (b: PaperSend) => { const old = v?.papers.find(p => p.paper === b.what); if (old?.doc) await call('DELETE', `/me/trust/docs/${encodeURIComponent(old.doc)}`);
    await call('POST', '/me/trust/docs', { kind: b.what, number: b.number, files: b.files, fields: {}, validUntil: b.ends ? Date.parse(b.ends + 'T23:59:59+05:30') : null }); l.load(); };
  return <Frame id={id} page="ShopStorePapers" store={store} title={$t(K + 'papers', 'Papers')} sub={store?.name}><Wait v={v} err={l.err} load={l.load} />{v ? <>{v.closed ? <Text style={T.body}>{$t(K + 'papers_closed', 'This kind of store can not open yet.')}</Text> : v.ok ? <Text style={T.body}>{$t(K + 'papers_none', 'Nothing more is needed now.')}</Text> : null}
    {vault ? <PaperTiles items={items} onSend={send} onRead={raji ? (what, file) => keep.readPaper(id, what, file) : undefined} /> : <Text style={T.body}>{$t(K + 'papers_off', 'Papers can not be added right now.')}</Text>}</> : null}</Frame>;
}
