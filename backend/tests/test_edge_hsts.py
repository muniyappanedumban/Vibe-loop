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
    blocks = site_blocks(caddy.read_text())
    assert len(blocks) >= 3, blocks
    for name, body in blocks:
        m = re.search(r'header\s+Strict-Transport-Security\s+"max-age=(\d+)', body)
        assert m, f"{name} has no HSTS"
        assert int(m.group(1)) >= 15552000, f"{name} HSTS max-age under 180 days"
