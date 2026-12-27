/* L1250 Hood identity (tab vibeloop6): a Hood's logo and accent colour on its page. Everyone who can see the Hood sees them; its owner
   and admins can change them (their own picture, scanned). features.townIdentity, strict OFF: nothing shows and nothing loads. */
import React, { useEffect, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { uploadMedia } from '../lib/uploads';
import { showUrl } from '../lib/showUrl';
import { ACCENTS, ACCENT_NAMES, identityOn, okAccent } from '../lib/hoodIdentity';
import { CC } from './theme';
import { CBtn, ct } from './ui';
import { S } from '../theme/tokens';

export function HoodIdentity({ id, admin, show }: { id: string; admin: boolean; show: (m: string, err?: boolean) => void }) {
  const on = useConfig(s => identityOn(s.cfg.features));
  const [v, setV] = useState<{ logo?: string; accent?: string }>({}); const [edit, setEdit] = useState(false); const [busy, setBusy] = useState(false);
  useEffect(() => { if (on && online()) call<any>('GET', `/towns/${encodeURIComponent(id)}/identity`).then(r => setV(r ?? {})).catch(() => setV({})); }, [on, id]);
  if (!on) return null;
  const put = (body: Record<string, string | null>) => call<any>('PUT', `/towns/${encodeURIComponent(id)}/identity`, body);
  const save = (body: Record<string, string | null>, tries = 0): void => {
    setBusy(true);
    put(body).then(r => { setV(r ?? {}); show($t("app.chat.HoodIdentity.saved", "Saved")); setBusy(false); }).catch((e: any) => {
      if (e?.status === 409 && body.logo && tries < 6) {      // a fresh upload is still being checked: say so and try again
        if (!tries) show($t("app.chat.HoodIdentity.checking", "Your picture is being checked. It appears in a minute."));
        setTimeout(() => save(body, tries + 1), 10_000); return;
      }
      show(e?.message ?? $t('app.chat.HoodIdentity.not_saved', 'Not saved'), true); setBusy(false);
    });
  };
  const pick = async () => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.85, allowsEditing: true, aspect: [1, 1] }); if (r.canceled) return;
    const a = r.assets[0]; setBusy(true);
    try { const up = await uploadMedia(a.uri, a.mimeType ?? 'image/jpeg', a.fileName ?? 'logo.jpg'); save({ logo: up.url }); } catch (e: any) { setBusy(false); show(e?.message ?? $t('app.chat.HoodIdentity.upload_failed', 'Upload failed'), true); }
  };
  const accent = okAccent(v.accent) ? v.accent : null;
  if (!v.logo && !accent && !admin) return null;
  return <View style={{ marginBottom: S.sm }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
      {v.logo ? <Image source={{ uri: showUrl(v.logo) ?? undefined }} style={{ width: 44, height: 44, borderRadius: 12 }} accessibilityLabel={$t("app.chat.HoodIdentity.logo", "Hood logo")} accessible /> : null}
      {accent ? <View style={{ flex: 1, height: 4, borderRadius: 2, backgroundColor: accent }} /> : <View style={{ flex: 1 }} />}
      {admin ? <CBtn small kind="ghost" title={edit ? $t("app.chat.HoodIdentity.done", "Done") : $t("app.chat.HoodIdentity.edit", "Logo and colour")} onPress={() => setEdit(e => !e)} /> : null}
    </View>
    {admin && edit ? <View style={{ marginTop: S.sm, gap: S.sm }}>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
        <CBtn small title={v.logo ? $t("app.chat.HoodIdentity.change_logo", "Change logo") : $t("app.chat.HoodIdentity.add_logo", "Add a logo")} disabled={busy} onPress={pick} />
        {v.logo ? <CBtn small kind="ghost" title={$t("app.chat.HoodIdentity.remove_logo", "Remove logo")} disabled={busy} onPress={() => save({ logo: null })} /> : null}
      </View>
      <Text style={ct.small}>{$t("app.chat.HoodIdentity.colour", "Colour")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>
        {ACCENTS.map(c => <Pressable hitSlop={{ top: 6, bottom: 6, left: 4, right: 4 }} key={c} onPress={() => save({ accent: c })} disabled={busy} accessibilityRole="radio" accessibilityState={{ checked: accent === c }} accessibilityLabel={$t(`app.chat.HoodIdentity.c_${c.slice(1)}`, ACCENT_NAMES[c] ?? c)}
          style={{ width: 32, height: 32, borderRadius: 16, backgroundColor: c, borderWidth: accent === c ? 3 : 0, borderColor: CC.ink }} />)}
        {accent ? <CBtn small kind="ghost" title={$t("app.chat.HoodIdentity.no_colour", "No colour")} disabled={busy} onPress={() => save({ accent: null })} /> : null}
      </View>
    </View> : null}
  </View>;
}
