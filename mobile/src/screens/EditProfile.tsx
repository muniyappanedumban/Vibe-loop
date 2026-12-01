// Profile editor — Two Faces: separate Glow (social) and Hush (chat) photos; bio, pronouns, links, region, last seen.
import { Pop } from '../lib/motionKit';
import { IN_STATES } from '../lib/india';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, Image, StyleSheet, KeyboardAvoidingView } from 'react-native';
import { pickMedia } from '../lib/media';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Row, Toggle, Chip, Avatar, useToast } from '../components/UI';
import { call, online, useSession } from '../lib/api';
import { useChat, chat } from '../chat/useChat';
import { useStore } from '../store/useStore';
import { uploadMedia } from '../lib/uploads';
import { CollapsibleSection } from '../components/Collapsible';
import { useSectionsOpen } from '../lib/sectionsOpenStore';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { BirthDateCard } from '../components/BirthDateCard';

// All 28 states + 8 UTs (lib/india); same codes as before (TN, KA, KL, MH, DL, WB, TS, GJ …).
// Avatar & cover use the same resumable /uploads flow as Drops and Blinks.
const uploadImage = async (uri: string, mime: string) => (await uploadMedia(uri, mime, mime.includes('png') ? 'avatar.png' : 'avatar.jpg')).url;
/** Suggested taglines (owner spec §14); a custom one is allowed, links/@IDs refused by the server. */
export const TAGLINES = ['Digital Creator', 'Content Creator', 'Professional Content Writer', 'Video Creator', 'Photographer', 'Creative Artist', 'Entrepreneur', 'Technology Professional', 'Business Professional', 'Independent Creator', 'Community Builder'];

/** R90 (owner screenshot): a compact state picker: type to find, see at most 6 matches, never a wall of 36 chips. */
export function statesMatching(q: string, limit = 6) { const k = q.trim().toLowerCase(); return (k ? IN_STATES.filter(x => x.name.toLowerCase().includes(k) || x.code.toLowerCase() === k) : []).slice(0, limit); }
function StatePicker({ value, onChange }: { value: string; onChange: (code: string) => void }) {
  const [q, setQ] = useState(''); const cur = IN_STATES.find(x => x.code === value); const hits = statesMatching(q);
  return <View style={{ marginVertical: S.sm }}>
    {cur ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginBottom: S.sm }}><Chip label={cur.name} active onPress={() => onChange('')} /><Text style={T.small}>Tap to clear</Text></View> : null}
    <Field placeholder={cur ? 'Change state…' : 'Type your state, e.g. Tamil Nadu'} value={q} onChangeText={setQ} maxLength={40} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{hits.map(x => <Chip key={x.code} label={x.name} active={value === x.code} onPress={() => { onChange(x.code); setQ(''); }} />)}</View>
  </View>;
}

export function EditProfile({ navigation, route }: any) {
  const [saved, setSaved] = useState(0); const [allTags, setAllTags] = useState(false);   // glow.edit_profile_save
  const which: 'social' | 'chat' = route?.params?.module === 'chat' ? 'chat' : 'social';
  const p = useChat(s => s.profile); const me = useStore(s => s.user); const { toast, show } = useToast();
  const ins = useSafeAreaInsets(); const [f, setF] = useState<any>({}); const [busy, setBusy] = useState(false);
  useEffect(() => { if (!p) chat.loadAll().catch(() => {}); }, []);
  useEffect(() => { if (p) setF({ name: p.name, tagline: (p as any).tagline ?? '', social_bio: p.social_bio, chat_bio: p.chat_bio, pronouns: p.pronouns ?? '', links: (p.links ?? []).join(' '), state: p.state ?? '', last_seen_visible: p.last_seen_visible !== false, avatar_social: p.avatar_social, avatar_chat: p.avatar_chat, cover: p.cover, profile_video: p.profile_video }); }, [p]);
  if (!online()) return <Screen><Header title="Edit profile" /><Text style={T.small}>Sign in to edit your profile.</Text></Screen>;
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
    setBusy(true);
    try { const links = String(f.links || '').split(/\s+/).filter(Boolean).slice(0, 3); const r = await call<any>('PATCH', '/me/profile', { ...f, links }); useChat.setState({ profile: r }); setSaved(n => n + 1); show('Profile saved'); setTimeout(() => navigation.goBack(), 600); }
    catch (e: any) { revealFor(e.message); show(e.message, 'err'); } finally { setBusy(false); }
  };
  // A refused field may sit in a closed section: open the section the error is about, so the person sees what to fix.
  const revealFor = (msg = '') => { const m = msg.toLowerCase(); const id = m.includes('tagline') ? 'tagline' : m.includes('link') ? 'links' : m.includes('bio') ? 'bios' : m.includes('state') ? 'state' : m.includes('name') || m.includes('pronoun') ? 'basics' : null;
    if (id) useSectionsOpen.getState().reveal('EditProfile', id); };
  const abs = (u?: string | null) => (u ? (u.startsWith('/') ? useSession.getState().apiUrl + u : u) : null);
  return (
    // The keyboard pushes the fixed Save bar up instead of covering the fields (Android draws edge-to-edge, as in Chats).
    <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}><Screen>
      <Header title="Edit profile" sub={which === 'chat' ? 'Your Hush face' : 'Your Glow face'} />
      <Btn small title="Badges" kind="ghost" onPress={() => navigation.navigate('Badges')} style={{ alignSelf: 'flex-start', marginBottom: S.sm }} />
      <CollapsibleSection screen="EditProfile" id="photos" index={1} title="Photos & video">
      <Pressable accessibilityRole="button" onPress={() => pick('cover')} style={s.cover} accessibilityLabel={f.cover ? 'Change cover' : 'Add a cover photo (optional)'}>{f.cover ? <Image source={{ uri: abs(f.cover)! }} style={StyleSheet.absoluteFill} /> : <Text style={{ color: C.inkSoft, fontWeight: '700' }}>Add a cover photo (optional)</Text>}</Pressable>
      {f.cover ? <Btn small kind="ghost" title="Remove cover" icon="trash" style={{ alignSelf: 'flex-end', marginTop: 6 }} onPress={() => setF((x: any) => ({ ...x, cover: null }))} /> : null}
      <View style={{ flexDirection: 'row', gap: 16, marginTop: -36, paddingHorizontal: 12 }}>
        {(['social', 'chat'] as const).map(m => (
          <Pressable accessibilityRole="button" key={m} onPress={() => pick(m === 'social' ? 'avatar_social' : 'avatar_chat')} style={{ alignItems: 'center' }} accessibilityHint="Choose a new photo">
            <View>
            <Avatar name={me.name} hue={280} size={78} ring uri={f[m === 'social' ? 'avatar_social' : 'avatar_chat']} /></View>
            <Text style={[T.small, { marginTop: 4, fontWeight: '700' }]}>{m === 'social' ? 'Glow photo' : 'Hush photo'}</Text>
          </Pressable>))}
      </View>
      <Text style={[T.small, { marginTop: 8 }]}>Two Faces: friends in Hush see your Hush photo & bio; everyone in Glow sees the Glow ones.</Text>
      <Card style={{ marginTop: 12 }}>
        <Row icon="film" title={f.profile_video ? 'Profile video · set' : 'Add a profile video'} sub={f.profile_video ? 'Plays muted on your Glow profile cover · tap to change' : 'Up to 30 seconds, plays muted on your profile'} onPress={pickVideo}
        right={f.profile_video ? <Btn small kind="ghost" title="Remove" onPress={() => setF((x: any) => ({ ...x, profile_video: null }))} /> : undefined} />
      </Card>
      </CollapsibleSection>
      <CollapsibleSection screen="EditProfile" id="basics" index={0} title="Basics">
      <Card>
        <Field label="Display name" value={f.name ?? ''} onChangeText={v => setF({ ...f, name: v })} maxLength={40} />
        <BirthDateCard show={show} />
        <Field label="Pronouns (optional)" value={f.pronouns ?? ''} onChangeText={v => setF({ ...f, pronouns: v })} maxLength={20} placeholder="she/her" />
      </Card>
      </CollapsibleSection>
      <CollapsibleSection screen="EditProfile" id="tagline" index={2} title="Tagline" summary={f.tagline || 'Pick'}>
      <Card>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}>{(allTags ? TAGLINES : TAGLINES.slice(0, 6)).map(x => <Chip key={x} label={x} active={f.tagline === x} onPress={() => setF({ ...f, tagline: f.tagline === x ? '' : x })} />)}{!allTags && TAGLINES.length > 6 ? <Chip label={`More (${TAGLINES.length - 6})`} onPress={() => setAllTags(true)} /> : null}</View>
        <Field label="Or write your own (no links or @IDs)" value={f.tagline ?? ''} onChangeText={v => setF({ ...f, tagline: v })} maxLength={40} placeholder="Chai-powered storyteller" />
      </Card>
      </CollapsibleSection>
      <CollapsibleSection screen="EditProfile" id="bios" index={3} title="Bios">
      <Card>
        <Field label="Glow bio (optional)" value={f.social_bio ?? ''} onChangeText={v => setF({ ...f, social_bio: v })} multiline maxLength={160} />
        <Field label="Hush bio (optional)" value={f.chat_bio ?? ''} onChangeText={v => setF({ ...f, chat_bio: v })} maxLength={140} />
      </Card>
      </CollapsibleSection>
      <CollapsibleSection screen="EditProfile" id="links" index={4} title="Links">
      <Card>
        <Field label="Links (optional, up to 3, space separated)" value={f.links ?? ''} onChangeText={v => setF({ ...f, links: v })} autoCapitalize="none" placeholder="https://…" />
      </Card>
      </CollapsibleSection>
      <CollapsibleSection screen="EditProfile" id="state" index={5} title="State" summary={f.state ? (IN_STATES.find(x => x.code === f.state)?.name ?? f.state) : 'Not set'}>
      <Card>
        <Text style={T.tiny}>STATE (OPTIONAL · for local Hoods & promos · tap again to clear)</Text>
        <StatePicker value={f.state} onChange={state => setF({ ...f, state })} />
      </Card>
      </CollapsibleSection>
      <CollapsibleSection screen="EditProfile" id="lastseen" index={6} title="Last seen" summary={f.last_seen_visible ? 'On' : 'Off'}>
      <Card>
        <Row icon="clock" title="Show last seen" sub="If off, you also won't see others' last seen" right={<Toggle value={!!f.last_seen_visible} onChange={v => setF({ ...f, last_seen_visible: v })} label="Show last seen" />} />
      </Card>
      </CollapsibleSection>
      <CollapsibleSection screen="EditProfile" id="media" index={7} title="Media">
      <Card>
        <Row icon="image" title="Media preferences" sub="Upload quality (720p / 1080p HD / Original)" onPress={() => navigation.navigate('Settings', { section: 'creation' })} />
      </Card>
      </CollapsibleSection>
      <Text style={[T.small, { marginTop: 8 }]}>Only your display name is needed. Everything else is optional.</Text>
    </Screen>
    <View style={{ paddingHorizontal: S.lg, paddingTop: 8, paddingBottom: 16 + ins.bottom, backgroundColor: C.bg, borderTopWidth: 1, borderTopColor: C.line }}>
      <Pop motionKey="glow.edit_profile_save" trigger={saved}><Btn title={busy ? 'Saving…' : saved ? '✓ Saved' : 'Save profile'} icon="check" disabled={busy} onPress={save} /></Pop>
    </View>{toast}</KeyboardAvoidingView>
  );
}
const s = StyleSheet.create({ cover: { height: 130, borderRadius: 20, backgroundColor: C.line, overflow: 'hidden', alignItems: 'center', justifyContent: 'center' } });
