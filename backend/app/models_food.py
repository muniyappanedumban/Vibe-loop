"""Tables for the owner's list of 27 Dec 2026 (restaurants, bookings, suppliers, agreements; every switch OFF). One migration: c6e8a0b2d4f7.

They add to what is there: a table booking stays a ShopBooking (shop_book.py), a supply order still adds stock through shop_stock.add, money stays in shop_money, journal and
pay_orders. Paise and thousandths are whole numbers; None = not set, never 0. A person who leaves is set to NULL here (SET NULL) and their words are emptied by their part's own code."""
from sqlalchemy import BigInteger, Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models_shop import _at, _dict, _id, _list, _paise, _store, _when, _words

def _who(**k): return mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True, **k)


# ---------------------------------------------------------------- tables, seating, waiting list
class StoreTable(Base):
    """One table of a restaurant on one of its floors. x, y, w, h: its place on the drawing, in hundredths of the floor. `marks`: family, couple, group, private, access, outdoor."""
    __tablename__ = "store_tables"
    id: Mapped[str] = _id("stb"); store_id: Mapped[str] = _store(); floor: Mapped[str] = _words(40); area: Mapped[str] = _words(40); no: Mapped[str] = mapped_column(String(12)); seats: Mapped[int] = mapped_column(Integer)
    least: Mapped[int] = mapped_column(Integer, default=1); marks: Mapped[list] = _list(); joins: Mapped[list] = _list()      # joins: ids of the tables that may be put together with it
    x: Mapped[int] = mapped_column(Integer, default=0); y: Mapped[int] = mapped_column(Integer, default=0); w: Mapped[int] = mapped_column(Integer, default=10); h: Mapped[int] = mapped_column(Integer, default=10)
    state: Mapped[str] = mapped_column(String(8), default="open"); until: Mapped[int | None] = _when(); why: Mapped[str] = _words(200); at: Mapped[int] = _at()      # open | blocked | repair | gone
    __table_args__ = (Index("uq_store_tables_no", "store_id", "no", unique=True, postgresql_where=text("state <> 'gone'")), CheckConstraint("seats > 0 AND least > 0 AND least <= seats", name="ck_store_tables_seats"))

class TableTake(Base):
    """Which table is taken from when to when, and by which booking (none: people who walked in). Written under the lock of the store's row, so one table never has two at a time."""
    __tablename__ = "table_takes"
    id: Mapped[str] = _id("stk"); store_id: Mapped[str] = _store(); table_id: Mapped[str] = mapped_column(ForeignKey("store_tables.id")); booking_id: Mapped[str | None] = mapped_column(ForeignKey("shop_bookings.id"), nullable=True, index=True)
    from_at: Mapped[int] = mapped_column(BigInteger); until_at: Mapped[int] = mapped_column(BigInteger); people: Mapped[int] = mapped_column(Integer, default=1); state: Mapped[str] = mapped_column(String(8), default="kept")      # kept | seated | over
    sat_at: Mapped[int | None] = _when(); left_at: Mapped[int | None] = _when(); steps: Mapped[list] = _list(); at: Mapped[int] = _at()
    __table_args__ = (CheckConstraint("until_at > from_at", name="ck_table_takes_time"), Index("ix_table_takes_when", "table_id", "from_at", postgresql_where=text("state <> 'over'")))

class StoreWait(Base):
    """The waiting list of one restaurant for today. waiting -> offered -> seated, or left / late / no (the store)."""
    __tablename__ = "store_waits"
    id: Mapped[str] = _id("swt"); store_id: Mapped[str] = mapped_column(ForeignKey("shop_stores.id")); user_id: Mapped[str | None] = _who(); name: Mapped[str] = _words(60); key: Mapped[str] = mapped_column(String(80)); people: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(8), default="waiting"); state_at: Mapped[int] = _at(); offer_until: Mapped[int | None] = _when(); table_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    note: Mapped[str] = _words(200); data: Mapped[dict] = _dict(); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("store_id", "key", name="uq_store_waits_once"), CheckConstraint("people > 0", name="ck_store_waits_people"), Index("ix_store_waits_open", "store_id", "at", postgresql_where=text("state IN ('waiting', 'offered')")), Index("ix_store_waits_offer", "offer_until", postgresql_where=text("state = 'offered'")))


# ---------------------------------------------------------------- special days
class SpecialDay(Base):
    """What is different on some days, in one place, for some services: closed, other hours, a cut-off, fewer places, offers, a notice. Without a store it is the staff's day. The normal plan counts on every other day."""
    __tablename__ = "special_days"
    id: Mapped[str] = _id("spd"); store_id: Mapped[str | None] = _store(nullable=True); area: Mapped[str] = mapped_column(String(90), default="IN"); services: Mapped[list] = _list(); name: Mapped[str] = mapped_column(String(80))
    from_day: Mapped[Date] = mapped_column(Date); to_day: Mapped[Date] = mapped_column(Date); closed: Mapped[bool] = mapped_column(Boolean, default=False); hours: Mapped[list] = _list(); data: Mapped[dict] = _dict()      # data: cutoffMin, most, offers, notice
    state: Mapped[str] = mapped_column(String(8), default="on"); by_id: Mapped[str | None] = _who(); at: Mapped[int] = _at()
    __table_args__ = (CheckConstraint("to_day >= from_day", name="ck_special_days_order"), Index("ix_special_days_when", "to_day", "from_day", postgresql_where=text("state = 'on'")))


# ---------------------------------------------------------------- ingredients and suppliers
class PantryItem(Base):
    """An ingredient of one store. qty and low in thousandths of the unit (1.5 kg = 1500)."""
    __tablename__ = "pantry_items"
    id: Mapped[str] = _id("pit"); store_id: Mapped[str] = _store(); name: Mapped[str] = mapped_column(String(80)); unit: Mapped[str] = mapped_column(String(12)); qty: Mapped[int] = mapped_column(BigInteger, default=0); low: Mapped[int | None] = _when()
    price: Mapped[int | None] = _paise(); supplier_id: Mapped[str | None] = mapped_column(String(40), nullable=True); counted_at: Mapped[int | None] = _when(); told_at: Mapped[int | None] = _when(); state: Mapped[str] = mapped_column(String(8), default="on"); at: Mapped[int] = _at()
    __table_args__ = (Index("uq_pantry_items_name", "store_id", text("lower(name)"), unique=True, postgresql_where=text("state = 'on'")),)

class PantryMove(Base):
    """Every change of an ingredient: in, used, wasted, counted, back. Added to, never edited."""
    __tablename__ = "pantry_moves"
    id: Mapped[str] = _id("pmv"); store_id: Mapped[str] = _store(); item_id: Mapped[str] = mapped_column(ForeignKey("pantry_items.id")); kind: Mapped[str] = mapped_column(String(8)); qty: Mapped[int] = mapped_column(BigInteger); left: Mapped[int] = mapped_column(BigInteger)
    cost: Mapped[int | None] = _paise(); why: Mapped[str] = _words(120); ends_on: Mapped[Date | None] = mapped_column(Date, nullable=True); ref: Mapped[str] = _words(60); key: Mapped[str] = mapped_column(String(80)); by_id: Mapped[str | None] = _who(); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("store_id", "key", name="uq_pantry_moves_once"), Index("ix_pantry_moves_item", "item_id", "at"), Index("ix_pantry_moves_ends", "ends_on", postgresql_where=text("ends_on IS NOT NULL")))

class PantryPart(Base):
    """What one dish needs: so much of an ingredient, in thousandths of its unit."""
    __tablename__ = "pantry_parts"
    id: Mapped[str] = _id("ppt"); store_id: Mapped[str] = _store(); product_id: Mapped[str] = mapped_column(ForeignKey("store_products.id")); item_id: Mapped[str] = mapped_column(ForeignKey("pantry_items.id"), index=True); qty: Mapped[int] = mapped_column(BigInteger)
    __table_args__ = (UniqueConstraint("product_id", "item_id", name="uq_pantry_parts_once"), CheckConstraint("qty > 0", name="ck_pantry_parts_qty"))

class Supplier(Base):
    """Who a store buys from. Phone and e-mail are encrypted (crypto_store)."""
    __tablename__ = "store_suppliers"
    id: Mapped[str] = _id("spl"); store_id: Mapped[str] = _store(); name: Mapped[str] = mapped_column(String(80)); person: Mapped[str] = _words(80); phone_enc: Mapped[str | None] = mapped_column(Text, nullable=True); email_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    gstin: Mapped[str] = _words(15); sells: Mapped[list] = _list(); note: Mapped[str] = _words(300); state: Mapped[str] = mapped_column(String(8), default="on"); at: Mapped[int] = _at()

class SupplierPaper(Base):
    """An order to a supplier, goods received, a bill, a payment written down, or a fault. Apart from buyers' orders and from LoopVib's money; nothing is paid here."""
    __tablename__ = "supplier_papers"
    id: Mapped[str] = _id("spp"); store_id: Mapped[str] = _store(); supplier_id: Mapped[str] = mapped_column(ForeignKey("store_suppliers.id"), index=True); kind: Mapped[str] = mapped_column(String(8)); ref_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True); number: Mapped[str] = _words(40)
    lines: Mapped[list] = _list(); amount: Mapped[int | None] = _paise(); state: Mapped[str] = mapped_column(String(8), default="open"); state_at: Mapped[int] = _at(); due_at: Mapped[int | None] = _when(); file_id: Mapped[str | None] = mapped_column(String(200), nullable=True); note: Mapped[str] = _words(600)
    steps: Mapped[list] = _list(); key: Mapped[str] = mapped_column(String(80)); by_id: Mapped[str | None] = _who(); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("store_id", "key", name="uq_supplier_papers_once"), Index("ix_supplier_papers_list", "store_id", "kind", "at"))


# ---------------------------------------------------------------- agreements, and who brought whom
class Agreement(Base):
    """One version of an agreement with a store, a driver, a seller or a partner. A new text is a new row (`before_id`); an accepted one never changes. An uploaded file counts for nothing until the other side accepts it."""
    __tablename__ = "agreements"
    id: Mapped[str] = _id("agr"); kind: Mapped[str] = mapped_column(String(12)); party: Mapped[str] = mapped_column(String(10)); party_id: Mapped[str | None] = mapped_column(String(40), nullable=True); person_id: Mapped[str | None] = _who(); area: Mapped[str] = mapped_column(String(90), default="IN"); title: Mapped[str] = mapped_column(String(120))
    version: Mapped[int] = mapped_column(Integer, default=1); before_id: Mapped[str | None] = mapped_column(String(40), nullable=True); words: Mapped[str] = mapped_column(Text, default=""); file_id: Mapped[str | None] = mapped_column(String(200), nullable=True); print_hash: Mapped[str] = _words(64)      # sha-256 of what was shown
    from_at: Mapped[int | None] = _when(); until_at: Mapped[int | None] = _when(); state: Mapped[str] = mapped_column(String(10), default="draft"); state_at: Mapped[int] = _at(); made_by: Mapped[str | None] = _who(); approved_by: Mapped[str | None] = _who(); approved_at: Mapped[int | None] = _when()
    accepted_by: Mapped[str | None] = _who(); accepted_at: Mapped[int | None] = _when(); told_at: Mapped[int | None] = _when(); steps: Mapped[list] = _list(); at: Mapped[int] = _at()
    __table_args__ = (Index("ix_agreements_party", "party", "party_id", "at"), Index("ix_agreements_until", "until_at", postgresql_where=text("state = 'accepted'")))

class Brought(Base):
    """Who brought whom, once per new person, and what became of it."""
    __tablename__ = "brought"
    id: Mapped[str] = _id("brg"); by_id: Mapped[str | None] = _who(); user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, unique=True); code: Mapped[str] = _words(24); state: Mapped[str] = mapped_column(String(8), default="waiting"); state_at: Mapped[int] = _at(); why: Mapped[str] = _words(200); data: Mapped[dict] = _dict(); at: Mapped[int] = _at()
