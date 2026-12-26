// What our pages with vision files share (eye.mjs: the camera, face.mjs: my own avatar): how they talk to the app and how they read the files. eye_page.py puts this in front of each of them.
const C = JSON.parse(document.getElementById('c').textContent), Q = new URLSearchParams(location.search), F = C.files;
const HOME = globalThis.location?.ancestorOrigins?.[0] || (globalThis.document?.referrer ? new URL(document.referrer).origin : globalThis.location?.origin);      // the web app this page stands in: nobody else gets a word
const say = m => { const s = JSON.stringify(m); if (globalThis.ReactNativeWebView) ReactNativeWebView.postMessage(s); else if (parent !== window) parent.postMessage({ eye: s }, HOME); else console.log(s); };      // only our own web app may put this page in a frame
/** Can this browser do it? The small program is one that needs the fast path the files are made for (since 2021 on Android, 2023 on iPhone). */
const able = () => { try { return WebAssembly.validate(new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 10, 1, 8, 0, 65, 0, 253, 15, 253, 98, 11])); } catch { return false; } };
/** Is this the very file our staff fetched? Its size and its fingerprint (SHA-256), worked out on this phone. */
const isRight = async (b, f) => b.length === f.size && [...new Uint8Array(await crypto.subtle.digest('SHA-256', b))].map(x => x.toString(16).padStart(2, '0')).join('') === f.sha;
/** Reads the files once and keeps them on the phone; the app shows how far it is. */
async function files(names) {
  if (names.some(n => !F[n])) throw new Error('files');
  let bag = null; try { bag = await caches.open('eye'); const good = new Set([...Object.values(F).map(f => f.url), ...(C.keep ?? [])]);      // keep: what our other pages with files still need
     for (const r of await bag.keys()) if (!good.has(new URL(r.url).pathname)) await bag.delete(r); } catch { /* no room to keep them: read them again next time */ }
  const have = await Promise.all(names.map(async n => { try { const h = await bag?.match(F[n].url); return h ? new Uint8Array(await h.arrayBuffer()) : null; } catch { return null; } }));
  const all = names.reduce((s, n, i) => s + (have[i] ? 0 : F[n].size), 0); let got = 0, said = 0;
  return Promise.all(names.map(async (n, i) => {
    if (have[i] && await isRight(have[i], F[n])) return have[i];
    const r = await fetch(F[n].url); if (!r.ok) throw new Error(r.status === 503 ? 'wait' : 'files');
    const out = new Uint8Array(F[n].size), rd = r.body.getReader(); let at = 0;
    for (;;) { const { done, value } = await rd.read(); if (done) break; if (at + value.length > out.length) throw new Error('files'); out.set(value, at); at += value.length; got += value.length; if (performance.now() - said > 200) { said = performance.now(); say({ t: 'load', a: got, b: all }); } }
    if (at !== out.length || !await isRight(out, F[n])) throw new Error('files');
    try { await bag?.put(F[n].url, new Response(out)); } catch { /* the phone is full */ }
    return out;
  }));
}
