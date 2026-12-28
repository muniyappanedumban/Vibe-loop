import { vfs, vsp } from '../theme/tokens';
import { readOn } from '../lib/contrast';
import { MomentArt } from '../components/MomentArt';
import { hushShown } from '../lib/sides';
import { EditMore, LineCard } from './ProfileParts';
import { DeclaredSelf } from '../shop/DeclaredSelf';
import { LinearGradient } from 'expo-linear-gradient';
import { mainOf } from '../theme/skyline';
import { toBox, fromBox } from '../lib/mojiText';
import { liveSheet } from '../theme/liveSheet';
import { Icon } from '../components/Icon';
import { useSkyline } from '../theme/skylineHooks';
import { SuggestBar } from '../components/SuggestBar';
import { MojiKeyButton, MojiKeyboard, useMojiField } from '../components/MojiKeyboard';
// Profile editor — Two Faces: separate Glow (social) and Hush (chat) photos; bio, pronouns, links, region, last seen.
import { useSectionOn } from '../lib/useSection';
import { AvatarMaker } from '../components/AvatarMaker';
import { useUnsavedGuard } from '../lib/unsaved';
import { ProfileThemeCard } from '../components/ProfileThemeCard';
import { usePassportOn } from './Passport';
import { ProfileSongCard } from '../components/ProfileSong';
import { ProfileMore } from '../components/ProfilePostMore';
import { HomeDistrict } from '../components/HomeDistrict';
import { t as $t, useFeature, useLimit, useSwitch } from '../lib/config';
import { Pop } from '../lib/motionKit';
import { IN_STATES } from '../lib/india';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, Image, StyleSheet, KeyboardAvoidingView } from 'react-native';
import { pickMedia } from '../lib/media';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Row, Toggle, Chip, Avatar, useToast } from '../components/UI';
import { FieldRow } from '../components/FieldRow';
import { call, keepName, online, useSession } from '../lib/api';
import { useChat, chat } from '../chat/useChat';
import { useStore } from '../store/useStore';
import { uploadMedia } from '../lib/uploads';
import { clearMine, sendMine } from '../lib/avatarFiles';
import { CollapsibleSection } from '../components/Collapsible';
import { useSectionsOpen } from '../lib/sectionsOpenStore';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { BirthDateCard } from '../components/BirthDateCard';
import { Mo } from '../lib/motionKit';
import { VoiceIntroEditor } from '../components/VoiceBits';

// All 28 states + 8 UTs (lib/india); same codes as before (TN, KA, KL, MH, DL, WB, TS, GJ …).
// Avatar & cover use the same resumable /uploads flow as Drops and Blinks.
const uploadImage = async (uri: string, mime: string) => (await uploadMedia(uri, mime, mime.includes('png') ? 'avatar.png' : 'avatar.jpg')).url;
/** Suggested taglines (owner spec §14); a custom one is allowed, links/@IDs refused by the server. */
export const TAGLINES = ['Digital Creator', 'Content Creator', 'Professional Content Writer', 'Video Creator', 'Photographer', 'Creative Artist', 'Entrepreneur', 'Technology Professional', 'Business Professional', 'Independent Creator', 'Community Builder'];

/** R90 (owner screenshot): a compact state picker: type to find, see at most 6 matches, never a wall of 36 chips. */
export function statesMatching(q: string, limit = 6) { const k = q.trim().toLowerCase(); return (k ? IN_STATES.filter(x => x.name.toLowerCase().includes(k) || x.code.toLowerCase() === k) : []).slice(0, limit); }
function StatePicker({ value, onChange }: { value: string; onChange: (code: string) => void }) {
  const [q, setQ] = useState(''); const [picked, setPicked] = useState(0); const cur = IN_STATES.find(x => x.code === value); const hits = statesMatching(q);
  return <View style={{ marginVertical: S.sm }}>
    {cur ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginBottom: S.sm }}><Chip label={cur.name} active onPress={() => onChange('')} /><Text style={T.small}>{$t("app.screens.EditProfile.tap_to_clear", "Tap to clear")}</Text>{picked ? <MomentArt motionKey="both.moment_adsloc_65" trigger={picked} size={28} /> : null}</View> : null}
    <Field placeholder={cur ? 'Change state…' : 'Type your state, e.g. Tamil Nadu'} value={q} onChangeText={setQ} maxLength={40} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{hits.map(x => <Chip key={x.code} label={x.name} active={value === x.code} onPress={() => { onChange(x.code); setPicked(n => n + 1); setQ(''); }} />)}</View>
  </View>;
}

export function EditProfile({ navigation, route }: any) {
  const sealsOn = useFeature('trust');   // one badge system: with Trust & seals on, badges are seals (server answers 409)
  const badgesOn = useSectionOn('Badges') && !sealsOn;
  const linksMost = useLimit('profileLinks', 3);
  const [saved, setSaved] = useState(0); const [allTags, setAllTags] = useState(false);   // glow.edit_profile_save
  const which: 'social' | 'chat' = route?.params?.module === 'chat' ? 'chat' : 'social';
  const sky = useSkyline(which === 'chat' ? 'hush' : 'glow');      // R190 Skyline (the preview's Edit profile): rounded 48 fields with plain labels and the gradient Save; null (switch OFF) = today
  const fs = sky ? { labelPlain: true, labelStyle: { fontSize: vfs(12), fontWeight: '600' as const, color: sky.c.inkSoft, letterSpacing: 0 },
    style: { minHeight: 48, borderRadius: 16, borderWidth: 1, borderColor: sky.c.line, backgroundColor: sky.c.surface, color: sky.c.ink, paddingHorizontal: vsp(14), fontSize: vfs(15) } } : {};
  const p = useChat(s => s.profile); const me = useStore(s => s.user); const { toast, show } = useToast();
  const ins = useSafeAreaInsets(); const [f, setF] = useState<any>({}); const passportOn = usePassportOn(), loopPass = useSwitch('loopPassport'); const [busy, setBusy] = useState(false);
  const gBio = useMojiField(f.social_bio ?? '', v => setF((x: any) => (v.length > 160 ? x : { ...x, social_bio: v }))); const hBio = useMojiField(f.chat_bio ?? '', v => setF((x: any) => (v.length > 140 ? x : { ...x, chat_bio: v })));   /* an emoji that would pass the limit is not put in (never cut half-way) */   // L124: the same emoji keyboard as captions and comments (its own admin switch)
  useEffect(() => { if (!p) chat.loadAll().catch(() => {}); }, []);
  const base = React.useRef<string>(''); const mineOn = useSwitch('myAvatar'), made = route?.params?.made as { field: 'avatar_social' | 'avatar_chat' | 'cover'; uri: string } | undefined, madeKept = React.useRef(false);
  useEffect(() => () => { if (made?.uri && !madeKept.current) clearMine(); }, [made?.uri]);      // left without Save: nothing was sent, and the file goes
  useEffect(() => { if (p) setF({ name: p.name, tagline: (p as any).tagline ?? '', social_bio: p.social_bio, chat_bio: p.chat_bio, pronouns: p.pronouns ?? '', links: (p.links ?? []).join(' '), state: p.state ?? '', last_seen_visible: p.last_seen_visible !== false, avatar_social: p.avatar_social, avatar_chat: p.avatar_chat, cover: p.cover, profile_video: p.profile_video }); }, [p]);
  useEffect(() => { if (!p || !made?.uri || !['avatar_social', 'avatar_chat', 'cover'].includes(made.field)) return; setF((x: any) => ({ ...x, [made.field]: made.uri })); show(made.field === 'cover' ? $t('app.screens.EditProfile.cover_ready', 'Cover ready. Tap Save.') : $t('app.screens.EditProfile.avatar_ready', 'Avatar ready. Tap Save.')); }, [!!p, made?.uri]);      // from My avatar: a file on this phone; it is sent with Save, not before
  // Rules of hooks: the baseline effect and the unsaved guard stay ABOVE the signed-out early return.
  useEffect(() => { if (!base.current && Object.keys(f).length) base.current = JSON.stringify(f); }, [f]);
  const signedIn = useSession(x => x.mode === 'online' && !!x.token);   // reactive: online() read once could miss the session arriving after the first paint
  const markClean = useUnsavedGuard(navigation, !!base.current && JSON.stringify(f) !== base.current);
  if (!signedIn) return <Screen><Header title={$t("app.screens.EditProfile.edit_profile", "Edit profile")} /><Text style={T.small}>{$t("app.screens.EditProfile.sign_in_to_edit_your_profile", "Sign in to edit your profile.")}</Text></Screen>;
  const pick = async (field: 'avatar_social' | 'avatar_chat' | 'cover') => {
    let f0; try { f0 = await pickMedia('gallery', 'images', { aspect: field === 'cover' ? [3, 1] : [1, 1] }); } catch (e: any) { return show(e.message, 'err'); }
    if (!f0) return; setBusy(true);
    try { const url = await uploadImage(f0.uri, f0.mime); setF((x: any) => ({ ...x, [field]: url })); show('Photo ready — tap Save'); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const pickVideo = async () => {
    let v; try { v = await pickMedia('gallery', 'videos', { maxVideoSec: 30 }); } catch (e: any) { return show(e.message, 'err'); }
    if (!v) return; setBusy(true);
    try { const r = await uploadMedia(v.uri, v.mime, v.name); setF((x: any) => ({ ...x, profile_video: r.url })); show('Video ready — tap Save'); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const save = async () => {
    if (!p) return show('Your profile hasn’t loaded yet. Nothing was changed.', 'err');   // else empty fields would be saved over it
    setBusy(true);
    try { const links = String(f.links || '').split(/\s+/).filter(Boolean).slice(0, linksMost); const mine = made?.uri && [f.avatar_social, f.avatar_chat, f.cover].includes(made.uri) ? await sendMine(made.uri) : null, sent = mine ? { ...f, avatar_social: f.avatar_social === made!.uri ? mine : f.avatar_social, avatar_chat: f.avatar_chat === made!.uri ? mine : f.avatar_chat, cover: f.cover === made!.uri ? mine : f.cover } : f; if (mine) { madeKept.current = true; setF(sent); }
      const r = await call<any>('PATCH', '/me/profile', { ...sent, links }); base.current = '';   /* what came back is the new starting point: nothing is unsaved */ useChat.setState({ profile: r }); keepName(r); setSaved(n => n + 1); show('Profile saved'); markClean(); setTimeout(() => navigation.goBack(), 600); }
    catch (e: any) { revealFor(e.message); show(e.message, 'err'); } finally { setBusy(false); }
  };
  // A refused field may sit in a closed section: open the section the error is about, so the person sees what to fix.
  const revealFor = (msg = '') => { const m = msg.toLowerCase(); const id = m.includes('tagline') ? 'tagline' : m.includes('link') ? 'links' : m.includes('bio') ? 'bios' : m.includes('state') ? 'state' : m.includes('name') || m.includes('pronoun') ? 'basics' : null;
    if (id) useSectionsOpen.getState().reveal('EditProfile', id); };
  const abs = (u?: string | null) => (u ? (u.startsWith('/') ? useSession.getState().apiUrl + u : u) : null);
  return (
    // The keyboard pushes the fixed Save bar up instead of covering the fields (Android draws edge-to-edge, as in Chats).
    <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.EditProfile.edit_profile", "Edit profile")} sub={sky ? undefined : which === 'chat' ? 'Your Hush face' : 'Your Glow face'}
        right={sky ? <Pressable onPress={save} disabled={busy} accessibilityRole="button" accessibilityLabel={$t("app.screens.EditProfile.save", "Save")} hitSlop={14}>
          <Text style={{ color: readOn(sky.c.accent, sky.c.surface2), fontSize: vfs(15), fontWeight: '700', opacity: busy ? 0.5 : 1 }}>{busy ? $t("app.screens.EditProfile.saving", "Saving…") : saved ? $t("app.screens.EditProfile.saved", "Saved") : $t("app.screens.EditProfile.save", "Save")}</Text></Pressable> : undefined} />
      {sky ? <Pressable onPress={() => pick(which === 'chat' ? 'avatar_chat' : 'avatar_social')} accessibilityRole="button" accessibilityLabel={$t("app.screens.EditProfile.change_photo", "Change photo")}
        style={{ alignSelf: 'center', marginVertical: 12 }}>
        <Avatar name={f.name || me.name} hue={280} size={86} radius={30} uri={((k: 'avatar_chat' | 'avatar_social') => (k in f ? f[k] : (p as any)?.[k]) ?? undefined)(which === 'chat' ? 'avatar_chat' : 'avatar_social')} />
        <LinearGradient colors={mainOf(sky.c).grad as unknown as [string, string]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}
          style={{ position: 'absolute', right: -4, bottom: -4, width: 30, height: 30, borderRadius: 12, alignItems: 'center', justifyContent: 'center' }}><Icon name="camera" size={15} color={mainOf(sky.c).ink} /></LinearGradient>
      </Pressable> : null}
      <VoiceIntroEditor me={useSession.getState().activeId ?? undefined} />
      {badgesOn ? <Btn small title={$t("app.screens.EditProfile.badges", "Badges")} kind="ghost" onPress={() => navigation.navigate('Badges')} style={{ alignSelf: 'flex-start', marginBottom: S.sm }} /> : null}
      <CollapsibleSection screen="EditProfile" id="photos" index={1} title={$t("app.screens.EditProfile.photos_video", "Photos & video")}>
      <Pressable accessibilityRole="button" onPress={() => pick('cover')} style={s.cover} accessibilityLabel={f.cover ? 'Change cover' : 'Add a cover photo (optional)'}>{f.cover ? <Image source={{ uri: abs(f.cover)! }} style={StyleSheet.absoluteFill} /> : <Text style={{ color: C.inkSoft, fontWeight: '700' }}>{$t("app.screens.EditProfile.add_a_cover_photo_optional", "Add a cover photo (optional)")}</Text>}</Pressable>
      {f.cover ? <Btn small kind="ghost" title={$t("app.screens.EditProfile.remove_cover", "Remove cover")} icon="trash" style={{ alignSelf: 'flex-end', marginTop: 6 }} onPress={() => setF((x: any) => ({ ...x, cover: null }))} /> : null}
      <View style={{ flexDirection: 'row', gap: 16, marginTop: -36, paddingHorizontal: vsp(12) }}>
        {(['social', 'chat'] as const).map(m => (
          <Pressable accessibilityRole="button" key={m} onPress={() => pick(m === 'social' ? 'avatar_social' : 'avatar_chat')} style={{ alignItems: 'center' }} accessibilityHint={$t("app.screens.EditProfile.choose_a_new_photo", "Choose a new photo")}>
            <View>
            <Mo motionKey="glow.r72_profile_creator_avatar_crop_circle" trigger={f[m === 'social' ? 'avatar_social' : 'avatar_chat']}><Avatar name={me.name} hue={280} size={78} ring uri={f[m === 'social' ? 'avatar_social' : 'avatar_chat']} /></Mo></View>
            <Text style={[T.small, { marginTop: 4, fontWeight: '700' }]}>{m === 'social' ? 'Glow photo' : 'Hush photo'}</Text>
          </Pressable>))}
      </View>
      {f.avatar_social || f.avatar_chat ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
        {f.avatar_social ? <Btn small kind="ghost" icon="trash" title={$t('app.screens.EditProfile.remove_glow_photo', 'Remove Glow photo')} onPress={() => setF((x: any) => ({ ...x, avatar_social: null }))} /> : null}
        {f.avatar_chat ? <Btn small kind="ghost" icon="trash" title={$t('app.screens.EditProfile.remove_hush_photo', 'Remove Hush photo')} onPress={() => setF((x: any) => ({ ...x, avatar_chat: null }))} /> : null}</View> : null}
      {mineOn ? <Btn small kind="ghost" icon="user" title={$t('app.screens.EditProfile.my_avatar', 'My avatar from my photo')} onPress={() => navigation.navigate('MyAvatar')} style={{ marginTop: S.sm }} /> : null}
      {f.avatar_social && (f.moving_face === undefined ? f.avatar_social === p?.avatar_social && p?.moving_face : f.moving_face) ? <View style={{ marginTop: S.sm, gap: 4 }}><Text style={T.small}>{$t('app.screens.EditProfile.moving_face', 'Your drawn face blinks and smiles on your Glow profile.')}</Text><Btn small kind="ghost" title={$t('app.screens.EditProfile.moving_face_off', 'Keep it still')} onPress={() => setF((x: any) => ({ ...x, moving_face: null }))} /></View> : null}
      <AvatarMaker onUse={(field: 'avatar_social' | 'avatar_chat', url: string, you?: unknown) => { setF((x: any) => ({ ...x, [field]: url, ...(field === 'avatar_social' ? { moving_face: you ?? null } : {}) })); show('Avatar ready — tap Save'); }} />
      {hushShown() ? <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.EditProfile.two_faces_friends_in_hush_see_your_hush_", "Two Faces: friends in Hush see your Hush photo & bio; everyone in Glow sees the Glow ones.")}</Text> : null}
      <Card style={{ marginTop: 12 }}>
        <Row icon="film" title={f.profile_video ? 'Profile video · set' : 'Add a profile video'} sub={f.profile_video ? 'Plays muted on your Glow profile cover · tap to change' : 'Up to 30 seconds, plays muted on your profile'} onPress={pickVideo}
        right={f.profile_video ? <Btn small kind="ghost" title={$t("app.screens.EditProfile.remove", "Remove")} onPress={() => setF((x: any) => ({ ...x, profile_video: null }))} /> : undefined} />
      </Card>
      </CollapsibleSection>
      {which === 'social' ? <>{loopPass ? <Btn small kind="ink" title={$t('app.screens.LoopPassport.title', 'LoopVib Passport')} onPress={() => navigation.navigate('LoopPassport')} style={{ alignSelf: 'flex-start', marginBottom: S.sm }} /> : passportOn ? <Btn small kind="ink" title={$t("app.screens.EditProfile.passport", "Creator Passport")} onPress={() => navigation.navigate('Passport')} style={{ alignSelf: 'flex-start', marginBottom: S.sm }} /> : null}<ProfileThemeCard show={show} /><ProfileSongCard show={show} />{p?.handle ? <ProfileMore handle={p.handle} mine show={show} /> : null}</> : null}
      <CollapsibleSection screen="EditProfile" id="basics" index={0} title={$t("app.screens.EditProfile.basics", "Basics")}>
      <Card>
        <Field {...fs} label={$t("app.screens.EditProfile.display_name", "Display name")} value={f.name ?? ''} onChangeText={v => setF({ ...f, name: v })} maxLength={40} />
        <BirthDateCard show={show} />
        <Field {...fs} label={$t("app.screens.EditProfile.pronouns_optional", "Pronouns (optional)")} value={f.pronouns ?? ''} onChangeText={v => setF({ ...f, pronouns: v })} maxLength={20} placeholder={$t("app.screens.EditProfile.she_her", "she/her")} />
      </Card>
      </CollapsibleSection>
      <CollapsibleSection screen="EditProfile" id="tagline" index={2} title={$t("app.screens.EditProfile.tagline", "Tagline")} summary={f.tagline || 'Pick'}>
      <Card>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}>{(allTags ? TAGLINES : TAGLINES.slice(0, 6)).map(x => <Chip key={x} label={x} active={f.tagline === x} onPress={() => setF({ ...f, tagline: f.tagline === x ? '' : x })} />)}{!allTags && TAGLINES.length > 6 ? <Chip label={`More (${TAGLINES.length - 6})`} onPress={() => setAllTags(true)} /> : null}</View>
        <Field {...fs} label={$t("app.screens.EditProfile.or_write_your_own_no_links_or_ids", "Or write your own (no links or @IDs)")} value={f.tagline ?? ''} onChangeText={v => setF({ ...f, tagline: v })} maxLength={40} placeholder={$t("app.screens.EditProfile.chai_powered_storyteller", "Chai-powered storyteller")} />
      </Card>
      </CollapsibleSection>
      <CollapsibleSection screen="EditProfile" id="bios" index={3} title={$t("app.screens.EditProfile.bios", "Bios")}>
      <Card>
        <FieldRow style={{ gap: 6 }}><View style={{ flex: 1 }}><Field {...fs} label={$t("app.screens.EditProfile.glow_bio_optional", "Glow bio (optional)")} value={toBox(f.social_bio ?? '')} onChangeText={v => setF({ ...f, social_bio: fromBox(v) })} onSelectionChange={gBio.onSelectionChange} multiline maxLength={160} /></View><MojiKeyButton f={gBio} /></FieldRow>
        {f.social_bio ? <SuggestBar text={f.social_bio} kind="vibe" f={gBio} /> : null}<MojiKeyboard f={gBio} />
        <FieldRow style={{ gap: 6 }}><View style={{ flex: 1 }}><Field {...fs} label={$t("app.screens.EditProfile.hush_bio_optional", "Hush bio (optional)")} value={toBox(f.chat_bio ?? '')} onChangeText={v => setF({ ...f, chat_bio: fromBox(v) })} onSelectionChange={hBio.onSelectionChange} maxLength={140} /></View><MojiKeyButton f={hBio} /></FieldRow>
        {f.chat_bio ? <SuggestBar text={f.chat_bio} kind="bubble" f={hBio} /> : null}<MojiKeyboard f={hBio} hush />
      </Card>
      </CollapsibleSection>
      <CollapsibleSection screen="EditProfile" id="links" index={4} title={$t("app.screens.EditProfile.links", "Links")}>
      <Card>
        <Field {...fs} label={linksMost === 3 ? $t("app.screens.EditProfile.links_optional_up_to_3_space_separated", "Links (optional, up to 3, space separated)") : $t("app.screens.EditProfile.links_up_to_n", "Links (optional, up to {n}, space separated)").replace('{n}', String(linksMost))} value={f.links ?? ''} onChangeText={v => setF({ ...f, links: v })} autoCapitalize="none" placeholder={$t("app.screens.EditProfile.https", "https://…")} />
      </Card>
      </CollapsibleSection>
      <LineCard show={show} />{which === 'social' ? <EditMore show={show} /> : null}<DeclaredSelf />
      <CollapsibleSection screen="EditProfile" id="state" index={5} title={$t("app.screens.EditProfile.state", "State")} summary={f.state ? (IN_STATES.find(x => x.code === f.state)?.name ?? f.state) : 'Not set'}>
      <Card>
        <Text style={T.tiny}>{$t("app.screens.EditProfile.state_optional_for_local_hoods_promos_ta", "STATE (OPTIONAL · for local Hoods & promos · tap again to clear)")}</Text>
        <StatePicker value={f.state} onChange={state => setF({ ...f, state })} />
        {(f.state ?? '') === (p?.state ?? '') ? <HomeDistrict state={p?.state ?? ''} /> : null}{/* a district belongs to the saved state */}
      </Card>
      </CollapsibleSection>
      <CollapsibleSection screen="EditProfile" id="lastseen" index={6} title={$t("app.screens.EditProfile.last_seen", "Last seen")} summary={f.last_seen_visible ? 'On' : 'Off'}>
      <Card>
        <Row icon="clock" title={$t("app.screens.EditProfile.show_last_seen", "Show last seen")} sub={$t("app.screens.EditProfile.if_off_you_also_won_t_see_others_last_se", "If off, you also won't see others' last seen")} right={<Toggle value={!!f.last_seen_visible} onChange={v => setF({ ...f, last_seen_visible: v })} label={$t("app.screens.EditProfile.show_last_seen", "Show last seen")} />} />
      </Card>
      </CollapsibleSection>
      <CollapsibleSection screen="EditProfile" id="media" index={7} title={$t("app.screens.EditProfile.media", "Media")}>
      <Card>
        <Row icon="image" title={$t("app.screens.EditProfile.media_preferences", "Media preferences")} sub={$t("app.screens.EditProfile.upload_quality_720p_1080p_hd_original", "Upload quality (720p / 1080p HD / Original)")} onPress={() => navigation.navigate('Settings', { section: 'creation' })} />
      </Card>
      </CollapsibleSection>
      <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.EditProfile.only_your_display_name_is_needed_everyth", "Only your display name is needed. Everything else is optional.")}</Text>
    </Screen>
    {sky ? null : <View style={{ paddingHorizontal: S.lg, paddingTop: vsp(8), paddingBottom: vsp(16) + ins.bottom, backgroundColor: C.bg, borderTopWidth: 1, borderTopColor: C.line }}>
      <Pop motionKey="glow.edit_profile_save" trigger={saved}><Btn title={busy ? $t("app.screens.EditProfile.saving", "Saving…") : saved ? $t("app.screens.EditProfile.saved", "Saved") : $t("app.screens.EditProfile.save_profile", "Save profile")} icon="check" disabled={busy} onPress={save} /></Pop>
    </View>}{toast}</KeyboardAvoidingView>
  );
}
const s = liveSheet(() => StyleSheet.create({ cover: { height: 130, borderRadius: 20, backgroundColor: C.line, overflow: 'hidden', alignItems: 'center', justifyContent: 'center' } }));
