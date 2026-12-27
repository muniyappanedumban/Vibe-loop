// Signs a sample person in through the app's real sign-in page, for the scripts that look at the web build. The same steps as e2e-network.mjs, which GitHub runs.
/** `wrong(pg)` is called once while the code is asked for. A person can ask for a few codes in a quarter of an hour: SIGN_IN_AS=@somebody.else for more runs. Throws with what the page says when the tab bar doesn't come. */
export async function signInWeb(pg, base, api, { who = process.env.SIGN_IN_AS || '@riya.makes', wrong } = {}) {
  const button = name => pg.getByRole('button', { name, exact: true }).first(), up = l => l.isVisible().catch(() => false);
  const visit = async () => { await pg.goto(`${base}/?s=SignIn`, { waitUntil: 'domcontentloaded' }); await pg.getByRole('textbox').first().waitFor({ timeout: 30000 }); };
  try {
    await visit();
    await pg.evaluate(a => { const k = 'vibeloop-session'; const s = JSON.parse(localStorage.getItem(k) || '{"state":{},"version":0}'); s.state.apiUrl = a; localStorage.setItem(k, JSON.stringify(s)); }, api);
    await visit();
    const demo = pg.getByText('Demo mode', { exact: false }).first(), other = pg.getByRole('button', { name: /^Use email, @ID/ }).first();
    for (let i = 0; i < 4 && !(await up(demo)); i++) {      // the form is drawn again when the settings arrive, and a press at that moment is lost
      if (await up(other)) await other.click({ timeout: 5000 }).catch(() => {});      // the phone number is asked first: change to @ID
      await pg.getByRole('textbox').first().fill(who, { timeout: 5000 }).catch(() => {}); await button('Send login code').click({ timeout: 5000 }).catch(() => {});
      await demo.waitFor({ timeout: 6000 }).catch(() => {});
    }
    await demo.waitFor({ timeout: 11000 }); if (wrong) await wrong(pg);
    await button('Use').click();
    const gate = button('Accept and continue'), hub = pg.getByRole('tablist').or(pg.getByText(/^(Hub|Home)$/)).first(); let calm = 0;
    for (const end = Date.now() + 40000; calm < 8 && Date.now() < end; await pg.waitForTimeout(400)) {      // whatever is on top, until the tab bar has been the top thing for 3 seconds
      const no = await up(button('Not now')) ? button('Not now') : await up(button('Skip for now')) ? button('Skip for now') : null; const hubUp = await up(hub);
      if (await up(gate)) {
        calm = 0;
        for (const box of await pg.getByRole('checkbox').all()) if ((await box.getAttribute('aria-checked')) !== 'true') await box.click({ timeout: 3000 }).catch(() => {});
        await gate.click({ timeout: 3000 }).catch(() => {});
      } else if (no) { calm = hubUp ? calm + 1 : 0; await no.click({ timeout: 3000 }).catch(() => {}); }      // a notice on top of the tab bar (a new order every minute, "add your phone") is closed and does not hold the sign-in
      else calm = hubUp ? calm + 1 : 0;
    }
    if (calm < 8) throw new Error('the tab bar did not come');
  } catch (e) { throw new Error(`Sign-in: ${e.message.split('\n')[0]}. The page says: ${(await pg.evaluate(() => document.body.innerText).catch(() => '')).replace(/\s+/g, ' ').slice(0, 300)}`); }
}
/** Signs this browser out again: a person has room for a few devices only, and with none left the app rightly sends no sealed message. Never fails a run. */
export const signOutWeb = (pg, api) => pg.evaluate(async a => {
  for (const k of Object.keys(sessionStorage).filter(x => x.startsWith('vibeloop.token.'))) await fetch(`${a}/auth/logout`, { method: 'POST', headers: { Authorization: `Bearer ${sessionStorage.getItem(k)}`, 'Content-Type': 'application/json' }, body: '{}' });
}, api).catch(() => {});
/** The phone the page is looked at on: WIDTH=320 for the narrowest one, TEXT=xl for the app's own largest text (the same choice as in Settings). */
export const phone = { width: Number(process.env.WIDTH || 390), height: 844 };
export async function wearText(ctx, text = process.env.TEXT) {
  if (text) await ctx.addInitScript(t => { try { localStorage.setItem('vl.a11y', JSON.stringify({ text: t, contrast: false })); } catch {} }, text);
}
/** Buttons and words that go past the side of the phone, where nobody can scroll to them. */
export const pastTheEdge = pg => pg.evaluate(() => {
  const w = document.documentElement.clientWidth, seen = [];
  const slides = e => { for (let p = e.parentElement; p; p = p.parentElement) if (/auto|scroll/.test(getComputedStyle(p).overflowX) && p.scrollWidth > p.clientWidth + 1) return true; return false; };
  const hidden = e => { for (let p = e; p; p = p.parentElement) { const c = getComputedStyle(p); if (c.visibility === 'hidden' || c.opacity === '0' || p.getAttribute('aria-hidden') === 'true') return true; } return false; };
  for (const e of document.querySelectorAll('[role=button],[role=tab],[role=link],[role=switch],input,textarea,[dir=auto]')) {
    const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2 || r.left >= w || r.right <= 0) continue;
    if ((r.right > w + 2 || r.left < -2) && !slides(e) && !hidden(e)) seen.push(`${(e.getAttribute('aria-label') || e.textContent || e.tagName).slice(0, 50)} (${Math.round(r.left)} to ${Math.round(r.right)} of ${w})`);
  }
  return [...new Set(seen)].slice(0, 8);
});
/** Pages a link must not open (web-target.mjs), reached the way a person does: the page to start on, then what is pressed. A name here is used only when SCREENS asks for it. */
export const BY_TAPPING = { ChatRoom: ['Chats', /^Aanya Rao/], ShopCart: ['ShopHome', /cart/i], ShopOrders: ['ShopHome', /^My orders/], CityMap: ['Me', /^Content/, /^City view/] };
export const tappedPages = only => Object.keys(BY_TAPPING).filter(n => only?.has(n)).map(name => ({ name, query: '', taps: BY_TAPPING[name] }));
/** Goes to the page; `ready` is called just before the last press, for scripts that make the server slow or broken from there on. */
export async function goByTapping(pg, base, [from, ...names], ready) {
  await pg.goto(`${base}/?space=${from === 'Chats' ? 'hush' : 'glow'}&s=${from}`, { waitUntil: 'networkidle', timeout: 30000 }); await pg.waitForTimeout(1200);
  for (const [i, name] of names.entries()) {
    const it = pg.locator('[role=button],[role=tab],[role=link]').and(pg.getByRole('button', { name }).or(pg.getByRole('tab', { name })).or(pg.getByRole('link', { name }))).filter({ visible: true }).first();
    if (i === names.length - 1) ready?.();
    await it.click({ timeout: 12000 }); await pg.waitForTimeout(1200);
  }
}
