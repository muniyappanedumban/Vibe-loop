import { CollapsibleSection } from '../../components/Collapsible';
// Add-on batch 12 (Glow): Fit Check · Study Notes Exchange · Pet Corner · Local Deals Board · Daily Doodle Prompt · Creator Milestones.
// Every screen talks to /addons/b12/* — the server enforces each switch (addons.glow.*), privacy, blocks and every rule.
import React, { useCallback, useState } from 'react';
import { View, Text, ActivityIndicator, Pressable, Image } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../../theme/tokens';
import { Screen, Header, Card, Row, Section, Btn, Field, Chip, Tag, Bar, useToast } from '../../components/UI';
import { call } from '../../lib/api';
import { ago } from '../../lib/util';
import { uploadMedia } from '../../lib/uploads';
import { pickMedia } from '../../chat/media';
import { mediaUri } from '../Studio';
import type { AddonEntry } from './B2';

type U = { id: string; name: string; handle: string } | null;
const DAY = 86_400_000;

function useLoad<X>(path: string | null): [X | null, string | null, () => void] {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (!path) return; setErr(null); call<X>('GET', path).then(setD).catch(e => setErr(e.message)); }, [path]);
  useFocusEffect(load);
  return [d, err, load];
}
const Wait = ({ err, retry }: { err: string | null; retry: () => void }) => err
  ? <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title="Try again" onPress={retry} style={{ marginTop: 10 }} /></Card>
  : <ActivityIndicator style={{ marginTop: 30 }} color={C.violet} />;
const Empty = ({ text }: { text: string }) => <Text style={T.small}>{text}</Text>;
const Chips = ({ children }: { children: React.ReactNode }) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>{children}</View>;
const Photo = ({ url, h = 220, label }: { url: string | null; h?: number; label: string }) => url
  ? <Image source={{ uri: mediaUri(url)! }} style={{ height: h, borderRadius: 14, backgroundColor: C.line }} resizeMode="cover" accessibilityLabel={label} /> : null;
const Toggle = ({ on, label, onPress, a11y }: { on: boolean; label: string; onPress: () => void; a11y: string }) =>
  <Pressable accessibilityRole="button" accessibilityLabel={a11y} onPress={onPress}><Tag label={label} color={on ? C.violet : C.inkSoft} bg={on ? C.violetSoft : C.track} /></Pressable>;
function useAct(show: (m: string, k?: 'ok' | 'err') => void, after: () => void) {
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<any>, ok?: string) => { if (busy) return; setBusy(true); try { await fn(); after(); if (ok) show(ok); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return { busy, run };
}
async function pickPhoto(): Promise<string | null> {
  const p = await pickMedia('gallery', 'images'); if (!p) return null;
  return (await uploadMedia(p.uri, p.mime, p.name)).url;
}

// ---------------- Fit Check ----------------
type Avg = { style: number | null; colour: number | null; vibe: number | null };
type Fit = { id: string; mediaUrl: string; caption: string; items: string[]; at: number; user: U; mine: boolean; ratings: number; averages: Avg; myRating: { style: number; colour: number; vibe: number } | null };
const CATS: { k: 'style' | 'colour' | 'vibe'; label: string }[] = [{ k: 'style', label: 'Style' }, { k: 'colour', label: 'Colour' }, { k: 'vibe', label: 'Vibe' }];
export function FitCheck({ navigation }: any) {
  const { toast, show } = useToast(); const [mine, setMine] = useState(false);
  const [d, err, reload] = useLoad<{ items: Fit[] }>(`/addons/b12/fits${mine ? '?mine=true' : ''}`); const { busy, run } = useAct(show, reload);
  const [caption, setCaption] = useState(''); const [items, setItems] = useState(''); const [photo, setPhoto] = useState<string | null>(null);
  const list = items.split(',').map(x => x.trim()).filter(Boolean);
  return <View style={{ flex: 1 }}><Screen>
    <Header title="Fit Check" sub="Show today's outfit — people rate style, colour and vibe" />
    <Card>
      {photo ? <Photo url={photo} h={180} label="Your outfit photo" /> : null}
      <Btn small kind="ghost" icon="camera" title={photo ? 'Change photo' : 'Pick outfit photo'} disabled={busy} onPress={() => run(async () => { const u = await pickPhoto(); if (u) setPhoto(u); })} style={{ marginVertical: 8 }} />
      <Field label="What you're wearing (comma separated)" value={items} onChangeText={setItems} maxLength={600} placeholder="Linen shirt, cargo pants, white sneakers" />
      <Field label="Caption (optional)" value={caption} onChangeText={setCaption} maxLength={200} placeholder="Monsoon-ready" />
      <Btn title={busy ? 'Posting…' : 'Post fit'} disabled={busy || !photo || !list.length}
        onPress={() => run(() => call('POST', '/addons/b12/fits', { mediaUrl: photo, caption: caption.trim(), items: list }).then(() => { setPhoto(null); setItems(''); setCaption(''); }), 'Fit posted')} />
    </Card>
    <Chips><Chip label="Everyone" active={!mine} onPress={() => setMine(false)} /><Chip label="My fits" active={mine} onPress={() => setMine(true)} /></Chips>
    {!d ? <Wait err={err} retry={reload} /> : !d.items.length ? <Card><Empty text={mine ? 'You haven’t posted a fit yet.' : 'No fits yet — post the first one.'} /></Card>
      : d.items.map(f => <Card key={f.id} style={{ marginBottom: S.md }} onPress={() => navigation.navigate('FitCheckPost', { id: f.id })}>
        <Photo url={f.mediaUrl} label={f.caption || 'Outfit photo'} />
        <Text style={[T.tiny, { marginTop: 8 }]}>{f.user?.name ?? 'Someone'}{f.mine ? ' · YOU' : ''} · {ago(f.at)}</Text>
        {f.caption ? <Text style={T.body}>{f.caption}</Text> : null}
        <Text style={T.small}>{f.ratings ? CATS.map(c => `${c.label} ${f.averages[c.k]}`).join(' · ') + ` · ${f.ratings} rating${f.ratings === 1 ? '' : 's'}` : 'No ratings yet'}</Text>
      </Card>)}
  </Screen>{toast}</View>;
}
export function FitCheckPost({ route, navigation }: any) {
  const id = route?.params?.id as string | undefined;
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<Fit>(id ? `/addons/b12/fits/${id}` : null); const { busy, run } = useAct(show, reload);
  const [r, setR] = useState<{ style: number; colour: number; vibe: number }>({ style: 0, colour: 0, vibe: 0 });
  if (!id) return <Screen><Header title="Fit Check" /><Card><Empty text="Open a fit from the list." /></Card></Screen>;
  const cur = (k: 'style' | 'colour' | 'vibe') => r[k] || d?.myRating?.[k] || 0;
  return <View style={{ flex: 1 }}><Screen>
    <Header title="Fit Check" sub={d ? `by ${d.user?.name ?? 'someone'} · ${ago(d.at)}` : ''} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Photo url={d.mediaUrl} h={320} label={d.caption || 'Outfit photo'} />
      <Card style={{ marginTop: S.md }}>{d.caption ? <Text style={T.h2}>{d.caption}</Text> : null}
        <Text style={T.tiny}>THE FIT</Text>{d.items.map((x, i) => <Row key={i} icon="star" title={x} />)}</Card>
      <CollapsibleSection screen="FitCheckPost" id="scores-rating-d-ratings-s" index={0} title={`Scores · ${d.ratings} rating${d.ratings === 1 ? '' : 's'}`}><Card>
        {CATS.map(c => <View key={c.k} style={{ marginBottom: 8 }}><Text style={T.small}>{c.label} {d.averages[c.k] ?? '–'} / 5</Text><Bar pct={((d.averages[c.k] ?? 0) / 5) * 100} /></View>)}
      </Card></CollapsibleSection>
      {d.mine ? <Btn kind="danger" title="Delete fit" disabled={busy} onPress={() => run(() => call('DELETE', `/addons/b12/fits/${id}`).then(() => navigation.goBack()), 'Deleted')} />
        : <CollapsibleSection screen="FitCheckPost" id="d-myrating-change-your-rating-rate-this-fit" index={1} title={d.myRating ? 'Change your rating' : 'Rate this fit'}><Card>
          {CATS.map(c => <View key={c.k}><Text style={T.small}>{c.label}</Text><Chips>{[1, 2, 3, 4, 5].map(n => <Chip key={n} label={`${n}`} active={cur(c.k) === n} onPress={() => setR({ ...r, [c.k]: n })} />)}</Chips></View>)}
          <Btn title={busy ? 'Saving…' : 'Save rating'} disabled={busy || !cur('style') || !cur('colour') || !cur('vibe')}
            onPress={() => run(() => call('PUT', `/addons/b12/fits/${id}/rating`, { style: cur('style'), colour: cur('colour'), vibe: cur('vibe') }), 'Rating saved')} />
        </Card></CollapsibleSection>}
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Study Notes Exchange ----------------
type Note = { id: string; title: string; subject: string; text: string; at: number; user: U; mine: boolean; upvotes: number; upvoted: boolean; saved: boolean };
export function StudyNotesExchange({ navigation }: any) {
  const { toast, show } = useToast(); const [subject, setSubject] = useState<string | null>(null); const [saved, setSaved] = useState(false);
  const qs = [subject ? `subject=${encodeURIComponent(subject)}` : '', saved ? 'saved=true' : ''].filter(Boolean).join('&');
  const [d, err, reload] = useLoad<{ items: Note[]; subjects: string[] }>(`/addons/b12/notes${qs ? '?' + qs : ''}`); const { busy, run } = useAct(show, reload);
  const [f, setF] = useState({ title: '', subject: '', text: '' });
  return <View style={{ flex: 1 }}><Screen>
    <Header title="Study Notes" sub="Share notes with your Fans — save and upvote the best" />
    <Card>
      <Field label="Title" value={f.title} onChangeText={v => setF({ ...f, title: v })} maxLength={100} placeholder="Photosynthesis in 5 lines" />
      <Field label="Subject" value={f.subject} onChangeText={v => setF({ ...f, subject: v })} maxLength={40} placeholder="Biology" />
      <Field label="Notes" value={f.text} onChangeText={v => setF({ ...f, text: v })} multiline maxLength={10000} placeholder="Write it the way you'd explain it to a friend" />
      <Btn title={busy ? 'Sharing…' : 'Share with Fans'} disabled={busy || !f.title.trim() || !f.subject.trim() || !f.text.trim()}
        onPress={() => run(() => call('POST', '/addons/b12/notes', { title: f.title.trim(), subject: f.subject.trim(), text: f.text.trim() }).then(() => setF({ title: '', subject: f.subject, text: '' })), 'Notes shared')} />
    </Card>
    <Chips>
      <Chip label="Saved" icon="bookmark" active={saved} onPress={() => setSaved(!saved)} />
      <Chip label="All subjects" active={!subject} onPress={() => setSubject(null)} />
      {(d?.subjects ?? []).map(s => <Chip key={s} label={s} active={subject === s} onPress={() => setSubject(s)} />)}
    </Chips>
    {!d ? <Wait err={err} retry={reload} /> : <Card>
      {d.items.map(n => <Row key={n.id} icon="book" title={n.title} sub={`${n.subject} · ${n.user?.name ?? ''}${n.mine ? ' (you)' : ''} · ▲ ${n.upvotes} · ${ago(n.at)}`}
        onPress={() => navigation.navigate('StudyNoteView', { id: n.id })} />)}
      {!d.items.length ? <Empty text={saved ? 'Nothing saved yet.' : 'No notes yet — follow classmates or share your own.'} /> : null}
    </Card>}
  </Screen>{toast}</View>;
}
export function StudyNoteView({ route, navigation }: any) {
  const id = route?.params?.id as string | undefined;
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<Note>(id ? `/addons/b12/notes/${id}` : null); const { busy, run } = useAct(show, reload);
  if (!id) return <Screen><Header title="Notes" /><Card><Empty text="Open notes from the list." /></Card></Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={d?.title ?? 'Notes'} sub={d ? `${d.subject} · ${d.user?.name ?? ''} · ${ago(d.at)}` : ''} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card><Text style={T.body} selectable>{d.text}</Text></Card>
      <Chips>
        {d.mine ? <Tag label={`▲ ${d.upvotes}`} /> : <Toggle on={d.upvoted} label={`${d.upvoted ? '▲' : '△'} ${d.upvotes}`} a11y="Upvote" onPress={() => run(() => call('POST', `/addons/b12/notes/${id}/upvote`))} />}
        <Toggle on={d.saved} label={d.saved ? 'Saved' : 'Save'} a11y="Save notes" onPress={() => run(() => call('POST', `/addons/b12/notes/${id}/save`), d.saved ? 'Removed from saved' : 'Saved')} />
      </Chips>
      {d.mine ? <Btn kind="danger" title="Delete notes" disabled={busy} onPress={() => run(() => call('DELETE', `/addons/b12/notes/${id}`).then(() => navigation.goBack()), 'Deleted')} /> : null}
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Pet Corner ----------------
type Pet = { id: string; name: string; species: string; bio: string; mediaUrl: string | null; at: number; owner: U; mine: boolean; followers: number; following: boolean; likes: number; liked: boolean; weekLikes?: number };
type PetData = { petOfWeek: Pet | null; mine: Pet[]; pets: Pet[]; species: string[] };
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
export function PetCorner({ navigation }: any) {
  const { toast, show } = useToast(); const [sp, setSp] = useState<string | null>(null); const [fol, setFol] = useState(false);
  const qs = [sp ? `species=${sp}` : '', fol ? 'following=true' : ''].filter(Boolean).join('&');
  const [d, err, reload] = useLoad<PetData>(`/addons/b12/pets${qs ? '?' + qs : ''}`); const { busy, run } = useAct(show, reload);
  const [f, setF] = useState({ name: '', species: 'dog', bio: '' }); const [photo, setPhoto] = useState<string | null>(null); const [adding, setAdding] = useState(false);
  const open = (p: Pet) => navigation.navigate('PetCornerPet', { id: p.id });
  return <View style={{ flex: 1 }}><Screen>
    <Header title="Pet Corner" sub="Profiles for the pets you love — follow, Glow, crown Pet of the Week" />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card style={{ backgroundColor: C.violetSoft }} onPress={d.petOfWeek ? () => open(d.petOfWeek!) : undefined}>
        <Text style={T.tiny}>PET OF THE WEEK</Text>
        {d.petOfWeek ? <><Text style={[T.h2, { marginTop: 4 }]}>{d.petOfWeek.name}</Text><Text style={T.small}>{cap(d.petOfWeek.species)} · {d.petOfWeek.weekLikes} Glows this week · {d.petOfWeek.owner?.name ?? ''}</Text>
          <View style={{ marginTop: 8 }}><Photo url={d.petOfWeek.mediaUrl} h={180} label={d.petOfWeek.name} /></View></>
          : <Empty text="No Glows this week yet — Glow a pet to crown one." />}
      </Card>
      <Section title="Your pets" action={adding ? 'Close' : '+ Add pet'} onAction={() => setAdding(!adding)}><Card>
        {d.mine.map(p => <Row key={p.id} icon="heart" title={p.name} sub={`${cap(p.species)} · ${p.followers} Fans · ${p.likes} Glows`} onPress={() => open(p)} />)}
        {!d.mine.length && !adding ? <Empty text="Add your pet's profile so friends can follow along." /> : null}
        {adding ? <View style={{ marginTop: 8 }}>
          <Field label="Name" value={f.name} onChangeText={v => setF({ ...f, name: v })} maxLength={40} placeholder="Biscuit" />
          <Chips>{d.species.map(s => <Chip key={s} label={cap(s)} active={f.species === s} onPress={() => setF({ ...f, species: s })} />)}</Chips>
          <Field label="Bio" value={f.bio} onChangeText={v => setF({ ...f, bio: v })} maxLength={300} multiline placeholder="Favourite snack, best trick…" />
          {photo ? <Photo url={photo} h={140} label="Pet photo" /> : null}
          <Btn small kind="ghost" icon="camera" title={photo ? 'Change photo' : 'Add a photo (optional)'} disabled={busy} onPress={() => run(async () => { const u = await pickPhoto(); if (u) setPhoto(u); })} style={{ marginVertical: 8 }} />
          <Btn title={busy ? 'Saving…' : 'Create profile'} disabled={busy || !f.name.trim()}
            onPress={() => run(() => call('POST', '/addons/b12/pets', { name: f.name.trim(), species: f.species, bio: f.bio.trim(), mediaUrl: photo }).then(() => { setF({ name: '', species: 'dog', bio: '' }); setPhoto(null); setAdding(false); }), 'Pet added')} />
        </View> : null}
      </Card></Section>
      <Chips>
        <Chip label="Following" icon="heart" active={fol} onPress={() => setFol(!fol)} />
        <Chip label="All" active={!sp} onPress={() => setSp(null)} />
        {d.species.map(s => <Chip key={s} label={cap(s)} active={sp === s} onPress={() => setSp(s)} />)}
      </Chips>
      <Card>
        {d.pets.map(p => <Row key={p.id} icon="smile" title={`${p.name}${p.mine ? ' (yours)' : ''}`} sub={`${cap(p.species)} · ${p.owner?.name ?? ''} · ♥ ${p.likes}`} onPress={() => open(p)}
          right={p.mine ? undefined : <Toggle on={p.liked} label={`${p.liked ? '♥' : '♡'} ${p.likes}`} a11y={`Glow ${p.name}`} onPress={() => run(() => call('POST', `/addons/b12/pets/${p.id}/like`))} />} />)}
        {!d.pets.length ? <Empty text={fol ? 'You’re not following any pets yet.' : 'No pets here yet.'} /> : null}
      </Card>
    </>}
  </Screen>{toast}</View>;
}
export function PetCornerPet({ route, navigation }: any) {
  const id = route?.params?.id as string | undefined;
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<Pet>(id ? `/addons/b12/pets/${id}` : null); const { busy, run } = useAct(show, reload);
  const [edit, setEdit] = useState<{ name: string; bio: string } | null>(null);
  if (!id) return <Screen><Header title="Pet" /><Card><Empty text="Open a pet from Pet Corner." /></Card></Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={d?.name ?? 'Pet'} sub={d ? `${cap(d.species)} · looked after by ${d.owner?.name ?? 'someone'}` : ''} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Photo url={d.mediaUrl} h={280} label={d.name} />
      <Card style={{ marginTop: S.md }}>
        <Text style={T.body}>{d.bio || 'No bio yet.'}</Text>
        <Text style={[T.small, { marginTop: 6 }]}>{d.followers} Fan{d.followers === 1 ? "" : "s"} · {d.likes} Glow{d.likes === 1 ? "" : "s"}</Text>
        {!d.mine ? <Chips>
          <Btn small kind={d.following ? 'ghost' : 'prism'} title={d.following ? 'Following' : 'Follow'} disabled={busy} onPress={() => run(() => call('POST', `/addons/b12/pets/${id}/follow`), d.following ? 'Unfollowed' : `Following ${d.name}`)} />
          <Btn small kind="ghost" icon="heart" title={d.liked ? 'Glowed' : 'Glow'} disabled={busy} onPress={() => run(() => call('POST', `/addons/b12/pets/${id}/like`))} />
        </Chips> : null}
      </Card>
      {d.mine ? <CollapsibleSection screen="PetCornerPet" id="manage" index={0} title="Manage"><Card>
        {edit ? <>
          <Field label="Name" value={edit.name} onChangeText={v => setEdit({ ...edit, name: v })} maxLength={40} />
          <Field label="Bio" value={edit.bio} onChangeText={v => setEdit({ ...edit, bio: v })} maxLength={300} multiline />
          <Btn title="Save" disabled={busy || !edit.name.trim()} onPress={() => run(() => call('PUT', `/addons/b12/pets/${id}`, { name: edit.name.trim(), species: d.species, bio: edit.bio.trim(), mediaUrl: d.mediaUrl }).then(() => setEdit(null)), 'Saved')} />
        </> : <Btn kind="ghost" title="Edit profile" onPress={() => setEdit({ name: d.name, bio: d.bio })} />}
        <Btn kind="ghost" icon="camera" title="Change photo" disabled={busy} style={{ marginTop: 8 }}
          onPress={() => run(async () => { const u = await pickPhoto(); if (u) await call('PUT', `/addons/b12/pets/${id}`, { name: d.name, species: d.species, bio: d.bio, mediaUrl: u }); }, 'Photo updated')} />
        <Btn kind="danger" title="Remove pet" disabled={busy} style={{ marginTop: 8 }} onPress={() => run(() => call('DELETE', `/addons/b12/pets/${id}`).then(() => navigation.goBack()), 'Removed')} />
      </Card></CollapsibleSection> : null}
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Local Deals Board ----------------
type Deal = { id: string; shop: string; text: string; area: string; expiresAt: number; expired: boolean; at: number; user: U; mine: boolean; upvotes: number; upvoted: boolean; reported: boolean; hidden?: boolean };
const REASONS = ['fake', 'expired', 'spam', 'offensive', 'other'];
const left = (t: number) => { const h = Math.max(0, Math.round((t - Date.now()) / 3_600_000)); return h >= 48 ? `${Math.round(h / 24)} days left` : `${h} h left`; };
export function LocalDealsBoard() {
  const { toast, show } = useToast(); const [area, setArea] = useState<string | null>(null); const [sort, setSort] = useState<'top' | 'new' | 'ending'>('top');
  const [d, err, reload] = useLoad<{ items: Deal[]; areas: string[]; myArea: string | null; mine: Deal[] }>(`/addons/b12/deals?sort=${sort}${area ? '&area=' + encodeURIComponent(area) : ''}`);
  const { busy, run } = useAct(show, reload);
  const [f, setF] = useState({ shop: '', text: '', area: '', days: 7 }); const [reporting, setReporting] = useState<string | null>(null);
  return <View style={{ flex: 1 }}><Screen>
    <Header title="Local Deals" sub="Offers near you, shared by neighbours — they vanish when they expire" />
    <Card>
      <Field label="Shop" value={f.shop} onChangeText={v => setF({ ...f, shop: v })} maxLength={80} placeholder="Corner bakery" />
      <Field label="The deal" value={f.text} onChangeText={v => setF({ ...f, text: v })} maxLength={300} placeholder="20% off all cakes after 8 pm" />
      <Field label="Area" value={f.area} onChangeText={v => setF({ ...f, area: v })} maxLength={60} placeholder={d?.myArea ?? 'Your neighbourhood'} />
      <Text style={T.small}>Runs for</Text>
      <Chips>{[1, 3, 7, 14, 30].map(n => <Chip key={n} label={`${n} day${n > 1 ? 's' : ''}`} active={f.days === n} onPress={() => setF({ ...f, days: n })} />)}</Chips>
      <Btn title={busy ? 'Sharing…' : 'Share deal'} disabled={busy || !f.shop.trim() || f.text.trim().length < 3 || (f.area.trim() || d?.myArea || '').length < 2}
        onPress={() => run(() => call('POST', '/addons/b12/deals', { shop: f.shop.trim(), text: f.text.trim(), area: f.area.trim() || d?.myArea, expiresAt: Date.now() + f.days * DAY }).then(() => setF({ ...f, shop: '', text: '' })), 'Deal shared')} />
    </Card>
    <Chips>{(['top', 'new', 'ending'] as const).map(s => <Chip key={s} label={s === 'top' ? 'Top' : s === 'new' ? 'Newest' : 'Ending soon'} active={sort === s} onPress={() => setSort(s)} />)}</Chips>
    {d ? <Chips><Chip label="All areas" icon="pin" active={!area} onPress={() => setArea(null)} />{d.areas.map(a => <Chip key={a} label={a} active={area === a} onPress={() => setArea(a)} />)}</Chips> : null}
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card>
        {d.items.map(x => <View key={x.id}>
          <Row icon="shop" title={`${x.shop} · ${x.area}`} sub={`${x.text} · ${left(x.expiresAt)} · ${x.user?.name ?? ''}`}
            right={x.mine ? <Tag label={`▲ ${x.upvotes}`} /> : <Toggle on={x.upvoted} label={`${x.upvoted ? '▲' : '△'} ${x.upvotes}`} a11y="Upvote deal" onPress={() => run(() => call('POST', `/addons/b12/deals/${x.id}/upvote`))} />} />
          {!x.mine ? (x.reported ? <Text style={T.tiny}>REPORTED — thanks</Text> : reporting === x.id
            ? <Chips>{REASONS.map(r => <Chip key={r} label={cap(r)} onPress={() => run(() => call('POST', `/addons/b12/deals/${x.id}/report`, { reason: r }).then(() => setReporting(null)), 'Reported — our team will check it')} />)}<Chip label="Cancel" onPress={() => setReporting(null)} /></Chips>
            : <Pressable accessibilityRole="button" accessibilityLabel="Report deal" onPress={() => setReporting(x.id)}><Text style={T.tiny}>Report</Text></Pressable>) : null}
        </View>)}
        {!d.items.length ? <Empty text="No live deals here — share one you spotted." /> : null}
      </Card>
      {d.mine.length ? <CollapsibleSection screen="LocalDealsBoard" id="deals-you-shared" index={0} title="Deals you shared"><Card>
        {d.mine.map(x => <Row key={x.id} icon="shop" title={x.shop} sub={`${x.expired ? 'Expired' : left(x.expiresAt)}${x.hidden ? ' · held for review' : ''} · ▲ ${x.upvotes}`}
          right={<Toggle on={false} label="Delete" a11y="Delete deal" onPress={() => run(() => call('DELETE', `/addons/b12/deals/${x.id}`), 'Deleted')} />} />)}
      </Card></CollapsibleSection> : null}
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Daily Doodle Prompt ----------------
type Doodle = { id: string; day: string; mediaUrl: string; caption: string; at: number; user: U; mine: boolean; likes: number; liked: boolean };
export function DailyDoodlePrompt() {
  const { toast, show } = useToast(); const [day, setDay] = useState<string | null>(null);
  const [d, err, reload] = useLoad<{ day: string; today: boolean; word: string; mine: Doodle | null; gallery: Doodle[] }>(`/addons/b12/doodles${day ? '?day=' + day : ''}`);
  const { busy, run } = useAct(show, reload); const [caption, setCaption] = useState('');
  const days = [0, 1, 2, 3, 4, 5, 6].map(i => new Date(Date.now() - i * DAY).toISOString().slice(0, 10));
  return <View style={{ flex: 1 }}><Screen>
    <Header title="Daily Doodle" sub="One word a day — draw it, snap it, share it" />
    <Chips>{days.map((x, i) => <Chip key={x} label={i === 0 ? 'Today' : x.slice(5)} active={(day ?? days[0]) === x} onPress={() => setDay(i === 0 ? null : x)} />)}</Chips>
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card style={{ alignItems: 'center', backgroundColor: C.violetSoft }}>
        <Text style={T.tiny}>{d.today ? "TODAY'S WORD" : `WORD FOR ${d.day}`}</Text><Text style={[T.h1, { marginTop: 6 }]}>{d.word}</Text>
      </Card>
      {d.today ? <Card style={{ marginTop: S.md }}>
        {d.mine ? <>
          <Photo url={d.mine.mediaUrl} h={200} label="Your doodle" />
          <Row icon="palette" title="Your doodle is in" sub={`${d.mine.likes} Glow${d.mine.likes === 1 ? '' : 's'}${d.mine.caption ? ' · ' + d.mine.caption : ''}`}
            right={<Btn small kind="ghost" title="Redraw" disabled={busy} onPress={() => run(() => call('DELETE', `/addons/b12/doodles/${d.mine!.id}`), 'Removed — submit a new one')} />} />
        </> : <>
          <Field label="Caption (optional)" value={caption} onChangeText={setCaption} maxLength={140} placeholder="Drawn on the metro" />
          <Btn icon="camera" title={busy ? 'Uploading…' : 'Pick my drawing & submit'} disabled={busy}
            onPress={() => run(async () => { const u = await pickPhoto(); if (u) { await call('POST', '/addons/b12/doodles', { mediaUrl: u, caption: caption.trim() }); setCaption(''); } }, 'Doodle submitted')} />
        </>}
      </Card> : null}
      <CollapsibleSection screen="DailyDoodlePrompt" id="gallery-d-gallery-length" index={0} title={`Gallery · ${d.gallery.length}`}>
        {d.gallery.map(x => <Card key={x.id} style={{ marginBottom: S.sm }}>
          <Photo url={x.mediaUrl} label={x.caption || `Doodle of ${d.word}`} />
          <Row icon="user" title={`${x.user?.name ?? 'Someone'}${x.mine ? ' (you)' : ''}`} sub={[x.caption, ago(x.at)].filter(Boolean).join(' · ')}
            right={x.mine ? <Tag label={`♥ ${x.likes}`} /> : <Toggle on={x.liked} label={`${x.liked ? '♥' : '♡'} ${x.likes}`} a11y="Glow doodle" onPress={() => run(() => call('POST', `/addons/b12/doodles/${x.id}/like`))} />} />
        </Card>)}
        {!d.gallery.length ? <Card><Empty text={d.today ? 'No doodles yet today — be the first.' : 'No doodles that day.'} /></Card> : null}
      </CollapsibleSection>
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Creator Milestones ----------------
type MS = { id: string; threshold: number; label: string; at: number; user: U; mine: boolean; congrats: number; congratulated: boolean; notes?: { id: string; user: U; note: string; at: number }[] };
export function CreatorMilestones({ navigation }: any) {
  const [d, err, reload] = useLoad<{ progress: { followers: number; next: number | null; pct: number }; thresholds: number[]; mine: MS[]; feed: MS[] }>('/addons/b12/milestones');
  const open = (m: MS) => navigation.navigate('CreatorMilestone', { id: m.id });
  return <Screen>
    <Header title="Creator Milestones" sub="Cards at 100, 1k and 10k Fans — cheer the creators you follow" />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card style={{ backgroundColor: C.violetSoft }}>
        <Text style={T.tiny}>YOUR PROGRESS</Text>
        <Text style={[T.h2, { marginTop: 4 }]}>{d.progress.followers.toLocaleString('en-IN')} Fans</Text>
        <Bar pct={d.progress.pct} />
        <Text style={[T.small, { marginTop: 4 }]}>{d.progress.next ? `Next card at ${d.progress.next.toLocaleString('en-IN')}` : 'Every milestone unlocked'}</Text>
      </Card>
      {d.mine.length ? <CollapsibleSection screen="CreatorMilestones" id="your-cards" index={0} title="Your cards"><Card>{d.mine.map(m => <Row key={m.id} icon="trophy" title={m.label} sub={`${m.congrats} congrats · ${ago(m.at)}`} onPress={() => open(m)} />)}</Card></CollapsibleSection> : null}
      <CollapsibleSection screen="CreatorMilestones" id="from-creators-you-follow" index={1} title="From creators you follow"><Card>
        {d.feed.map(m => <Row key={m.id} icon="trophy" title={`${m.user?.name ?? 'Creator'} hit ${m.label}`} sub={`${m.congrats} congrats · ${ago(m.at)}`} onPress={() => open(m)}
          right={m.congratulated ? <Tag label="CHEERED" /> : undefined} />)}
        {!d.feed.length ? <Empty text="No milestones yet from creators you follow." /> : null}
      </Card></CollapsibleSection>
    </>}
  </Screen>;
}
export function CreatorMilestone({ route }: any) {
  const id = route?.params?.id as string | undefined;
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<MS>(id ? `/addons/b12/milestones/${id}` : null); const { busy, run } = useAct(show, reload);
  const [note, setNote] = useState('');
  if (!id) return <Screen><Header title="Milestone" /><Card><Empty text="Open a milestone from the list." /></Card></Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title="Milestone" sub={d ? ago(d.at) : ''} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card style={{ alignItems: 'center', backgroundColor: C.violetSoft }}>
        <Text style={{ fontSize: 48 }}>🏆</Text><Text style={T.h2}>{d.label}</Text><Text style={T.small}>{d.user?.name ?? 'Creator'} @{d.user?.handle ?? ''}</Text>
      </Card>
      {!d.mine ? <Card style={{ marginTop: S.md }}>
        <Field label={d.congratulated ? 'Change your note' : 'Say congrats'} value={note} onChangeText={setNote} maxLength={140} placeholder="Well deserved!" />
        <Btn title={busy ? 'Sending…' : d.congratulated ? 'Update congrats' : 'Congratulate'} disabled={busy} onPress={() => run(() => call('POST', `/addons/b12/milestones/${id}/congrats`, { note: note.trim() }).then(() => setNote('')), 'Congrats sent')} />
        {d.congratulated ? <Btn small kind="ghost" title="Take it back" disabled={busy} style={{ marginTop: 8 }} onPress={() => run(() => call('DELETE', `/addons/b12/milestones/${id}/congrats`))} /> : null}
      </Card> : null}
      <CollapsibleSection screen="CreatorMilestone" id="congrats-d-congrats" index={0} title={`Congrats · ${d.congrats}`}><Card>
        {(d.notes ?? []).map(c => <Row key={c.id} icon="heart" title={c.user?.name ?? 'Someone'} sub={[c.note, ago(c.at)].filter(Boolean).join(' · ')} />)}
        {!(d.notes ?? []).length ? <Empty text="No congrats yet." /> : null}
      </Card></CollapsibleSection>
    </>}
  </Screen>{toast}</View>;
}

export const SCREENS: Record<string, React.ComponentType<any>> = {
  FitCheck, FitCheckPost, StudyNotesExchange, StudyNoteView, PetCorner, PetCornerPet, LocalDealsBoard, DailyDoodlePrompt, CreatorMilestones, CreatorMilestone,
};
export const ENTRIES: AddonEntry[] = [
  { route: 'FitCheck', title: 'Fit Check', sub: 'Post your outfit · rated on style, colour, vibe', icon: 'camera', module: 'glow', flag: 'glow.fitCheck' },
  { route: 'StudyNotesExchange', title: 'Study Notes', sub: 'Share notes with Fans · save and upvote', icon: 'book', module: 'glow', flag: 'glow.studyNotes' },
  { route: 'PetCorner', title: 'Pet Corner', sub: 'Pet profiles · follow · Pet of the Week', icon: 'heart', module: 'glow', flag: 'glow.petCorner' },
  { route: 'LocalDealsBoard', title: 'Local Deals', sub: 'Neighbourhood offers that expire on their own', icon: 'shop', module: 'glow', flag: 'glow.localDeals' },
  { route: 'DailyDoodlePrompt', title: 'Daily Doodle', sub: 'One word a day — draw it and share', icon: 'palette', module: 'glow', flag: 'glow.dailyDoodle' },
  { route: 'CreatorMilestones', title: 'Creator Milestones', sub: '100 / 1k / 10k Fan cards to cheer', icon: 'trophy', module: 'glow', flag: 'glow.creatorMilestones' },
];
