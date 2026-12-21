// Ads Manager app: make an ad picture (Magic Edit for businesses; features.magicEdit and the admin's "ads" place, both OFF). Pick a photo, clean it, add
// words, choose the sizes; each size is saved in the advertiser's creative library and is reviewed like any other ad.
import React, { useState } from 'react';
import { ActivityIndicator, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { pickMany } from '../lib/media';
import { S, T } from '../theme/tokens';
import { Btn, Chip, Field } from '../components/UI';
import { Card } from '../components/CompactCard';
import { PhotoEdit, useMagicTools, usePhotoEdit, type EditPhoto } from '../components/PhotoEdit';

export function AdPicture() {
  const tools = useMagicTools('ads'); const [photo, setPhoto] = useState<EditPhoto | null>(null); const edit = usePhotoEdit(photo, 'ads');
  const [title, setTitle] = useState(''); const [sizes, setSizes] = useState<string[]>([]); const [fill, setFill] = useState<'blur' | 'crop'>('blur');
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(''); const [ask, setAsk] = useState<{ pay: number; text: string } | null>(null);
  if (!tools?.tools.fonts?.ready) return null;
  const pick = async () => { setMsg(''); try { const l = await pickMany('gallery', { allow: 'images', max: 1 }); if (l[0]) setPhoto({ uri: l[0].uri, name: l[0].name, mime: l[0].mime, width: l[0].width, height: l[0].height }); } catch (e: any) { setMsg(e?.message ?? $t('app.ads.adPicture.no_open', 'The photo could not be opened')); } };
  const save = async (pay = 0) => { setBusy(true); setMsg('');
    try {
      if (!pay) { const c = await edit.cost(sizes.length || 1, sizes.length > 0); if (c) { setAsk(c); return; } }
      const made = await edit.bake(await edit.url(), pay, { title: title.trim(), sizes, fill });
      setPhoto(null); setTitle(''); setAsk(null); setMsg(`${made.length} ${$t('app.ads.adPicture.saved', 'saved in your Studio creatives. Choose one when you make an ad.')}`);
    } catch (e: any) { setAsk(null); setMsg(e?.message ?? $t('app.ads.adPicture.failed', 'The picture could not be made. Try again.')); } finally { setBusy(false); } };
  return <Card>
    <Text style={T.h3}>{$t('app.ads.adPicture.title', 'Make an ad picture')}</Text>
    <Text style={T.small}>{$t('app.ads.adPicture.sub', 'Use a photo of your own. Clean it, add words and save it in several sizes.')}</Text>
    <View style={{ marginTop: S.sm }}><Btn small kind="ghost" icon="image" title={photo ? $t('app.ads.adPicture.other', 'Choose another photo') : $t('app.ads.adPicture.choose', 'Choose a photo')} disabled={busy} onPress={pick} /></View>
    {photo ? <>
      <PhotoEdit edit={edit} tools={tools} use="ads" onError={setMsg} />
      {tools.tools.sizes?.ready ? <><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>{tools.sizes.map(x => <Chip key={x} label={x} active={sizes.includes(x)} onPress={() => { setAsk(null); setSizes(s => (s.includes(x) ? s.filter(y => y !== x) : [...s, x])); }} />)}</View>
        {sizes.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}><Chip label={$t('app.components.MagicEdit.fit_blur', 'Fit with blur')} active={fill === 'blur'} onPress={() => setFill('blur')} /><Chip label={$t('app.components.MagicEdit.fit_crop', 'Crop')} active={fill === 'crop'} onPress={() => setFill('crop')} /></View> : null}</> : null}
      <Field label={$t('app.ads.adPicture.name', 'Name for your library')} value={title} onChangeText={setTitle} maxLength={80} />
      {ask ? <Text style={[T.body, { marginTop: S.sm }]}>{ask.text}</Text> : null}
      <View style={{ marginTop: S.sm }}>{busy ? <ActivityIndicator /> : <Btn title={ask ? $t('app.components.MagicEdit.pay', 'Pay and continue') : $t('app.ads.adPicture.save', 'Save to my library')} disabled={!edit.layers.length} onPress={() => save(ask?.pay ?? 0)} />}</View>
      {!edit.layers.length ? <Text style={[T.small, { marginTop: S.xs }]}>{$t('app.ads.adPicture.need_words', 'Add some words, an icon or a drawing first.')}</Text> : null}</> : null}
    {msg ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: S.sm }]}>{msg}</Text> : null}
  </Card>;
}
