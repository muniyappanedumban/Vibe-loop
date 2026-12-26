import { storeState } from '../components/StoreBadges';
import { useSiteLook } from '../lib/siteLook';
// The Android app from our own site (owner, 17 Dec: the website had no download page). The file and its facts (get/app.json) are put on the server with each
// release; while there is none, the page says so and offers the web app. Nothing about the file is written here by hand.
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import qrcode from 'qrcode-generator';
import { Crumbs } from '../components/ui';
import { SupportMail } from '../components/SupportMail';
import { config } from '../config';

export type AppFile = { file: string; version: string; date: string; bytes: number; sha256: string; android: string };
/** Only a file of ours with every fact is offered: a half-written app.json offers nothing. */
export function appFile(j: unknown): AppFile | null {
  const a = j as AppFile; const s = (v: unknown) => typeof v === 'string' && v.length > 0;
  return a && /^[\w.-]+\.apk$/.test(a.file ?? '') && /^[0-9a-f]{64}$/.test(a.sha256 ?? '') && s(a.version) && s(a.date) && s(a.android) && Number.isInteger(a.bytes) && a.bytes > 0 ? a : null;
}

function PlayButton() {
  const play = storeState(useSiteLook()).play;
  return <p style={{ marginTop: 'var(--s-6)' }}><a className="btn btn--prism" href={play} rel="noopener" target="_blank">Get the Android app</a></p>;
}

/** Scan with a phone to open the store page (landingDownloadQr, OFF): drawn here from the store link, no outside service. */
export function qrSvgPath(link: string): { box: string; d: string } {
  const g = qrcode(0, 'M'); g.addData(link); g.make(); const n = g.getModuleCount(); let d = '';
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (g.isDark(y, x)) d += `M${x + 4} ${y + 4}h1v1h-1z`;
  return { box: `0 0 ${n + 8} ${n + 8}`, d };
}
function StoreQr() {
  const look = useSiteLook(); const play = storeState(look).play;
  if (look?.live?.landingDownloadQr !== true || !/^https:\/\//.test(play)) return null;
  const p = qrSvgPath(play);
  return <figure style={{ marginTop: 'var(--s-6)', display: 'inline-block', background: '#fff', padding: 12, borderRadius: 16 }}>
    <svg role="img" aria-label="QR code to open LoopVib’s Android app page" viewBox={p.box} shapeRendering="crispEdges" width={180} height={180}><path d={p.d} fill="#000" /></svg>
    <figcaption style={{ color: '#141634', fontSize: 14, textAlign: 'center' }}>Scan with your phone</figcaption>
  </figure>;
}

export function Download() {
  const [app, setApp] = useState<AppFile | null | undefined>(undefined);
  useEffect(() => { let on = true; fetch('/get/app.json').then(r => (r.ok ? r.json() : null)).then(j => { if (on) setApp(appFile(j)); }).catch(() => { if (on) setApp(null); }); return () => { on = false; }; }, []);
  return (
    <>
      <Crumbs trail={[{ label: 'Download' }]} />
      <section className="container page-hero" style={{ paddingBottom: 'var(--section-y)' }}>
        <span className="eyebrow">LoopVib for Android</span>
        <h1>Download LoopVib</h1>
        <p className="lead">Posts, private chats and calls in one app made in India. For people aged 18 and over.</p>
        <PlayButton />
        <StoreQr />
        <div aria-live="polite" style={{ marginTop: 'var(--s-6)' }}>
          {app ? <>
            <p>Or install the file yourself:</p>
            <a className="btn btn--ghost" href={`/get/${app.file}`} download>Download the Android file</a>
            <p>Version {app.version}, {app.date}. {Math.round(app.bytes / 1e6)} MB. For {app.android} and newer.</p>
          </> : null}
          {config.webAppUrl ? <p>No Android phone? <a href={config.webAppUrl}>Use LoopVib in your browser</a>.</p> : null}
        </div>
        <div className="prose" style={{ marginTop: 'var(--s-6)' }}>
          <h2>How to install</h2>
          <ol>
            <li>The easiest way: tap <strong>Get the Android app</strong> and install from there. Updates then come by themselves.</li>
            {app ? <><li>To use the file instead, tap <strong>Download the Android file</strong>.</li>
            <li>Open the file when the download is finished.</li>
            <li>Android may ask if your browser is allowed to install apps. Allow it for this one time, then go back and tap <strong>Install</strong>.</li>
            <li>Afterwards you can take that permission away again in the settings of your phone.</li></> : null}
          </ol>
          <h2>Updating</h2>
          <p>{app ? 'Install the new file over the old app.' : 'Your app store updates LoopVib for you, or open it there and tap Update.'} Please don't delete the old app first: things kept only on your phone would be lost.</p>
          <h2>Stay safe</h2>
          <p>Download LoopVib only from your phone’s app store or this website. If somebody sends you the file in a chat, don't install it. We never ask for a password or a sign-in code.</p>
          {app ? <p>To check the file, compare its SHA-256: <code style={{ overflowWrap: 'anywhere' }}>{app.sha256}</code></p> : null}
          <p>A problem with the installation? Write to <SupportMail subject="Installing LoopVib" />. See also our <Link to="/privacy">privacy policy</Link>.</p>
        </div>
      </section>
    </>
  );
}
