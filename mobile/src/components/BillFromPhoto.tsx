// Fill in a bill from its photo (billReader, OFF; server: rji_vision.py): the amount, the last day and who gets it. Only a suggestion: the person checks it and saves. The photo is not kept and nothing is paid.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { Btn } from './UI';
import { sendPhoto } from '../engines/sendPhoto';
import { t as $t, useSwitch } from '../lib/config';
import { billDay, type BillRead } from '../lib/billRead';
import { pickMany } from '../lib/media';
import { S, T } from '../theme/tokens';

const K = 'app.billPhoto.';
export function BillFromPhoto({ onRead, show }: { onRead: (b: { amount: string; day: string; payee: string }) => void; show: (m: string, k?: any) => void }) {
  const on = [useSwitch('billReader'), useSwitch('rjiVision'), useSwitch('rji')].every(Boolean); const [busy, setBusy] = useState(false); if (!on) return null;
  const read = async (from: 'camera' | 'gallery') => { if (busy) return; setBusy(true); try { const [m] = await pickMany(from, { allow: 'images', max: 1 }); if (!m) return; const b = await sendPhoto<BillRead>('/rji/vision/bill', m.uri);
    if (!b.read || (!b.amount && !b.due && !b.payee)) return show($t(K + 'nothing', 'Nothing could be read. Please type it.'), 'err'); onRead({ amount: b.amount ? String(b.amount) : '', day: billDay(b.due), payee: b.payee ?? '' }); show($t(K + 'check', 'Please check what was read.')); }
    catch (e: any) { show(e?.message ?? $t(K + 'nothing', 'Nothing could be read. Please type it.'), 'err'); } finally { setBusy(false); } };
  return <View style={{ marginTop: S.md }}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small kind="ghost" icon="camera" title={busy ? $t(K + 'reading', 'Reading…') : $t(K + 'take', 'Read a bill')} disabled={busy} onPress={() => read('camera')} /><Btn small kind="ghost" icon="image" title={$t(K + 'choose', 'From my photos')} disabled={busy} onPress={() => read('gallery')} /></View>
    <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'note', 'It fills in the form. The photo is not kept and nothing is paid.')}</Text></View>;
}
