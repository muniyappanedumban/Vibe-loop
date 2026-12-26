// R136 app half (owner approved R137; contract .coord/R136_CONTRACT_vibeloop4.md; shapes from vibeloop2).
// My access: what applies to my own account in Glow and in Hush, with the price before any paid step. Wallet: LoopVib credits, never cash.
// Both strictly OFF: features.access_v2 === true / features.wallet === true (the server also answers 404 while off).
import { MoneyTop } from '../components/MoneyTop';
import { TourSpot } from '../components/Tour';
import { useMoneyLook } from '../lib/moneyLook';
import { vfs } from '../theme/tokens';
import { Fx, useMotion } from '../lib/motion';
import React, { useEffect, useRef, useState } from 'react';
import { usePulled } from '../lib/usePulled';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Card, Row, Btn, Toggle, Segmented, LoadState, useToast } from '../components/UI';
import { call, online, useSession } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { inTurn, saver } from '../lib/saver';
import { MoneyHead, moneyPage } from '../components/MoneyTabs';
import { AsksCard, useAsks } from '../components/AccessAsks';
import { accessLine, isAccessItem, isWallet, labelOf, showsPref, walletLine, NOT_CASH, type AccessItem, type Group, type Mode, type Wallet as W } from '../lib/myAccess';

const OFF_WORDS = 'This isn’t available yet.';

export const MyAccess = moneyPage('access', AccessBody);
function AccessBody() {
  const on = useConfig(x => (x.cfg.features as any).access_v2 === true);
  const account = useSession(s => s.activeId); const [mode, setMode] = useState<Mode>('glow'); const [items, setItems] = useState<AccessItem[] | null>(null); const [err, setErr] = useState<string | null>(null); const [groups, setGroups] = useState<Group[]>([]);
  const { toast, show } = useToast(); const asked = useRef(0); const modeNow = useRef(mode); modeNow.current = mode;
  const load = () => { if (!on) return; if (!online()) { setErr('Sign in and connect to see your access.'); return; } const n = ++asked.current; setErr(null);
    call<any>('GET', `/me/access?mode=${mode}`).then(r => { if (n !== asked.current) return; const l = Array.isArray(r?.items) ? r.items : null; if (!l || !l.every(isAccessItem)) throw new Error('Your access couldn’t be read. Try again.'); setItems(l); setGroups(Array.isArray(r.groups) ? r.groups.filter((g: any) => typeof g?.name === 'string') : []); })
      .catch(e => { if (n === asked.current) setErr(e.message); }); };
  usePulled(load);
  useEffect(() => { setGroups([]); setItems(null); load(); }, [mode, on, account]);
  // The person's own switch moves only after the server's answer, and can never widen access (the server re-checks every layer).
  const keep = useRef(inTurn(saver<AccessItem[]>({ set: setItems, load: () => call<any>('GET', `/me/access?mode=${modeNow.current}`).then(r => r.items), fail: e => show(e.message, 'err') }))).current;
  const setPref = (i: AccessItem, v: boolean) => keep(() => call('PUT', `/me/access/${encodeURIComponent(i.feature)}`, { mode, on: v }).then(() => call<any>('GET', `/me/access?mode=${mode}`)).then(r => r.items));
  const asks = useAsks(on, show);
  if (!on) return <Screen><MoneyHead /><Text style={T.small}>{OFF_WORDS}</Text></Screen>;
  return <Screen><MoneyHead sub={$t('app.access.sub', 'What your account can use, and what it costs, before you pay')} />
    <Segmented options={[{ key: 'glow', label: 'Glow' }, { key: 'hush', label: 'Hush' }]} value={mode} onChange={setMode} style={{ marginBottom: S.sm }} />
    {groups.length ? <Card style={{ marginBottom: S.sm }}><Text style={T.small}>{$t('app.kept.account', 'Your account')}</Text><Text style={[T.body, { fontWeight: '700' }]}>{[...new Set(groups.map(g => g.name))].join(' · ')}</Text></Card> : null}
    {!items ? <LoadState loading={!err} err={err} onRetry={load} /> : !items.length ? <Text style={T.body}>{$t("app.screens.MyAccess.nothing_extra_applies_to_your_account_he", "Nothing extra applies to your account here yet.")}</Text>
      : <Card>{items.map(i => { const l = accessLine(i, $t); return <Row key={i.feature} icon={l.state === 'on' ? 'check' : l.state === 'price' ? 'cash' : 'lock'} title={labelOf(i.feature)} sub={l.words}
          right={showsPref(i) ? <Toggle value={i.pref !== false && i.allowed} onChange={v => setPref(i, v)} label={labelOf(i.feature)} /> : asks.can(i) ? <Btn small kind="ghost" title={$t('app.access.ask', 'Ask')} disabled={asks.busy} onPress={() => asks.ask(i.feature)} /> : undefined} />; })}</Card>}
    <AsksCard a={asks} />
    <Text style={[T.small, { marginTop: S.sm }]}>{mode === 'hush' ? 'Your Hush privacy settings are not changed by any plan.' : 'A paid plan never renews without your OK.'}</Text>
    {toast}
  </Screen>;
}

export const Wallet = moneyPage('wallet', WalletBody);
function WalletBody() {
  const ml = useMoneyLook();
  const on = useConfig(x => (x.cfg.features as any).wallet === true);
  const account = useSession(s => s.activeId); const [w, setW] = useState<W | null>(null); const [err, setErr] = useState<string | null>(null); const [more, setMore] = useState(false); const [busy, setBusy] = useState(false);
  const load = (before?: number) => { if (!on) return; if (!online()) { setErr('Sign in and connect to see your wallet.'); return; } setBusy(true);
    call<any>('GET', `/me/wallet${before ? `?before=${before}` : ''}`).then(r => { if (!isWallet(r)) throw new Error('Your wallet couldn’t be read. Try again.');
      setW(x => (before && x ? { ...r, history: [...x.history, ...r.history] } : r)); setMore(r.history.length >= 50); setErr(null); }).catch(e => setErr(e.message)).finally(() => setBusy(false)); };
  usePulled(() => load()); const moCredits = useMotion('both.credits_balance');   // R124 (OFF)
  useEffect(() => { setW(null); load(); }, [on, account]);
  if (!on) return <Screen><MoneyHead /><Text style={T.small}>{OFF_WORDS}</Text></Screen>;
  return <Screen><MoneyHead />
    {!w ? <LoadState loading={!err} err={err} onRetry={() => load()} /> : <>
      <TourSpot id="wallet.balance"><MoneyTop who="credits" label={$t("app.screens.MyAccess.available", "Available")} amount={`${w.available} ${$t("app.screens.MyAccess.credits", "credits")}`} note={[w.expired ? `${w.expired} ${$t("app.screens.MyAccess.expired", "expired")}` : '', NOT_CASH, w.eligible.length ? `${$t("app.screens.MyAccess.can_be_used_for", "Can be used for:")} ${w.eligible.join(', ')}` : ''].filter(Boolean).join('\n')} style={{ marginBottom: S.sm }}><Card style={{ marginBottom: S.sm, ...(ml?.total ?? {}) }}>
        <Text style={T.small}>{$t("app.screens.MyAccess.available", "Available")}</Text><Fx on={moCredits} kind="pop" trigger={w.available}><Text style={{ fontSize: vfs(28), fontWeight: '700', color: C.ink }}>{w.available} {$t("app.screens.MyAccess.credits", "credits")}</Text></Fx>
        {w.expired ? <Text style={T.small}>{w.expired} {$t("app.screens.MyAccess.expired", "expired")}</Text> : null}
        <Text style={[T.small, { marginTop: S.sm }]}>{NOT_CASH}</Text>
        {w.eligible.length ? <Text style={[T.small, { marginTop: S.xs }]}>{$t("app.screens.MyAccess.can_be_used_for", "Can be used for:")} {w.eligible.join(', ')}</Text> : null}
      </Card></MoneyTop></TourSpot>
      {!w.history.length ? <Text style={T.body}>{$t("app.screens.MyAccess.nothing_added_or_used_yet", "Nothing added or used yet.")}</Text>
        : <Card style={ml?.card}>{w.history.map(e => { const l = walletLine(e); return <Row key={e.id} icon={e.kind === 'credit' ? 'plus' : e.kind === 'expire' ? 'clock' : 'cash'} title={l.title} sub={l.sub} />; })}</Card>}
      {more ? <Btn kind="ghost" title={busy ? $t('app.loading', 'Loading…') : $t('app.wallet.older', 'Older')} disabled={busy} onPress={() => load(w.history[w.history.length - 1]?.at)} style={{ marginTop: S.sm }} /> : null}
      {err ? <LoadState err={err} onRetry={() => load()} /> : null}
    </>}
  </Screen>;
}
