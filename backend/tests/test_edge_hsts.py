"""Every public site block in the staging edge sends HSTS (staging AND production; R94 security evidence; vibeloop5 GAP 'no test for HSTS')."""
import pathlib
import re

import pytest

DEPLOY = pathlib.Path(__file__).resolve().parents[2] / "deploy"
CADDYFILES = [DEPLOY / "staging" / "Caddyfile", DEPLOY / "production" / "Caddyfile"]


def site_blocks(text: str):
    lines, blocks, depth, start, name = text.splitlines(), [], 0, None, None
    for i, line in enumerate(lines):
        s = line.split("#", 1)[0].rstrip()
        if depth == 0 and s.endswith("{") and s.strip() != "{":
            name, start = s[:-1].strip(), i
        depth += s.count("{") - s.count("}")
        if depth == 0 and start is not None:
            blocks.append((name, "\n".join(lines[start:i + 1])))
            start = None
    return blocks


@pytest.mark.parametrize("caddy", CADDYFILES, ids=lambda p: p.parent.name)
def test_every_site_block_sets_hsts(caddy):
    # "(name) { ... }" blocks are reusable snippets (CSP headers, imported into a site); the header belongs to the site that imports them.
    blocks = [(n, b) for n, b in site_blocks(caddy.read_text()) if not n.startswith("(")]
    assert len(blocks) >= 3, blocks
    for name, body in blocks:
        m = re.search(r'header\s+Strict-Transport-Security\s+"max-age=(\d+)', body)
        assert m, f"{name} has no HSTS"
        assert int(m.group(1)) >= 15552000, f"{name} HSTS max-age under 180 days"


@pytest.mark.parametrize("caddy", CADDYFILES, ids=lambda p: p.parent.name)
def test_every_site_that_imports_a_csp_snippet_sets_hsts(caddy):
    """The CSP snippets are only ever used inside a site block that already sends HSTS (Caddy's header applies to every response of the site)."""
    text = caddy.read_text()
    snippets = {n for n, _ in site_blocks(text) if n.startswith("(")}
    assert snippets, "expected the csp_* snippets"
    for name, body in site_blocks(text):
        if name.startswith("(") or not any(f"import {sn[1:-1]}" in body for sn in snippets): continue
        assert re.search(r'header\s+Strict-Transport-Security\s+"max-age=(\d+)', body), f"{name} imports a CSP snippet but sends no HSTS"


@pytest.mark.parametrize("caddy", CADDYFILES, ids=lambda p: p.parent.name)
def test_new_addresses_sit_beside_the_old_and_the_api_is_never_redirected(caddy):
    sites = {n: b for n, b in site_blocks(caddy.read_text()) if not n.startswith("(")}
    for k in ("API", "ADMIN", "WEB"): assert sum(f"{{${k}_HOST" in n and f"{{${k}_HOST_NEW}}" in n for n in sites) == 1, k
    for name, body in sites.items():
        assert ("redir @oldpage" in body) == ("API_HOST" not in name), name
        if "redir @oldpage" in body:
            assert "{$OLD_PAGES_REDIRECT:off}" in body and "not path /api/* /.well-known/*" in body and "method GET HEAD" in body
    compose = (caddy.parent / "docker-compose.yml").read_text()
    assert "PUBLIC_API_URL: https://${API_HOST}" in compose      # installed apps and payment callbacks keep the old API address


@pytest.mark.parametrize("caddy", CADDYFILES, ids=lambda p: p.parent.name)
def test_each_website_asks_the_admins_switch_before_it_is_served(caddy):
    """Production had no gate until 17 Dec: switching the website or the Ads Manager website OFF in admin did nothing there."""
    text = caddy.read_text(); snips = {n.strip("()"): b for n, b in site_blocks(text) if n.startswith("(")}
    sites = {n: re.sub(r"^\timport (\w+)$", lambda m: snips.get(m.group(1), m.group(0)), b, flags=re.M) for n, b in site_blocks(text) if not n.startswith("(")}      # a snippet counts where it is imported
    asks = lambda host: sorted(re.findall(r"uri /web-properties/gate\?prop=(\w+)", next(b for n, b in sites.items() if f"{{${host}_HOST" in n)))
    assert asks("ADMIN") == ["adsPortal", "webapp"] and asks("WEB") == ["landing", "webapp"] and asks("API") == []      # 28 Dec: the web app is on the website host too


def test_a_live_update_makes_a_request_wait_and_not_fail():
    """Production: every way to the app or the website waits while a new version starts. No lb_retry_match: only what was never sent goes again (or a GET)."""
    s = CADDYFILES[1].read_text(); ways = re.findall(r"^\t+(?:reverse_proxy|forward_auth)\b[^\n]*(?:\n\t+import wait_restart)?", s, re.M)
    assert len(ways) == 6 and all(w.endswith("import wait_restart") for w in ways), ways
    assert "lb_try_duration 75s" in s and "lb_retry_match" not in s


@pytest.mark.parametrize("caddy", CADDYFILES, ids=lambda p: p.parent.name)
def test_the_web_app_is_served_on_the_public_host_and_the_website_links_there(caddy):
    """28 Dec (vibeloop11): the download page's browser link showed the admin address. The web app (/app/) is served on the website host too, from
    one snippet, and the website is built with LINK_APP_HOST (default: the website host), never the admin host."""
    text = caddy.read_text()
    blocks = dict(site_blocks(text))
    assert "handle_path /app/* {" in blocks["(web_app)"]
    web = next(b for n, b in blocks.items() if n.startswith("{$WEB_HOST")); admin = next(b for n, b in blocks.items() if n.startswith("{$ADMIN_HOST"))
    assert "import web_app" in web and "import web_app" in admin and "handle_path /app/*" not in web + admin      # one copy of the rules
    assert web.index("import web_app") < max(web.find("\thandle {"), web.find("\treverse_proxy web:"))        # before the website's catch-all
    compose = (caddy.parent / "docker-compose.yml").read_text()
    line = next(l for l in compose.splitlines() if "VITE_WEB_APP_URL" in l)
    assert "LINK_APP_HOST:-${LINK_WEB_HOST" in line and "ADMIN_HOST" not in line.split("VITE_WEB_APP_URL", 1)[1]
