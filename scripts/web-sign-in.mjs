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
      const no = await up(button('Not now')) ? button('Not now') : await up(button('Skip for now')) ? button('Skip for now') : null;
      if (await up(gate)) {
        calm = 0;
        for (const box of await pg.getByRole('checkbox').all()) if ((await box.getAttribute('aria-checked')) !== 'true') await box.click({ timeout: 3000 }).catch(() => {});
        await gate.click({ timeout: 3000 }).catch(() => {});
      } else if (no) { calm = 0; await no.click({ timeout: 3000 }).catch(() => {}); }
      else calm = (await up(hub)) ? calm + 1 : 0;
    }
    if (calm < 8) throw new Error('the tab bar did not come');
  } catch (e) { throw new Error(`Sign-in: ${e.message.split('\n')[0]}. The page says: ${(await pg.evaluate(() => document.body.innerText).catch(() => '')).replace(/\s+/g, ' ').slice(0, 300)}`); }
}
