"""Every finance download also comes as a real Excel file with the same rows; text that looks like a formula stays text."""
import io, zipfile
from fastapi import Response
from app.csv_safe import as_asked

XL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

def sheet(b): return zipfile.ZipFile(io.BytesIO(b)).read("xl/worksheets/sheet1.xml").decode()

def test_numbers_are_numbers_and_the_rest_is_text():
    csv = Response("\ufeffPart,Rupees,Ref\r\nIncome,-1234.50,0012\r\nA&B,=1+1,12345678901234567\r\n", media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="a.csv"'})
    assert as_asked(csv, "csv") is csv
    x = as_asked(csv, "xlsx"); s = sheet(x.body)
    assert x.media_type == XL and x.headers["content-disposition"].endswith('a.xlsx"')
    assert "<v>-1234.50</v>" in s and s.count("<v>") == 1 and "A&amp;B" in s and "<f>" not in s

def test_the_finance_downloads_answer_in_excel(client, admin):
    for p in ("/admin/books/liability?format=xlsx", "/admin/books/settlement?fromMs=0&toMs=86400000&format=xlsx"):
        r = client.get(p, headers=admin); assert r.status_code == 200 and r.headers["content-type"] == XL and zipfile.ZipFile(io.BytesIO(r.content)).testzip() is None
