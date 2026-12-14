// Add-on batch 16 (Hush) — Recipe Swap Chat · Workout Log Pair · Packing Kits · Mood Weather · Question of the Night · Lost & Found Board.
// Every screen lives inside a chat (route.params.convId), talks to /addons/b16/* and respects addons.hush.* switches (server returns 403 when off).
import { SkyGlyph } from '../../components/SkyGlyph';
import { Ev } from '../../lib/motionEvent';
import { t as $t } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import React, { useCallback, useState } from 'react';
import { HOLDS } from '../../lib/holds';
import { withVault } from '../../components/VaultGate';
import { View, Text, ActivityIndicator, Pressable } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { Screen, Header, Card, Btn, Field, Chip, Tag, Bar, useToast } from '../../components/UI';
import { call } from '../../lib/api';
import { C, S, T } from '../../theme/tokens';
import { Icon } from '../../components/Icon';
import { SkyIcon } from '../../components/SkyIcon';
import { ago } from '../../lib/util';
import type { AddonEntry } from './B2';

type U = { id: string; name: string; handle: string } | null;
const GREEN = C.money;

function useLoad<X>(path: string | null): [X | null, string | null, () => void] {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (!path) { setErr('Open this from a chat'); return; } setErr(null); call<X>('GET', path).then(setD).catch(e => setErr(e.message)); }, [path]);
  usePulled(load);
  useFocusEffect(load);
  return [d, err, load];
}
const Wait = ({ err, retry }: { err: string | null; retry: () => void }) => err
  ? <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.extras.B16.try_again", "Try again")} onPress={retry} style={{ marginTop: 10 }} /></Card>
  : <ActivityIndicator style={{ marginTop: 30 }} color={C.violet} />;
const Empty = ({ text }: { text: string }) => <Text style={[T.small, { marginTop: S.md }]}>{text}</Text>;
function useAct(reload: () => void, show: (m: string, k?: 'ok' | 'err') => void) {
  const [busy, setBusy] = useState(false);
  const act = (method: string, path: string, body?: any, ok?: string) => { setBusy(true);
    return call(method, path, body).then(r => { reload(); if (ok) show(ok); return r; }).catch(e => { show(e.message, 'err'); throw e; }).finally(() => setBusy(false)); };
  return { busy, act: (m: string, p: string, b?: any, ok?: string) => act(m, p, b, ok).catch(() => undefined) };
}
const lines = (s: string) => s.split('\n').map(x => x.trim()).filter(Boolean);

// ---------------- Recipe Swap Chat ----------------
type Card16 = { id: string; title: string; minutes: number; servings: number; ingredients: string[]; steps: string[]; note: string; fromBox: boolean; by: U; mine: boolean; saves: number; saved: boolean; at: number };
type BoxRecipe = { id: string; title: string; minutes: number; servings: number };
function RecipeSwapScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast();
  const [d, err, reload] = useLoad<Card16[]>(cid ? `/addons/b16/convs/${cid}/recipes` : null); const { busy, act } = useAct(reload, show);
  const [mode, setMode] = useState<'chat' | 'box' | 'type' | 'shelf'>('chat'); const [open, setOpen] = useState<string | null>(null);
  const [box, setBox] = useState<BoxRecipe[] | null>(null); const [boxErr, setBoxErr] = useState<string | null>(null);
  const [shelf, setShelf] = useState<Card16[] | null>(null); const [shelfErr, setShelfErr] = useState<string | null>(null);
  const [title, setTitle] = useState(''); const [ing, setIng] = useState(''); const [steps, setSteps] = useState(''); const [mins, setMins] = useState(''); const [serv, setServ] = useState('2'); const [note, setNote] = useState('');
  const loadBox = () => { setBoxErr(null); Promise.all([call<BoxRecipe[]>('GET', '/addons/b4/recipes?tab=mine'), call<BoxRecipe[]>('GET', '/addons/b4/recipes?tab=saved')])
    .then(([a, b]) => setBox([...a, ...b])).catch(e => setBoxErr(e.message)); };
  const loadShelf = () => { setShelfErr(null); return call<Card16[]>('GET', '/addons/b16/recipes/saved').then(setShelf).catch(e => setShelfErr(e.message)); };
  const pick = (m: typeof mode) => { setMode(m); if (m === 'box') loadBox(); if (m === 'shelf') loadShelf(); };
  const shareInline = () => act('POST', `/addons/b16/convs/${cid}/recipes`, { title: title.trim(), ingredients: lines(ing), steps: lines(steps), minutes: +mins || 0, servings: +serv || 0, note: note.trim() }, 'Recipe shared')
    .then(r => { if (r) { setTitle(''); setIng(''); setSteps(''); setMins(''); setNote(''); setMode('chat'); } });
  const card = (r: Card16) => <Card holds key={r.id} style={{ marginTop: S.md }} onPress={() => setOpen(open === r.id ? null : r.id)}>
    <View style={{ flexDirection: 'row', alignItems: 'center' }}><Text style={[T.h3, { flex: 1 }]}>{r.title}</Text>{r.fromBox ? <Tag label={$t("app.screens.extras.B16.recipe_box", "RECIPE BOX")} /> : null}</View>
    <Text style={[T.small, { marginTop: 2 }]}>{r.minutes} {$t("app.screens.extras.B16.min_serves", "min · serves")} {r.servings} · {r.by?.name ?? 'Member'} · {ago(r.at)}</Text>
    {r.note ? <Text style={[T.body, { marginTop: 6 }]}>“{r.note}”</Text> : null}
    {open === r.id ? <View style={{ marginTop: 8 }}>
      <Text style={T.tiny}>{$t("app.screens.extras.B16.ingredients", "INGREDIENTS")}</Text>{r.ingredients.map((x, i) => <Text key={i} style={T.body}>• {x}</Text>)}
      <Text style={[T.tiny, { marginTop: 8 }]}>{$t("app.screens.extras.B16.steps", "STEPS")}</Text>{r.steps.map((x, i) => <Text key={i} style={T.body}>{i + 1}. {x}</Text>)}
    </View> : <Text style={[T.tiny, { marginTop: 6 }]}>{$t("app.screens.extras.B16.tap_to_see_the_recipe", "TAP TO SEE THE RECIPE")}</Text>}
    <View style={{ flexDirection: 'row', gap: 8, marginTop: 10, alignItems: 'center' }}>
      <Text style={[T.small, { flex: 1 }]}>{r.saves} {$t("app.screens.extras.B16.saved", "saved")}</Text>
      {r.mine ? <Btn small kind="ghost" title={$t("app.screens.extras.B16.remove", "Remove")} disabled={busy} onPress={() => act('DELETE', `/addons/b16/recipes/${r.id}`, undefined, 'Removed').then(() => { if (mode === 'shelf') loadShelf(); })} />
        : <Btn small kind={r.saved ? 'ghost' : 'prism'} icon="bookmark" title={r.saved ? 'Saved' : 'Save'} disabled={busy}
          onPress={() => act('POST', `/addons/b16/recipes/${r.id}/save`, undefined, r.saved ? 'Removed from shelf' : 'Saved to your shelf').then(() => { if (mode === 'shelf') loadShelf(); })} />}
    </View>
  </Card>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B16.recipe_swap", "Recipe Swap")} sub={$t("app.screens.extras.B16.swap_recipe_cards_in_this_chat_save_the_", "Swap recipe cards in this chat — save the ones you love")} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
      <Chip label={$t("app.screens.extras.B16.in_this_chat", "In this chat")} active={mode === 'chat'} onPress={() => pick('chat')} />
      <Chip label={$t("app.screens.extras.B16.share_from_recipe_box", "Share from Recipe Box")} active={mode === 'box'} onPress={() => pick('box')} />
      <Chip label={$t("app.screens.extras.B16.type_one", "Type one")} active={mode === 'type'} onPress={() => pick('type')} />
      <Chip label={$t("app.screens.extras.B16.my_swap_shelf", "My swap shelf")} active={mode === 'shelf'} onPress={() => pick('shelf')} />
    </View>
    {mode === 'box' ? <Card style={{ marginTop: S.md }}>
      <Field label={$t("app.screens.extras.B16.note_optional", "Note (optional)")} value={note} onChangeText={setNote} maxLength={140} placeholder={$t("app.screens.extras.B16.less_chilli_for_the_kids", "Less chilli for the kids")} />
      {boxErr ? <Wait err={boxErr} retry={loadBox} /> : !box ? <ActivityIndicator color={C.violet} /> : !box.length ? <Empty text="Your Recipe Box is empty — type one instead." />
        : box.map(b => <Pressable key={b.id} disabled={busy} accessibilityRole="button" accessibilityLabel={`Share ${b.title}`}
          onPress={() => act('POST', `/addons/b16/convs/${cid}/recipes`, { recipeId: b.id, note: note.trim() }, 'Recipe shared').then(r => { if (r) { setNote(''); setMode('chat'); } })}
          style={{ paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: C.line }}>
          <Text style={T.body}>{b.title}</Text><Text style={T.small}>{b.minutes} {$t("app.screens.extras.B16.min_serves", "min · serves")} {b.servings} · tap to share</Text></Pressable>)}
    </Card> : null}
    {mode === 'type' ? <Card style={{ marginTop: S.md }}>
      <Field label={$t("app.screens.extras.B16.recipe_name", "Recipe name")} value={title} onChangeText={setTitle} maxLength={80} placeholder={$t("app.screens.extras.B16.grandma_s_rasam", "Grandma's rasam")} />
      <Field label={$t("app.screens.extras.B16.ingredients_one_per_line", "Ingredients (one per line)")} value={ing} onChangeText={setIng} multiline placeholder={'Tamarind\nTomato\nPepper'} />
      <Field label={$t("app.screens.extras.B16.steps_one_per_line", "Steps (one per line)")} value={steps} onChangeText={setSteps} multiline placeholder={'Boil tamarind water\nAdd tomatoes'} />
      <View style={{ flexDirection: 'row', gap: 8 }}>
        <View style={{ flex: 1 }}><Field label={$t("app.screens.extras.B16.minutes", "Minutes")} value={mins} onChangeText={t => setMins(t.replace(/\D/g, '').slice(0, 4))} keyboardType="number-pad" placeholder="25" /></View>
        <View style={{ flex: 1 }}><Field label={$t("app.screens.extras.B16.serves", "Serves")} value={serv} onChangeText={t => setServ(t.replace(/\D/g, '').slice(0, 2))} keyboardType="number-pad" /></View>
      </View>
      <Field label={$t("app.screens.extras.B16.note_optional", "Note (optional)")} value={note} onChangeText={setNote} maxLength={140} />
      <Btn title={$t("app.screens.extras.B16.share_in_chat", "Share in chat")} icon="send" disabled={busy || title.trim().length < 2 || !lines(ing).length || !lines(steps).length || !+mins || !+serv} onPress={shareInline} />
    </Card> : null}
    {mode === 'shelf' ? (!shelf ? <Wait err={shelfErr} retry={loadShelf} /> : !shelf.length ? <Empty text="Nothing saved yet. Tap Save on a recipe someone shares." /> : shelf.map(card)) : null}
    {mode === 'chat' ? (!d ? <Wait err={err} retry={reload} /> : !d.length ? <Empty text="No recipes swapped here yet. Share the first one." /> : d.map(card)) : null}
  </Screen>{toast}</View>;
}
export const RecipeSwap = withVault('RecipeSwap', RecipeSwapScreen);

// ---------------- Workout Log Pair ----------------
type Side = { user: U; minutes: number; sessions: number; byKind: { kind: string; label: string; minutes: number }[]; perDay: number[] };
type Pair = { week: string[]; me: Side; them: Side; leader: 'me' | 'them' | 'tie'; nudgesLeft: number; kinds: { kind: string; label: string }[];
  log: { id: string; kind: string; label: string; minutes: number; note: string; day: string; user: U; mine: boolean; at: number }[] };
const DOW = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
function WorkoutPairScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast();
  const [d, err, reload] = useLoad<Pair>(cid ? `/addons/b16/convs/${cid}/workouts` : null); const { busy, act } = useAct(reload, show);
  const [kind, setKind] = useState('run'); const [mins, setMins] = useState(''); const [note, setNote] = useState('');
  const col = (s: Side, you: boolean, max: number) => <Card style={{ flex: 1, backgroundColor: you ? C.violetSoft : undefined }}>
    <Text style={T.tiny}>{you ? 'YOU' : (s.user?.name ?? 'Friend').toUpperCase()}</Text>
    <Text style={[T.h2, { marginTop: 4 }]}>{s.minutes} {$t("app.screens.extras.B16.min", "min")}</Text>
    <Text style={T.small}>{s.sessions} {$t("app.screens.extras.B16.session", "session")}{s.sessions === 1 ? '' : 's'}</Text>
    <View style={{ flexDirection: 'row', gap: 3, alignItems: 'flex-end', height: 48, marginTop: 8 }}>
      {s.perDay.map((m, i) => <View key={i} style={{ flex: 1, alignItems: 'center' }}>
        <View style={{ width: '100%', height: Math.max(2, Math.round(40 * m / (max || 1))), borderRadius: 3, backgroundColor: m ? (you ? C.violet : C.pink) : C.line }} /></View>)}
    </View>
    <View style={{ flexDirection: 'row' }}>{DOW.map((x, i) => <Text key={i} style={[T.tiny, { flex: 1, textAlign: 'center' }]}>{x}</Text>)}</View>
    {s.byKind.slice(0, 3).map(k => <Text key={k.kind} style={[T.small, { marginTop: 4 }]}>{k.label} · {k.minutes}m</Text>)}
  </Card>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B16.workout_pair", "Workout Pair")} sub={$t("app.screens.extras.B16.you_and_your_friend_this_week_side_by_si", "You and your friend, this week side by side")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <View style={{ flexDirection: 'row', gap: 8 }}>{(() => { const mx = Math.max(...d.me.perDay, ...d.them.perDay); return <>{col(d.me, true, mx)}{col(d.them, false, mx)}</>; })()}</View>
      <Text style={[T.small, { marginTop: S.sm, textAlign: 'center' }]}>{d.leader === 'tie' ? 'Neck and neck this week' : d.leader === 'me' ? 'You’re ahead this week' : `${d.them.user?.name ?? 'Your friend'} is ahead this week`}</Text>
      <Card style={{ marginTop: S.md }}>
        <Text style={T.h3}>{$t("app.screens.extras.B16.log_a_workout", "Log a workout")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: S.sm }}>{d.kinds.map(k => <Chip key={k.kind} label={k.label} active={kind === k.kind} onPress={() => setKind(k.kind)} />)}</View>
        <Field label={$t("app.screens.extras.B16.minutes", "Minutes")} value={mins} onChangeText={t => setMins(t.replace(/\D/g, '').slice(0, 3))} keyboardType="number-pad" placeholder="30" />
        <Field label={$t("app.screens.extras.B16.note_optional", "Note (optional)")} value={note} onChangeText={setNote} maxLength={100} placeholder="5k along the lake" />
        <Btn title={$t("app.screens.extras.B16.log_it", "Log it")} icon="flame" disabled={busy || !+mins} onPress={() => act('POST', `/addons/b16/convs/${cid}/workouts`, { kind, minutes: +mins, note: note.trim() }, 'Logged').then(r => { if (r) { setMins(''); setNote(''); } })} />
        <Btn small kind="ghost" icon="bell" title={d.nudgesLeft ? `Nudge ${d.them.user?.name ?? 'friend'} (${d.nudgesLeft} left today)` : 'No nudges left today'} disabled={busy || !d.nudgesLeft}
          onPress={() => act('POST', `/addons/b16/convs/${cid}/workouts/nudge`, undefined, 'Nudge sent')} style={{ marginTop: 8 }} />
      </Card>
      <Text style={[T.h3, { marginTop: S.lg }]}>{$t("app.screens.extras.B16.this_week_s_log", "This week’s log")}</Text>
      {d.log.map(w => <Card key={w.id} style={{ marginTop: S.sm }}>
        <View style={{ flexDirection: 'row', alignItems: 'center' }}>
          <View style={{ flex: 1 }}><Text style={T.body}>{w.label} · {w.minutes} {$t("app.screens.extras.B16.min", "min")}</Text><Text style={T.small}>{w.mine ? 'You' : w.user?.name} · {ago(w.at)}{w.note ? ` · ${w.note}` : ''}</Text></View>
          {w.mine ? <Btn small kind="ghost" title={$t("app.screens.extras.B16.remove", "Remove")} disabled={busy} onPress={() => act('DELETE', `/addons/b16/workouts/${w.id}`, undefined, 'Removed')} /> : null}
        </View>
      </Card>)}
      {!d.log.length ? <Empty text="No workouts yet this week. Log the first one." /> : null}
    </>}
  </Screen>{toast}</View>;
}
export const WorkoutPair = withVault('WorkoutPair', WorkoutPairScreen);

// ---------------- Packing Kits ----------------
type Kit = { id: string; name: string; items: string[]; uses: number; at: number };
type PackItem = { id: string; text: string; done: boolean; byUser: U };
type PackList = { id: string; title: string; createdBy: U; mine: boolean; items: PackItem[]; done: number; total: number; at: number };
function PackingKitsScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast();
  const [lists, err, reload] = useLoad<PackList[]>(cid ? `/addons/b16/convs/${cid}/packing` : null);
  const [kits, kErr, reloadKits] = useLoad<Kit[]>('/addons/b16/packing/templates');
  const { busy, act } = useAct(() => { reload(); reloadKits(); }, show);
  const [edit, setEdit] = useState<Kit | null>(null); const [name, setName] = useState(''); const [items, setItems] = useState(''); const [title, setTitle] = useState('');
  const [adds, setAdds] = useState<Record<string, string>>({});
  const startEdit = (k: Kit | null) => { setEdit(k); setName(k?.name ?? ''); setItems(k ? k.items.join('\n') : ''); };
  const saveKit = () => act(edit ? 'PUT' : 'POST', edit ? `/addons/b16/packing/templates/${edit.id}` : '/addons/b16/packing/templates', { name: name.trim(), items: lines(items) }, edit ? 'Kit updated' : 'Kit saved')
    .then(r => { if (r) startEdit(null); });
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B16.packing_kits", "Packing Kits")} sub={$t("app.screens.extras.B16.reusable_packing_lists_unpack_one_into_t", "Reusable packing lists — unpack one into this chat")} />
    <Text style={T.h3}>{$t("app.screens.extras.B16.lists_in_this_chat", "Lists in this chat")}</Text>
    {!lists ? <Wait err={err} retry={reload} /> : lists.map(p => <Card key={p.id} style={{ marginTop: S.sm }}>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}><Text style={[T.h3, { flex: 1 }]}>{p.title}</Text><Tag label={`${p.done}/${p.total}`} color={p.done === p.total && p.total ? GREEN : C.violet} /></View>
      <Text style={[T.small, { marginTop: 2 }]}>{$t("app.screens.extras.B16.by", "by")} {p.createdBy?.name ?? 'Member'} · {ago(p.at)}</Text>
      <Bar pct={p.total ? (100 * p.done) / p.total : 0} color={p.done === p.total && p.total ? GREEN : C.violet} />
      {p.items.map(i => <Pressable key={i.id} {...HOLDS} disabled={busy} accessibilityRole="checkbox" accessibilityState={{ checked: i.done }} aria-checked={i.done}
        onPress={() => act('PATCH', `/addons/b16/packing/${p.id}`, { toggle: i.id })} style={{ flexDirection: 'row', alignItems: 'center', paddingVertical: 8 }}>
        <Ev motionKey="hush.r72_hush_extras_pack_item_tick" kind="pop" trigger={i.done} style={{ flex: 1 }}><Text style={[T.body, { textDecorationLine: i.done ? 'line-through' : 'none', color: i.done ? C.inkSoft : C.ink }]}>{i.done ? <SkyGlyph name="check" off="✓" /> : '☐'} {i.text}</Text></Ev>
        {i.done && i.byUser ? <Text style={T.tiny}>{i.byUser.name}</Text> : null}
        <Pressable accessibilityRole="button" hitSlop={8} accessibilityLabel={`Remove ${i.text}`} disabled={busy} onPress={() => act('PATCH', `/addons/b16/packing/${p.id}`, { remove: i.id })}><Text style={[T.small, { marginLeft: 10 }]}>✕</Text></Pressable>
      </Pressable>)}
      <View style={{ flexDirection: 'row', gap: 8, alignItems: 'flex-end' }}>
        <View style={{ flex: 1 }}><Field value={adds[p.id] ?? ''} onChangeText={t => setAdds({ ...adds, [p.id]: t })} maxLength={100} placeholder={$t("app.screens.extras.B16.add_an_item", "Add an item")} /></View>
        <Btn small title={$t("app.screens.extras.B16.add", "Add")} disabled={busy || !(adds[p.id] ?? '').trim()} style={{ marginBottom: 12 }}
          onPress={() => act('PATCH', `/addons/b16/packing/${p.id}`, { add: (adds[p.id] ?? '').trim() }).then(r => { if (r) setAdds({ ...adds, [p.id]: '' }); })} />
      </View>
      {p.mine ? <Btn small kind="ghost" title={$t("app.screens.extras.B16.delete_list", "Delete list")} disabled={busy} onPress={() => act('DELETE', `/addons/b16/packing/${p.id}`, undefined, 'Deleted')} /> : null}
    </Card>)}
    {lists && !lists.length ? <Empty text="No packing lists here yet. Unpack one of your kits below." /> : null}

    <Text style={[T.h3, { marginTop: S.lg }]}>{$t("app.screens.extras.B16.my_kits", "My kits")}</Text>
    <Field label={$t("app.screens.extras.B16.list_title_in_this_chat_optional", "List title in this chat (optional)")} value={title} onChangeText={setTitle} maxLength={80} placeholder={$t("app.screens.extras.B16.goa_dec_24_27", "Goa, Dec 24–27")} />
    {!kits ? <Wait err={kErr} retry={reloadKits} /> : kits.map(k => <Card key={k.id} style={{ marginTop: S.sm }}>
      <Text style={T.h3}>{k.name}</Text>
      <Text style={[T.small, { marginTop: 2 }]} numberOfLines={2}>{k.items.length} {$t("app.screens.extras.B16.items_used", "items · used")} {k.uses}× · {k.items.join(', ')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>
        <Btn small icon="send" title={$t("app.screens.extras.B16.unpack_here", "Unpack here")} disabled={busy || !cid} onPress={() => act('POST', `/addons/b16/packing/templates/${k.id}/use`, { convId: cid, title: title.trim() }, 'Shared in chat').then(r => { if (r) setTitle(''); })} />
        <Btn small kind="ghost" title={$t("app.screens.extras.B16.edit", "Edit")} onPress={() => startEdit(k)} />
        <Btn small kind="ghost" title={$t("app.screens.extras.B16.delete", "Delete")} disabled={busy} onPress={() => act('DELETE', `/addons/b16/packing/templates/${k.id}`, undefined, 'Kit deleted')} />
      </View>
    </Card>)}
    {kits && !kits.length ? <Empty text="No kits yet. Make one for trips you take often." /> : null}
    <Card style={{ marginTop: S.md }}>
      <Text style={T.h3}>{edit ? `Edit “${edit.name}”` : 'New kit'}</Text>
      <Field label={$t("app.screens.extras.B16.kit_name", "Kit name")} value={name} onChangeText={setName} maxLength={60} placeholder={$t("app.screens.extras.B16.weekend_trek", "Weekend trek")} />
      <Field label={$t("app.screens.extras.B16.items_one_per_line", "Items (one per line)")} value={items} onChangeText={setItems} multiline placeholder={'Water bottle\nRain jacket\nPower bank'} />
      <Btn title={edit ? 'Save changes' : 'Save kit'} icon="check" disabled={busy || !name.trim() || !lines(items).length} onPress={saveKit} />
      {edit ? <Btn small kind="ghost" title={$t("app.screens.extras.B16.cancel", "Cancel")} onPress={() => startEdit(null)} style={{ marginTop: 8 }} /> : null}
    </Card>
  </Screen>{toast}</View>;
}
export const PackingKits = withVault('PackingKits', PackingKitsScreen);

// ---------------- Mood Weather ----------------
const SKY_C: Record<string, string> = { sunny: '#F5A524', partly: '#C9A400', cloudy: '#8B8D98', rainy: '#3E63DD', stormy: '#6E56CF' };
type Weather = { day: string; skies: { sky: string; label: string }[]; forecast: string | null; forecastLabel: string | null; counts: Record<string, number>; reported: number; members: number;
  mine: { sky: string; note: string } | null; people: { id?: string | null; user: U; sky: string | null; note: string }[]; week: { day: string; forecast: string | null; reports: number }[] };
function MoodWeatherScreen({ route, navigation }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast();
  const [d, err, reload] = useLoad<Weather>(cid ? `/addons/b16/convs/${cid}/weather` : null); const { busy, act } = useAct(reload, show);
  const [note, setNote] = useState('');
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B16.mood_weather", "Mood Weather")} sub={$t("app.screens.extras.B16.what_s_the_weather_inside_you_today", "What’s the weather inside you today?")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card style={{ alignItems: 'center', backgroundColor: C.violetSoft }}>
        <Text style={T.tiny}>{$t("app.screens.extras.B16.group_forecast", "GROUP FORECAST")}</Text>
        {d.forecast ? <SkyIcon sky={d.forecast} size={64} /> : null}
        <Text style={T.h2}>{d.forecastLabel ?? 'No reports yet'}</Text>
        <Text style={T.small}>{d.reported} {$t("app.screens.extras.B16.of", "of")} {d.members} {$t("app.screens.extras.B16.reported_today", "reported today")}</Text>
      </Card>
      <Card style={{ marginTop: S.md }}>
        <Text style={T.h3}>{d.mine ? 'Your weather today — tap to change' : 'Set your weather'}</Text>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginVertical: S.md }}>
          {d.skies.map(s => <Pressable accessibilityRole="button" key={s.sky} disabled={busy} accessibilityLabel={s.label} accessibilityState={{ selected: d.mine?.sky === s.sky }}
            onPress={() => act('PUT', `/addons/b16/convs/${cid}/weather`, { sky: s.sky, note: note.trim() || d.mine?.note || '' }, `${s.label} — saved`)}
            style={{ alignItems: 'center', padding: 6, borderRadius: 14, borderWidth: 2, borderColor: d.mine?.sky === s.sky ? SKY_C[s.sky] : 'transparent' }}>
            <SkyIcon sky={s.sky} size={34} /><Text style={T.tiny}>{d.counts[s.sky] ?? 0}</Text></Pressable>)}
        </View>
        <Field value={note} onChangeText={setNote} maxLength={100} placeholder={d.mine?.note || 'Add a line (optional), then tap a sky'} />
        {d.mine ? <Btn small kind="ghost" title={$t("app.screens.extras.B16.clear_my_weather", "Clear my weather")} disabled={busy} onPress={() => act('DELETE', `/addons/b16/convs/${cid}/weather`, undefined, 'Cleared')} /> : null}
      </Card>
      <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.extras.B16.mood_not_medical", "Everybody in this group sees it. This is not medical advice.")}</Text>
      {d.mine?.sky === 'stormy' ? <Btn small kind="ghost" title={$t("app.screens.extras.B16.find_help_now", "Find help now")} onPress={() => navigation.navigate('PageView', { slug: 'sos-lane' })} style={{ marginTop: 8, alignSelf: 'flex-start' }} /> : null}
      <Text style={[T.h3, { marginTop: S.lg }]}>{$t("app.screens.extras.B16.today_in_the_group", "Today in the group")}</Text>
      {d.people.map(p => <Card key={p.user?.id} style={{ marginTop: S.sm }}>
        <View style={{ flexDirection: 'row', alignItems: 'center' }}>
          <View style={{ width: 28, marginRight: 10, alignItems: 'center' }}>{p.sky ? <SkyIcon sky={p.sky} size={26} /> : <Text style={T.small}>·</Text>}</View>
          <View style={{ flex: 1 }}><Text style={T.body}>{p.user?.name ?? 'Member'}</Text>{p.note ? <Text style={T.small}>“{p.note}”</Text> : !p.sky ? <Text style={T.small}>{$t("app.screens.extras.B16.not_reported_yet", "Not reported yet")}</Text> : null}</View>
          {p.note && p.id ? <Btn small kind="ghost" icon="flag" title={$t("app.screens.extras.B16.report", "Report")} onPress={() => navigation.navigate('SpeakUp', { target: { type: 'mood', id: p.id } })} /> : null}
        </View>
      </Card>)}
      <Text style={[T.h3, { marginTop: S.lg }]}>{$t("app.screens.extras.B16.last_7_days", "Last 7 days")}</Text>
      <Card style={{ marginTop: S.sm }}><View style={{ flexDirection: 'row' }}>
        {d.week.map(w => <View key={w.day} style={{ flex: 1, alignItems: 'center' }}>{w.forecast ? <SkyIcon sky={w.forecast} size={24} /> : <Text style={T.small}>·</Text>}<Text style={T.tiny}>{w.day.slice(8)}</Text></View>)}
      </View></Card>
    </>}
  </Screen>{toast}</View>;
}
export const MoodWeather = withVault('MoodWeather', MoodWeatherScreen);

// ---------------- Question of the Night ----------------
type NightQ = { id: string; night: string; question: string; answered: boolean; theyAnswered: boolean; revealed: boolean; mine: string | null; theirs: string | null; them: U; at: number };
type NightView = { open: boolean; opensAt: number; closesAt: number; localHour: number; tonight: NightQ | null; past: NightQ[] };
const TZ = -new Date().getTimezoneOffset();
function NightQuestionScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast();
  const [d, err, reload] = useLoad<NightView>(cid ? `/addons/b16/convs/${cid}/night?tz=${TZ}` : null); const { busy, act } = useAct(reload, show);
  const [text, setText] = useState('');
  const t = d?.tonight;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B16.question_of_the_night", "Question of the Night")} sub={$t("app.screens.extras.B16.one_question_each_night_answers_unlock_w", "One question each night — answers unlock when you both reply")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      {!d.open || !t ? <Card style={{ alignItems: 'center' }}>
        <Icon name="clock" size={44} color={C.violet} />
        <Text style={[T.h3, { marginTop: 6, textAlign: 'center' }]}>{$t("app.screens.extras.B16.tonight_s_question_opens_at", "Tonight’s question opens at")} {String(d.opensAt).padStart(2, '0')}:00</Text>
        <Text style={[T.small, { textAlign: 'center', marginTop: 4 }]}>{$t("app.screens.extras.B16.come_back_this_evening_it_stays_open_unt", "Come back this evening — it stays open until")} {String(d.closesAt).padStart(2, '0')}:00.</Text>
      </Card> : <Card style={{ backgroundColor: C.violetSoft }}>
        <Text style={T.tiny}>{$t("app.screens.extras.B16.tonight", "TONIGHT ·")} {t.night}</Text>
        <Text style={[T.h2, { marginTop: 6 }]}>{t.question}</Text>
        {t.revealed ? <View style={{ marginTop: S.md }}>
          <Text style={T.tiny}>{$t("app.screens.extras.B16.you", "YOU")}</Text><Text style={T.body}>{t.mine}</Text>
          <Text style={[T.tiny, { marginTop: 10 }]}>{(t.them?.name ?? 'THEM').toUpperCase()}</Text><Text style={T.body}>{t.theirs}</Text>
        </View> : <View style={{ marginTop: S.md }}>
          <Text style={[T.small, { marginBottom: 8 }]}>{t.answered ? (t.theyAnswered ? '' : `Your answer is in. Waiting for ${t.them?.name ?? 'them'}…`) : t.theyAnswered ? `${t.them?.name ?? 'They'} answered — reply to unlock both.` : 'Neither of you has answered yet.'}</Text>
          <Field value={text} onChangeText={setText} multiline maxLength={500} placeholder={t.mine ?? 'Your answer'} />
          <Btn title={t.answered ? 'Update my answer' : 'Answer'} icon="send" disabled={busy || !text.trim()}
            onPress={() => act('POST', `/addons/b16/convs/${cid}/night`, { text: text.trim(), tz: TZ }, 'Answer saved').then(r => { if (r) setText(''); })} />
        </View>}
      </Card>}
      <Text style={[T.h3, { marginTop: S.lg }]}>{$t("app.screens.extras.B16.past_nights", "Past nights")}</Text>
      {d.past.map(n => <Ev key={n.id} motionKey="hush.r72_hush_extras_night_question_fade" kind="rise"><Card style={{ marginTop: S.sm }}>
        <Text style={T.tiny}>{n.night}</Text><Text style={[T.body, { fontWeight: '700', marginTop: 2 }]}>{n.question}</Text>
        <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.extras.B16.you_2", "You:")} {n.mine}</Text><Text style={T.small}>{n.them?.name ?? 'Them'}: {n.theirs}</Text>
      </Card></Ev>)}
      {!d.past.length ? <Empty text="Nights you both answered will show up here." /> : null}
    </>}
  </Screen>{toast}</View>;
}
export const NightQuestion = withVault('NightQuestion', NightQuestionScreen);

// ---------------- Lost & Found Board ----------------
type Lost = { id: string; kind: 'lost' | 'found'; item: string; details: string; place: string; by: U; mine: boolean; seen: U[]; iSaw: boolean; resolved: boolean; resolution: string; resolvedAt: number | null; at: number };
function LostFoundBoardScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [status, setStatus] = useState<'open' | 'resolved'>('open');
  const [d, err, reload] = useLoad<Lost[]>(cid ? `/addons/b16/convs/${cid}/lost?status=${status}` : null); const { busy, act } = useAct(reload, show);
  const [kind, setKind] = useState<'lost' | 'found'>('lost'); const [item, setItem] = useState(''); const [place, setPlace] = useState(''); const [details, setDetails] = useState('');
  const [res, setRes] = useState<Record<string, string>>({});
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B16.lost_found", "Lost & Found")} sub={$t("app.screens.extras.B16.lost_something_found_something_tell_the_", "Lost something? Found something? Tell the group")} />
    <Card>
      <View style={{ flexDirection: 'row', gap: 6, marginBottom: S.sm }}>
        <Chip label={$t("app.screens.extras.B16.i_lost_something", "I lost something")} active={kind === 'lost'} onPress={() => setKind('lost')} />
        <Chip label={$t("app.screens.extras.B16.i_found_something", "I found something")} active={kind === 'found'} onPress={() => setKind('found')} />
      </View>
      <Field label={$t("app.screens.extras.B16.item", "Item")} value={item} onChangeText={setItem} maxLength={80} placeholder={$t("app.screens.extras.B16.blue_umbrella", "Blue umbrella")} />
      <Field label={$t("app.screens.extras.B16.where", "Where")} value={place} onChangeText={setPlace} maxLength={80} placeholder={$t("app.screens.extras.B16.third_wave_cafe", "Third Wave Cafe")} />
      <Field label={$t("app.screens.extras.B16.details_optional", "Details (optional)")} value={details} onChangeText={setDetails} maxLength={280} multiline placeholder={$t("app.screens.extras.B16.has_a_wooden_handle", "Has a wooden handle")} />
      <Btn title={$t("app.screens.extras.B16.post_to_the_board", "Post to the board")} icon="pin" disabled={busy || item.trim().length < 2}
        onPress={() => act('POST', `/addons/b16/convs/${cid}/lost`, { kind, item: item.trim(), place: place.trim(), details: details.trim() }, 'Posted').then(r => { if (r) { setItem(''); setPlace(''); setDetails(''); } })} />
    </Card>
    <View style={{ flexDirection: 'row', gap: 6, marginTop: S.lg }}>
      <Chip label={$t("app.screens.extras.B16.open", "Open")} active={status === 'open'} onPress={() => setStatus('open')} />
      <Chip label={$t("app.screens.extras.B16.resolved", "Resolved")} active={status === 'resolved'} onPress={() => setStatus('resolved')} />
    </View>
    {!d ? <Wait err={err} retry={reload} /> : d.map(x => <Card key={x.id} style={{ marginTop: S.md }}>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}>
        <Text style={[T.h3, { flex: 1 }]}>{x.item}</Text>
        <Tag label={x.resolved ? 'RESOLVED' : x.kind === 'lost' ? 'LOST' : 'FOUND'} color={x.resolved ? GREEN : x.kind === 'lost' ? C.pink : C.violet} />
      </View>
      <Text style={[T.small, { marginTop: 2 }]}>{x.place ? `${x.place} · ` : ''}{x.by?.name ?? 'Member'} · {ago(x.at)}</Text>
      {x.details ? <Text style={[T.body, { marginTop: 6 }]}>{x.details}</Text> : null}
      {x.seen.length ? <Text style={[T.small, { marginTop: 6 }]}>{x.kind === 'lost' ? 'Seen by' : 'Might be'}: {x.seen.map(s => s?.name).join(', ')}</Text> : null}
      {x.resolved ? <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.extras.B16.resolved", "Resolved")}{x.resolution ? `: ${x.resolution}` : ''}</Text> : x.mine ? <View style={{ marginTop: 8 }}>
        <Field value={res[x.id] ?? ''} onChangeText={t => setRes({ ...res, [x.id]: t })} maxLength={140} placeholder={$t("app.screens.extras.B16.how_it_ended_optional", "How it ended (optional)")} />
        <View style={{ flexDirection: 'row', gap: 8 }}>
          <Btn small kind="ink" icon="check" title={$t("app.screens.extras.B16.mark_resolved", "Mark resolved")} disabled={busy} onPress={() => act('POST', `/addons/b16/lost/${x.id}/resolve`, { note: (res[x.id] ?? '').trim() }, 'Resolved')} />
          <Btn small kind="ghost" title={$t("app.screens.extras.B16.delete", "Delete")} disabled={busy} onPress={() => act('DELETE', `/addons/b16/lost/${x.id}`, undefined, 'Deleted')} />
        </View>
      </View> : <Btn small kind={x.iSaw ? 'ghost' : 'prism'} icon="eye" disabled={busy} style={{ marginTop: 8 }}
        title={x.iSaw ? 'Undo' : x.kind === 'lost' ? 'I’ve seen it' : 'That’s mine'} onPress={() => act('POST', `/addons/b16/lost/${x.id}/seen`, undefined, x.iSaw ? undefined : `Told ${x.by?.name ?? 'them'}`)} />}
    </Card>)}
    {d && !d.length ? <Empty text={status === 'open' ? 'Nothing lost or found right now.' : 'No resolved posts yet.'} /> : null}
  </Screen>{toast}</View>;
}
export const LostFoundBoard = withVault('LostFoundBoard', LostFoundBoardScreen);

export const SCREENS: Record<string, React.ComponentType<any>> = { RecipeSwap, WorkoutPair, PackingKits, MoodWeather, NightQuestion, LostFoundBoard };
export const ENTRIES: AddonEntry[] = [
  { route: 'RecipeSwap', title: 'Recipe Swap', sub: 'Share recipe cards in a chat; save the good ones', icon: 'book', module: 'hush', flag: 'hush.recipeSwap', needsConv: true },
  { route: 'WorkoutPair', title: 'Workout Pair', sub: 'Log workouts with a friend; weekly totals side by side', icon: 'flame', module: 'hush', flag: 'hush.workoutPair', needsConv: true },
  { route: 'PackingKits', title: 'Packing Kits', sub: 'Reusable packing lists, ticked off together', icon: 'archive', module: 'hush', flag: 'hush.packingKits', needsConv: true },
  { route: 'MoodWeather', title: 'Mood Weather', sub: 'Sunny to stormy — the group’s mood forecast', icon: 'smile', module: 'hush', flag: 'hush.moodWeather', needsConv: true },
  { route: 'NightQuestion', title: 'Question of the Night', sub: 'A nightly question; answers unlock together', icon: 'comment', module: 'hush', flag: 'hush.nightQuestion', needsConv: true },
  { route: 'LostFoundBoard', title: 'Lost & Found', sub: 'Post lost and found items in a group', icon: 'search', module: 'hush', flag: 'hush.lostFound', needsConv: true },
];
