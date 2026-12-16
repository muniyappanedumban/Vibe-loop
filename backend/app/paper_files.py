"""Bills and reports as a picture and as Excel, next to the PDF (owner, 16 Dec 2026: "PDF, Excel and image" for the buyer, the store and the delivery person).
Drawn on this server with Pillow and our own fonts. The same words and sums as the PDF: from shop_papers, nothing is worked out again here."""
import io
from fastapi import Response

W, PAD, INK, SOFT, LINE = 1080, 56, "#14161C", "#5B6070", "#D9DCE6"

def _font(text: str, size: int):
    from .layer_export import _font as f
    return f(text).font_variant(size=size)

def _wrap(text: str, size: int, width: int) -> list[str]:
    """By words; a word longer than the line is cut, so nothing runs out of the picture."""
    f, out = _font(text, size), []
    for part in str(text).split("\n"):
        line = ""
        for w in part.split(" "):
            while f.getlength(w) > width and len(w) > 1:
                n = max(1, next((i for i in range(len(w), 0, -1) if f.getlength(w[:i]) <= width), 1)); out += [line] if line else []; line = ""; out.append(w[:n]); w = w[n:]
            if line and f.getlength(f"{line} {w}") > width: out.append(line); line = w
            else: line = f"{line} {w}" if line else w
        out.append(line)
    return out

def picture(rows: list[dict], width: int = W) -> bytes:
    """rows: {cells: [text], share?: [parts of the width], size?, bold?, soft?, gap?} or {rule: True}. The last of several cells stands at the right side."""
    from PIL import Image, ImageDraw
    plan, y = [], PAD
    for r in rows:
        if r.get("rule"): plan.append((y + 10, None, r)); y += 21; continue
        n = len(r["cells"]); share = r.get("share") or ([7, 3] if n == 2 else [1] * n); size = r.get("size", 28); room = width - 2 * PAD - 16 * (n - 1); ws = [int(room * s / sum(share)) for s in share]
        cells = [_wrap(c, size, w) for c, w in zip(r["cells"], ws)]; plan.append((y, (cells, ws, size), r)); y += max(map(len, cells)) * int(size * 1.45) + r.get("gap", 6)
        if y > 16_000: raise ValueError("too long for a picture")
    im = Image.new("RGB", (width, y + PAD), "white"); d = ImageDraw.Draw(im)
    for top, body, r in plan:
        if body is None: d.line((PAD, top, width - PAD, top), fill=LINE, width=2); continue
        cells, ws, size = body; x = PAD
        for k, (lines, w) in enumerate(zip(cells, ws)):
            for i, t in enumerate(lines):
                f = _font(t, size); left = x + w - f.getlength(t) if k and k == len(cells) - 1 else x
                d.text((left, top + i * int(size * 1.45)), t, font=f, fill=SOFT if r.get("soft") else INK, stroke_width=1 if r.get("bold") else 0, stroke_fill=INK)
            x += w + 16
    b = io.BytesIO(); im.save(b, "PNG", optimize=True); return b.getvalue()

def _rs(n: int) -> str:
    from .shop_papers import rupees
    return f"₹{rupees(n)}" if n >= 0 else f"-₹{rupees(-n)}"

def taxes(d: dict) -> list[tuple[str, int]]:
    """Before GST, then each kind of GST, for every rate on this bill."""
    return [x for t in d["taxes"] for x in ((f"Before GST at {t['bps'] / 100:g}%", t["taxable"]), *((f"{k.upper()} {t['bps'] / (100 if k == 'igst' else 200):g}%, inside the amount", t[k]) for k in ("cgst", "sgst", "igst") if t[k]))]

def bill_rows(ds: list[dict]) -> list[dict]:
    from .shop_papers import day_of, words
    out = []
    for n, d in enumerate(ds):
        se, bu = d["seller"], d["buyer"]; out += [{"rule": True}, {"rule": True}] if n else []
        out += [{"cells": [d["title"] + (" (TEST: not a real payment)" if d["test"] else "")], "size": 44, "bold": True}, {"cells": [se["name"]], "bold": True, "size": 32}]
        out += [{"cells": [x], "soft": True, "size": 24} for x in (se.get("address"), f"GSTIN {se['gstin']}" if se.get("gstin") else "", f"No. {d['number'] or d.get('storeNo') or d['order']}, {day_of(d['at'])}", "Billed to: " + ", ".join(x for x in (bu.get("name"), bu.get("address"), f"GSTIN {bu['gstin']}" if bu.get("gstin") else "") if x) if bu.get("name") or bu.get("gstin") else "") if x]
        out.append({"rule": True})
        for r in d["rows"]: out.append({"cells": [f"{r['name']} × {r['qty']}", _rs(r["gross"])]}); out += [{"cells": [f"Less {_rs(r['off'])}"], "soft": True, "size": 24}] if r["off"] else []
        out += [{"rule": True}, *({"cells": [k, _rs(v)], "soft": True, "size": 24} for k, v in taxes(d)), {"cells": ["Total", _rs(d["total"])], "bold": True, "size": 36}, *({"cells": [w], "soft": True, "size": 24} for w in words(d))]
    return out

def bill_sheet(ds: list[dict]) -> list[list]:
    from .shop_papers import day_of, rupees
    out = [["Paper", "Number", "Day", "Seller", "Item", "HSN", "How many", "Less", "Amount"]]
    for d in ds:
        head = [d["title"] + (" (TEST)" if d["test"] else ""), d["number"] or d.get("storeNo") or d["order"], day_of(d["at"]), d["seller"]["name"]]
        out += [[*head, r["name"], r["hsn"], r["qty"], rupees(r["off"]) if r["off"] else "", rupees(r["gross"])] for r in d["rows"]] + [[*head, k, "", "", "", rupees(v)] for k, v in taxes(d)] + [[*head, "Total", "", "", "", rupees(d["total"])]]
    return out

def bill(ds: list[dict], fmt: str, name: str) -> Response:
    """One order's bills as pdf, xlsx or png."""
    head = lambda e: {"Content-Disposition": f'attachment; filename="{name}.{e}"', "Cache-Control": "no-store"}
    if fmt == "png": return Response(picture(bill_rows(ds)), media_type="image/png", headers=head("png"))
    if fmt == "xlsx":
        from .csv_safe import as_asked, sheet
        return as_asked(Response("﻿" + sheet(bill_sheet(ds)), media_type="text/csv; charset=utf-8", headers=head("csv")), "xlsx")
    from .invoice_pdf import render_shop
    return Response(render_shop(ds), media_type="application/pdf", headers=head("pdf"))

def table_png(t: dict) -> bytes:
    """A report (shop_papers.table) as a picture, wide enough for its columns."""
    n = len(t["header"]); row = lambda cells, **k: {"cells": [str(c) for c in cells], "share": [1] * n, "size": 22, **k}
    return picture([{"cells": [t["title"]], "size": 40, "bold": True}, *({"cells": [w], "soft": True, "size": 24} for w in t.get("above") or ()), {"rule": True}, row(t["header"], bold=True), {"rule": True}, *(row(r) for r in t["rows"]), {"rule": True}, row(t["total"], bold=True), *({"cells": [w], "soft": True, "size": 24} for w in t.get("below") or ())], max(W, 170 * n))
