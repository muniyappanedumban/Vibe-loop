// R179 Download Manager (features.downloadManager, OFF; the route is opt-in in lib/sectionSwitches.ts). What this phone downloaded:
// active, completed, failed, with progress, retry, cancel, open, delete from the phone, and the space it takes. "Download" = a copy on
// this device; "Save" = kept in your account (Saved). Plain styling: restyled to the approved prototype.
import React, { useEffect, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { Header, Screen, Btn } from '../components/UI';
import { t as $t } from '../lib/config';
import { useDownloads, queueOf, downloads } from '../lib/downloads';
import { groups, progress, size, storageUsed, type Item } from '../lib/downloadQueue';
import { MediaPreview } from './MediaLibrary';
import { C, S, T } from '../theme/tokens';

function Row({ it, open }: { it: Item; open: (it: Item) => void }) {
  const p = progress(it);
  return <View style={{ paddingVertical: S.sm, borderBottomWidth: 1, borderColor: C.line, gap: S.xs }} testID={`dl-${it.id}`}>
    <Text style={T.body} numberOfLines={1}>{it.name}</Text>
    {it.state === 'active' || it.state === 'queued' ? <>
      <View style={{ height: 6, borderRadius: 3, backgroundColor: C.line, overflow: 'hidden' }} accessibilityLabel={$t('app.screens.Downloads.progress', 'Download progress')} accessibilityRole="progressbar" accessibilityValue={{ min: 0, max: 100, now: Math.round(p * 100) }}>
        <View style={{ width: `${Math.round(p * 100)}%`, height: 6, backgroundColor: C.violet }} />
      </View>
      <View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'center' }}>
        <Text style={T.small}>{it.state === 'queued' ? $t("app.screens.Downloads.waiting", "Waiting") : it.total ? `${size(it.received)} / ${size(it.total)}` : $t("app.screens.Downloads.starting", "Starting…")}</Text>
        <Btn small kind="ghost" title={$t("app.screens.Downloads.cancel", "Cancel")} onPress={() => downloads.cancel(it.id)} />
      </View>
    </> : null}
    {it.state === 'done' ? <View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'center' }}>
      <Text style={T.small}>{size(it.total)}</Text>
      <Btn small title={$t("app.screens.Downloads.open", "Open")} onPress={() => open(it)} />
      <Btn small kind="ghost" title={$t("app.screens.Downloads.delete", "Delete from phone")} onPress={() => downloads.removeLocal(it.id)} />
    </View> : null}
    {it.state === 'failed' ? <View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'center', flexWrap: 'wrap' }}>
      <Text style={T.small}>{it.error}</Text>
      {it.tries < 3 ? <Btn small title={$t("app.screens.Downloads.retry", "Try again")} onPress={() => downloads.retry(it.id)} /> : null}
      <Btn small kind="ghost" title={$t("app.screens.Downloads.remove", "Remove")} onPress={() => downloads.removeLocal(it.id)} />
    </View> : null}
  </View>;
}

export function Downloads() {
  const q = useDownloads(s => queueOf(s));
  const g = groups(q); const [open, setOpen] = useState<Item | null>(null);
  useEffect(() => { downloads.resume(); }, []);
  const part = (title: string, list: Item[]) => list.length ? <View style={{ gap: S.xs }}><Text style={T.h3}>{title}</Text>{list.map(it => <Row key={it.id} it={it} open={setOpen} />)}</View> : null;
  return <Screen><Header title={$t("app.screens.Downloads.title", "Downloads")} />
    <ScrollView contentContainerStyle={{ gap: S.lg, paddingBottom: S.xl }}>
      <Text style={T.small}>{$t("app.screens.Downloads.storage", "On this phone:")} {size(storageUsed(q))}</Text>
      {part($t("app.screens.Downloads.active", "Downloading"), g.active)}
      {part($t("app.screens.Downloads.failed", "Didn't finish"), g.failed)}
      {part($t("app.screens.Downloads.completed", "Downloaded"), g.completed)}
      {!(g.active.length + g.failed.length + g.completed.length) ? <Text style={T.small}>{$t("app.screens.Downloads.empty", "Nothing downloaded yet. Downloads you start appear here.")}</Text> : null}
    </ScrollView>
    <MediaPreview open={open && open.localUri ? { id: open.id, url: open.localUri, kind: open.kind, name: open.name } : null} title={$t("app.screens.Downloads.title", "Downloads")} onClose={() => setOpen(null)} />
  </Screen>;
}
