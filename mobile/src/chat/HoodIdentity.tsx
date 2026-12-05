/* L1250 Hood identity (tab vibeloop6): a Hood's logo and accent colour on its page. Everyone who can see the Hood sees them; its owner
   and admins can change them (their own picture, scanned). features.townIdentity, strict OFF: nothing shows and nothing loads. */
import React, { useEffect, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { uploadMedia } from '../lib/uploads';
import { showUrl } from '../lib/showUrl';
import { ACCENTS, identityOn, okAccent } from '../lib/hoodIdentity';
import { CBtn, ct } from './ui';
import { S } from '../theme/tokens';

export function HoodIdentity({ id, admin, show }: { id: string; admin: boolean; show: (m: string, err?: boolean) => void }) {
  const on = useConfig(s => identityOn(s.cfg.features));
  const [v, setV] = useState<{ logo?: string; accent?: string }>({}); const [edit, setEdit] = useState(false); const [busy, setBusy] = useState(false);
  useEffect(() => { if (on && online()) call<any>('GET', `/towns/${encodeURIComponent(id)}/identity`).then(r => setV(r ?? {})).catch(() => setV({})); }, [on, id]);
  if (!on) return null;
  const save = (body: Record<string, string | null>) => { setBusy(true); call<any>('PUT', `/towns/${encodeURIComponent(id)}/identity`, body).then(r => { setV(r ?? {}); show($t("app.chat.HoodIdentity.saved", "Saved")); }).catch((e: any) => show(e?.message ?? 'Not saved', true)).finally(() => setBusy(false)); };
  const pick = async () => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.85, allowsEditing: true, aspect: [1, 1] }); if (r.canceled) return;
    const a = r.assets[0]; setBusy(true);
    try { const up = await uploadMedia(a.uri, a.mimeType ?? 'image/jpeg', a.fileName ?? 'logo.jpg'); save({ logo: up.url }); } catch (e: any) { setBusy(false); show(e?.message ?? 'Upload failed', true); }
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
      <View style={{ flexDirection: 'row', gap: S.sm }}>
        <CBtn small title={v.logo ? $t("app.chat.HoodIdentity.change_logo", "Change logo") : $t("app.chat.HoodIdentity.add_logo", "Add a logo")} disabled={busy} onPress={pick} />
        {v.logo ? <CBtn small kind="ghost" title={$t("app.chat.HoodIdentity.remove_logo", "Remove logo")} disabled={busy} onPress={() => save({ logo: null })} /> : null}
      </View>
      <Text style={ct.small}>{$t("app.chat.HoodIdentity.colour", "Colour")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>
        {ACCENTS.map(c => <Pressable key={c} onPress={() => save({ accent: c })} disabled={busy} accessibilityRole="radio" accessibilityState={{ checked: accent === c }} accessibilityLabel={c}
          style={{ width: 32, height: 32, borderRadius: 16, backgroundColor: c, borderWidth: accent === c ? 3 : 0, borderColor: '#fff' }} />)}
        {accent ? <CBtn small kind="ghost" title={$t("app.chat.HoodIdentity.no_colour", "No colour")} disabled={busy} onPress={() => save({ accent: null })} /> : null}
      </View>
    </View> : null}
  </View>;
}
