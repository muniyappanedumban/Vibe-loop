// My Day: recipes (features.myDayRecipes; OFF). Only recipes that a named person has checked come from the server, and each one says who checked it.
// The energy range is shown only where the server sends it (adults with the calories part); nothing is worked out or invented on the phone.
import { t as $t, useSwitch } from '../lib/config';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, LoadState, Row } from '../components/UI';
import { RecipeSave } from '../components/RecipeSave';
import { MyDayPart, type Act } from '../components/MyDayPart';
import { useGet } from '../lib/useGet';
import { saveMyDayList, useMyDayList } from '../lib/myDayStore';
import { addToBuy, type Buy } from '../lib/myDayRules';
import { ingredientLine, listPath, servingsIn, toBuy, type Recipe, type RecipeCard } from '../lib/myDayRecipes';

const K = 'app.screens.MyDayRecipes.'; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const; const gap = { marginBottom: S.md } as const;
const DIET: Record<string, () => string> = { veg: () => $t(K + 'veg', 'Veg'), egg: () => $t(K + 'egg', 'Egg'), nonveg: () => $t(K + 'nonveg', 'Non-veg'), jain: () => $t(K + 'jain', 'Jain') };
export const dietWord = (d: string) => (DIET[d] ?? (() => d))();
const TIMES = [15, 30, 60]; let n = 0; const id = () => `r${Date.now().toString(36)}${n++}`;
type List = { items: RecipeCard[]; diets: string[]; regions: string[] };
const mins = (m: number) => $t(K + 'minutes', '{n} minutes').replace('{n}', String(m));
const checked = (c: RecipeCard['checkedBy']) => $t(K + 'checked_by', 'Checked by {name}').replace('{name}', c.role ? `${c.name}, ${c.role}` : c.name);

export const MyDayRecipes = ({ route, navigation }: any) => <MyDayPart part="recipes" title={$t(K + 'title', 'Recipes')}>{(act, busy) => <Recipes nav={navigation} act={act} busy={busy} first={typeof route?.params?.slug === 'string' ? route.params.slug : null} />}</MyDayPart>;
function Recipes({ nav, act, busy, first }: { nav: any; act: Act; busy: boolean; first: string | null }) {
  const [diet, setDiet] = useState<string | null>(null); const [region, setRegion] = useState<string | null>(null); const [max, setMax] = useState<number | null>(null); const [open, setOpen] = useState<string | null>(first);
  const g = useGet<List>(listPath({ diet, region, maxMinutes: max }));
  if (open) return <One nav={nav} slug={open} back={() => setOpen(null)} act={act} busy={busy} />;
  if (g.err && !g.d) return <LoadState err={g.err} onRetry={g.load} />; if (!g.d) return <LoadState loading />;
  return <>
    <Card style={gap}><Text style={T.h3}>{$t(K + 'find', 'Find a recipe')}</Text>
      <View style={wrap}>{g.d.diets.map(d => <Chip key={d} label={(DIET[d] ?? (() => d))()} active={diet === d} onPress={() => setDiet(diet === d ? null : d)} />)}</View>
      <View style={wrap}>{TIMES.map(m => <Chip key={m} label={$t(K + 'within', 'Within {n} minutes').replace('{n}', String(m))} active={max === m} onPress={() => setMax(max === m ? null : m)} />)}</View>
      {g.d.regions.length ? <View style={wrap}>{g.d.regions.map(r => <Chip key={r} label={r} active={region === r} onPress={() => setRegion(region === r ? null : r)} />)}</View> : null}</Card>
    {g.d.items.length ? <Card>{g.d.items.map(r => <Row key={r.slug} icon="book" title={r.title} sub={[(DIET[r.diet] ?? (() => r.diet))(), mins(r.minutes), r.region].filter(Boolean).join(' · ')} onPress={() => setOpen(r.slug)} />)}</Card>
      : <LoadState empty={diet || region || max ? $t(K + 'none_match', 'No recipe matches. Take a filter off.') : $t(K + 'none', 'No recipes yet. Each one is checked by a named person before it is shown.')} action={diet || region || max ? $t('app.next.no_filters', 'Take the filters off') : undefined} onAction={() => { setDiet(null); setRegion(null); setMax(null); }} />}
  </>;
}

function One({ nav, slug, back, act, busy }: { nav: any; slug: string; back: () => void; act: Act; busy: boolean }) {
  const shop = useSwitch('shop'), cook = useSwitch('shopCookFor') && shop; const [serves, setServes] = useState<number | null>(null); const g = useGet<Recipe>(`/myday/recipes/${encodeURIComponent(slug)}${serves ? `?servings=${serves}` : ''}`); const buy = useMyDayList<Buy[]>('shopping', []);
  if (g.err && !g.d) return <><Btn small kind="ghost" icon="back" title={$t(K + 'all', 'All recipes')} onPress={back} style={{ alignSelf: 'flex-start' }} /><LoadState err={g.err} onRetry={g.load} /></>;
  if (!g.d) return <LoadState loading />; const r = g.d; const change = (d: number) => setServes(servingsIn(r.servings + d));
  const add = () => act(() => saveMyDayList('shopping', toBuy(r).reduce((l, t) => addToBuy(l, t, id), buy.value)), $t(K + 'added', 'Added to your shopping list'));
  return <>
    <Btn small kind="ghost" icon="back" title={$t(K + 'all', 'All recipes')} onPress={back} style={{ alignSelf: 'flex-start', marginBottom: S.md }} />
    <Card style={gap}><Text style={T.h3} accessibilityRole="header">{r.title}</Text>
      <Text style={[T.small, { marginTop: 4 }]}>{[(DIET[r.diet] ?? (() => r.diet))(), mins(r.minutes), r.region].filter(Boolean).join(' · ')}</Text>
      <Text style={[T.small, { marginTop: 4 }]}>{checked(r.checkedBy)}</Text>
      {r.energy ? <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'energy', 'About {low} to {high} kcal for one serving. An estimate.').replace('{low}', String(r.energy.low)).replace('{high}', String(r.energy.high))}{r.energy.source ? ` ${r.energy.source}` : ''}</Text> : null}</Card>
    <Card style={gap}><Text style={T.h3}>{$t(K + 'ingredients', 'Ingredients')}</Text>
      <View style={[wrap, { alignItems: 'center' }]}><Btn small kind="ghost" title={$t(K + 'fewer', 'Fewer')} disabled={r.servings <= 1} onPress={() => change(-1)} />
        <Text style={T.body} accessibilityLiveRegion="polite">{$t(K + 'serves', 'Serves {n}').replace('{n}', String(r.servings))}</Text>
        <Btn small kind="ghost" title={$t(K + 'more', 'More')} disabled={r.servings >= 20} onPress={() => change(1)} /></View>
      {r.ingredients.map((i, k) => <Text key={k} style={[T.body, { marginTop: S.sm }]}>{ingredientLine(i)}</Text>)}
      {buy.ready && !buy.failed ? <Btn small icon="plus" title={$t(K + 'to_list', 'Add all to my shopping list')} disabled={busy} onPress={add} style={{ alignSelf: 'flex-start', marginTop: S.md }} /> : null}
      {cook ? <Btn small kind="ghost" icon="shop" title={$t(K + 'buy_near', 'Find these in a store near me')} onPress={() => nav.navigate('ShopCook', { slug })} style={{ alignSelf: 'flex-start', marginTop: S.sm }} /> : null}</Card>
    <Card><Text style={T.h3}>{$t(K + 'steps', 'Steps')}</Text>{r.steps.map((s, k) => <Text key={k} style={[T.body, { marginTop: S.sm }]}>{`${k + 1}. ${s}`}</Text>)}</Card>
    <RecipeSave r={r} meta={[(DIET[r.diet] ?? (() => r.diet))(), mins(r.minutes), r.region].filter(Boolean).join(' · ')} checked={checked(r.checkedBy)} serves={$t(K + 'serves', 'Serves {n}').replace('{n}', String(r.servings))} />
  </>;
}
