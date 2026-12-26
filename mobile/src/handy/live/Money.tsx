// Before a first payment to somebody who hurries (safe-slow-down-hold, OFF): it waits a little, so the person can ask somebody they trust. The signs of pressure are
// counted on this phone in what the other one wrote here; the words go nowhere. The server only says whether they were paid before and how long the admin lets it wait.
import React, { useEffect, useMemo, useState } from 'react';
import { Linking } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useChat } from '../../chat/useChat';
import { t as $t } from '../../lib/config';
import { hurryRisk, pressure } from '../lib/core';
import { useHandy } from '../store';
import { Strip } from './Strip';

const K = 'app.handy.live.', MIN = 60_000, THREE_DAYS = 259_200_000, KEY = 'vibeloop.handy.holds';
const read = async (): Promise<Record<string, number>> => { try { const v = JSON.parse((await AsyncStorage.getItem(KEY)) ?? '{}'); return v && typeof v === 'object' ? v : {}; } catch { return {}; } };
export function SlowPay({ rid, cid, paise, known, wait, children }: { rid: string; cid?: string; paise: number; known?: boolean; wait?: number; children: React.ReactNode }) {
  const on = useHandy('safe-slow-down-hold') && known === false && !!wait && !!cid, said = useChat(s => (on ? s.msgs[cid!] : undefined)); const [from, setFrom] = useState<number | null>(null), [now, setNow] = useState(Date.now());
  const risk = useMemo(() => (on ? hurryRisk(false, pressure((said ?? []).filter(m => m.from !== 'me' && Date.now() - m.at < THREE_DAYS).slice(-40).map(m => m.plain ?? m.text ?? '').join(' . ')), paise / 100) : 0), [on, said, paise]), high = risk >= 60;
  // The wait begins when the person first sees it, and goes on while the app is closed.
  useEffect(() => { if (!high) return; let live = true; read().then(all => { const at = all[rid] ?? Date.now(); if (live) setFrom(at); if (!all[rid]) AsyncStorage.setItem(KEY, JSON.stringify({ ...Object.fromEntries(Object.entries(all).filter(x => Date.now() - x[1] < 7 * 86_400_000)), [rid]: at })).catch(() => {}); }); return () => { live = false; }; }, [high, rid]);
  const left = high && wait ? (from ?? now) + wait * MIN - now : 0; useEffect(() => { if (left <= 0) return; const h = setInterval(() => setNow(Date.now()), 15_000); return () => clearInterval(h); }, [left > 0]);
  if (risk < 40) return <>{children}</>; const words = $t(K + 'hold_no_pay', 'We see no earlier payment from you in this chat, and they hurry you. Talk to somebody you trust. The scam helpline is 1930.'), help = { label: $t(K + 'hold_1930', 'Call 1930'), on: () => Linking.openURL('tel:1930') };
  if (left > 0) return <Strip fixed id="safe-slow-down-hold" side="hush" icon="shield" big={$t(K + 'hold', 'This payment waits {n} minutes').replace('{n}', String(Math.max(1, Math.ceil(left / MIN))))} sub={words} acts={[help]} />;
  return <><Strip id="safe-slow-down-hold" side="hush" icon="shield" big={$t(K + 'hold_read', 'Read this first')} sub={words} acts={[help]} />{children}</>;
}
