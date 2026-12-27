"""R193 part 1: an A4 PDF of one of the person's own receipts or tax invoices (features.invoicePdf, OFF).

Made on the server from the saved record (routes_my_orders._doc: the order, its tax snapshot and its series number), never from values the
app sends. The document title is whatever the record already is: "Tax invoice" only with a number from the owner's GST series, otherwise
"Receipt with tax details" or "Receipt". Business details come from the admin's GST settings; nothing is filled in when they are blank."""
import io
from zoneinfo import ZoneInfo


def _rs(paise) -> str:
    return "Rs " + f"{(int(paise or 0)) / 100:,.2f}"


def _date(ms) -> str:
    from datetime import datetime
    return datetime.fromtimestamp(ms / 1000, ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y") if ms else ""


def _confirmed(d: dict, share: bool) -> list[str]:
    """Who confirmed the money. To our own UPI ID it was our team with the bank, not a payment company; the bank number stays on the person's own copy."""
    x = d.get("direct")
    if not x: return ["Payment confirmed by the payment provider to LoopVib's server."]
    to = x.get("to") or {}; own = [] if share else [*([f"Bank number (UTR) {x['utr']}"] if x.get("utr") else []), *([f"Paid by UPI to {to.get('name')}, {to['upiId']}"] if to.get("upiId") else [])]
    return [*own, "Payment checked by LoopVib's team with the bank."]


def bill_lines(d: dict, seller: dict, buyer: str, share: bool = False) -> dict:
    """The one list of lines of a receipt or tax invoice: the PDF, the picture and the page that shows what will be shared all come from it. Plain words, no markup.
    share: the copy for other people, without the order number."""
    tax = d.get("tax") or {}; sup = tax.get("supplier") or seller
    dep = d.get("kind") in ("ad_topup", "shop_wallet") and not tax       # money put into the ad wallet: held for the advertiser, not a sale (journal.on_ad_topup)
    sac = d.get("sac"); rows = [["Item", "Amount"], [(d.get("label") or d.get("kind")) + (f" (SAC {sac})" if sac else ""), _rs(d["amount"])]]
    if tax:
        if tax.get("onFee"): rows += [["Of this, LoopVib's fee with its GST", _rs(tax["total"])]]
        rows += [["Taxable value" + (" of the fee" if tax.get("onFee") else ""), _rs(tax["taxable"])]]
        rows += [[f"IGST {tax['rateBps'] / 100:g}%", _rs(tax["igst"])]] if tax.get("igst") else [[f"CGST {tax['rateBps'] / 200:g}%", _rs(tax["cgst"])], [f"SGST {tax['rateBps'] / 200:g}%", _rs(tax["sgst"])]]
    rows += [["Total paid", _rs(d["amount"])]]
    for c in d.get("creditNotes") or []: rows += [[f"Credit note {c.get('number') or c['ref']}", "-" + _rs(c["amount"])]]
    to = tax.get("buyer") or {}
    return {"title": ("Wallet deposit receipt" if dep else d["document"]) + (" (test of our own UPI ID, nothing was bought)" if d.get("kind") == "upi_test" else " (TEST: not a real payment)" if d.get("testMode") else ""), "name": d["document"], "no": tax.get("number") or d["id"], "test": bool(d.get("testMode")),
            "left": [x for x in (sup.get("legalName"), sup.get("address"), f"GSTIN {sup['gstin']}" if sup.get("gstin") else "") if x],
            "right": [f"No. {tax.get('number') or (d['id'] if not share else 'on the original')}", f"Date {_date(d.get('paidAt'))}", *([f"Place of supply {tax['placeOfSupply']}"] if tax.get("placeOfSupply") else [])],
            "to": [f"Billed to: {to.get('name') or buyer}", *[x for x in (to.get("address"), f"GSTIN {to['gstin']}" if to.get("gstin") else "") if x]], "rows": rows,
            "below": [*([] if share else [f"Order {d['orderId']} · Status {d['status']} · {d['currency']}"]), *_confirmed(d, share),
                      *(["This is not an invoice: ad invoices are issued each month for what the ads actually spent."] if dep and d["kind"] == "ad_topup" else [])]}


def refund_lines(r: dict, seller: dict, buyer: str, share: bool = False) -> dict:
    """The same list for money that came back. 'Credit note' only when the GST series gave it a number; otherwise a refund receipt."""
    title = "Credit note" if r.get("number") else "Refund receipt"
    return {"title": title + (" (TEST: not a real payment)" if r.get("testMode") else ""), "name": title, "no": r.get("number") or r["id"], "test": bool(r.get("testMode")),
            "left": [x for x in (seller.get("legalName"), seller.get("address"), f"GSTIN {seller['gstin']}" if seller.get("gstin") else "") if x],
            "right": [*([f"No. {r.get('number') or r['id']}"] if r.get("number") or not share else []), f"Date {_date(r.get('processedAt'))}", *([f"Against receipt {r.get('invoiceNo') or r['orderId']}"] if r.get("invoiceNo") or not share else [])],
            "to": [f"Refunded to: {buyer}"], "rows": [["Description", "Amount"], ["Refund" if share else r.get("reason") or "Refund", _rs(r["amount"])]],
            "below": [*([f"Refund reference {r['providerRef']}"] if r.get("providerRef") and not share else []), "The amount is returned to where you paid from."]}


def render_lines(L: dict) -> bytes:
    """A4 PDF of one list of lines."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from .pdf_fonts import ready, markup, BASE
    st = getSampleStyleSheet(); body, head = st["BodyText"], st["Heading2"]; body.fontSize = 9
    if ready(): body.fontName = BASE; head.fontName = BASE
    P = lambda s: Paragraph(markup(str(s)), body)      # noqa: E731
    many = lambda ws: [P(w) for w in ws] or [P("")]      # noqa: E731
    top = Table([[many(L["left"]), many(L["right"])]], colWidths=[300, 200]); top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    t = Table([L["rows"][0], *[[P(a), b] for a, b in L["rows"][1:]]], colWidths=[350, 150])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF0F6")), ("ALIGN", (1, 0), (1, -1), "RIGHT")]))
    buf = io.BytesIO(); doc = SimpleDocTemplate(buf, pagesize=A4, title=f"{L['name']} {L['no']}")
    doc.build([*([Paragraph("LoopVib", head)] if L.get("logo") else []), Paragraph(markup(L["title"]), head), top, Spacer(1, 10), *many(L["to"]), Spacer(1, 8), t, Spacer(1, 10), *many(L["below"])])
    return buf.getvalue()


def picture(L: dict, width: int = 1080) -> bytes:
    """The same lines as a PNG, drawn with Pillow: for a chat or a gallery. Long words wrap; the height follows the text. A test bill says TEST in large letters across it."""
    import os
    from PIL import Image, ImageDraw, ImageFont
    from . import pdf_fonts as F
    pad = 64; size = {"h": 46, "b": 30, "t": 34}; got: dict = {}
    def font(name, px):
        if (name, px) not in got: got[name, px] = ImageFont.truetype(os.path.join(F._DIR, f"{name}-Regular.ttf"), px)
        return got[name, px]
    def runs(text):      # every Indian script in its own font, as the PDF does
        out = []
        for ch in text:
            f = F._font_for(ch)
            if f is None and out and out[-1][0] != F.BASE and not ch.isalnum(): f = out[-1][0]
            f = f or F.BASE
            if out and out[-1][0] == f: out[-1][1] += ch
            else: out.append([f, ch])
        return out
    wide = lambda text, px: sum(font(f, px).getlength(w) for f, w in runs(text))      # noqa: E731
    def wrap(text, px, room):
        out, now = [], ""
        for w in str(text).split():
            while wide(w, px) > room and len(w) > 1:
                n = next((i for i in range(len(w) - 1, 0, -1) if wide(w[:i], px) <= room), 1)
                if now: out.append(now); now = ""
                out.append(w[:n]); w = w[n:]
            if wide(f"{now} {w}".strip(), px) <= room: now = f"{now} {w}".strip()
            else: out.append(now); now = w
        return [*out, now]
    full = width - 2 * pad; plan = []; y = pad      # (kind, x, y, text, size, colour)
    def put(text, px, room=full, x=pad, colour="#14161F", gap=10):
        nonlocal y
        for w in wrap(text, px, room): plan.append(("t", x, y, w, px, colour)); y += round(px * 1.5)
        y += gap
    if L.get("logo"): put("LoopVib", size["h"], colour="#5B3DF5")
    put(L["title"], size["h"])
    for w in (*L["left"], *L["right"]): put(w, size["b"], gap=0)
    y += 24
    for w in L["to"]: put(w, size["b"], gap=0)
    y += 24; boxes = []
    for i, (a, b) in enumerate(L["rows"]):
        px = size["t"] if i == len(L["rows"]) - 1 else size["b"]; right = wide(b, px); top = y; y += 16
        for w in wrap(a, px, full - right - 60): plan.append(("t", pad + 20, y, w, px, "#14161F")); y += round(px * 1.5)
        plan.append(("t", width - pad - 20 - right, top + 16, b, px, "#14161F")); y += 12; boxes.append((top, y, i == 0))
    y += 24
    for w in L["below"]: put(w, 26, colour="#5A6072", gap=4)
    im = Image.new("RGB", (width, y + pad), "#FFFFFF"); d = ImageDraw.Draw(im)
    for a, b, head in boxes: d.rectangle((pad, a, width - pad, b), outline="#B9BECC", width=2, fill="#EEF0F6" if head else None)
    if L.get("test"):
        big = font(F.BASE, 260); n = big.getlength("TEST"); d.text(((width - n) / 2, (y + pad) / 2 - 180), "TEST", font=big, fill="#FBE3E3")
        for a, b, head in boxes: d.rectangle((pad, a, width - pad, b), outline="#B9BECC", width=2)
    for _, x, y0, w, px, colour in plan:
        for f, part in runs(w): d.text((x, y0), part, font=font(f, px), fill=colour); x += font(f, px).getlength(part)
    out = io.BytesIO(); im.save(out, "PNG", optimize=True); return out.getvalue()


def render(d: dict, seller: dict, buyer: str) -> bytes: return render_lines(bill_lines(d, seller, buyer))


def render_proforma(d: dict, seller: dict, buyer: str) -> bytes:
    """What will be charged, before it is paid. Not a tax invoice and not proof of payment, and it says so."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from .pdf_fonts import ready, markup, BASE
    st = getSampleStyleSheet(); body, head = st["BodyText"], st["Heading2"]; body.fontSize = 9
    if ready(): body.fontName = BASE; head.fontName = BASE
    P = lambda s: Paragraph(markup(str(s)), body)
    top = Table([[P(f"<b>{seller.get('legalName') or ''}</b><br/>{seller.get('address') or ''}" + (f"<br/>GSTIN {seller['gstin']}" if seller.get("gstin") else "")),
                  P(f"No. {d['id']}<br/>Date {_date(d['at'])}<br/>Pay by {_date(d['until'])}")]], colWidths=[300, 200])
    rows = [["Item", "Amount"], [P(d["label"] + (f" (SAC {d['sac']})" if d.get("sac") else "")), _rs(d["amount"])]]
    if d["tax"]: rows += [["Taxable value", _rs(d["taxable"])], [f"GST {d['rateBps'] / 100:g}% (included)", _rs(d["tax"])]]
    rows += [["Total to pay", _rs(d["amount"])]]
    t = Table(rows, colWidths=[350, 150]); t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF0F6")), ("ALIGN", (1, 0), (1, -1), "RIGHT")]))
    buf = io.BytesIO(); doc = SimpleDocTemplate(buf, pagesize=A4, title=f"Proforma invoice {d['id']}")
    doc.build([Paragraph(markup("Proforma invoice" + (" (TEST: not a real payment)" if d["testMode"] else "")), head), top, Spacer(1, 10), P(f"For: {buyer}"), Spacer(1, 8), t, Spacer(1, 10),
               P(f"Order {d['orderId']} · Not paid yet"), P("This is not a tax invoice and not a receipt. Those come after the payment is confirmed.")])
    return buf.getvalue()


def render_ad(d: dict) -> bytes:
    """An advertiser's monthly ad invoice (routes_ad_billing.inv_json full=True): seller and buyer as recorded when it was made."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from .pdf_fonts import ready, markup, BASE
    st = getSampleStyleSheet(); body, head = st["BodyText"], st["Heading2"]; body.fontSize = 9
    if ready(): body.fontName = BASE; head.fontName = BASE
    P = lambda s: Paragraph(markup(str(s)), body)
    se, bu = d.get("seller") or {}, d.get("buyer") or {}
    title = "Tax invoice" if d.get("taxInvoice") else "Invoice"
    top = Table([[P(f"<b>{se.get('legalName') or ''}</b><br/>{se.get('address') or ''}" + (f"<br/>GSTIN {se['gstin']}" if se.get("gstin") else "")),
                  P(f"No. {d.get('number') or d['id']}<br/>Date {_date(d.get('at'))}<br/>Period {d.get('month') or ''}" + (f"<br/>Place of supply {d['placeOfSupply']}" if d.get("placeOfSupply") else ""))]], colWidths=[300, 200])
    rows = [["Description", "SAC", "Taxable"]] + [[P(x["description"]), d.get("sac") or "", _rs(x["taxable"])] for x in d.get("lines") or []]
    if d.get("igst"): rows += [["IGST", "", _rs(d["igst"])]]
    elif d.get("cgst") or d.get("sgst"): rows += [["CGST", "", _rs(d["cgst"])], ["SGST", "", _rs(d["sgst"])]]
    if d.get("promoDiscount"): rows += [["Paid by promo credit (not billed)", "", "-" + _rs(d["promoDiscount"])]]
    rows += [["Total", "", _rs(d["gross"])]]
    t = Table(rows, colWidths=[300, 70, 130]); t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF0F6")), ("ALIGN", (2, 0), (2, -1), "RIGHT")]))
    buf = io.BytesIO(); doc = SimpleDocTemplate(buf, pagesize=A4, title=f"{title} {d.get('number') or d['id']}")
    doc.build([Paragraph(title, head), top, Spacer(1, 10), P(f"Billed to: {bu.get('name') or ''}" + (f", GSTIN {bu['gstin']}" if bu.get("gstin") else "") + (f"<br/>{bu['address']}" if bu.get("address") else "")),
               Spacer(1, 8), t])
    return buf.getvalue()


def render_refund(r: dict, seller: dict, buyer: str) -> bytes: return render_lines(refund_lines(r, seller, buyer))      # R193


def render_debit(d: dict, seller: dict, buyer: dict) -> bytes:
    """A debit note (debit_notes.py): more is owed on an earlier tax invoice."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from .pdf_fonts import ready, markup, BASE
    st = getSampleStyleSheet(); body, head = st["BodyText"], st["Heading2"]; body.fontSize = 9
    if ready(): body.fontName = BASE; head.fontName = BASE
    P = lambda s: Paragraph(markup(str(s)), body)  # noqa: E731
    who = lambda x, n: f"<b>{x.get(n) or ''}</b><br/>{x.get('address') or ''}" + (f"<br/>GSTIN {x['gstin']}" if x.get("gstin") else "")  # noqa: E731
    top = Table([[P(who(seller, "legalName")), P(f"No. {d.get('number') or d['id']}<br/>Date {_date(d['at'])}<br/>On invoice {d['original']}<br/>Place of supply {d['placeOfSupply']}")]], colWidths=[300, 200])
    r = d["rateBps"]; rows = [["Description", "Amount"], [P(d["reason"]), ""], ["Taxable value", _rs(d["taxable"])]]
    rows += [[f"IGST {r / 100:g}%", _rs(d["igst"])]] if d["igst"] else [[f"CGST {r / 200:g}%", _rs(d["cgst"])], [f"SGST {r / 200:g}%", _rs(d["sgst"])]]
    rows += [["To pay", _rs(d["amount"])]]
    t = Table(rows, colWidths=[370, 130]); t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF0F6")), ("ALIGN", (1, 0), (1, -1), "RIGHT")]))
    buf = io.BytesIO(); SimpleDocTemplate(buf, pagesize=A4, title=f"Debit note {d.get('number') or d['id']}").build([Paragraph("Debit note", head), top, Spacer(1, 10), P("Billed to: " + who(buyer, "name")), Spacer(1, 8), t] + ([Spacer(1, 8), P("Paid. Thank you.")] if d.get("receivedAt") else []))
    return buf.getvalue()


def _sheet(title: str):
    """(styles, cell) shared by the shop's papers and reports."""
    from reportlab.platypus import Paragraph
    from reportlab.lib.styles import getSampleStyleSheet
    from .pdf_fonts import ready, markup, BASE
    from xml.sax.saxutils import escape
    st = getSampleStyleSheet(); body, head = st["BodyText"], st["Heading2"]; body.fontSize = 8.5
    if ready(): body.fontName = BASE; head.fontName = BASE
    return head, lambda s: Paragraph(markup(escape(str(s)).replace("\n", "<br/>")), body), Paragraph(markup(escape(title)), head)

def render_shop(ds: list[dict]) -> bytes:
    """The bills and credit notes of one shop order, a page for each seller (shop_papers.bills and credit_note)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import PageBreak, SimpleDocTemplate, Spacer, Table, TableStyle
    from .shop_papers import words
    look = TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF0F6")), ("ALIGN", (1, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "TOP")]); out = []
    for d in ds:
        _, P, head = _sheet(d["title"] + (" (TEST: not a real payment)" if d["test"] else "")); se, bu = d["seller"], d["buyer"]
        top = Table([[P("\n".join(x for x in (se["name"], se.get("address"), f"GSTIN {se['gstin']}" if se.get("gstin") else "") if x)), P("\n".join(x for x in (f"No. {d['number'] or d.get('storeNo') or d['order']}", f"Date {_date(d['at'])}", f"Place of supply {d['placeOfSupply']}" if d.get("placeOfSupply") else "") if x))]], colWidths=[300, 200])
        rows = [["Item", "HSN", "How many", "Less", "Amount"]] + [[P(r["name"]), r["hsn"], r["qty"], _rs(r["off"]) if r["off"] else "", _rs(r["gross"])] for r in d["rows"]]
        for t in d["taxes"]: rows += [[P(f"Before GST at {t['bps'] / 100:g}%"), "", "", "", _rs(t["taxable"])]] + [[P(f"{k.upper()} {t['bps'] / (100 if k == 'igst' else 200):g}% (inside the amount)"), "", "", "", _rs(t[k])] for k in ("cgst", "sgst", "igst") if t[k]]
        t = Table([*rows, ["Total", "", "", "", _rs(d["total"])]], colWidths=[240, 55, 55, 70, 80], repeatRows=1); t.setStyle(look)
        who = "\n".join(x for x in (bu.get("name"), bu.get("address"), f"GSTIN {bu['gstin']}" if bu.get("gstin") else "") if x)
        out += [head, top, Spacer(1, 10), *([P("Billed to: " + who), Spacer(1, 8)] if who else []), t, Spacer(1, 10), *(P(w) for w in words(d)), PageBreak()]
    buf = io.BytesIO(); SimpleDocTemplate(buf, pagesize=A4, title=f"Order {ds[0]['order']}").build(out[:-1]); return buf.getvalue()

def render_table(t: dict) -> bytes:
    """A report of the shop (shop_papers.table)."""
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Spacer, Table, TableStyle
    _, P, head = _sheet(t["title"]); n = len(t["header"])
    g = Table([[P(c) for c in r] for r in (t["header"], *t["rows"], t["total"])], colWidths=[780 / n] * n, repeatRows=1)
    g.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF0F6")), ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#F7F8FB")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    buf = io.BytesIO(); SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=30, rightMargin=30, title=t["title"]).build([head, *(P(w) for w in t.get("above") or ()), Spacer(1, 8), g, Spacer(1, 8), *(P(w) for w in t.get("below") or ())]); return buf.getvalue()
