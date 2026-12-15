// "Save or share" under an open recipe: the recipe as a picture or a PDF, with the person's own photo if they add one.
// The picture is made on this phone. For a PDF the finished picture, photo included, goes to our server, which puts it on a page and keeps nothing.
import { t as $t } from '../lib/config';
import React, { useMemo, useRef, useState } from 'react';
import { Text, View, useWindowDimensions } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card } from './UI';
import { DesignSheet, type SheetRef } from './DesignSheet';
import { call } from '../lib/api';
import { LOOKS } from '../lib/designKinds';
import { pickMedia } from '../lib/media';
import { asFileName, saveFile, savePng } from '../lib/savePng';
import { CARD_W, cardPixels, recipeCard } from '../lib/recipeCard';
import type { Recipe } from '../lib/myDayRecipes';

const K = 'app.components.RecipeSave.';
export function RecipeSave({ r, meta, checked, serves }: { r: Recipe; meta: string; checked: string; serves: string }) {
  const [open, setOpen] = useState(false); const [photo, setPhoto] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(''); const sheet = useRef<SheetRef>(null); const { width } = useWindowDimensions();
  const c = useMemo(() => recipeCard(r, { meta, checked, serves, ingredients: $t(K + 'ingredients', 'Ingredients'), steps: $t(K + 'steps', 'Steps') }, LOOKS[0], !!photo), [r, meta, checked, serves, photo]);
  const pick = async () => { try { const m = await pickMedia('gallery', 'images'); if (m) setPhoto(m.uri); } catch (e: any) { setMsg(e.message); } };
  const save = async (as: 'png' | 'pdf') => {
    if (busy) return; setBusy(true); setMsg('');
    try {
      const px = cardPixels(c.h); const png = (await sheet.current!.png(px.width, px.height)).replace(/\s/g, ''); const name = asFileName(r.title, 'recipe');
      const ok = as === 'png' ? await savePng(png, name) : await saveFile((await call<{ pdf: string }>('POST', `/myday/recipes/${encodeURIComponent(r.slug)}/pdf`, { png }, 30000)).pdf, name, 'pdf', 'application/pdf');
      if (ok) setMsg($t(K + 'saved', 'Saved'));
    } catch (e: any) { setMsg(e?.message ?? $t(K + 'not_saved', 'Not saved. Please try again.')); } finally { setBusy(false); }
  };
  if (!open) return <Btn small kind="ghost" icon="download" title={$t(K + 'open', 'Save as picture or PDF')} onPress={() => setOpen(true)} style={{ alignSelf: 'flex-start', marginTop: S.md }} />;
  return <View style={{ marginTop: S.md }}>
    <Card style={{ padding: 0, overflow: 'hidden', alignSelf: 'center' }}><DesignSheet ref={sheet} ops={c.ops} w={CARD_W} h={c.h} shown={Math.min(width - S.lg * 2, 420)} photoUri={photo} /></Card>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>
      <Btn small icon="image" title={$t(K + 'png', 'Save picture')} disabled={busy} onPress={() => save('png')} /><Btn small kind="ink" icon="download" title={$t(K + 'pdf', 'Save PDF')} disabled={busy} onPress={() => save('pdf')} />
      <Btn small kind="ghost" title={photo ? $t(K + 'no_photo', 'Remove photo') : $t(K + 'photo', 'Add your photo')} disabled={busy} onPress={() => (photo ? setPhoto(null) : pick())} /></View>
    <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'where', 'The picture is made on this phone. For a PDF, our server puts that picture, with your photo if you added one, on a page and keeps nothing.')}</Text>
    {msg ? <Text style={[T.small, { marginTop: S.sm }]} accessibilityLiveRegion="polite">{msg}</Text> : null}
  </View>;
}
