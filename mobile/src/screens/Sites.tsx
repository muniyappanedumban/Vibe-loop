// LoopVib Sites (vl9, 21 Dec; owner "OK START DEVELOPMENT"; features.sites and its parts, all OFF). Resume websites, business and
// portfolio sites, link-in-bio pages, visiting cards and staff/event ID cards. Each has a share link and QR; downloads open from a link
// or QR only after payment (the price book line the admin sets). The download is opened by the server after the verified payment, never here.
// Extends: design maker looks, price book + PaySheet, Ads Manager (Promote), print shops (the PDF link). RAJI only suggests.
import React, { useEffect, useRef, useState } from 'react';
import { ScrollView, Text, TextInput, View, Share, Linking } from 'react-native';
import { Header, Screen, Card, Btn, LoadState, useToast } from '../components/UI';
import { call, online, ApiError } from '../lib/api';
import { t as $t } from '../lib/config';
import { usePhotoPair } from '../engines/photoPair';
import { usePulled } from '../lib/usePulled';
import { dateTime } from '../lib/locale';
import { payTitle, usePayShown } from '../lib/payShown';
import { PaySheet, PayOrder } from '../components/PaySheet';
import { C, S, T } from '../theme/tokens';
import { HandyRow } from '../handy/Row';

type Block = { type: string; title: string; text: string };
type Site = { id: string; kind: string; title: string; look: string; fields: Record<string, string>; pages: { name: string; blocks: Block[] }[];
  links: { label: string; url: string }[]; slug: string; published: boolean; search?: boolean; hidden: boolean; link: string | null };
type Mine = { sites: Site[]; kinds: Record<string, boolean>; looks: string[]; blocks: string[]; downloads: boolean; print: boolean; raji: boolean; manage?: Record<string, boolean> };

/** The words people read for the server's short names. Asked each time they are drawn, so another language is there at once. */
const K = 'app.screens.Sites.';
const kindNames = (): Record<string, string> => ({ resume: $t(K + 'kind_resume', 'Resume website'), business: $t(K + 'kind_business', 'Business site'), portfolio: $t(K + 'kind_portfolio', 'Portfolio'),
  bio: $t(K + 'kind_bio', 'Link in bio'), card: $t(K + 'kind_card', 'Visiting card'), idcard: $t(K + 'kind_idcard', 'Staff or event ID card') });
const lookNames = (): Record<string, string> => ({ blue: $t(K + 'look_blue', 'Blue'), sun: $t(K + 'look_sun', 'Yellow'), leaf: $t(K + 'look_leaf', 'Green'), rose: $t(K + 'look_rose', 'Red'), ink: $t(K + 'look_ink', 'Black'), plum: $t(K + 'look_plum', 'Purple') });
const blockNames = (): Record<string, string> => ({ hero: $t(K + 'block_hero', 'Big title'), about: $t(K + 'block_about', 'About'), services: $t(K + 'block_services', 'Services'), gallery: $t(K + 'block_gallery', 'Pictures'),
  prices: $t(K + 'block_prices', 'Prices'), contact: $t(K + 'block_contact', 'Contact'), map: $t(K + 'block_map', 'Map'), experience: $t(K + 'experience', 'Experience'), skills: $t(K + 'skills', 'Skills'), education: $t(K + 'education', 'Education'), links: $t(K + 'block_links', 'Links') });
const fieldsOf = (kind: string): [string, string][] => {
  const phone: [string, string] = ['phone', $t(K + 'phone', 'Phone')], email: [string, string] = ['email', $t(K + 'email', 'E-mail')], address: [string, string] = ['place', $t(K + 'address', 'Address')];
  return kind === 'resume' ? [['role', $t(K + 'job_title', 'Job title')], email, phone, ['place', $t(K + 'town', 'Town')], ['summary', $t(K + 'about_you', 'About you')], ['experience', $t(K + 'experience', 'Experience')], ['education', $t(K + 'education', 'Education')], ['skills', $t(K + 'skills', 'Skills')]]
    : kind === 'business' ? [['tagline', $t(K + 'line_about_it', 'One line about it')], phone, email, address]
    : kind === 'portfolio' ? [['tagline', $t(K + 'line_about_you', 'One line about you')], email]
    : kind === 'bio' ? [['about', $t(K + 'about_you', 'About you')]]
    : kind === 'card' ? [['role', $t(K + 'what_you_do', 'What you do')], phone, email, ['org', $t(K + 'business', 'Business')], address, ['back', $t(K + 'back_line', 'Line on the back')]]
    : kind === 'idcard' ? [['role', $t(K + 'role', 'Role')], ['org', $t(K + 'company_or_event', 'Company or event')], ['phone', $t(K + 'emergency_phone', 'Emergency phone')]] : [];
};
const FORMATS: [string, string][] = [['pdf', 'PDF'], ['docx', 'Word'], ['png', 'PNG'], ['jpg', 'JPG'], ['zip', '']];

function Field({ label, value, onChange, many }: { label: string; value: string; onChange: (v: string) => void; many?: boolean }) {
  return <View style={{ gap: 4 }}>
    <Text style={T.small}>{label}</Text>
    <TextInput value={value} onChangeText={onChange} multiline={many} accessibilityLabel={label}
      style={{ borderWidth: 1, borderColor: C.line, borderRadius: 10, padding: S.sm, color: C.ink, minHeight: many ? 80 : undefined, textAlignVertical: many ? 'top' : 'center' }} />
  </View>;
}

function QR({ value }: { value: string }) {
  const QRCode = require('react-native-qrcode-svg').default;
  return <View style={{ alignSelf: 'center', backgroundColor: '#fff', padding: 10, borderRadius: 12 }}><QRCode value={value} size={160} /></View>;
}

type Show = (m: string, k?: 'ok' | 'err') => void;      // one message bar for the whole page: a part of its own never showed what it had to say
function Editor({ m, site, onDone, show }: { m: Mine; site: Partial<Site> & { kind: string }; onDone: () => void; show: Show }) {
  const [title, setTitle] = useState(site.title ?? ''); const [look, setLook] = useState(site.look ?? 'blue');
  const [f, setF] = useState<Record<string, string>>(site.fields ?? {});
  const [pages, setPages] = useState(site.pages?.length ? site.pages : [{ name: 'Home', blocks: [] as Block[] }]);
  const [links, setLinks] = useState(site.links ?? []); const [search, setSearch] = useState(!!site.search); const [busy, setBusy] = useState(false); const [notes, setNotes] = useState<string[]>([]);
  const many = site.kind === 'business' || site.kind === 'portfolio', photo = usePhotoPair('sites');
  const ask = async (key: string, mode: 'tidy' | 'shorter' | 'formal') => {
    try { const r = await call<{ text: string }>('POST', '/me/sites/raji', { text: f[key] ?? '', ask: mode }); setF({ ...f, [key]: r.text }); show($t('app.screens.Sites.raji_done', 'RAJI suggested a change: keep it or edit it')); }
    catch (e: any) { show(e.message, 'err'); } };
  const id = useRef(site.id);      // the page made by the first Save: with RAJI's notes open, or after a failed check, the next Save changes it instead of making a second one
  const save = async () => { if (!title.trim() || busy) return; setBusy(true);
    const body = { kind: site.kind, title, look, fields: f, pages: many ? pages : pages.slice(0, 1), links, search };
    try {
      const r = id.current ? await call<Site>('PUT', `/me/sites/${id.current}`, body) : await call<Site>('POST', '/me/sites', body); id.current = r.id;
      if (m.raji) { const c = await call<{ notes: string[] }>('GET', `/me/sites/${r.id}/check`); setNotes(c.notes); if (c.notes.length) { setBusy(false); return; } }
      show($t('app.screens.Sites.saved', 'Saved')); onDone();
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: S.md, gap: S.sm }}>
    <Text style={T.h2}>{kindNames()[site.kind]}</Text>
    <Field label={site.kind === 'business' ? $t(K + 'business_name', 'Business name') : $t(K + 'name', 'Name')} value={title} onChange={setTitle} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{m.looks.map(l => <Btn key={l} small kind={l === look ? undefined : 'ghost'} title={lookNames()[l] ?? l} onPress={() => setLook(l)} />)}{photo || look.startsWith('photo:') ? <Btn small icon="image" kind={look.startsWith('photo:') ? undefined : 'ghost'} title={$t('app.engines.Colours.mine', 'From my photo')} onPress={() => { if (photo) setLook(photo); }} /> : null}</View>
    {fieldsOf(site.kind).map(([k, label]) => <View key={k} style={{ gap: 4 }}>
      <Field label={label} value={f[k] ?? ''} onChange={v => setF({ ...f, [k]: v })} many={['summary', 'experience', 'education', 'about'].includes(k)} />
      {m.raji && (f[k] ?? '').length > 20 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        <Btn small kind="ghost" title={$t('app.screens.Sites.tidy', 'RAJI: tidy')} onPress={() => ask(k, 'tidy')} />
        <Btn small kind="ghost" title={$t('app.screens.Sites.shorter', 'Shorter')} onPress={() => ask(k, 'shorter')} />
      </View> : null}
    </View>)}
    {many ? pages.map((p, pi) => <Card key={pi}>
      <Field label={$t('app.screens.Sites.page_name', 'Page name')} value={p.name} onChange={v => setPages(pages.map((x, i) => i === pi ? { ...x, name: v } : x))} />
      {p.blocks.map((b, bi) => <View key={bi} style={{ gap: 4, marginTop: S.sm }}>
        <Text style={T.small}>{blockNames()[b.type] ?? b.type}</Text>
        <Field label={$t('app.screens.Sites.block_text', 'Words')} value={b.text} many onChange={v => setPages(pages.map((x, i) => i === pi ? { ...x, blocks: x.blocks.map((y, j) => j === bi ? { ...y, text: v } : y) } : x))} />
        <Btn small kind="ghost" title={$t('app.screens.Sites.remove_block', 'Remove block')} onPress={() => setPages(pages.map((x, i) => i === pi ? { ...x, blocks: x.blocks.filter((_, j) => j !== bi) } : x))} />
      </View>)}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>{m.blocks.filter(t => !['experience', 'skills', 'education'].includes(t)).map(t =>
        <Btn key={t} small kind="ghost" title={`+ ${blockNames()[t] ?? t}`} onPress={() => setPages(pages.map((x, i) => i === pi ? { ...x, blocks: [...x.blocks, { type: t, title: '', text: '' }] } : x))} />)}</View>
    </Card>) : null}
    {many && pages.length < 8 ? <Btn kind="ghost" title={$t('app.screens.Sites.add_page', 'Add a page')} onPress={() => setPages([...pages, { name: `Page ${pages.length + 1}`, blocks: [] }])} /> : null}
    {site.kind === 'bio' ? <>
      {links.map((l, i) => <View key={i} style={{ gap: 4 }}>
        <Field label={$t('app.screens.Sites.link_label', 'Label')} value={l.label} onChange={v => setLinks(links.map((x, j) => j === i ? { ...x, label: v } : x))} />
        <Field label={$t('app.screens.Sites.link_url', 'Link (https://, mailto: or tel:)')} value={l.url} onChange={v => setLinks(links.map((x, j) => j === i ? { ...x, url: v } : x))} />
      </View>)}
      <Btn kind="ghost" title={$t('app.screens.Sites.add_link', 'Add a link')} onPress={() => setLinks([...links, { label: '', url: 'https://' }])} />
    </> : null}
    {site.kind === 'idcard' ? <Text style={T.small}>{$t('app.screens.Sites.not_govt', 'A staff or event card. It is never a government ID, and its back says so.')}</Text> : null}
    {site.kind !== 'idcard' ? <Btn kind="ghost" title={search ? $t('app.screens.Sites.search_on', 'Shown in search engines: tap to hide') : $t('app.screens.Sites.search_off', 'Hidden from search engines: tap to show')} onPress={() => setSearch(!search)} /> : null}
    {notes.length ? <Card>{notes.map(n => <Text key={n} style={T.small}>• {n}</Text>)}<Btn small kind="ghost" title={$t('app.screens.Sites.save_anyway', 'Save anyway')} onPress={onDone} /></Card> : null}
    <Btn title={$t('app.screens.Sites.save', 'Save')} disabled={busy || !title.trim()} onPress={save} />
    <Btn kind="ghost" title={$t('app.screens.Sites.cancel', 'Cancel')} onPress={onDone} />
  </ScrollView>;
}

function One({ m, s, reload, edit, show }: { m: Mine; s: Site; reload: () => void; edit: () => void; show: Show }) {
  const [qr, setQr] = useState<string | null>(null); const [pay, setPay] = useState<PayOrder | null>(null);
  const [open, setOpen] = useState(false); const [busy, setBusy] = useState(false); const nav = require('../../App').navRef; const payOn = usePayShown('service');   // nothing about paying shows unless the admin shows it
  const publish = async (on: boolean) => { try { await call('POST', `/me/sites/${s.id}/publish?on=${on}`); reload(); } catch (e: any) { show(e.message, 'err'); } };
  const share = async () => { try { const r = await call<{ link: string }>('GET', `/me/sites/${s.id}/share`); setQr(r.link); } catch (e: any) { show(e.message, 'err'); } };
  const get = async (fmt: string) => { if (busy) return; setBusy(true);
    try { const r = await call<{ link: string }>('GET', `/me/sites/${s.id}/download/${fmt}`); setQr(r.link); }
    catch (e: any) {
      const p = e instanceof ApiError && e.status === 402 ? e.body?.detail?.pay : null;
      if (!p) { show(e.message, 'err'); return; }
      try {
        const q = await call<any>('POST', '/pricing/quote', { items: [{ code: p.code, site: p.site }] });
        if (q.total < (q.minDirect ?? 1000)) { await call('POST', `/pricing/quotes/${q.id}/pay-credits`); get(fmt); }
        else { const r = await call<any>('POST', `/pricing/quotes/${q.id}/confirm`, {}); setPay({ ...r, amount: q.total }); }
      } catch (e2: any) { show(e2.message, 'err'); }
    } finally { setBusy(false); } };
  return <Card>
    <Text style={T.h3}>{s.title}</Text>
    <Text style={T.small}>{kindNames()[s.kind]}{s.hidden ? ' · ' + $t('app.screens.Sites.hidden', 'hidden by LoopVib') : s.published ? ' · ' + $t('app.screens.Sites.live', 'published') : ' · ' + $t('app.screens.Sites.draft', 'draft')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>
      <Btn small title={$t('app.screens.Sites.edit', 'Edit')} onPress={edit} />
      <Btn small kind="ghost" title={s.published ? $t('app.screens.Sites.unpublish', 'Unpublish') : $t('app.screens.Sites.publish', 'Publish')} onPress={() => publish(!s.published)} />
      {s.published && !s.hidden ? <>
        <Btn small kind="ghost" title={$t('app.screens.Sites.share', 'Link and QR')} onPress={share} />
        <Btn small kind="ghost" title={$t('app.screens.Sites.promote', 'Promote')} onPress={() => s.link && nav?.navigate?.('BusinessCampaignNew', { url: s.link })} />
      </> : null}
    </View>
    {m.downloads && payOn ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>
      {FORMATS.filter(([f]) => f !== 'zip' || s.kind === 'business' || s.kind === 'portfolio').map(([f, n]) => <Btn key={f} small kind="ghost" title={payTitle(n || $t(K + 'whole_site', 'Whole website'))} disabled={busy} onPress={() => get(f)} />)}
    </View> : null}
    {m.print && s.published ? <Btn small kind="ghost" title={$t('app.screens.Sites.print', 'Print at a nearby shop')} onPress={() => nav?.navigate?.('ShopPrint')} /> : null}
    {qr ? <View style={{ gap: S.sm, marginTop: S.sm }}>
      <QR value={qr} />
      <Text style={T.small} selectable>{qr}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        <Btn small title={$t('app.screens.Sites.send', 'Send')} onPress={() => Share.share({ message: qr })} />
        <Btn small kind="ghost" title={$t('app.screens.Sites.open', 'Open')} onPress={() => Linking.openURL(qr)} />
      </View>
    </View> : null}
    {Object.values(m.manage ?? {}).some(Boolean) ? (open ? <Manage m={m} s={s} reload={reload} show={show} /> : <Btn small kind="ghost" title={$t('app.screens.Sites.manage', 'Manage site')} onPress={() => setOpen(true)} />) : null}
    <PaySheet order={pay} title={$t('app.screens.Sites.pay_title', 'Site download')} onClose={() => { setPay(null); reload(); }} />
  </Card>;
}

function Manage({ m, s, reload, show }: { m: Mine; s: Site; reload: () => void; show: Show }) {
  const on = m.manage ?? {}; const [d, setD] = useState<any>(null); const [dom, setDom] = useState(''); const [seo, setSeo] = useState({ title: '', description: '' });
  const load = async () => {
    const g = (p: string) => call<any>('GET', `/me/sites/${s.id}/${p}`).catch(() => null);
    const [health, versions, stats, forms] = await Promise.all([g('health'), on.versions ? g('versions') : null, on.analytics ? g('stats') : null, on.forms ? g('forms') : null]);
    setD({ health, versions: versions?.versions ?? [], stats, forms: forms?.answers ?? [] }); };
  useEffect(() => { load(); }, [s.id]);
  const act = async (fn: () => Promise<any>, ok: string) => { try { const r = await fn(); show(ok); load(); reload(); return r; } catch (e: any) { show(e.message, 'err'); } };
  if (!d) return null;
  return <View style={{ gap: S.sm, marginTop: S.sm }}>
    {d.health ? <View>{d.health.checks.filter((c: any) => !c.ok).map((c: any) => <Text key={c.name} style={T.small}>• {c.fix}</Text>)}
      {d.health.ok ? <Text style={T.small}>{$t('app.screens.Sites.healthy', 'Everything looks right.')}</Text> : null}</View> : null}
    {d.stats ? <Text style={T.small}>{$t('app.screens.Sites.opens', 'Opened {n} times · {f} messages').replace('{n}', String(d.stats.opens)).replace('{f}', String(d.stats.forms))}</Text> : null}
    {d.forms.slice(0, 5).map((f: any, i: number) => <Text key={i} style={T.small}>{f.name} · {f.contact}: {f.message}</Text>)}
    {on.seo ? <View style={{ gap: 4 }}>
      <Field label={$t('app.screens.Sites.seo_title', 'Search title')} value={seo.title} onChange={v => setSeo({ ...seo, title: v })} />
      <Field label={$t('app.screens.Sites.seo_desc', 'Search description')} value={seo.description} onChange={v => setSeo({ ...seo, description: v })} many />
      <Btn small kind="ghost" title={$t('app.screens.Sites.seo_save', 'Save search text')} onPress={() => act(() => call('PUT', `/me/sites/${s.id}/seo`, seo), $t('app.screens.Sites.saved', 'Saved'))} />
    </View> : null}
    {on.domains ? <View style={{ gap: 4 }}>
      <Field label={$t('app.screens.Sites.domain', 'Your own domain, like www.myshop.in')} value={dom} onChange={setDom} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        <Btn small kind="ghost" title={$t('app.screens.Sites.domain_add', 'Link domain')} onPress={async () => { const r = await act(() => call<any>('PUT', `/me/sites/${s.id}/domain`, { domain: dom }), $t('app.screens.Sites.saved', 'Saved')); if (r) setD((x: any) => ({ ...x, token: r.token })); }} />
        <Btn small kind="ghost" title={$t('app.screens.Sites.domain_check', 'Check')} onPress={() => act(() => call('POST', `/me/sites/${s.id}/domain/check`), $t('app.screens.Sites.checked', 'Checked'))} />
      </View>
      {d.token ? <Text style={T.small} selectable>{$t('app.screens.Sites.domain_say', 'Put a file at /.well-known/loopvib-site.txt on your domain with only this in it:')} {d.token}</Text> : null}
    </View> : null}
    {on.versions ? <View style={{ gap: 4 }}>
      {d.versions.slice(0, 5).map((v: any) => <View key={v.n} style={{ flexDirection: 'row', gap: 6, alignItems: 'center' }}>
        <Text style={[T.small, { flex: 1 }]}>{dateTime(v.at * 1000)} · {v.title}</Text>
        <Btn small kind="ghost" title={$t('app.screens.Sites.restore', 'Restore')} onPress={() => act(() => call('POST', `/me/sites/${s.id}/versions/${v.n}/restore`), $t('app.screens.Sites.restored', 'Restored'))} />
      </View>)}
    </View> : null}
  </View>;
}

export function Sites() {
  const [m, setM] = useState<Mine | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const [editing, setEditing] = useState<(Partial<Site> & { kind: string }) | null>(null);
  const load = () => { setErr(null); return call<Mine>('GET', '/me/sites').then(setM).catch(e => setErr(e.message)); };
  usePulled(load);
  useEffect(() => { if (online()) load(); }, []);
  if (m && editing) return <View style={{ flex: 1 }}><Screen><Editor m={m} site={editing} onDone={() => { setEditing(null); load(); }} show={show} /><HandyRow sec="web" ids={['how-search-will-show-it', 'short-address', 'same-place-other-screen', 'answer-block']} /></Screen>{toast}</View>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t('app.screens.Sites.title', 'LoopVib Sites')} sub={$t('app.screens.Sites.sub', 'Resume websites, business sites, link pages and cards, each with its own link and QR.')} />
    <LoadState loading={!m && !err} err={err} onRetry={load} />
    {m ? <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: S.md, gap: S.sm }}>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        {Object.entries(kindNames()).filter(([k]) => m.kinds[k]).map(([k, n]) => <Btn key={k} small title={`+ ${n}`} onPress={() => setEditing({ kind: k })} />)}
      </View>
      {m.sites.length ? m.sites.map(s => <One key={s.id} m={m} s={s} reload={load} edit={() => setEditing(s)} show={show} />)
        : <Text style={T.small}>{$t('app.screens.Sites.empty', 'Nothing made yet. Pick what to make above.')}</Text>}
    </ScrollView> : null}
  </Screen>{toast}</View>;
}
