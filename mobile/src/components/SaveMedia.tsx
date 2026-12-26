// A Drop's menu: save its photo or video, and the author's "others may save this" (features.mediaDownloads, OFF; server media_rights.py).
// What the server wouldn't hand over isn't offered.
import { vsp } from '../theme/tokens';
import { saveUrlToGallery } from '../lib/gallery';
import { downloads } from '../lib/downloads';
import { t as $t, useSwitch } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Platform, Pressable, Text, View } from 'react-native';
import { Icon } from './Icon';
import { Chip } from './UI';
import { CleanSave } from './CleanSave';
import type { MakerStatus } from '../lib/maker';
import { MyWatermark } from './MyWatermark';
import { C, S, T } from '../theme/tokens';
import { call, online, useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { date } from '../lib/locale';

type Item = { item: number; kind: string; clean: boolean; uhd: boolean; review?: boolean; original?: boolean; edited?: boolean };
type Options = { mine: boolean; downloads: boolean; items: Item[]; cleanFree?: boolean; /** a save without the watermark, by plan or price (cleanSaves, OFF) */ cleanOffer?: MakerStatus };
export function SaveMedia({ postId, done }: { postId: string; done: () => void }) {
  const me = useSession(s => s.activeId); const [def, setDef] = useState<boolean | null>(null); const [o, setO] = useState<Options | null>(null); const [at, setAt] = useState(0); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null); const [saved, setSaved] = useState(false); const keepOn = useSwitch('downloadManager') && Platform.OS !== 'web'; const [kept, setKept] = useState(false);
  const path = `/posts/${encodeURIComponent(postId)}`;
  // L1468: the author's other per-Drop choices (remix and embed), from the one share-settings answer
  const embedOn = useSwitch('publicSite.embed'); const [share, setShare] = useState<{ allowDuets: boolean; allowEmbed: boolean } | null>(null);
  useEffect(() => {
    setO(null); setAt(0); setErr(null); if (!online()) return; let live = true; const who = scope();
    call<Options>('GET', `${path}/download-settings`).then(r => { if (live && same(who)) setO(r); if (live && same(who) && r.mine) call<{ allow: boolean }>('GET', '/me/downloads-default').then(d => { if (live && same(who)) setDef(d.allow); }).catch(() => {}); }).catch(() => {}); return () => { live = false; };   // no answer: nothing is offered
  }, [path, me]);
  useEffect(() => { setShare(null); if (!o?.mine || !online()) return; let live = true; const who = scope();
    call<{ allowDuets: boolean; allowEmbed: boolean }>('GET', `${path}/share-settings`).then(r => { if (live && same(who)) setShare(r); }).catch(() => {}); return () => { live = false; }; }, [path, o?.mine]);
  if (!o) return null;
  const run = async (fn: () => Promise<void>) => { if (busy) return; setBusy(true); setErr(null); setSaved(false); const who = scope(); try { await fn(); } catch (e: any) { if (same(who)) setErr(e?.message ?? $t("app.components.SaveMedia.failed", "That didn't work. Try again.")); } finally { setBusy(false); } };
  const allow = () => run(async () => { const who = scope(), r = await call<{ downloads: boolean }>('PUT', `${path}/download-settings`, { downloads: !o.downloads }); if (same(who)) setO({ ...o, downloads: r.downloads }); });
  const told = (where: string) => { if (where === 'gallery') setSaved(true); else done(); };      // in the gallery: say so here; the browser shows its own
  const save = (how: string) => run(async () => { const who = scope(), r = await call<{ url: string }>('GET', `${path}/download?item=${it.item}${how}`); if (!same(who)) return; told(await saveUrlToGallery(useSession.getState().apiUrl + r.url, `loopvib-${postId}-${it.item}`)); });
  // R187 §20: my photo as people see it. What couldn't be drawn is said, never left out silently.
  const saveEdited = () => run(async () => { const who = scope(), r = await call<{ url: string; skipped?: number[]; notApplied?: string[] }>('GET', `${path}/download?item=${it.item}&edited=1`); if (!same(who)) return;
    const where = await saveUrlToGallery(useSession.getState().apiUrl + r.url, `loopvib-${postId}-${it.item}-edited`);
    if (r.skipped?.length || r.notApplied?.length) setErr($t("app.components.SaveMedia.edited_partly", "Saved, but the lens or a sticker couldn't be added to the photo.")); else told(where); });
  const setRemix = () => run(async () => { if (!share) return; const who = scope(), r = await call<{ allowDuets: boolean }>('PUT', `${path}/duet-settings`, { allow: !share.allowDuets }); if (same(who)) setShare({ ...share, allowDuets: r.allowDuets }); });
  const setEmbed = () => run(async () => { if (!share) return; const who = scope(), r = await call<{ allowEmbed: boolean }>('PUT', `${path}/embed-settings`, { allow: !share.allowEmbed }); if (same(who)) setShare({ ...share, allowEmbed: r.allowEmbed }); });
  const setDefault = () => run(async () => { const who = scope(), r = await call<{ allow: boolean }>('PUT', '/me/downloads-default', { allow: !def }); if (same(who)) setDef(r.allow); });
  // R179: a copy inside the app, to watch without internet (Library > Downloads); the runner asks the server again for the author's setting
  const keep = () => { downloads.resume(); downloads.add(`${postId}:${it.item}`, `${video ? $t("app.components.SaveMedia.video", "Video") : $t("app.components.SaveMedia.photo", "Photo")} ${it.item + 1}, ${date(Date.now(), { day: 'numeric', month: 'short' })}.${video ? 'mp4' : 'jpg'}`, video ? 'video' : 'image'); setKept(true); };
  const it = o.items[at] ?? o.items[0]; const video = it?.kind === 'video';
  const row = (label: string, go: () => void, sw?: boolean) => <Pressable key={label} disabled={busy} onPress={go} accessibilityRole={sw === undefined ? 'button' : 'switch'} accessibilityState={sw === undefined ? { disabled: busy } : { checked: sw, disabled: busy }} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: S.md, paddingVertical: vsp(11), minHeight: 44, opacity: busy ? 0.6 : 1 }}>
    <Icon name="download" size={16} color={C.ink} /><Text style={{ fontWeight: '700', color: C.ink, flex: 1 }}>{label}</Text>{sw === undefined ? null : <Text style={T.small}>{sw ? $t("app.components.SaveMedia.on", "On") : $t("app.components.SaveMedia.off", "Off")}</Text>}</Pressable>;
  return <>
    {o.items.length > 1 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, paddingHorizontal: S.md, paddingTop: S.sm }}>{o.items.map((x, i) => <Chip key={x.item} label={`${x.kind === 'video' ? $t("app.components.SaveMedia.video", "Video") : $t("app.components.SaveMedia.photo", "Photo")} ${x.item + 1}`} active={i === at} onPress={() => setAt(i)} />)}</View> : null}
    {it?.edited ? row($t("app.components.SaveMedia.save_edited", "Save photo with my edits"), saveEdited) : null}
    {it && it.original !== false ? row(o.mine ? (video ? $t("app.components.SaveMedia.save_video", "Save video") : it.edited ? $t("app.components.SaveMedia.save_original", "Save original photo") : $t("app.components.SaveMedia.save_photo", "Save photo")) : $t("app.components.SaveMedia.save_marked", "Save with watermark"), () => save('')) : null}
    {it && keepOn ? row($t("app.components.SaveMedia.keep", "Keep in the app, to watch offline"), keep) : null}
    {it?.uhd && it.original !== false ? row($t("app.components.SaveMedia.save_full", "Save in full quality"), () => save('&quality=uhd')) : null}
    {it?.clean && !o.mine ? row($t("app.components.SaveMedia.save_clean", "Save without watermark"), () => save('&clean=1')) : null}
    {it && !it.clean && !it.review && !o.mine && o.cleanOffer ? <CleanSave postId={postId} item={it.item} offer={o.cleanOffer} busy={busy} onUnlocked={() => { setO(x => x && { ...x, items: x.items.map(i => (i.item === it.item ? { ...i, clean: true } : i)) }); return save('&clean=1'); }} /> : null}
    {it?.review ? <Text style={[T.small, { paddingHorizontal: S.md, paddingBottom: S.sm }]}>{$t("app.components.SaveMedia.review", "Your payment is under review. You don’t need to pay again.")}</Text> : null}
    {o.mine && o.items.length ? row($t("app.components.SaveMedia.others", "Others may save this"), allow, o.downloads) : null}
    {o.mine && o.items.length && o.downloads ? <MyWatermark /> : null}
    {o.mine && share ? row($t("app.components.SaveMedia.remix", "Others may remix this (duet and stitch)"), setRemix, share.allowDuets) : null}
    {o.mine && share && embedOn ? row($t("app.components.SaveMedia.embed", "Other websites may show this"), setEmbed, share.allowEmbed) : null}
    {o.mine && def !== null ? row($t("app.components.SaveMedia.others_default", "New posts: others may save my media"), setDefault, def) : null}
    {saved ? <Text accessibilityLiveRegion="polite" style={[T.small, { paddingHorizontal: S.md, paddingBottom: S.sm }]}>{$t("app.screens.StudioTools.saved", "Saved to your phone")}</Text> : null}
    {kept ? <Text accessibilityLiveRegion="polite" style={[T.small, { paddingHorizontal: S.md, paddingBottom: S.sm }]}>{$t("app.components.SaveMedia.kept", "Added to Downloads, in your Media library")}</Text> : null}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, paddingHorizontal: S.md, paddingBottom: S.sm }]}>{err}</Text> : null}
  </>;
}
