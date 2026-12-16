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


def render(d: dict, seller: dict, buyer: str) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from .pdf_fonts import ready, markup, BASE
    st = getSampleStyleSheet(); body, head = st["BodyText"], st["Heading2"]; body.fontSize = 9
    if ready(): body.fontName = BASE; head.fontName = BASE
    P = lambda s: Paragraph(markup(str(s)), body)
    tax = d.get("tax") or {}; sup = tax.get("supplier") or seller
    dep = d.get("kind") in ("ad_topup", "shop_wallet") and not tax       # money put into the ad wallet: held for the advertiser, not a sale (journal.on_ad_topup)
    title = ("Wallet deposit receipt" if dep else d["document"]) + (" (TEST: not a real payment)" if d.get("testMode") else "")
    no = tax.get("number") or d["id"]
    top = Table([[P(f"<b>{sup.get('legalName') or ''}</b><br/>{sup.get('address') or ''}" + (f"<br/>GSTIN {sup['gstin']}" if sup.get("gstin") else "")),
                  P(f"No. {no}<br/>Date {_date(d.get('paidAt'))}" + (f"<br/>Place of supply {tax['placeOfSupply']}" if tax.get("placeOfSupply") else ""))]], colWidths=[300, 200])
    sac = d.get("sac")
    rows = [["Item", "Amount"], [P((d.get("label") or d.get("kind")) + (f" (SAC {sac})" if sac else "")), _rs(d["amount"])]]
    if tax:
        rows += [["Taxable value", _rs(tax["taxable"])]]
        rows += [[f"IGST {tax['rateBps'] / 100:g}%", _rs(tax["igst"])]] if tax.get("igst") else [[f"CGST {tax['rateBps'] / 200:g}%", _rs(tax["cgst"])], [f"SGST {tax['rateBps'] / 200:g}%", _rs(tax["sgst"])]]
    rows += [["Total paid", _rs(d["amount"])]]
    for c in d.get("creditNotes") or []: rows += [[P(f"Credit note {c.get('number') or c['ref']}"), "-" + _rs(c["amount"])]]
    t = Table(rows, colWidths=[350, 150]); t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF0F6")),
                                                                ("ALIGN", (1, 0), (1, -1), "RIGHT")]))
    buf = io.BytesIO(); doc = SimpleDocTemplate(buf, pagesize=A4, title=f"{d['document']} {no}")
    doc.build([Paragraph(markup(title), head), top, Spacer(1, 10), P(f"Billed to: {buyer}" if not tax.get("buyer") else f"Billed to: {tax['buyer']['name']}<br/>{tax['buyer']['address']}<br/>GSTIN {tax['buyer']['gstin']}"), Spacer(1, 8), t, Spacer(1, 10),
               P(f"Order {d['orderId']} · Status {d['status']} · {d['currency']}"), P("Payment confirmed by the payment provider to LoopVib's server.")]
              + ([P("This is not an invoice: ad invoices are issued each month for what the ads actually spent.")] if dep and d["kind"] == "ad_topup" else []))
    return buf.getvalue()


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


def render_refund(r: dict, seller: dict, buyer: str) -> bytes:
    """R193: a processed refund. 'Credit note' only when the GST series gave it a number; otherwise a refund receipt."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from .pdf_fonts import ready, markup, BASE
    st = getSampleStyleSheet(); body, head = st["BodyText"], st["Heading2"]; body.fontSize = 9
    if ready(): body.fontName = BASE; head.fontName = BASE
    P = lambda s: Paragraph(markup(str(s)), body)
    title = "Credit note" if r.get("number") else "Refund receipt"
    top = Table([[P(f"<b>{seller.get('legalName') or ''}</b><br/>{seller.get('address') or ''}" + (f"<br/>GSTIN {seller['gstin']}" if seller.get("gstin") else "")),
                  P(f"No. {r.get('number') or r['id']}<br/>Date {_date(r.get('processedAt'))}<br/>Against receipt {r.get('invoiceNo') or r['orderId']}")]], colWidths=[300, 200])
    rows = [["Description", "Amount"], [P(r.get("reason") or "Refund"), _rs(r["amount"])]]
    if r.get("providerRef"): rows.append([P(f"Refund reference {r['providerRef']}"), ""])
    t = Table(rows, colWidths=[370, 130]); t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF0F6")), ("ALIGN", (1, 0), (1, -1), "RIGHT")]))
    buf = io.BytesIO(); doc = SimpleDocTemplate(buf, pagesize=A4, title=f"{title} {r.get('number') or r['id']}")
    doc.build([Paragraph(title, head), top, Spacer(1, 10), P(f"Refunded to: {buyer}"), Spacer(1, 8), t,
               Spacer(1, 8), P("The amount is returned to where you paid from.")])
    return buf.getvalue()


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
