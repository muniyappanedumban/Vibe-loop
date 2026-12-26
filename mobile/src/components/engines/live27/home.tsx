// Live engines: festivals, birthdays, the pet and the family (owner 26 Dec 2026, all OFF; backend app/live27/home.py and app/live_home.py). Their pages.
// Everything shown is real: today's confirmed festival, wishes people let go today, a picture its owner allows, a pet from Pet Corner, a photo a family member hung. Nothing is seen by others without a yes.
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { call } from '../../../lib/api';
import { t as $t, useConfig, useSwitch } from '../../../lib/config';
import { confirm } from '../../../lib/dialog';
import { shareOne, type FamilyDoc } from '../../../lib/family';
import { breath, firstName, MIC_MOST, hung, petKind, wishOf } from '../../../lib/live27/homeReal';
import { pickMedia } from '../../../lib/media';
import { mediaUri } from '../../../lib/mediaUri';
import { uploadMedia } from '../../../lib/uploads';
import { useGet } from '../../../lib/useGet';
import { canHear, cantHear, useEar } from '../../../engines/useEar';
import { C, S, T } from '../../../theme/tokens';
import { ListLoading } from '../../ListStates';
import { Btn, Chip, Field, ToggleRow } from '../../UI';
import { LivePhoto } from '../LivePhoto';
import { Failed, small } from '../LiveReal';
import type { EnginePage } from './page';
const K = 'app.components.engines.live27.home.';
const gap = { gap: S.md } as const, wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 6 } as const;
const soft = () => [T.small, { color: C.inkSoft }];
const Say = ({ text }: { text: string }) => (text ? <Text style={T.small} accessibilityLiveRegion="polite">{text}</Text> : null);
const failed = (e: any) => e?.message || $t(K + 'failed', 'That did not work. Try again.');

/* ---- the sky ---- */
type Sky = { open: boolean; festival: string | null; n: number; wishes: { i: string; w: string }[]; mine: { w: string; at: number; down?: boolean } | null };
export function LanternSky({ navigation }: any) {
  const { d, setD, err, load } = useGet<Sky>('/keepsakes/lanterns'); const [w, setW] = useState(''), [busy, setBusy] = useState(false), [said, setSaid] = useState(''), [one, setOne] = useState<string | null>(null);
  useEffect(() => navigation?.addListener?.('focus', () => load()), [navigation, load]);      // back from Speak Up: a reported wish is gone from my sky
  useEffect(() => { const t = setInterval(() => { if (navigation?.isFocused?.() !== false) load(); }, 60_000); return () => clearInterval(t); }, [load]);      // eslint-disable-line react-hooks/exhaustive-deps
  if (!d) return err ? <Failed text={err} again={load} /> : <ListLoading />;
  const seen = d.wishes.find(q => q.i === one), down = d.mine?.down === true;
  const go = async () => { const q = wishOf(w); if (busy || d.mine) return; if (q.wrong) { setSaid(q.wrong === 'empty' ? $t(K + 'write_first', 'Write a short wish first.') : $t(K + 'only_words', 'Only words, please: no numbers, names of accounts or links.')); return; }
    if (!(await confirm({ title: $t(K + 'go_q', 'Let your light go?'), message: $t(K + 'go_why', 'Everybody in this sky can read “{w}”. Your name is not on it. You can take it back.').replace('{w}', q.w), ok: $t(K + 'go', 'Let it go') }))) return;
    setBusy(true); setSaid(''); try { setD(await call<Sky>('POST', '/keepsakes/lanterns', { w: q.w })); setSaid($t(K + 'gone_up', 'Your light is in the sky.')); } catch (e) { setSaid(failed(e)); } finally { setBusy(false); } };
  const back = async () => { setBusy(true); try { await call('DELETE', '/keepsakes/lanterns'); setSaid($t(K + 'took_back', 'Your light is gone.')); await load(); } catch (e) { setSaid(failed(e)); } finally { setBusy(false); } };
  return <View style={gap}>
    <LivePhoto engine="lanternSky" navigation={navigation} real={{ data: { n: d.n, wishes: d.wishes, mine: down ? null : d.mine, down, open: d.open && !down, draft: w }, look: true }} onAct={(n, v) => { if (n === 'release') go(); else if (n === 'wish') setOne(String(v)); }} />
    {seen ? <View style={gap}><Text style={T.body} accessibilityLiveRegion="polite">“{seen.w}”</Text><Btn kind="ghost" icon="flag" title={$t(K + 'report_wish', 'Report this wish')} onPress={() => navigation.navigate('SpeakUp', { target: { type: 'lantern', id: seen.i } })} /></View> : null}
    {down ? <Text style={T.small}>{$t(K + 'taken_down', 'Our team took your wish down after a report. No new light can go up today.')}</Text> : d.mine ? <Btn kind="ghost" title={$t(K + 'take_back', 'Take my light back')} disabled={busy} onPress={back} /> : d.open ? <><Field label={$t(K + 'wish', 'Your wish, at most 16 letters')} value={w} maxLength={16} onChangeText={setW} /><Btn title={$t(K + 'let_go', 'Let my light go')} disabled={busy || !w.trim()} onPress={go} /></>
      : <Text style={T.small}>{$t(K + 'sky_shut', 'Today is no festival of lamps where you are, so no new light can go up.')}</Text>}
    <Say text={said} />
    {d.wishes.length ? <><Text style={soft()}>{$t(K + 'some', 'Some wishes of today:')} {$t(K + 'some_tap', 'Tap one to read it alone or to report it.')}</Text><View style={wrap}>{d.wishes.map(q => <Chip key={q.i} label={q.w} active={q.i === one} onPress={() => setOne(q.i === one ? null : q.i)} />)}</View></> : null}
    <Text style={soft()}>{$t(K + 'sky_how', 'One light a day. Wishes carry no names and are gone after a day or two.')}</Text></View>;
}

/* ---- a picture from the server as text for the page: a friend's, a pet's, the family's ---- */
function usePicture(url: string | null) {
  const [r, setR] = useState<{ url: string; photo?: string; bad?: boolean } | null>(null), [n, setN] = useState(0);
  useEffect(() => { if (!url) { setR(null); return; } let on = true; small(mediaUri(url) ?? url, 700).then(photo => { if (on) setR({ url, photo }); }).catch(() => { if (on) setR({ url, bad: true }); }); return () => { on = false; }; }, [url, n]);
  return { photo: r?.url === url ? r?.photo : undefined, bad: r?.url === url && !!r?.bad, again: () => { setR(null); setN(x => x + 1); } };
}
const NoPicture = ({ again }: { again: () => void }) => <Failed text={$t(K + 'no_picture', 'This picture could not be opened.')} again={again} />;

/* ---- colour storm ---- */
type Storm = { open: boolean; may: boolean; mine: boolean; friends: { id: string; name: string; avatar: string }[] };
export function ColourStorm({ navigation }: any) {
  const { d, setD, err, load } = useGet<Storm>('/keepsakes/storm'); const [id, setId] = useState(''), [said, setSaid] = useState(''); const who = d?.friends.find(f => f.id === id), pic = usePicture(who?.avatar ?? null);
  const allow = async (on: boolean) => { if (on && !(await confirm({ title: $t(K + 'allow_q', 'May friends throw colour at your profile picture?'), message: $t(K + 'allow_why', 'Friends who may see your profile picture can colour it on their phone, and use or post the result. You can take this back any time; what they saved already stays with them.'), ok: $t(K + 'allow_ok', 'Yes, they may') }))) return;
    try { const r = await call<{ mine: boolean }>('PUT', '/keepsakes/storm', { on }); setD(o => (o ? { ...o, mine: r.mine } : o)); setSaid(''); } catch (e) { setSaid(failed(e)); } };
  const mine = !d ? (err ? <Failed text={err} again={load} /> : null) : d.may || d.mine ? <View style={{ gap: 4 }}><ToggleRow label={$t(K + 'allow', 'Friends may colour my profile picture')} value={d.mine} onChange={allow} /><Say text={said} /></View> : null;
  if (!d) return mine ?? <ListLoading />;
  if (!d.open) return <View style={gap}><Text style={T.small}>{$t(K + 'storm_shut', 'The colours come out on a festival of colours, such as Holi. It opens here on that day.')}</Text>{mine}</View>;
  return <View style={gap}>
    {d.friends.length ? <View style={{ gap: 6 }}><Text style={soft()}>{$t(K + 'whom', 'Whose picture?')}</Text><View style={wrap}><Chip label={$t(K + 'my_photo', 'A photo of mine')} active={!who} onPress={() => setId('')} />{d.friends.map(f => <Chip key={f.id} label={f.name} active={f.id === id} onPress={() => setId(f.id)} />)}</View></View> : null}
    {!who ? <LivePhoto key="own" engine="colourStorm" navigation={navigation} /> : pic.photo ? <LivePhoto key={who.id} engine="colourStorm" navigation={navigation} real={{ data: {}, photo: pic.photo }} /> : pic.bad ? <NoPicture again={pic.again} /> : <ListLoading />}
    {who ? <Text style={soft()}>{$t(K + 'allowed_by', '{name} allows this for their profile picture. Nothing is posted until you say so.').replace('{name}', who.name)}</Text> : null}
    {mine}</View>;
}

/* ---- candles: also opened inside a chat (homeChat.tsx) ---- */
/** The microphone while it is on: every small piece becomes one number and is forgotten. */
function Mic({ onLoud, out }: { onLoud: (v: number | null) => void; /** how often all candles went out */ out: number }) {
  const ear = useEar(1024, 1024, x => onLoud(Math.round(breath(x) * 10) / 10)); useEffect(() => { if (!ear.on) onLoud(null); }, [ear.on]);      // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (!ear.on) return; const t = setTimeout(ear.stop, MIC_MOST); return () => clearTimeout(t); }, [ear.on]);      // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (out) ear.stop(); }, [out]);      // eslint-disable-line react-hooks/exhaustive-deps      the candles are out: nothing left to listen for. Leaving, the background and a covered chat close it too (useEar)
  return <View style={{ gap: 4 }}><Btn kind="ghost" icon="mic" title={ear.on ? $t(K + 'mic_off', 'Stop listening') : $t(K + 'mic_on', 'Blow at the phone')} onPress={() => (ear.on ? ear.stop() : void ear.start())} /><Say text={ear.said} /></View>;
}
export function Candles({ navigation, name, look }: { navigation: any; name?: string; look?: boolean }) {
  const [loud, setLoud] = useState<number | null>(null), [out, setOut] = useState(0); const hear = useCallback((v: number | null) => setLoud(v), []);
  return <View style={gap}><LivePhoto engine="candleBlow" navigation={navigation} at={loud} real={{ data: {}, look, ...(name ? { start: { w: firstName(name) } } : {}) }} onAct={n => { if (n === 'done') setOut(x => x + 1); }} />
    {canHear ? <Mic onLoud={hear} out={out} /> : <Text style={soft()}>{cantHear()} {$t(K + 'hold_too', 'Holding a finger on the cake works everywhere.')}</Text>}
    <Text style={soft()}>{$t(K + 'mic_why', 'The microphone only tells how loud it is. Nothing is recorded, and nothing leaves this phone. It closes when the candles are out, or after half a minute.')}</Text></View>;
}
const CandlePage = ({ navigation }: any) => <Candles navigation={navigation} />;

/* ---- pet star ---- */
type Pet = { id: string; name: string; species: string; mediaUrl?: string | null };
export function PetStar({ navigation, route }: any) {
  const corner = useConfig(s => (s.cfg.features as any)?.['addons.glow.petCorner'] !== false); const { d } = useGet<{ mine: Pet[] }>(corner ? '/addons/b12/pets' : null); const mine = (d?.mine ?? []).filter(p => p.mediaUrl); const [id, setId] = useState<string>(route?.params?.pet ?? ''); const pet = mine.find(p => p.id === id), pic = usePicture(pet?.mediaUrl ?? null);
  return <View style={gap}>
    {mine.length ? <View style={{ gap: 6 }}><Text style={soft()}>{$t(K + 'which_pet', 'Which pet?')}</Text><View style={wrap}><Chip label={$t(K + 'any_photo', 'Another photo')} active={!pet} onPress={() => setId('')} />{mine.map(p => <Chip key={p.id} label={p.name} active={p.id === id} onPress={() => setId(p.id)} />)}</View></View> : null}
    {!pet ? <LivePhoto key="own" engine="petStar" navigation={navigation} /> : pic.photo ? <LivePhoto key={pet.id} engine="petStar" navigation={navigation} real={{ data: {}, photo: pic.photo, start: { w: pet.name.slice(0, 10), kd: petKind(pet.species) } }} /> : pic.bad ? <NoPicture again={pic.again} /> : <ListLoading />}
    <Text style={soft()}>{$t(K + 'pet_cut', 'The pet is cut out on this phone. If the edge is wrong, fix it with your finger.')}</Text></View>;
}

/* ---- family frame ---- */
type Frame = { mine: { url: string | null; words: string; at: number } | null };
export function FamilyFrame({ navigation }: any) {
  const fam = useSwitch('familyPeople'); const f = useGet<FamilyDoc>(fam ? '/family' : null), { d, setD, err, load } = useGet<Frame>('/keepsakes/frame'); const [id, setId] = useState(''), [words, setWords] = useState(''), [busy, setBusy] = useState(false), [said, setSaid] = useState('');
  const rows = hung(f.d?.family?.hold ? [] : f.d?.family?.members), who = rows.find(r => r.id === id), pic = usePicture(who?.url ?? null), me = f.d?.family?.members.find(m => m.me), may = !!me && me.state === 'yes' && !!f.d?.canShare.includes('photo'), sharing = !!me?.share.includes('photo');
  const share = async (on: boolean) => { f.setD(await call<FamilyDoc>('PUT', '/family/share', shareOne('photo', on))); };
  const run = async (fn: () => Promise<void>) => { if (busy) return; setBusy(true); setSaid(''); try { await fn(); } catch (e) { setSaid(failed(e)); } finally { setBusy(false); } };
  const hang = () => run(async () => { const p = await pickMedia('gallery', 'images'); if (!p) return; if (!(await confirm({ title: $t(K + 'hang_q', 'Hang this photo for your family?'), message: $t(K + 'hang_why', 'Only the people in your family here can see it. You can take it down any time, and then it is deleted.'), ok: $t(K + 'hang_ok', 'Hang it') }))) return;
    const up = await uploadMedia(p.uri, p.mime ?? 'image/jpeg', p.name ?? 'family.jpg'); setD(await call<Frame>('PUT', '/keepsakes/frame', { mediaUrl: up.url, words: words.trim() })); await share(true); setSaid($t(K + 'hangs', 'It hangs for your family now.')); });
  const down = () => run(async () => { if (!(await confirm({ title: $t(K + 'down_q', 'Take your photo down?'), message: $t(K + 'down_why', 'Nobody in the family sees it any more, and it is deleted.'), ok: $t(K + 'down', 'Take it down'), destructive: true }))) return; await call('DELETE', '/keepsakes/frame'); if (fam) await share(false).catch(() => {}); await load(); });
  return <View style={gap}>
    {rows.length ? <View style={{ gap: 6 }}><Text style={soft()}>{$t(K + 'whose', 'Whose photo?')}</Text><View style={wrap}><Chip label={$t(K + 'my_photo', 'A photo of mine')} active={!who} onPress={() => setId('')} />{rows.map(r => <Chip key={r.id} label={r.name} active={r.id === id} onPress={() => setId(r.id)} />)}</View></View> : null}
    {!who ? <LivePhoto key="own" engine="familyFrame" navigation={navigation} /> : pic.photo ? <LivePhoto key={who.id} engine="familyFrame" navigation={navigation} real={{ data: {}, photo: pic.photo, look: true, start: { w: who.words } }} /> : pic.bad ? <NoPicture again={pic.again} /> : <ListLoading />}
    <Text style={soft()}>{$t(K + 'guess_why', 'A photo in colour shows its own colours. For a grey one the phone guesses them, and says so.')}</Text>
    {err && !d ? <Failed text={err} again={load} /> : d?.mine ? <View style={{ gap: 6 }}><Text style={T.small}>{sharing ? $t(K + 'hangs_now', 'One photo of yours hangs for your family.') : $t(K + 'hangs_hidden', 'Your photo is kept, but your family does not see it. You share it in My family.')}</Text><Btn kind="ghost" title={$t(K + 'down_btn', 'Take my photo down')} disabled={busy} onPress={down} /></View>
      : may ? <View style={{ gap: S.sm }}><Field label={$t(K + 'below', 'Words under the photo')} value={words} maxLength={18} onChangeText={setWords} /><Btn kind="ghost" icon="image" title={busy ? $t(K + 'hanging', 'One moment…') : $t(K + 'hang', 'Hang a photo for my family')} disabled={busy} onPress={hang} /></View>
        : fam && f.d ? <Btn kind="ghost" title={$t(K + 'my_family', 'My family')} onPress={() => navigation.navigate('FamilyPeople')} /> : null}
    <Say text={said} /></View>;
}
export const homePages = (): EnginePage[] => [
  { key: 'lanternSky', title: $t(K + 't_sky', 'Lantern sky'), sub: $t(K + 's_sky', 'Let one light go with a wish'), icon: 'spark', page: LanternSky },
  { key: 'colourStorm', title: $t(K + 't_storm', 'Colour storm'), sub: $t(K + 's_storm', 'Throw colour at a photo'), icon: 'spark', page: ColourStorm },
  { key: 'candleBlow', title: $t(K + 't_candles', 'Blow the candles'), sub: $t(K + 's_candles', 'A birthday cake in the dark'), icon: 'gift', page: CandlePage },
  { key: 'petStar', title: $t(K + 't_pet', 'Pet star'), sub: $t(K + 's_pet', 'A film for your pet'), icon: 'heart', page: PetStar },
  { key: 'familyFrame', title: $t(K + 't_frame', 'Family frame'), sub: $t(K + 's_frame', 'An old photo in colour again'), icon: 'image', page: FamilyFrame },
];
