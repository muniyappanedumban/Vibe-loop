// My Day: food notes with water, and the meal plan with a shopping list (features.myDayFood, myDayPlanner; OFF). Everything stays on this phone.
// Calories are not here: they need the checked food table first, and no number is invented.
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, LoadState } from '../components/UI';
import { MyDayPart, NotRead, type Act } from '../components/MyDayPart';
import { changeMyDay, dayOf, removeMyDay, saveMyDay, saveMyDayList, useMyDay, useMyDayList } from '../lib/myDayStore';
import { addToBuy, fits, LIKES, mealAt, MEALS, plannedLeft, type Buy, type Like, type MealId, type MealPlan } from '../lib/myDayRules';
import { useGet } from '../lib/useGet';

const K = 'app.screens.MyDayFood.'; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const; const gap = { marginBottom: S.md } as const;
const MEAL: Record<MealId, () => string> = { breakfast: () => $t(K + 'breakfast', 'Breakfast'), lunch: () => $t(K + 'lunch', 'Lunch'), snack: () => $t(K + 'snack', 'Snack'), dinner: () => $t(K + 'dinner', 'Dinner') };
type Ate = { meal: MealId; text: string };

export const MyDayFood = () => <MyDayPart part="food" title={$t(K + 'food', 'Food and water')}>{(act, busy) => <Food act={act} busy={busy} />}</MyDayPart>;
function Food({ act, busy }: { act: Act; busy: boolean }) {
  const today = dayOf(), d = useMyDay(today), fav = useMyDayList<string[]>('favourites', []); const [meal, setMeal] = useState<MealId>(() => mealAt(new Date().getHours())); const [text, setText] = useState('');
  if (d.failed || fav.failed) return <NotRead />; if (!d.ready || !fav.ready) return <LoadState loading />;
  const water = (d.value.find(e => e.id === 'water')?.value as number | undefined) ?? 0, ate = d.value.filter(e => e.kind === 'meal') as { id: string; value: Ate }[], planned = plannedLeft(d.value.find(e => e.id === 'meals')?.value, meal, ate.map(e => e.value));
  const add = (t: string) => act(() => saveMyDay<Ate>('meal', { meal, text: t.trim() }, { day: today })).then(ok => { if (ok) setText(''); });
  const glass = (n: number) => act(() => changeMyDay<number>('water', 'water', o => Math.max(0, Math.min(40, (o ?? 0) + n)), today));
  const star = (t: string) => act(() => saveMyDayList('favourites', fav.value.includes(t) ? fav.value.filter(x => x !== t) : [...fav.value, t].slice(-20)));
  return <>
    <Card style={gap}><Text style={T.h3}>{$t(K + 'water', 'Water')}</Text><Text style={[T.body, { marginTop: S.sm }]} accessibilityLiveRegion="polite">{$t(K + 'glasses', 'Glasses today: {n}').replace('{n}', String(water))}</Text>
      <View style={wrap}><Btn small icon="plus" title={$t(K + 'glass', 'One glass')} onPress={() => glass(1)} />{water ? <Btn small kind="ghost" title={$t(K + 'less', 'Take one back')} onPress={() => glass(-1)} /> : null}</View></Card>
    <Card style={gap}><Text style={T.h3}>{$t(K + 'what', 'What did you eat?')}</Text><View style={[wrap, gap]}>{MEALS.map(m => <Chip key={m} label={MEAL[m]()} active={meal === m} onPress={() => setMeal(m)} />)}</View>
      {planned ? <View style={gap}><Text style={T.small}>{$t(K + 'planned', 'You planned this: tap to note it')}</Text><View style={wrap}><Chip icon="plus" label={planned} onPress={() => add(planned)} /></View></View> : null}
      <Field label={$t(K + 'dish', 'Dish')} placeholder={$t(K + 'example', 'Two idlis and sambar')} value={text} onChangeText={setText} maxLength={120} />
      <Btn small icon="plus" title={$t(K + 'note', 'Note it')} disabled={busy || !text.trim()} onPress={() => add(text)} style={{ alignSelf: 'flex-start' }} />
      {fav.value.length ? <><Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'often', 'My usual dishes: tap to note')}</Text><View style={wrap}>{fav.value.map(f => <Chip key={f} icon="plus" label={f} onPress={() => add(f)} />)}</View></> : null}</Card>
    <Card><Text style={T.h3}>{$t(K + 'today', 'Today')}</Text>{ate.length ? ate.map(e => <View key={e.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 4, minHeight: 56 }}><View style={{ flex: 1 }}><Text style={T.body}>{e.value.text}</Text><Text style={T.small}>{MEAL[e.value.meal]?.() ?? ''}</Text></View>
      <Btn small iconOnly kind="ghost" icon={fav.value.includes(e.value.text) ? 'close' : 'star'} title={fav.value.includes(e.value.text) ? $t(K + 'unstar', 'Not a usual dish') : $t(K + 'star', 'Keep as a usual dish')} onPress={() => star(e.value.text)} />
      <Btn small iconOnly kind="ghost" icon="trash" title={$t(K + 'remove', 'Remove')} onPress={() => act(() => removeMyDay(e.id, today), undefined, true)} /></View>) : <Text style={[T.body, { marginTop: S.sm }]}>{$t(K + 'nothing', 'Nothing noted yet.')}</Text>}</Card>
  </>;
}

export const MyDayPlanner = () => <MyDayPart part="planner" title={$t(K + 'planner', 'Meal plan')}>{(act, busy, info) => <Plan act={act} busy={busy} recipes={info.parts.recipes?.on === true && info.parts.recipes.allowed} />}</MyDayPart>;
const LIKE: Record<Like, () => string> = { veg: () => $t(K + 'veg', 'Vegetarian'), egg: () => $t(K + 'egg', 'Vegetarian and egg'), nonveg: () => $t(K + 'nonveg', 'Everything'), jain: () => $t(K + 'jain', 'Jain') };
/** Ideas for the meal being planned: checked recipes only, sorted out on this phone, so the server never hears what a person eats. */
function Ideas({ act, onPick }: { act: Act; onPick: (t: string) => void }) {
  const g = useGet<{ items: { slug: string; title: string; diet: Like }[] }>('/myday/recipes'), mine = useMyDayList<{ food?: Like }>('choices', {}); const like = mine.value.food;
  if (!g.d?.items.length || !mine.ready || mine.failed) return null;
  const l = like ? g.d.items.filter(x => fits(x.diet, like)).slice(0, 8) : [];
  return <View style={{ marginTop: S.md }}><Text style={T.small}>{$t(K + 'like', 'What do you eat?')}</Text><View style={wrap}>{LIKES.map(k => <Chip key={k} label={LIKE[k]()} active={like === k} onPress={() => act(() => saveMyDayList('choices', { ...mine.value, food: k }), undefined, true)} />)}</View>
    {l.length ? <><Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'ideas', 'Ideas from our recipes')}</Text><View style={wrap}>{l.map(x => <Chip key={x.slug} label={x.title} onPress={() => onPick(x.title)} />)}</View></> : like ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'no_ideas', 'No recipe for this yet.')}</Text> : null}</View>;
}
const ahead = (n: number) => { const t = new Date(); return dayOf(new Date(t.getFullYear(), t.getMonth(), t.getDate() + n, 12)); };
function Plan({ act, busy, recipes }: { act: Act; busy: boolean; recipes: boolean }) {
  const [n, setN] = useState(0); const day = ahead(n), d = useMyDay(day), buy = useMyDayList<Buy[]>('shopping', []); const [edit, setEdit] = useState<{ meal: MealId; text: string } | null>(null); const [more, setMore] = useState('');
  if (d.failed || buy.failed) return <NotRead />; if (!buy.ready) return <LoadState loading />;
  const plan = (d.value.find(e => e.id === 'meals')?.value ?? {}) as MealPlan;
  const name = (i: number) => i === 0 ? $t(K + 'today', 'Today') : i === 1 ? $t(K + 'tomorrow', 'Tomorrow') : ahead(i).split('-').reverse().slice(0, 2).join('/');
  const save = () => edit && act(() => changeMyDay<MealPlan>('plan', 'meals', o => ({ ...o, [edit.meal]: edit.text.trim() || undefined }), day)).then(ok => { if (ok) setEdit(null); });
  const id = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`;
  return <>
    <View style={[wrap, gap, { marginTop: 0 }]}>{[0, 1, 2, 3, 4, 5, 6].map(i => <Chip key={i} label={name(i)} active={n === i} onPress={() => { setN(i); setEdit(null); }} />)}</View>
    <Card style={gap}>{!d.ready ? <LoadState loading /> : MEALS.map(m => edit?.meal === m ? <View key={m} style={gap}><Field label={MEAL[m]()} value={edit.text} onChangeText={text => setEdit({ meal: m, text })} maxLength={120} autoFocus />
      <View style={[wrap, { marginTop: 0 }]}><Btn small title={$t(K + 'save', 'Save')} disabled={busy} onPress={save} /><Btn small kind="ghost" title={$t(K + 'cancel', 'Cancel')} onPress={() => setEdit(null)} /></View>{recipes ? <Ideas act={act} onPick={text => setEdit({ meal: m, text: text.slice(0, 120) })} /> : null}</View>
      : <Pressable key={m} accessibilityRole="button" onPress={() => setEdit({ meal: m, text: plan[m] ?? '' })} style={{ minHeight: 56, justifyContent: 'center' }}><Text style={T.small}>{MEAL[m]()}</Text><Text style={T.body}>{plan[m] || $t(K + 'choose', 'Tap to plan')}</Text></Pressable>)}</Card>
    <Card><Text style={T.h3}>{$t(K + 'shopping', 'Shopping list')}</Text>
      {buy.value.map(b => <View key={b.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 48 }}><Pressable accessibilityRole="checkbox" accessibilityState={{ checked: b.got }} accessibilityLabel={b.text} onPress={() => act(() => saveMyDayList('shopping', buy.value.map(x => x.id === b.id ? { ...x, got: !x.got } : x)))} style={{ flex: 1, minHeight: 48, justifyContent: 'center' }}>
        <Text style={[T.body, b.got ? { textDecorationLine: 'line-through', opacity: 0.6 } : null]}>{b.text}</Text></Pressable><Btn small iconOnly kind="ghost" icon="trash" title={$t(K + 'remove', 'Remove')} onPress={() => act(() => saveMyDayList('shopping', buy.value.filter(x => x.id !== b.id)), undefined, true)} /></View>)}
      <Field label={$t(K + 'to_buy', 'To buy')} placeholder={$t(K + 'buy_example', 'Rice, dal, tomatoes')} value={more} onChangeText={setMore} maxLength={300} />
      <View style={[wrap, { marginTop: 0 }]}><Btn small icon="plus" title={$t(K + 'add', 'Add')} disabled={busy || !more.trim()} onPress={() => act(() => saveMyDayList('shopping', addToBuy(buy.value, more, id))).then(ok => { if (ok) setMore(''); })} />
        {buy.value.some(b => b.got) ? <Btn small kind="ghost" disabled={busy} title={$t(K + 'clear', 'Clear what I have')} onPress={() => act(() => saveMyDayList('shopping', buy.value.filter(x => !x.got)), undefined, true)} /> : null}</View></Card>
  </>;
}
