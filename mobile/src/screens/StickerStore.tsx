// L199 sticker store (features.stickerStore, OFF): packs the admin published, at the admin's price. Buying goes through the price book quote:
// small amounts are paid with credits, larger ones through PaySheet. The pack is granted only by the verified payment (server), never here.
import { payTitle, usePayShown } from '../lib/payShown';
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text, Image, ScrollView } from 'react-native';
import { S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, LoadState, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { showUrl } from '../lib/showUrl';
import { inr } from '../lib/locale';
import { PaySheet, PayOrder } from '../components/PaySheet';

type Pack = { id: string; title: string; art: string[]; owned: boolean; price: number | null; priceCode: string | null; available: boolean };

export function StickerStore() {
  const { toast, show } = useToast(); const shown = usePayShown('service');
  const [packs, setPacks] = useState<Pack[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null); const [pay, setPay] = useState<PayOrder | null>(null);
  const load = () => { setErr(null); return call<{ items: Pack[] }>('GET', '/sticker-packs').then(r => setPacks(r.items)).catch(e => setErr(e.message)); };
  usePulled(load);
  useEffect(() => { if (online()) load(); }, []);
  const buy = async (p: Pack) => { if (!p.priceCode || busy) return; setBusy(p.id);
    try {
      const q = await call<any>('POST', '/pricing/quote', { items: [{ code: p.priceCode, pack: p.id }] });
      if (q.total < (q.minDirect ?? 1000)) { await call('POST', `/pricing/quotes/${q.id}/pay-credits`); show($t("app.screens.StickerStore.bought", "Pack added")); load(); }
      else { const r = await call<any>('POST', `/pricing/quotes/${q.id}/confirm`, {}); setPay({ ...r, amount: q.total }); }
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(null); } };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.StickerStore.title", "Sticker packs")} sub={$t("app.screens.StickerStore.sub", "Packs you buy stay yours, even after they leave the store.")} />
      {!packs ? <LoadState loading={!err} err={err} onRetry={load} /> : null}
      {packs && !packs.some(p => shown || p.owned) ? <Card><Text style={T.small}>{$t("app.screens.StickerStore.empty", "No sticker packs yet. Check back soon.")}</Text></Card> : null}
      {(packs ?? []).filter(p => shown || p.owned).map(p => (
        <Card key={p.id} style={{ marginTop: S.md }}>
          <Text style={T.h3}>{p.title}</Text>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginVertical: 8 }}>
            {p.art.slice(0, 12).map(a => <Image key={a} source={{ uri: showUrl(a) ?? a }} style={{ width: 64, height: 64, marginRight: 8 }} resizeMode="contain" accessibilityLabel={`${p.title} sticker`} />)}
          </ScrollView>
          {p.owned ? <Text style={T.body}>{$t("app.screens.StickerStore.owned", "In your stickers")}</Text>
            : p.available && p.price ? <View><Btn title={payTitle(inr(p.price))} disabled={!!busy} onPress={() => buy(p)} /></View>
            : <Text style={T.small}>{$t("app.screens.StickerStore.not_for_sale", "Not on sale right now.")}</Text>}
        </Card>))}
      <PaySheet order={pay} title={$t("app.screens.StickerStore.pay_title", "Sticker pack")} onClose={() => { setPay(null); load(); }} />
    </Screen>{toast}</View>
  );
}
