"""Lift (owner yes 16 Dec 2026, "OK all, develop now"): go, or send, with people on the way. Every switch OFF. One migration: e7b9d1f3a5c6. Names and shapes: .coord/LIFT_API.md.

The driver is the shop's driver (shop_drivers): one account, one set of papers. Here is only what Lift adds. Paise, whole numbers; None = not set, never 0.
The fare goes from the person to the driver; LoopVib holds none of it. The door, the codes and the number plate are encrypted; only the newest place of a running order is kept."""
from sqlalchemy import BigInteger, Boolean, CheckConstraint, Float, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models_shop import _at, _dict, _id, _list, _paise, _user, _when, _words

VEHICLES = ("bike", "auto", "car")
SERVICES = (*VEHICLES, "way", "parcel")                                  # way: own-way drop, the cost is shared
VEHICLE = ("draft", "waiting", "open", "refused", "paused", "ended")
TRIP = ("open", "going", "done", "cancelled")
ORDER = ("asking", "paying", "booked", "here", "riding", "done", "cancelled", "ended", "not_there")
HOLDS = ("paying", "booked", "here", "riding")                           # a seat and the driver's time belong to it
OVER = ("done", "cancelled", "ended", "not_there")


class LiftVehicle(Base):
    __tablename__ = "lift_vehicles"
    id: Mapped[str] = _id("lve"); user_id: Mapped[str] = _user(); kind: Mapped[str] = mapped_column(String(6)); name: Mapped[str] = _words(60); colour: Mapped[str] = _words(30); seats: Mapped[int] = mapped_column(Integer, default=1)
    plate_enc: Mapped[str | None] = mapped_column(Text, nullable=True); plate_hash: Mapped[str | None] = mapped_column(String(64), nullable=True); photos: Mapped[list] = _list(); helmets: Mapped[int] = mapped_column(Integer, default=0)
    works: Mapped[list] = _list(); per_km: Mapped[int | None] = _paise(); parcel_kg: Mapped[int] = mapped_column(Integer, default=0); state: Mapped[str] = mapped_column(String(8), default="draft"); reason: Mapped[str] = _words(300)
    opened_at: Mapped[int | None] = _when(); decided_by: Mapped[str | None] = mapped_column(String(40), nullable=True); decided_at: Mapped[int | None] = _when(); sent_at: Mapped[int | None] = _when(); at: Mapped[int] = _at()
    __table_args__ = (Index("uq_lift_vehicles_plate", "plate_hash", unique=True, postgresql_where=text("state <> 'ended'"), sqlite_where=text("state <> 'ended'")), Index("ix_lift_vehicles_state", "state", "sent_at"))

class LiftTrip(Base):
    """Own-way drop: "I am going to Erode at 5:30". `free` is the one truth about the seats and can't go below 0 or above `seats`."""
    __tablename__ = "lift_trips"
    id: Mapped[str] = _id("ltr"); driver_id: Mapped[str] = _user(); vehicle_id: Mapped[str] = mapped_column(ForeignKey("lift_vehicles.id")); key: Mapped[str] = mapped_column(String(80)); state: Mapped[str] = mapped_column(String(10), default="open")
    from_name: Mapped[str] = _words(120); from_lat: Mapped[float] = mapped_column(Float); from_lng: Mapped[float] = mapped_column(Float); to_name: Mapped[str] = _words(120); to_lat: Mapped[float] = mapped_column(Float); to_lng: Mapped[float] = mapped_column(Float)
    line: Mapped[list] = _list(); km: Mapped[int] = mapped_column(Integer); leave_at: Mapped[int] = mapped_column(BigInteger); seats: Mapped[int] = mapped_column(Integer); free: Mapped[int] = mapped_column(Integer); per_km: Mapped[int] = mapped_column(BigInteger)
    parcels: Mapped[bool] = mapped_column(Boolean, default=False); women: Mapped[bool] = mapped_column(Boolean, default=False); state_code: Mapped[str | None] = mapped_column(String(4), nullable=True); district: Mapped[str | None] = mapped_column(String(90), nullable=True)
    lat0: Mapped[float] = mapped_column(Float); lat1: Mapped[float] = mapped_column(Float); lng0: Mapped[float] = mapped_column(Float); lng1: Mapped[float] = mapped_column(Float); at: Mapped[int] = _at()      # the box around the line, to find it
    __table_args__ = (UniqueConstraint("driver_id", "key", name="uq_lift_trips_once"), CheckConstraint("free >= 0 AND free <= seats", name="ck_lift_trips_free"), Index("ix_lift_trips_state_leave", "state", "leave_at"), Index("ix_lift_trips_open", "leave_at", postgresql_where=text("state = 'open'")))

class LiftOrder(Base):
    """One lift or one parcel. `steps` is the history line of every change."""
    __tablename__ = "lift_orders"
    id: Mapped[str] = _id("lor"); number: Mapped[str] = mapped_column(String(20), unique=True); person_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True); key: Mapped[str] = mapped_column(String(80))
    service: Mapped[str] = mapped_column(String(8)); state: Mapped[str] = mapped_column(String(10), default="asking"); state_at: Mapped[int] = _at(); driver_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    vehicle_id: Mapped[str | None] = mapped_column(ForeignKey("lift_vehicles.id"), nullable=True); trip_id: Mapped[str | None] = mapped_column(ForeignKey("lift_trips.id"), nullable=True, index=True); seats: Mapped[int] = mapped_column(Integer, default=1)
    from_name: Mapped[str] = _words(120); from_lat: Mapped[float | None] = mapped_column(Float, nullable=True); from_lng: Mapped[float | None] = mapped_column(Float, nullable=True); to_name: Mapped[str] = _words(120); to_lat: Mapped[float | None] = mapped_column(Float, nullable=True); to_lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    exact_enc: Mapped[str | None] = mapped_column(Text, nullable=True); km: Mapped[int] = mapped_column(Integer); far: Mapped[bool] = mapped_column(Boolean, default=False); later_at: Mapped[int | None] = _when(); begin_at: Mapped[int] = mapped_column(BigInteger); end_at: Mapped[int] = mapped_column(BigInteger)
    offer: Mapped[int | None] = _paise(); price: Mapped[int | None] = _paise(); fee: Mapped[int | None] = _paise(); fee_gst: Mapped[int | None] = _paise(); driver_fee: Mapped[int | None] = _paise(); pay_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    women: Mapped[bool] = mapped_column(Boolean, default=False); parcel: Mapped[dict] = _dict(); code_enc: Mapped[str | None] = mapped_column(Text, nullable=True); end_code_enc: Mapped[str | None] = mapped_column(Text, nullable=True); tries: Mapped[int] = mapped_column(Integer, default=0)
    until_at: Mapped[int | None] = _when(); live: Mapped[dict | None] = mapped_column(JSON, nullable=True); steps: Mapped[list] = _list(); why: Mapped[str] = _words(300); state_code: Mapped[str | None] = mapped_column(String(4), nullable=True); district: Mapped[str | None] = mapped_column(String(90), nullable=True); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("person_id", "key", name="uq_lift_orders_once"), Index("ix_lift_orders_person", "person_id", "at"), Index("ix_lift_orders_driver", "driver_id", "state", "begin_at"), Index("ix_lift_orders_until", "until_at", postgresql_where=text("until_at IS NOT NULL")))

class LiftAnswer(Base):
    """One driver asked for one order: rang, yes (with a price), no, or gone (the time ended, or somebody else was chosen)."""
    __tablename__ = "lift_answers"
    id: Mapped[str] = _id("lan"); order_id: Mapped[str] = mapped_column(ForeignKey("lift_orders.id", ondelete="CASCADE")); driver_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE")); vehicle_id: Mapped[str] = mapped_column(ForeignKey("lift_vehicles.id", ondelete="CASCADE"))
    state: Mapped[str] = mapped_column(String(6), default="rang"); price: Mapped[int | None] = _paise(); at: Mapped[int] = _at(); answered_at: Mapped[int | None] = _when()
    __table_args__ = (UniqueConstraint("order_id", "driver_id", name="uq_lift_answers_once"), Index("ix_lift_answers_driver", "driver_id", "state", "at"))

class LiftFee(Base):
    """LoopVib's own fees (vibeloop5). `once` is the key against taking one twice: person:<order>, driver:<order>, open:<vehicle>. A fee that goes back changes its state, the row stays."""
    __tablename__ = "lift_fees"
    id: Mapped[str] = _id("lfe"); once: Mapped[str] = mapped_column(String(80), unique=True); kind: Mapped[str] = mapped_column(String(8)); who_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True); order_id: Mapped[str | None] = mapped_column(ForeignKey("lift_orders.id"), nullable=True, index=True)
    vehicle_id: Mapped[str | None] = mapped_column(ForeignKey("lift_vehicles.id"), nullable=True); amount: Mapped[int] = mapped_column(BigInteger); gst: Mapped[int] = mapped_column(BigInteger, default=0); state: Mapped[str] = mapped_column(String(8), default="due"); ref: Mapped[str] = _words(80); why: Mapped[str] = _words(300)
    at: Mapped[int] = _at(); state_at: Mapped[int] = _at()
    __table_args__ = (CheckConstraint("amount >= 0 AND gst >= 0", name="ck_lift_fees_amount"),)

class LiftTip(Base):
    """Only a note that a thank-you was given. It goes straight to the driver, no fee and no tax line of ours, and it changes nothing else."""
    __tablename__ = "lift_tips"
    id: Mapped[str] = _id("lti"); about: Mapped[str] = mapped_column(String(8)); about_id: Mapped[str] = mapped_column(String(60)); person_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True); driver_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    amount: Mapped[int] = mapped_column(BigInteger); way: Mapped[str] = mapped_column(String(5)); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("about", "about_id", name="uq_lift_tips_once"), CheckConstraint("amount > 0", name="ck_lift_tips_amount"))

class LiftStar(Base):
    __tablename__ = "lift_stars"
    id: Mapped[str] = _id("lst"); order_id: Mapped[str] = mapped_column(ForeignKey("lift_orders.id", ondelete="CASCADE")); by_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True); about_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    stars: Mapped[int] = mapped_column(Integer); words: Mapped[str] = _words(500); at: Mapped[int] = _at()
    __table_args__ = (UniqueConstraint("order_id", "by_id", name="uq_lift_stars_once"), CheckConstraint("stars BETWEEN 1 AND 5", name="ck_lift_stars"))
