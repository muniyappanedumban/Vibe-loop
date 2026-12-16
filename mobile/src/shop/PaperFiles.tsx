// One bill as PDF, Excel or a picture (server shop_pay.py bill, paper_files.py): on the bill's page, on the store's order and under the chat of an order.
import React, { useState } from 'react';
import { View } from 'react-native';
import { Chip } from '../components/UI';
import { t as $t } from '../lib/config';
import { downloadFile } from '../lib/downloadPdf';
import { S } from '../theme/tokens';
import { failed } from './storeKit';

export const billOf = (x: { order: string; part?: string; store?: string | null }) => (x.store ? `/shop/stores/${encodeURIComponent(x.store)}/orders/${encodeURIComponent(x.part ?? '')}/bill` : `/shop/orders/${encodeURIComponent(x.order)}/bill`);
export function PaperFiles({ path, name, show }: { path: string; name: string; show: (m: string, k?: 'err') => void }) {
  const [busy, setBusy] = useState(false); const get = async (f: string) => { if (busy) return; setBusy(true); try { show(await downloadFile(`${path}${path.includes('?') ? '&' : '?'}format=${f}`, `${name}.${f}`)); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{([['pdf', 'PDF'], ['xlsx', 'Excel'], ['png', $t('app.shop.PaperFiles.picture', 'Picture')]] as const).map(([k, n]) => <Chip key={k} icon="download" label={n} onPress={() => { void get(k); }} />)}</View>;
}
