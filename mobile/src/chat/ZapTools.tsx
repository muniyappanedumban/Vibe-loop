import { vfs, vsp } from '../theme/tokens';
import React from 'react';
import { liveSheet } from '../theme/liveSheet';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { ZOOMS, nextFlash, zoomStep, type Flash } from '../lib/zapTools';

/** The row over the shutter: a photo from the gallery, zoom, flash. A browser has no zoom or flash to offer: `lens` is false there. */
export function ZapTools({ lens, zoom, onZoom, flash, onFlash, onGallery, busy }: { lens: boolean; zoom: number; onZoom: (i: number) => void; flash: Flash; onFlash: (f: Flash) => void; onGallery?: () => void; busy: boolean }) {
  const B = ({ label, a11y, onPress, off }: { label: string; a11y: string; onPress: () => void; off?: boolean }) => (
    <Pressable accessibilityRole="button" accessibilityLabel={a11y} accessibilityState={{ disabled: !!off || busy }} disabled={off || busy} onPress={onPress} style={[s.b, (off || busy) && { opacity: 0.45 }]}><Text style={s.t}>{label}</Text></Pressable>);
  const says = { off: $t("app.chat.ZapTools.flash_off", "Flash off"), auto: $t("app.chat.ZapTools.flash_auto", "Flash auto"), on: $t("app.chat.ZapTools.flash_on", "Flash on") }[flash];
  const gallery = $t("app.chat.ZapTools.gallery", "Gallery");
  return <View style={s.row}>
    {onGallery ? B({ label: gallery, a11y: gallery, onPress: onGallery }) : null}
    {lens ? <>
      {B({ label: '−', a11y: $t("app.chat.ZapTools.zoom_out", "Zoom out"), onPress: () => onZoom(zoomStep(zoom, -1)), off: zoom === 0 })}
      {B({ label: '+', a11y: $t("app.chat.ZapTools.zoom_in", "Zoom in"), onPress: () => onZoom(zoomStep(zoom, 1)), off: zoom === ZOOMS.length - 1 })}
      {B({ label: says, a11y: says, onPress: () => onFlash(nextFlash(flash)) })}
    </> : null}
  </View>;
}
const s = liveSheet(() => StyleSheet.create({
  row: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: 8, paddingHorizontal: vsp(16), marginBottom: 14 },
  b: { minWidth: 44, minHeight: 44, borderRadius: 22, paddingHorizontal: vsp(14), alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,.45)' },
  t: { color: '#fff', fontWeight: '800', fontSize: vfs(13) },
}));
