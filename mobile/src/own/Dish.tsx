// A dish on a video or a post (server: own_plans.py; ownApps + ownFoodVideo, OFF). One press opens it in the food app, which takes the order and the money.
// The server looks at the address each time, so a post can't send anybody to another site.
import React, { useEffect, useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { Pressable, Text, View } from 'react-native';
import { Field } from '../components/UI';
import { Icon } from '../components/Icon';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { openLink } from '../lib/guard';
import { inr } from '../lib/locale';
import { C, R, S, T } from '../theme/tokens';
import { dishReady, type DishForm } from './dishRules';

const K = 'app.own.dish.'; type Dish = { title: string; price: number | null; url: string; appName: string };
export const useDishes = () => { const a = useSwitch('ownApps'), b = useSwitch('ownFoodVideo'); return a && b; };

/** `has`: the post says it carries a dish. Nothing is asked and nothing drawn without it. `dark`: on a video. */
export function DishOnPost({ postId, has, dark }: { postId: string; has: boolean; dark?: boolean }) {
  const on = useDishes(); const [d, setD] = useState<Dish | null>(null);
  useEffect(() => { setD(null); if (!on || !has) return; let live = true; call<{ dish: Dish | null }>('GET', `/posts/${postId}/dish`).then(r => { if (live) setD(r.dish); }).catch(() => {}); return () => { live = false; }; }, [on, has, postId]);
  if (!on || !has || !d) return null; const go = $t(K + 'order', 'Order in {app}').replace('{app}', d.appName);
  return <Pressable accessibilityRole="link" accessibilityLabel={`${d.title}${d.price ? `, ${inr(d.price)}` : ''}. ${go}`} onPress={() => openLink(d.url)}
    style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginTop: S.sm, marginHorizontal: dark ? 0 : 12, padding: S.sm, paddingLeft: S.md, borderRadius: R.lg, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>
    <View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: C.ink }} numberOfLines={2}>{d.title}</Text>{d.price ? <Text style={T.small}>{inr(d.price)}</Text> : null}</View>
    <Text style={{ color: linkInk(), fontWeight: '800' }}>{go}</Text><Icon name="chevron" size={16} color={C.violet} /></Pressable>;
}

/** In the composer: the name, the price and the link of the dish. */
export function DishPicker({ value, onChange }: { value: DishForm; onChange: (d: DishForm) => void }) {
  const on = useDishes(); if (!on) return null; const some = !!(value.title.trim() || value.url.trim()), no = some && !dishReady(value);
  return <View style={{ marginTop: S.md }}><Text style={[T.small, { fontWeight: '700' }]}>{$t(K + 'add', 'A dish people can order')}</Text>
    <Field label={$t(K + 'name', 'Dish')} value={value.title} onChangeText={title => onChange({ ...value, title })} maxLength={80} placeholder={$t(K + 'name_eg', 'Chicken dum biryani')} />
    {some ? <><Field label={$t(K + 'price', 'Price, ₹, if you want one')} value={value.price} onChangeText={price => onChange({ ...value, price })} keyboardType="decimal-pad" maxLength={9} />
      <Field label={$t(K + 'link', 'Share link of the dish from the food app')} value={value.url} onChangeText={url => onChange({ ...value, url })} autoCapitalize="none" autoCorrect={false} keyboardType="url" maxLength={400} placeholder={$t("app.own.Dish.https", "https://")} /></> : null}
    {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{$t(K + 'need', 'Write the dish, a price in numbers or none, and its link.')}</Text> : null}</View>;
}
