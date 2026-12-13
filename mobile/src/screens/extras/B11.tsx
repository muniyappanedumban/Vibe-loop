import { niceDay } from '../../lib/niceDay';
import { t as $t } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import { ReportFlag } from '../../components/ReportFlag';
import { CollapsibleSection } from '../../components/Collapsible';
// Add-on batch 11 (Glow): Playlist Pins · Two-Truths Game · Bucket Board · Throwback Thursday · Vibe Swap · Shoutout Swap.
// Every screen talks to /addons/b11/* — the server enforces each switch (addons.glow.*), privacy, blocks and every rule.
import React, { useCallback, useState } from 'react';
import { View, Text, ActivityIndicator, Pressable, Image, Linking } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import * as ImagePicker from 'expo-image-picker';
import { C, S, T } from '../../theme/tokens';
import { Screen, Header, Card, Row, Section, Btn, Field, Chip, Tag, Bar, useToast } from '../../components/UI';
import { call, useSession } from '../../lib/api';
import { uploadMedia } from '../../lib/uploads';
import { ago } from '../../lib/util';
import type { AddonEntry } from './B2';
import { Mo } from '../../lib/motionKit';

type U = { id: string; name: string; handle: string } | null;
type Show = (m: string, k?: 'ok' | 'err') => void;

function useLoad<X>(path: string | null): [X | null, string | null, () => void] {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (!path) return; setErr(null); call<X>('GET', path).then(setD).catch(e => setErr(e.message)); }, [path]);
  usePulled(load);
  useFocusEffect(load);
  return [d, err, load];
}
const Wait = ({ err, retry }: { err: string | null; retry: () => void }) => err
  ? <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.extras.B11.try_again", "Try again")} onPress={retry} style={{ marginTop: 10 }} /></Card>
  : <ActivityIndicator style={{ marginTop: 30 }} color={C.violet} />;
const Empty = ({ text }: { text: string }) => <Text style={T.small}>{text}</Text>;
function useAct(show: Show, after: () => void) {
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<any>, ok?: string) => { setBusy(true); try { await fn(); after(); if (ok) show(ok); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return { busy, run };
}
const src = (u: string) => ({ uri: u.startsWith('/') ? useSession.getState().apiUrl + u : u });
const Act = ({ label, onPress, color = C.violet, bg = C.violetSoft, a11y }: { label: string; onPress: () => void; color?: string; bg?: string; a11y?: string }) =>
  <Pressable accessibilityRole="button" accessibilityLabel={a11y ?? label} onPress={onPress} hitSlop={6}><Tag label={label} color={color} bg={bg} /></Pressable>;
const nameOf = (u: U) => u?.name ?? 'Someone';
const open = (url: string, show: Show) => Linking.openURL(url).catch(() => show('Could not open that link', 'err'));

// ---------------- Playlist Pins ----------------
type Pin = { id: string; url: string; title: string; artist: string; mood: string; note: string; at: number; user: U; mine: boolean; saves: number; saved: boolean; weekSaves?: number };
const MOODS = ['chill', 'hype', 'happy', 'sad', 'focus', 'romantic', 'nostalgic', 'party'];
export function PlaylistPins() {
  const { toast, show } = useToast();
  const [tab, setTab] = useState<'fresh' | 'top' | 'saved'>('fresh'); const [mood, setMood] = useState<string | null>(null);
  const path = tab === 'top' ? '/addons/b11/pins/top' : tab === 'saved' ? '/addons/b11/pins/saved' : `/addons/b11/pins${mood ? `?mood=${mood}` : ''}`;
  const [d, err, reload] = useLoad<{ pins: Pin[] } | Pin[]>(path); const { busy, run } = useAct(show, reload);
  const [f, setF] = useState({ url: '', title: '', artist: '', note: '', mood: 'chill' });
  const pins: Pin[] | null = !d ? null : Array.isArray(d) ? d : d.pins;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B11.playlist_pins", "Playlist Pins")} sub={$t("app.screens.extras.B11.pin_a_song_with_a_mood_save_the_ones_you", "Pin a song with a mood · save the ones you love")} />
    <Card>
      <Field label={$t("app.screens.extras.B11.song_link", "Song link")} value={f.url} onChangeText={url => setF({ ...f, url })} maxLength={300} autoCapitalize="none" keyboardType="url" placeholder={$t("app.screens.extras.B11.https", "https://…")} />
      <Field label={$t("app.screens.extras.B11.song_title", "Song title")} value={f.title} onChangeText={title => setF({ ...f, title })} maxLength={100} />
      <Field label={$t("app.screens.extras.B11.artist_optional", "Artist (optional)")} value={f.artist} onChangeText={artist => setF({ ...f, artist })} maxLength={80} />
      <Field label={$t("app.screens.extras.B11.why_this_song_optional", "Why this song? (optional)")} value={f.note} onChangeText={note => setF({ ...f, note })} maxLength={140} />
      <Text style={T.tiny}>{$t("app.screens.extras.B11.mood", "MOOD")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}>{MOODS.map(m => <Chip key={m} label={m} active={f.mood === m} onPress={() => setF({ ...f, mood: m })} />)}</View>
      <Btn icon="music" title={busy ? 'Pinning…' : 'Pin it'} disabled={busy || !f.url.trim() || !f.title.trim()}
        onPress={() => run(() => call('POST', '/addons/b11/pins', { url: f.url.trim(), title: f.title.trim(), artist: f.artist.trim(), note: f.note.trim(), mood: f.mood }).then(() => setF({ ...f, url: '', title: '', artist: '', note: '' })), 'Pinned')} />
    </Card>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.md }}>
      <Chip label={$t("app.screens.extras.B11.fresh", "Fresh")} active={tab === 'fresh'} onPress={() => setTab('fresh')} />
      <Chip label={$t("app.screens.extras.B11.top_this_week", "Top this week")} icon="trophy" active={tab === 'top'} onPress={() => setTab('top')} />
      <Chip label={$t("app.screens.extras.B11.my_saved", "My saved")} icon="bookmark" active={tab === 'saved'} onPress={() => setTab('saved')} />
    </View>
    {tab === 'fresh' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>
      <Chip label={$t("app.screens.extras.B11.all_moods", "All moods")} active={!mood} onPress={() => setMood(null)} />{MOODS.map(m => <Chip key={m} label={m} active={mood === m} onPress={() => setMood(m)} />)}
    </View> : null}
    <CollapsibleSection screen="PlaylistPins" id="pins" index={0} title={tab === 'top' ? 'Most saved in the last 7 days' : tab === 'saved' ? 'Your pin list' : 'Fresh pins'}>
      {!pins ? <Wait err={err} retry={reload} /> : <Mo motionKey="glow.r72_glow_extras_playlist_track_slide" trigger={pins.length}><Card>
        {pins.map(p => <Row key={p.id} icon="music" title={`${p.title}${p.artist ? ' · ' + p.artist : ''}`}
          sub={`${p.mood} · ${nameOf(p.user)}${p.mine ? ' (you)' : ''} · ${p.weekSaves ?? p.saves} save${(p.weekSaves ?? p.saves) === 1 ? '' : 's'}${p.note ? ' · ' + p.note : ''}`}
          onPress={() => open(p.url, show)}
          right={<ReportFlag id={`pin:${p.id}`} mine={p.mine}>{p.mine ? <Act label={$t("app.screens.extras.B11.remove", "Remove")} color={C.inkSoft} bg={C.track} onPress={() => !busy && run(() => call('DELETE', `/addons/b11/pins/${p.id}`), 'Removed')} />
            : <Act label={p.saved ? 'Saved' : 'Save'} a11y={p.saved ? 'Remove from saved' : 'Save pin'} onPress={() => !busy && run(() => call('POST', `/addons/b11/pins/${p.id}/save`), p.saved ? 'Removed from your list' : 'Saved to your list')} />}</ReportFlag>} />)}
        {!pins.length ? <Empty text={tab === 'saved' ? 'You haven\'t saved any pins yet.' : tab === 'top' ? 'No saves this week yet.' : 'No pins yet — share the first song.'} /> : null}
      </Card></Mo>}
    </CollapsibleSection>
  </Screen>{toast}</View>;
}

// ---------------- Two-Truths Game ----------------
type Game = { id: string; statements: string[]; author: U; mineGame: boolean; at: number; guesses: number; myGuess: number | null; revealed: boolean; revealAt: number;
  lie: number | null; counts: number[] | null; fooled: number | null; gotIt: boolean | null };
export function TwoTruthsGame({ navigation }: any) {
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<Game[]>('/addons/b11/truths'); const { busy, run } = useAct(show, reload);
  const [st, setSt] = useState(['', '', '']); const [lie, setLie] = useState<number | null>(null);
  const ok = st.every(s => s.trim().length >= 3) && lie !== null;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B11.two_truths_game", "Two-Truths Game")} sub={$t("app.screens.extras.B11.two_truths_one_lie_your_fans_guess", "Two truths, one lie — your Fans guess")} />
    <Card>
      {st.map((s, i) => <Field key={i} label={`Statement ${i + 1}`} value={s} onChangeText={v => setSt(st.map((x, j) => j === i ? v : x))} maxLength={140} />)}
      <Text style={T.tiny}>{$t("app.screens.extras.B11.which_one_is_the_lie_only_you_see_this", "WHICH ONE IS THE LIE? (ONLY YOU SEE THIS)")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}>{[0, 1, 2].map(i => <Chip key={i} label={`#${i + 1}`} active={lie === i} onPress={() => setLie(i)} />)}</View>
      <Btn title={busy ? 'Posting…' : 'Post game'} disabled={busy || !ok} onPress={() => run(() => call('POST', '/addons/b11/truths', { statements: st.map(s => s.trim()), lie }).then(() => { setSt(['', '', '']); setLie(null); }), 'Game posted')} />
    </Card>
    <CollapsibleSection screen="TwoTruthsGame" id="from-you-and-people-you-follow" index={0} title={$t("app.screens.extras.B11.from_you_and_people_you_follow", "From you and people you follow")}>{!d ? <Wait err={err} retry={reload} /> : <Card>
      {d.map(g => <Row key={g.id} icon="bulb" title={`${nameOf(g.author)}${g.mineGame ? ' (you)' : ''}`} sub={`${g.statements[0]} · ${g.guesses} guess${g.guesses === 1 ? '' : 'es'} · ${g.revealed ? 'revealed' : g.myGuess !== null ? 'you guessed' : 'open'}`}
        onPress={() => navigation.navigate('TwoTruthsRound', { id: g.id })} right={<Tag label={g.revealed ? 'REVEALED' : 'OPEN'} color={g.revealed ? C.inkSoft : C.violet} bg={g.revealed ? C.track : C.violetSoft} />} />)}
      {!d.length ? <Empty text="No games yet — post one, or follow people to see theirs." /> : null}
    </Card>}</CollapsibleSection>
  </Screen>{toast}</View>;
}
export function TwoTruthsRound({ route, navigation }: any) {
  const id = route?.params?.id as string | undefined;
  const { toast, show } = useToast(); const [g, err, reload] = useLoad<Game>(id ? `/addons/b11/truths/${id}` : null); const { busy, run } = useAct(show, reload);
  if (!id) return <Screen><Header title={$t("app.screens.extras.B11.two_truths", "Two-Truths")} /><Card><Empty text="Open a game from the list." /></Card></Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B11.spot_the_lie", "Spot the lie")} sub={g ? `${nameOf(g.author)} · ${g.guesses} guess${g.guesses === 1 ? '' : 'es'}${g.revealed ? '' : ` · reveals at ${g.revealAt}`}` : ''} />
    {!g ? <Wait err={err} retry={reload} /> : <>
      {g.revealed && g.gotIt !== null ? <Card style={{ backgroundColor: g.gotIt ? C.moneySoft : C.pinkSoft }}><Text style={T.h2}>{g.gotIt ? 'You spotted it!' : 'You got fooled'}</Text>
        <Text style={T.small}>{g.fooled} {$t("app.screens.extras.B11.of", "of")} {g.guesses} {$t("app.screens.extras.B11.people_were_fooled", "people were fooled.")}</Text></Card> : null}
      {g.statements.map((s, i) => {
        const isLie = g.lie === i; const n = g.counts?.[i] ?? 0;
        return <Card key={i} style={{ marginTop: S.md, borderWidth: 2, borderColor: g.myGuess === i ? C.violet : 'transparent' }}
          onPress={!g.mineGame && !g.revealed && !busy ? () => run(() => call('POST', `/addons/b11/truths/${g.id}/guess`, { pick: i }), 'Guess saved') : undefined}>
          <Text style={T.tiny}>#{i + 1}{g.myGuess === i ? ' · YOUR GUESS' : ''}{g.lie !== null ? (isLie ? ' · THE LIE' : ' · TRUE') : ''}</Text>
          <Text style={[T.body, { marginTop: 4 }]}>{s}</Text>
          {g.counts ? <View style={{ marginTop: 8 }}><Bar pct={g.guesses ? Math.round(100 * n / g.guesses) : 0} color={isLie ? C.pink : C.violet} /><Text style={T.tiny}>{n} {$t("app.screens.extras.B11.picked_this", "picked this")}</Text></View> : null}
        </Card>;
      })}
      <ReportFlag id={`truths:${g.id}`} mine={g.mineGame} />{!g.mineGame && !g.revealed ? <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.extras.B11.tap_the_statement_you_think_is_the_lie_y", "Tap the statement you think is the lie. You can change your guess until the reveal.")}</Text> : null}
      {g.mineGame ? <View style={{ marginTop: S.md, gap: 8 }}>
        {!g.revealed ? <Btn title={busy ? 'Revealing…' : 'Reveal the lie now'} disabled={busy} onPress={() => run(() => call('POST', `/addons/b11/truths/${g.id}/reveal`), 'Revealed')} /> : null}
        <Btn kind="danger" title={$t("app.screens.extras.B11.delete_game", "Delete game")} disabled={busy} onPress={() => run(() => call('DELETE', `/addons/b11/truths/${g.id}`).then(() => navigation.goBack()), 'Deleted')} />
      </View> : null}
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Bucket Board ----------------
type Item = { id: string; text: string; done: boolean; doneAt: number | null; photoUrl: string | null; at: number; user: U; mine: boolean; meToo: number; meTooed: boolean; meTooBy: U[] | null };
type Board = { user: U; items: Item[]; done: number; max?: number; friend?: boolean };
function ItemCard({ i, busy, run, onPerson, onDone }: { i: Item; busy: boolean; run: (fn: () => Promise<any>, ok?: string) => void; onPerson?: () => void; onDone?: () => void }) {
  return <Card style={{ marginBottom: S.md }}>
    <Pressable disabled={!onPerson} onPress={onPerson} accessibilityRole={onPerson ? 'link' : undefined}><Text style={T.tiny}>{i.mine ? 'YOUR BOARD' : nameOf(i.user).toUpperCase()}{i.done ? ' · DONE' : ''}</Text></Pressable>
    <Text style={[T.body, { marginTop: 4, textDecorationLine: i.done ? 'line-through' : 'none' }]}>{i.text}</Text>
    {i.photoUrl ? <Image source={src(i.photoUrl)} style={{ width: '100%', height: 160, borderRadius: 10, marginTop: 8 }} accessibilityLabel={`Proof: ${i.text}`} /> : null}
    <Text style={[T.small, { marginTop: 6 }]}>{i.meToo} {$t("app.screens.extras.B11.me_too", "me too")}{i.meTooBy?.length ? ` · ${i.meTooBy.map(nameOf).join(', ')}` : ''}{i.doneAt ? ` · done ${ago(i.doneAt)}` : ''}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>
      {i.mine ? <>
        {!i.done && onDone ? <Act label={$t("app.screens.extras.B11.mark_done_with_a_photo", "Mark done with a photo")} onPress={onDone} /> : null}
        {i.done ? <Act label={$t("app.screens.extras.B11.reopen", "Reopen")} color={C.inkSoft} bg={C.track} onPress={() => !busy && run(() => call('POST', `/addons/b11/bucket/${i.id}/reopen`), 'Back on the list')} /> : null}
        <Act label={$t("app.screens.extras.B11.delete", "Delete")} color={C.pink} bg={C.pinkSoft} onPress={() => !busy && run(() => call('DELETE', `/addons/b11/bucket/${i.id}`), 'Deleted')} />
      </> : <Act label={i.meTooed ? 'Me too ✓' : 'Me too'} onPress={() => !busy && run(() => call('POST', `/addons/b11/bucket/${i.id}/metoo`), i.meTooed ? 'Removed' : 'Added — they\'ll know')} />}<ReportFlag id={`bucket:${i.id}`} mine={i.mine} />
    </View>
  </Card>;
}
export function BucketBoard({ navigation }: any) {
  const { toast, show } = useToast();
  const [tab, setTab] = useState<'mine' | 'friends'>('mine');
  const [d, err, reload] = useLoad<Board>('/addons/b11/bucket'); const [fr, ferr, freload] = useLoad<Item[]>('/addons/b11/bucket/friends');
  const { busy, run } = useAct(show, () => { reload(); freload(); });
  const [txt, setTxt] = useState('');
  const done = async (i: Item) => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.85, preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Compatible }); if (r.canceled) return;
    const a = r.assets[0];
    await run(async () => { const up = await uploadMedia(a.uri, a.mimeType ?? 'image/jpeg', a.fileName ?? 'bucket.jpg'); await call('POST', `/addons/b11/bucket/${i.id}/done`, { photoUrl: up.url }); }, 'Ticked off!');
  };
  const person = (u: U) => u && navigation.navigate('BucketBoardPerson', { uid: u.id });
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B11.bucket_board", "Bucket Board")} sub={$t("app.screens.extras.B11.your_public_bucket_list_friends_can_say_", "Your public bucket list · friends can say me too")} />
    <View style={{ flexDirection: 'row', gap: 6 }}>
      <Chip label={$t("app.screens.extras.B11.my_board", "My board")} active={tab === 'mine'} onPress={() => setTab('mine')} /><Chip label={$t("app.screens.extras.B11.friends", "Friends")} icon="users" active={tab === 'friends'} onPress={() => setTab('friends')} />
    </View>
    {tab === 'mine' ? <>
      <Card style={{ marginTop: S.md }}>
        <Field label={$t("app.screens.extras.B11.add_to_your_board", "Add to your board")} value={txt} onChangeText={setTxt} maxLength={120} placeholder={$t("app.screens.extras.B11.watch_a_sunrise_from_a_mountain", "Watch a sunrise from a mountain")} />
        <Btn title={busy ? 'Adding…' : 'Add item'} disabled={busy || txt.trim().length < 3} onPress={() => run(() => call('POST', '/addons/b11/bucket', { text: txt.trim() }).then(() => setTxt('')), 'Added')} />
      </Card>
      <Section title={d ? `${d.done} of ${d.items.length} done${d.max ? ` · up to ${d.max}` : ''}` : 'Your items'}>
        {!d ? <Wait err={err} retry={reload} /> : <>
          {d.items.length ? <View style={{ marginBottom: S.md }}><Bar pct={Math.round(100 * d.done / d.items.length)} /></View> : null}
          {d.items.map(i => <ItemCard key={i.id} i={i} busy={busy} run={run} onDone={() => !busy && done(i)} />)}
          {!d.items.length ? <Card><Empty text="Your board is empty — add the first dream." /></Card> : null}
        </>}
      </Section>
    </> : <Section title={$t("app.screens.extras.B11.from_your_friends", "From your friends")}>
      {!fr ? <Wait err={ferr} retry={freload} /> : <>
        {fr.map(i => <ItemCard key={i.id} i={i} busy={busy} run={run} onPerson={() => person(i.user)} />)}
        {!fr.length ? <Card><Empty text="None of your friends have added items yet." /></Card> : null}
      </>}
    </Section>}
  </Screen>{toast}</View>;
}
export function BucketBoardPerson({ route }: any) {
  const uid = route?.params?.uid as string | undefined;
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<Board>(uid ? `/addons/b11/bucket/user/${uid}` : null); const { busy, run } = useAct(show, reload);
  if (!uid) return <Screen><Header title={$t("app.screens.extras.B11.bucket_board", "Bucket Board")} /><Card><Empty text="Open a board from Bucket Board." /></Card></Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={d ? `${nameOf(d.user)}'s board` : 'Bucket Board'} sub={d ? `${d.done} of ${d.items.length} done${d.friend ? '' : ' · only friends can say me too'}` : ''} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      {d.items.map(i => <ItemCard key={i.id} i={i} busy={busy} run={run} />)}
      {!d.items.length ? <Card><Empty text="Nothing on this board yet." /></Card> : null}
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Throwback Thursday ----------------
type PostB = { id: string; text: string; mediaUrl: string | null; mediaKind: string | null; hue: number; at: number };
type TbEntry = { id: string; caption: string; at: number; user: U; mine: boolean; post: PostB };
type Prompt = { id: string; week: string; text: string; opensAt: number; closesAt: number; open: boolean; entries: number };
type Tb = { prompt: Prompt | null; entries: TbEntry[]; mine: TbEntry | null; minAgeDays: number; past: Prompt[] };
const PostThumb = ({ p }: { p: PostB }) => <View style={{ marginTop: 8, padding: 10, borderRadius: 10, backgroundColor: C.bg }}>
  {p.mediaUrl && p.mediaKind !== 'video' ? <Image source={src(p.mediaUrl)} style={{ width: '100%', height: 150, borderRadius: 8, marginBottom: 6 }} accessibilityLabel={$t("app.screens.extras.B11.original_post", "Original post")} /> : null}
  <Text style={T.small} numberOfLines={3}>{p.text || (p.mediaKind === 'video' ? '(video post)' : '(media post)')}</Text>
  <Text style={T.tiny}>{$t("app.screens.extras.B11.originally_posted", "Originally posted")} {new Date(p.at).toLocaleDateString('en-IN')}</Text>
</View>;
export function ThrowbackThursday() {
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<Tb>('/addons/b11/throwback');
  const [posts, perr, preload] = useLoad<PostB[]>('/addons/b11/throwback-posts'); const { busy, run } = useAct(show, () => { reload(); preload(); });
  const [pick, setPick] = useState<string | null>(null); const [cap, setCap] = useState('');
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B11.throwback_thursday", "Throwback Thursday")} sub={$t("app.screens.extras.B11.a_weekly_prompt_bring_back_one_of_your_o", "A weekly prompt — bring back one of your old posts")} />
    {!d ? <Wait err={err} retry={reload} /> : !d.prompt ? <Card><Empty text="This week's throwback hasn't been unlocked yet — check back on Thursday." /></Card> : <>
      <Card style={{ backgroundColor: C.violetSoft }}>
        <Text style={T.tiny}>{$t("app.screens.extras.B11.this_week", "THIS WEEK ·")} {d.prompt.week} · CLOSES {new Date(d.prompt.closesAt).toLocaleDateString('en-IN')}</Text>
        <Text style={[T.h2, { marginTop: 4 }]}>{d.prompt.text}</Text>
      </Card>
      <CollapsibleSection screen="ThrowbackThursday" id="your-throwback" index={0} title={d.mine ? 'Change your throwback' : 'Your throwback'}><Card>
        <Text style={T.small}>{$t("app.screens.extras.B11.pick_one_of_your_posts_at_least", "Pick one of your posts at least")} {d.minAgeDays} {$t("app.screens.extras.B11.days_old", "days old.")}</Text>
        {!posts ? <Wait err={perr} retry={preload} /> : !posts.length ? <Empty text="You don't have a post that's old enough yet." /> : posts.slice(0, 20).map(p =>
          <Row key={p.id} icon={p.mediaUrl ? 'image' : 'text'} title={(p.text || '(media post)').slice(0, 60)} sub={new Date(p.at).toLocaleDateString('en-IN')} onPress={() => setPick(p.id)}
            right={pick === p.id ? <Tag label={$t("app.screens.extras.B11.picked", "PICKED")} /> : undefined} />)}
        <Field label={$t("app.screens.extras.B11.caption", "Caption")} value={cap} onChangeText={setCap} maxLength={200} placeholder={$t("app.screens.extras.B11.where_it_all_began", "Where it all began…")} />
        <Btn icon="undo" title={busy ? 'Posting…' : d.mine ? 'Replace my throwback' : 'Post throwback'} disabled={busy || !pick || cap.trim().length < 2}
          onPress={() => run(() => call('POST', `/addons/b11/throwback/${d.prompt!.id}/entry`, { postId: pick, caption: cap.trim() }).then(() => { setPick(null); setCap(''); }), 'Throwback posted')} />
      </Card></CollapsibleSection>
      <CollapsibleSection screen="ThrowbackThursday" id="throwbacks" index={1} title={`Throwbacks (${d.entries.length})`}>
        {d.entries.map(e => <Card key={e.id} style={{ marginBottom: S.md }}>
          <Text style={T.tiny}>{nameOf(e.user).toUpperCase()}{e.mine ? ' (YOU)' : ''} · {ago(e.at)}</Text>
          <Text style={[T.body, { marginTop: 4 }]}>{e.caption}</Text>
          <Mo motionKey="glow.r72_glow_extras_throwback_sepia_fade"><PostThumb p={e.post} /></Mo><ReportFlag id={`throwback:${e.id}`} mine={e.mine} />
          {e.mine ? <View style={{ marginTop: 8, flexDirection: 'row' }}><Act label={$t("app.screens.extras.B11.remove", "Remove")} color={C.pink} bg={C.pinkSoft} onPress={() => !busy && run(() => call('DELETE', `/addons/b11/throwback/entries/${e.id}`), 'Removed')} /></View> : null}
        </Card>)}
        {!d.entries.length ? <Card><Empty text="No throwbacks yet — be the first." /></Card> : null}
      </CollapsibleSection>
    </>}
    {d?.past.length ? <CollapsibleSection screen="ThrowbackThursday" id="past-prompts" index={2} title={$t("app.screens.extras.B11.past_prompts", "Past prompts")}><Card>{d.past.map(p => <Row key={p.id} icon="archive" title={p.text} sub={`${p.week} · ${p.entries} throwback${p.entries === 1 ? '' : 's'}`} />)}</Card></CollapsibleSection> : null}
  </Screen>{toast}</View>;
}

// ---------------- Vibe Swap ----------------
type Rec = { kind: string; title: string; note: string; url: string | null; at: number };
type Pair = { id: string; month: string; partner: U; mine: Rec | null; theirs: Rec | null; theySent: boolean; complete: boolean };
type Swap = { month: string; nextMonth: string; pairedThisMonth: boolean; joinedThisMonth: boolean; joinedNextMonth: boolean; optedIn: number; pair: Pair | null; history: Pair[]; kinds: string[] };
const RecView = ({ r, show }: { r: Rec; show: Show }) => <View style={{ marginTop: 6 }}>
  <Text style={T.body}>{r.kind.toUpperCase()} · {r.title}</Text>{r.note ? <Text style={T.small}>{r.note}</Text> : null}
  {r.url ? <View style={{ marginTop: 6, flexDirection: 'row' }}><Act label={$t("app.screens.extras.B11.open_link", "Open link")} onPress={() => open(r.url!, show)} /></View> : null}
</View>;
export function VibeSwap() {
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<Swap>('/addons/b11/swap'); const { busy, run } = useAct(show, reload);
  const [f, setF] = useState({ kind: 'song', title: '', note: '', url: '' });
  const waiting = d ? (d.pairedThisMonth ? d.joinedNextMonth : d.joinedThisMonth) : false;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B11.vibe_swap", "Vibe Swap")} sub={$t("app.screens.extras.B11.a_random_partner_each_month_swap_one_rec", "A random partner each month · swap one recommendation")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card>
        <Row icon="users" title={waiting ? `You're in for ${niceDay(d.pairedThisMonth ? d.nextMonth : d.month)}` : 'Not joined yet'}
          sub={d.pairedThisMonth ? `This month is paired · ${d.optedIn} waiting for ${niceDay(d.nextMonth)}` : `${d.optedIn} opted in · pairing happens during ${niceDay(d.month)}`} />
        {waiting ? <Btn kind="ghost" title={$t("app.screens.extras.B11.leave_the_queue", "Leave the queue")} disabled={busy} onPress={() => run(() => call('POST', '/addons/b11/swap/leave'), 'Left')} />
          : <Btn title={busy ? 'Joining…' : `Join ${d.pairedThisMonth ? 'next month' : 'this month'}`} disabled={busy} onPress={() => run(() => call('POST', '/addons/b11/swap/join'), 'You\'re in')} />}
      </Card>
      <CollapsibleSection screen="VibeSwap" id="partner" index={0} title={`Your partner · ${niceDay(d.month)}`}>{!d.pair ? <Card><Empty text={d.pairedThisMonth ? 'You weren\'t paired this month.' : 'No partner yet — pairs are made once a month.'} /></Card> : <Card>
        <Row icon="user" title={d.pair.partner ? `${d.pair.partner.name} ${d.pair.partner.handle}` : 'Partner unavailable'} sub={d.pair.complete ? 'Swap complete' : d.pair.theySent ? 'They sent theirs — send yours to unlock it' : 'Waiting on their recommendation'} />
        {d.pair.theirs ? <View style={{ marginTop: 6 }}><Text style={T.tiny}>{$t("app.screens.extras.B11.they_recommend", "THEY RECOMMEND")}</Text><RecView r={d.pair.theirs} show={show} /></View> : null}
        {d.pair.mine ? <Mo motionKey="glow.r72_glow_extras_vibe_swap_spin" trigger={d.pair.mine.title}><View style={{ marginTop: 10 }}><Text style={T.tiny}>{$t("app.screens.extras.B11.you_sent", "YOU SENT")}</Text><RecView r={d.pair.mine} show={show} /></View></Mo> : null}
        {d.pair.partner ? <View style={{ marginTop: 10 }}>
          <Text style={T.tiny}>{d.pair.mine ? 'EDIT YOURS' : 'SEND YOURS'}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}>{d.kinds.map(k => <Chip key={k} label={k} active={f.kind === k} onPress={() => setF({ ...f, kind: k })} />)}</View>
          <Field label={$t("app.screens.extras.B11.title", "Title")} value={f.title} onChangeText={title => setF({ ...f, title })} maxLength={100} />
          <Field label={$t("app.screens.extras.B11.why_they_ll_like_it_optional", "Why they'll like it (optional)")} value={f.note} onChangeText={note => setF({ ...f, note })} maxLength={280} multiline />
          <Field label={$t("app.screens.extras.B11.link_optional_https", "Link (optional, https)")} value={f.url} onChangeText={url => setF({ ...f, url })} maxLength={300} autoCapitalize="none" keyboardType="url" />
          <Btn icon="send" title={busy ? 'Sending…' : 'Send recommendation'} disabled={busy || !f.title.trim()}
            onPress={() => run(() => call('POST', '/addons/b11/swap/rec', { kind: f.kind, title: f.title.trim(), note: f.note.trim(), url: f.url.trim() || null }).then(() => setF({ ...f, title: '', note: '', url: '' })), 'Sent')} />
        </View> : null}
      </Card>}</CollapsibleSection>
      {d.history.length ? <CollapsibleSection screen="VibeSwap" id="past-swaps" index={1} title={$t("app.screens.extras.B11.past_swaps", "Past swaps")}><Card>{d.history.map(h => <Row key={h.id} icon="calendar" title={`${niceDay(h.month)} · ${h.partner?.name ?? 'Partner'}`}
        sub={h.theirs ? `They: ${h.theirs.title}${h.mine ? ` · You: ${h.mine.title}` : ''}` : 'Swap not completed'} />)}</Card></CollapsibleSection> : null}
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Shoutout Swap ----------------
type So = { id: string; status: string; note: string; at: number; updatedAt: number; outgoing: boolean; other: U; otherFollowers: number; iMarkedDone: boolean; theyMarkedDone: boolean };
type SoList = { followers: number; range: [number, number]; incoming: So[]; outgoing: So[]; active: So[]; history: So[] };
type Match = { user: U; followers: number };
export function ShoutoutSwap() {
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<SoList>('/addons/b11/shoutouts');
  const [m, merr, mreload] = useLoad<Match[]>('/addons/b11/shoutouts/matches'); const { busy, run } = useAct(show, () => { reload(); mreload(); });
  const [note, setNote] = useState('');
  const act = (s: So, action: string, ok: string) => !busy && run(() => call('POST', `/addons/b11/shoutouts/${s.id}`, { action }), ok);
  const open_ = new Set(d ? [...d.incoming, ...d.outgoing, ...d.active].map(s => s.other?.id) : []);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B11.shoutout_swap", "Shoutout Swap")} sub={$t("app.screens.extras.B11.trade_shoutouts_with_creators_your_size", "Trade shoutouts with creators your size")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card><Row icon="chart" title={`${d.followers} Fan${d.followers === 1 ? "" : "s"}`} sub={`You can swap with creators who have ${d.range[0]}–${d.range[1]} Fans`} /></Card>
      {d.incoming.length ? <CollapsibleSection screen="ShoutoutSwap" id="asking-you" index={0} title={$t("app.screens.extras.B11.asking_you", "Asking you")}><Card>{d.incoming.map(s => <Row key={s.id} icon="bell" title={`${nameOf(s.other)} · ${s.otherFollowers} Fans`} sub={s.note || ago(s.at)}
        right={<View style={{ flexDirection: 'row', gap: 6 }}><Act label={$t("app.screens.extras.B11.accept", "Accept")} onPress={() => act(s, 'accept', 'Accepted')} /><Act label={$t("app.screens.extras.B11.decline", "Decline")} color={C.inkSoft} bg={C.track} onPress={() => act(s, 'decline', 'Declined')} /><ReportFlag id={`shoutout:${s.id}`} /></View>} />)}</Card></CollapsibleSection> : null}
      {d.active.length ? <CollapsibleSection screen="ShoutoutSwap" id="in-progress" index={1} title={$t("app.screens.extras.B11.in_progress", "In progress")}><Mo motionKey="glow.r72_glow_extras_shoutout_swap_cards" trigger={d.active.filter(s => s.iMarkedDone).length}><Card>{d.active.map(s => <Row key={s.id} icon="star" title={nameOf(s.other)}
        sub={`You: ${s.iMarkedDone ? 'posted' : 'not yet'} · Them: ${s.theyMarkedDone ? 'posted' : 'not yet'}`}
        right={s.iMarkedDone ? <Tag label={$t("app.screens.extras.B11.done", "DONE")} /> : <Act label={$t("app.screens.extras.B11.i_posted_it", "I posted it")} onPress={() => act(s, 'done', 'Marked done')} />} />)}</Card></Mo></CollapsibleSection> : null}
      {d.outgoing.length ? <CollapsibleSection screen="ShoutoutSwap" id="waiting-on-them" index={2} title={$t("app.screens.extras.B11.waiting_on_them", "Waiting on them")}><Card>{d.outgoing.map(s => <Row key={s.id} icon="clock" title={nameOf(s.other)} sub={`Sent ${ago(s.at)}`}
        right={<Act label={$t("app.screens.extras.B11.cancel", "Cancel")} color={C.inkSoft} bg={C.track} onPress={() => act(s, 'cancel', 'Cancelled')} />} />)}</Card></CollapsibleSection> : null}
    </>}
    <CollapsibleSection screen="ShoutoutSwap" id="creators-in-your-range" index={3} title={$t("app.screens.extras.B11.creators_in_your_range", "Creators in your range")}>{!m ? <Wait err={merr} retry={mreload} /> : <Card>
      <Field label={$t("app.screens.extras.B11.note_with_your_request_optional", "Note with your request (optional)")} value={note} onChangeText={setNote} maxLength={200} placeholder={$t("app.screens.extras.B11.collab_week_i_ll_share_your_latest_reel", "Collab week? I'll share your latest Flick.")} />
      {m.map(x => <Row key={x.user?.id} icon="user" title={`${nameOf(x.user)} ${x.user?.handle ?? ''}`} sub={`${x.followers} Fans`}
        right={open_.has(x.user?.id) ? <Tag label={$t("app.screens.extras.B11.open", "OPEN")} color={C.inkSoft} bg={C.track} /> : <Act label={$t("app.screens.extras.B11.ask", "Ask")} a11y={`Ask ${nameOf(x.user)} for a shoutout swap`} onPress={() => !busy && x.user && run(() => call('POST', '/addons/b11/shoutouts', { to: x.user!.id, note: note.trim() }), 'Request sent')} />} />)}
      {!m.length ? <Empty text="No creators in your range right now." /> : null}
    </Card>}</CollapsibleSection>
    {d?.history.length ? <CollapsibleSection screen="ShoutoutSwap" id="history" index={4} title={$t("app.screens.extras.B11.history", "History")}><Card>{d.history.map(s => <Row key={s.id} icon="archive" title={nameOf(s.other)} sub={`${s.status} · ${ago(s.updatedAt)}`} />)}</Card></CollapsibleSection> : null}
  </Screen>{toast}</View>;
}

export const SCREENS: Record<string, React.ComponentType<any>> = {
  PlaylistPins, TwoTruthsGame, TwoTruthsRound, BucketBoard, BucketBoardPerson, ThrowbackThursday, VibeSwap, ShoutoutSwap,
};
export const ENTRIES: AddonEntry[] = [
  { route: 'PlaylistPins', title: 'Playlist Pins', sub: 'Pin songs with a mood · top pins this week', icon: 'music', module: 'glow', flag: 'glow.playlistPins' },
  { route: 'TwoTruthsGame', title: 'Two-Truths Game', sub: 'Two truths, one lie — Fans guess', icon: 'bulb', module: 'glow', flag: 'glow.twoTruths' },
  { route: 'BucketBoard', title: 'Bucket Board', sub: 'Public bucket list · done with a photo', icon: 'check', module: 'glow', flag: 'glow.bucketBoard' },
  { route: 'ThrowbackThursday', title: 'Throwback Thursday', sub: 'Weekly prompt · bring back an old post', icon: 'undo', module: 'glow', flag: 'glow.throwbackThursday' },
  { route: 'VibeSwap', title: 'Vibe Swap', sub: 'Monthly random partner · swap a recommendation', icon: 'gift', module: 'glow', flag: 'glow.vibeSwap' },
  { route: 'ShoutoutSwap', title: 'Shoutout Swap', sub: 'Trade shoutouts with creators your size', icon: 'star', module: 'glow', flag: 'glow.shoutoutSwap' },
];
