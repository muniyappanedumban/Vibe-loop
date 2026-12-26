// Share a public video Drop from a point in time; its author can also share a short excerpt (features.momentCards, OFF).
import React, { useState } from 'react';
import { Share, Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Field, useToast } from './UI';
import { t as $t, useConfig } from '../lib/config';
import { call } from '../lib/api';
import { siteBase } from '../lib/links';
import { inTrim, seconds } from '../lib/moment';

export const useMoments = () => useConfig(s => s.cfg.features.momentCards === true);
export function MomentCard({ p }: { p: any }) {
  const on = useMoments(); const { toast, show } = useToast(); const [from, setFrom] = useState(''); const [to, setTo] = useState(''); const [busy, setBusy] = useState(false);
  if (!on || p.mediaKind !== 'video' || p.audience !== 'public' || p.scheduled || (p.media?.length ?? 0) > 1) return null;
  const mine = p.by === 'me';
  const send = async () => {
    const a = seconds(from), b = mine && to.trim() ? seconds(to) : undefined;
    if (a === null || b === null) return show($t("app.components.MomentCard.bad_time", "Write the time like 1:15"), 'err');
    if (!inTrim(p.edit, a) || (b !== undefined && !inTrim(p.edit, b))) return show($t("app.components.MomentCard.outside", "That time isn’t in this video"), 'err');
    setBusy(true);
    try {
      const r = await call<{ webPath: string }>('POST', `/posts/${encodeURIComponent(p.id)}/moment`, { startSec: a, ...(b !== undefined ? { endSec: b } : {}) });
      await Share.share({ message: `${p.text ? `${String(p.text).slice(0, 80)} — ` : ''}${siteBase()}${r.webPath}` }).catch(() => {});   // closing the share sheet is not an error
    } catch (e: any) { show(e?.message ?? $t("app.components.MomentCard.failed", "Couldn’t make the link. Try again."), 'err'); } finally { setBusy(false); }
  };
  return (
    <Card style={{ marginBottom: S.lg }}>
      <Text style={T.h3}>{$t("app.components.MomentCard.title", "Share a moment")}</Text>
      <Text style={T.small}>{mine ? $t("app.components.MomentCard.sub_mine", "The link opens this Drop at the time you choose. Add an end time to share an excerpt.") : $t("app.components.MomentCard.sub", "The link opens this Drop at the time you choose.")}</Text>
      <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.sm, marginVertical: S.sm }}>
        <View style={{ flex: 1 }}><Field label={$t("app.components.MomentCard.from", "From")} value={from} onChangeText={setFrom} placeholder="0:15" maxLength={8} /></View>
        {mine ? <View style={{ flex: 1 }}><Field label={$t("app.components.MomentCard.to", "To (optional)")} value={to} onChangeText={setTo} placeholder="0:30" maxLength={8} /></View> : null}
      </View>
      <Btn small title={$t("app.components.MomentCard.share", "Share")} icon="send" disabled={busy || !from.trim()} onPress={send} />
      {toast}
    </Card>
  );
}
