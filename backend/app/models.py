import time, uuid
from sqlalchemy import event, text as sql_text, LargeBinary, Index, String, Integer, Float, Boolean, JSON, ForeignKey, Text, UniqueConstraint, BigInteger, text
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .user_json import Clean
def now_ms() -> int: return int(time.time() * 1000)
def nid(p: str) -> str: return f"{p}_{uuid.uuid4().hex[:12]}"

class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("usr"))
    email: Mapped[str] = mapped_column(String(200), index=True)  # not unique: up to 5 accounts per email (v2)
    # AUTH-OTP v2 (#137): E.164 phone, unique across accounts (partial unique index where not null); verified flags per channel.
    phone: Mapped[str | None] = mapped_column(String(16), nullable=True)
    phone_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    short_id: Mapped[str | None] = mapped_column(String(5), nullable=True)   # R138 A: the 5-character public ID (short_id.py); NULL until features.short_id
    # R113 (pii.py): email/phone encrypted at rest + a keyed blind index for exact lookups. Written with every change of email/phone (dual
    # write); read only while security.piiEncrypted is on. The plain columns stay until the owner says otherwise (never dropped by code).
    email_enc: Mapped[str | None] = mapped_column(Text, nullable=True); email_bidx: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    phone_enc: Mapped[str | None] = mapped_column(Text, nullable=True); phone_bidx: Mapped[str | None] = mapped_column(String(64), nullable=True)
    __table_args__ = (Index("uq_users_phone", "phone", unique=True, postgresql_where=text("phone IS NOT NULL")),
                      Index("uq_users_phone_bidx", "phone_bidx", unique=True, postgresql_where=text("phone_bidx IS NOT NULL")),
                      Index("uq_users_short_id", "short_id", unique=True, postgresql_where=text("short_id IS NOT NULL")),
                      Index("ix_users_gone", "id", postgresql_where=text("suspended OR CAST(settings ->> 'deletedAt' AS VARCHAR) IS NOT NULL")),      # leaving.gone_ids(): every list of posts leaves them out
                      Index("ix_users_life_until", "id", postgresql_where=text("CAST((settings -> 'life') ->> 'until' AS VARCHAR) IS NOT NULL")))      # account_life: an account with an end date
    handle: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(300))
    role: Mapped[str] = mapped_column(String(20), default="creator", index=True)  # owner|creator|editor|analyst|viewer|fan
    suspended: Mapped[bool] = mapped_column(Boolean, default=False)
    mfa_required: Mapped[bool] = mapped_column(Boolean, default=False)
    totp_secret: Mapped[str | None] = mapped_column(String(300), nullable=True)  # Fernet-encrypted base32 secret; set = 2FA on
    hue: Mapped[int] = mapped_column(Integer, default=280)
    city: Mapped[str] = mapped_column(String(80), default="")
    bio: Mapped[str] = mapped_column(Text, default="")
    badge: Mapped[bool] = mapped_column(Boolean, default=False)
    settings: Mapped[dict] = mapped_column(Clean("settings"), default=dict)
    social: Mapped[dict] = mapped_column(Clean("social"), default=dict)  # privacy, reactionPack, lessons, reminders, mood
    created_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    # v2 identity
    verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    handle_changed_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    # v4 profiles ("Two Faces") + presence
    avatar_social: Mapped[str | None] = mapped_column(String(200), nullable=True); avatar_chat: Mapped[str | None] = mapped_column(String(200), nullable=True)
    cover: Mapped[str | None] = mapped_column(String(200), nullable=True); state: Mapped[str] = mapped_column(String(10), default="", server_default="")
    pronouns: Mapped[str] = mapped_column(String(30), default="", server_default=""); links: Mapped[list] = mapped_column(JSON, default=list)
    last_seen_visible: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true"); last_seen_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    profile: Mapped[dict] = mapped_column(JSON, default=dict)  # chat_bio, hidden, who_can_message, ghost_hours, focus_social_muted, social_private, chat_read_receipts, mood

class Loop(Base):
    __tablename__ = "loops"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("loop"))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(200)); template: Mapped[str] = mapped_column(String(60))
    size_limit: Mapped[int] = mapped_column(Integer, default=20); min_score: Mapped[int] = mapped_column(Integer, default=70)
    window_hours: Mapped[int] = mapped_column(Integer, default=24); status: Mapped[str] = mapped_column(String(20), default="testing")
    opened_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    drafts: Mapped[list] = mapped_column(JSON, default=list); members: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[list] = mapped_column(JSON, default=list); dna: Mapped[dict] = mapped_column(JSON, default=dict)
    invite: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    silent: Mapped[bool] = mapped_column(Boolean, default=False); paid_only: Mapped[bool] = mapped_column(Boolean, default=False)
    fail_reason: Mapped[str | None] = mapped_column(Text, nullable=True); demo: Mapped[bool] = mapped_column(Boolean, default=False)

class Reaction(Base):
    __tablename__ = "reactions"
    __table_args__ = (UniqueConstraint("loop_id", "member_id", "version"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("r"))
    loop_id: Mapped[str] = mapped_column(ForeignKey("loops.id"), index=True)
    member_id: Mapped[str] = mapped_column(String(40)); version: Mapped[str] = mapped_column(String(1))
    kind: Mapped[str] = mapped_column(String(10)); text: Mapped[str] = mapped_column(Text, default="")
    anonymous: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class ApprovalToken(Base):
    __tablename__ = "approval_tokens"
    jti: Mapped[str] = mapped_column(String(60), primary_key=True)
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id")); action: Mapped[str] = mapped_column(String(20))
    payload_hash: Mapped[str] = mapped_column(String(80)); expires_at: Mapped[int] = mapped_column(BigInteger)
    used_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

class Publish(Base):
    __tablename__ = "publishes"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("pub"))
    loop_id: Mapped[str] = mapped_column(ForeignKey("loops.id"), index=True); visibility: Mapped[str] = mapped_column(String(20))
    approver: Mapped[str] = mapped_column(String(60)); token_id: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(20), default="released"); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class Txn(Base):
    __tablename__ = "txns"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("t"))
    creator_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True); kind: Mapped[str] = mapped_column(String(20))
    from_name: Mapped[str] = mapped_column(String(120)); gross: Mapped[float] = mapped_column(Float); fee: Mapped[float] = mapped_column(Float)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms); demo: Mapped[bool] = mapped_column(Boolean, default=False)

class Payout(Base):
    __tablename__ = "payouts"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("po"))
    creator_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    amount_paise: Mapped[int] = mapped_column(BigInteger)      # integer paise (b4d6f8a0c2e4); queries use this column
    @property
    def amount(self) -> float:
        """Rupees, for display and the API (unchanged shape). Read-only meaning: set it and it is stored as paise, half-up."""
        return (self.amount_paise or 0) / 100
    @amount.setter
    def amount(self, rupees) -> None:
        from decimal import Decimal, ROUND_HALF_UP
        self.amount_paise = int((Decimal(str(rupees)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    status: Mapped[str] = mapped_column(String(20), default="pending_review"); token_id: Mapped[str] = mapped_column(String(60))
    reviewed_by: Mapped[str | None] = mapped_column(String(60), nullable=True); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (Index("ix_payouts_status_at", "status", "at"),)      # what waits for staff

class Notice(Base):
    __tablename__ = "notices"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("n"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True); kind: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200)); body: Mapped[str] = mapped_column(Text, default="")
    route: Mapped[str | None] = mapped_column(String(40), nullable=True); params: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    read: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (Index("ix_notices_user_read", "user_id", "read"), Index("ix_notices_user_at", "user_id", "at"))
    module: Mapped[str] = mapped_column(String(10), default="social", server_default="social")  # social|chat

class Audit(Base):
    """Append-only: the API exposes no update or delete for this table."""
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
    actor: Mapped[str] = mapped_column(String(120), index=True); action: Mapped[str] = mapped_column(String(80), index=True); detail: Mapped[str] = mapped_column(Text, default="")
    more: Mapped[dict | None] = mapped_column(JSON, nullable=True)      # 27 Dec: {role, before, after, ref, approval, request} of a sensitive change; never a secret or a person's data

# ENT-01: the database itself refuses UPDATE / DELETE / TRUNCATE on audit_log (migration b3e5a7c9d1f2 installs the same
# triggers on real databases; this hook covers create_all, e.g. tests). Dropping the table (test resets) is unaffected.
AUDIT_LOCK_SQL = [
    "CREATE OR REPLACE FUNCTION audit_log_append_only() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'audit_log is append-only'; END $$",
    "DROP TRIGGER IF EXISTS audit_log_no_change ON audit_log",
    "CREATE TRIGGER audit_log_no_change BEFORE UPDATE OR DELETE ON audit_log FOR EACH ROW EXECUTE FUNCTION audit_log_append_only()",
    "DROP TRIGGER IF EXISTS audit_log_no_truncate ON audit_log",
    "CREATE TRIGGER audit_log_no_truncate BEFORE TRUNCATE ON audit_log FOR EACH STATEMENT EXECUTE FUNCTION audit_log_append_only()",
]
from sqlalchemy import event as _event, DDL as _DDL  # noqa: E402
for _sql in AUDIT_LOCK_SQL: _event.listen(Audit.__table__, "after_create", _DDL(_sql).execute_if(dialect="postgresql"))

class Asset(Base):
    __tablename__ = "assets"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("a"))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True); title: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(20)); hue: Mapped[int] = mapped_column(Integer, default=200)
    synthetic: Mapped[bool] = mapped_column(Boolean, default=False); core_identity: Mapped[bool] = mapped_column(Boolean, default=False)
    versions: Mapped[list] = mapped_column(JSON, default=list)

class Insight(Base):
    __tablename__ = "insights"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("i"))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True); text: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(200), default=""); corrected: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

class Post(Base):
    __tablename__ = "posts"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("p"))
    synthetic: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))   # AI-made label (ai_label.py)
    likes_off: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))   # R44: the author turned likes off
    comments_off: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    author_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True); kind: Mapped[str] = mapped_column(String(20))
    # scale (vl9 12 Dec): Mood / Interests feeds filter lower(mood|interest) and page newest first; without these a rare tag walked every post
    __table_args__ = (Index("ix_posts_author_at", "author_id", "at"), Index("ix_posts_lang_at", "lang", "at"),
                      Index("ix_posts_mood_at", text("lower(mood)"), "at"), Index("ix_posts_interest_at", text("lower(interest)"), "at"))
    text: Mapped[str] = mapped_column(Text); hue: Mapped[int] = mapped_column(Integer, default=200); mood: Mapped[str] = mapped_column(String(30), default="Happy")
    interest: Mapped[str] = mapped_column(String(30), default="Life"); place: Mapped[str | None] = mapped_column(String(120), nullable=True)
    bg: Mapped[str | None] = mapped_column(String(20), nullable=True); slides: Mapped[int | None] = mapped_column(Integer, nullable=True)
    shares: Mapped[int] = mapped_column(Integer, default=0); views: Mapped[int] = mapped_column(Integer, default=0)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
    seed_reactions: Mapped[dict] = mapped_column(JSON, default=dict)  # demo baseline counts, labelled demo in UI
    # creation studio: uploaded media, lens overlay, location tag, #tags/@mentions, collab partner, sound tag, audience
    media_url: Mapped[str | None] = mapped_column(String(200), nullable=True); lens: Mapped[str | None] = mapped_column(String(20), nullable=True)
    canvas: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # Canvas post layers: {audio:{url,durationSec,title}, caption:{text,color,y}, photos:[{rotate,flip,crop}], stickers:[…], drawing:[…]}
    lat: Mapped[float | None] = mapped_column(Float, nullable=True); lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    tags: Mapped[list] = mapped_column(JSON, default=list); collab: Mapped[str | None] = mapped_column(String(60), nullable=True)
    sound: Mapped[str | None] = mapped_column(String(80), nullable=True); audience: Mapped[str] = mapped_column(String(12), default="public")
    # v3 video: media kind of the attached upload + validated edit metadata {trimStart, trimEnd, speed, captions[]}
    media_kind: Mapped[str | None] = mapped_column(String(10), nullable=True); edit: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # v4: Mini Vote poll {q, options:[{text,votes}], voters:{uid: idx}} + Pin 3
    poll: Mapped[dict | None] = mapped_column(JSON, nullable=True); pinned_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    # multi-photo posts: ordered [{url, kind}] of the author's uploads; scheduled posts: publish_at set until published (hidden from others)
    media: Mapped[list | None] = mapped_column(JSON, nullable=True); publish_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    lang: Mapped[str | None] = mapped_column(String(8), nullable=True)   # L1151 Language Pulse: the text's script at create time (language_pulse.detect); older posts None

class PostReaction(Base):
    __tablename__ = "post_reactions"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True); post_id: Mapped[str] = mapped_column(ForeignKey("posts.id"), primary_key=True)
    key: Mapped[str] = mapped_column(String(10)); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, server_default="0")
    __table_args__ = (Index("ix_post_reactions_user_at", "user_id", "at"),)

class Comment(Base):
    __tablename__ = "comments"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("cm"))
    post_id: Mapped[str] = mapped_column(ForeignKey("posts.id"), index=True); by: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    text: Mapped[str] = mapped_column(Text); held: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    reply_to: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True); liked_by: Mapped[list] = mapped_column(JSON, default=list)
    edited_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); pinned: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    media_url: Mapped[str | None] = mapped_column(String(200), nullable=True); moji: Mapped[int | None] = mapped_column(Integer, nullable=True)  # Rich Replies
    __table_args__ = (Index("ix_comments_post_at", "post_id", "at"),)

class Edge(Base):
    """follow | save | block | restrict | join(tribe) | remind(live)"""
    __tablename__ = "edges"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(12), primary_key=True); target: Mapped[str] = mapped_column(String(40), primary_key=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (Index("ix_edges_kind_target", "kind", "target"),)  # follower counts / "who follows X"

class Chat(Base):
    __tablename__ = "chats"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("c"))
    title: Mapped[str] = mapped_column(String(200)); group: Mapped[bool] = mapped_column(Boolean, default=False)
    members: Mapped[list] = mapped_column(JSON, default=list)  # user ids
    state: Mapped[dict] = mapped_column(JSON, default=dict)    # {userId: {pinned, muted, request}}

class Message(Base):
    __tablename__ = "messages"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("m"))
    chat_id: Mapped[str] = mapped_column(ForeignKey("chats.id"), index=True); sender: Mapped[str] = mapped_column(String(40))
    text: Mapped[str] = mapped_column(Text); react: Mapped[int | None] = mapped_column(Integer, nullable=True); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (Index("ix_messages_chat_at", "chat_id", "at"),)

class Spark(Base):
    __tablename__ = "sparks"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("s"))
    author_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True); hue: Mapped[int] = mapped_column(Integer); text: Mapped[str] = mapped_column(Text)
    poll: Mapped[dict | None] = mapped_column(JSON, nullable=True); close: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
    lens: Mapped[str | None] = mapped_column(String(20), nullable=True); media_url: Mapped[str | None] = mapped_column(String(200), nullable=True)
    place: Mapped[str | None] = mapped_column(String(120), nullable=True); expires_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    chain_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)  # Blink Chains: root Blink id this frame belongs to
    chain_open: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")  # root only: friends may add frames
    # Who the author chose (blink_rule.py): include_ids = only these people; hide_from = never these. NULL = no choice. none_as_null: a missing choice is SQL NULL, never a JSON null.
    include_ids: Mapped[list | None] = mapped_column(JSON(none_as_null=True), nullable=True); hide_from: Mapped[list | None] = mapped_column(JSON(none_as_null=True), nullable=True)

    @property
    def audience(self) -> str:
        """Read-only, not a column: everyone | close | custom, worked out from close + include_ids (for older readers such as blink_audience.py)."""
        return "custom" if self.include_ids is not None else "close" if self.close else "everyone"

class MediaFile(Base):
    __tablename__ = "media_files"
    id: Mapped[str] = mapped_column(String(40), primary_key=True); owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    mime: Mapped[str] = mapped_column(String(100)); size: Mapped[int] = mapped_column(BigInteger); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
    # True once used in public content (post, story, avatar, product…). A file shared only in chats (MediaGrant rows) is private.
    public: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    kind: Mapped[str] = mapped_column(String(10), default="image", server_default="image")  # image|video|audio|file
    view_once: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")  # v6 snap media: owner or 60 s signed link only
    name: Mapped[str | None] = mapped_column(String(200), nullable=True); duration_sec: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Trust & safety: clean | pending (held until scanned / reviewed) | blocked. Only owner + staff can open non-clean media.
    scan_status: Mapped[str] = mapped_column(String(10), default="clean", server_default="clean", index=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    scan_note: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Piece two: who a PUBLIC file is for, from where it is used (media_scope). everyone | audience | none; NULL counts as audience until computed (fails closed).
    scope: Mapped[str | None] = mapped_column(String(10), nullable=True)

class MediaUse(Base):
    """Where a file is used live: (file, place, ref). audience: everyone | audience. Kept by media_scope's listeners in the same transaction as the content."""
    __tablename__ = "media_uses"
    media_id: Mapped[str] = mapped_column(String(40), primary_key=True); place: Mapped[str] = mapped_column(String(20), primary_key=True)
    ref_id: Mapped[str] = mapped_column(String(40), primary_key=True); audience: Mapped[str] = mapped_column(String(10)); owner_id: Mapped[str] = mapped_column(String(40), index=True)

class Tribe(Base):
    __tablename__ = "tribes"
    id: Mapped[str] = mapped_column(String(40), primary_key=True); name: Mapped[str] = mapped_column(String(120)); kind: Mapped[str] = mapped_column(String(30))
    members: Mapped[int] = mapped_column(Integer, default=0); hue: Mapped[int] = mapped_column(Integer); desc: Mapped[str] = mapped_column(Text)

class LiveEvent(Base):
    __tablename__ = "live_events"
    id: Mapped[str] = mapped_column(String(40), primary_key=True); author_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(200)); at: Mapped[int] = mapped_column(BigInteger); hue: Mapped[int] = mapped_column(Integer)
    # #97 Glow Live: set when a broadcast actually starts (scheduled-only rows keep room = None)
    room: Mapped[str | None] = mapped_column(String(60), nullable=True); status: Mapped[str] = mapped_column(String(10), default="scheduled", index=True)
    audience: Mapped[str] = mapped_column(String(10), default="everyone"); started_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    ended_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); peak_viewers: Mapped[int] = mapped_column(Integer, default=0)

class Report(Base):
    __tablename__ = "reports"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("rp"))
    reporter_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True); target: Mapped[str] = mapped_column(String(80)); reason: Mapped[str] = mapped_column(String(120))
    reason_code: Mapped[str | None] = mapped_column(String(20), nullable=True); status: Mapped[str] = mapped_column(String(20), default="open", index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
    __table_args__ = (Index("ix_reports_target", "target"),)      # who reported this ad, post or person

class PrivacyRequest(Base):
    __tablename__ = "privacy_requests"
    __table_args__ = (Index("ix_privacy_requests_kind_status", "kind", "status"),)   # pending-deletion lookup (migration a1d3f5b7c9e2)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("dsr"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True); kind: Mapped[str] = mapped_column(String(10))  # access|deletion
    status: Mapped[str] = mapped_column(String(20), default="pending"); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class KV(Base):
    """Platform settings, feature flags, kill switches, role matrix."""
    __tablename__ = "kv"
    ns: Mapped[str] = mapped_column(String(20), primary_key=True); key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)

class FeatureUse(Base):
    """#54 adoption: one row per person, switch-gated feature and India day on which a server check of that switch let them through.
    Only the fact of use: no content, no counts per person. Old days are dropped after 35 days (pulse.adoption_sweep)."""
    __tablename__ = "feature_use"
    __table_args__ = (Index("ix_feature_use_flag_day", "flag", "day"),)
    day: Mapped[str] = mapped_column(String(10), primary_key=True); flag: Mapped[str] = mapped_column(String(60), primary_key=True)
    user_id: Mapped[str] = mapped_column(String, primary_key=True)

class Announcement(Base):
    __tablename__ = "announcements"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("an"))
    title: Mapped[str] = mapped_column(String(200)); body: Mapped[str] = mapped_column(Text); audience: Mapped[str] = mapped_column(String(30))
    by: Mapped[str] = mapped_column(String(120)); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


# ======================= v2: identity + chat module =======================
class OtpRequest(Base):
    """One row per OTP request. code_hash is HMAC-SHA256 (never the code). Unknown identifiers get a row with no user and no code."""
    __tablename__ = "otp_requests"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("otp"))
    user_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    identifier: Mapped[str] = mapped_column(String(200)); ip: Mapped[str] = mapped_column(String(64), default="")
    code_hash: Mapped[str | None] = mapped_column(String(80), nullable=True)
    expires_at: Mapped[int] = mapped_column(BigInteger, default=0); attempts: Mapped[int] = mapped_column(Integer, default=0)
    used_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); verified: Mapped[bool] = mapped_column(Boolean, default=False)
    # AUTH-OTP v2: which channel carried the code, what it is for, and the address it went to (change flows send to a NEW address)
    channel: Mapped[str] = mapped_column(String(8), default="email", server_default="email")
    purpose: Mapped[str] = mapped_column(String(16), default="login", server_default="login")
    target: Mapped[str | None] = mapped_column(String(200), nullable=True)
    rate_limited: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
    __table_args__ = (Index("ix_otp_requests_identifier", "identifier", "expires_at"),)      # the last code of a number or e-mail, asked several times for each sign-up

class HandleChange(Base):
    __tablename__ = "handle_changes"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("hc"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    old: Mapped[str] = mapped_column(String(60), index=True); new: Mapped[str] = mapped_column(String(60)); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class Friend(Base):
    """Directional row per side of a friendship (close/bestie are per-side labels)."""
    __tablename__ = "friends"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    friend_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)  # reverse lookups
    close: Mapped[bool] = mapped_column(Boolean, default=False); bestie: Mapped[bool] = mapped_column(Boolean, default=False)
    since: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    # v4 Friend Flame: day numbers (UTC days since epoch); flame mirrored on both sides
    flame: Mapped[int] = mapped_column(Integer, default=0, server_default="0"); flame_day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_msg_day: Mapped[int | None] = mapped_column(Integer, nullable=True)

class FriendRequest(Base):
    __tablename__ = "friend_requests"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("fr"))
    from_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True); to_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(12), default="pending"); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class Conv(Base):
    __tablename__ = "convs"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("cv"))
    title: Mapped[str] = mapped_column(String(120), default=""); group: Mapped[bool] = mapped_column(Boolean, default=False)
    members: Mapped[list] = mapped_column(JSON, default=list)
    state: Mapped[dict] = mapped_column(JSON, default=dict)  # {userId: {folder, muted, pinned, locked, theme, request, lastRead}}
    fade_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_by: Mapped[str] = mapped_column(String(40), default=""); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    last_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)   # R104: newest delivered message (inbox order and paging); None = never since
    module: Mapped[str] = mapped_column(String(8), default="hush", server_default="hush")          # R44: where it was started (badge)
    pair_key: Mapped[str | None] = mapped_column(String(90), nullable=True)           # R44: the one 1:1 chat of two people
    visibility: Mapped[str] = mapped_column(String(10), default="private", server_default="private")  # R44 public groups
    category: Mapped[str | None] = mapped_column(String(30), nullable=True)
    __table_args__ = (Index("uq_convs_pair_key", "pair_key", unique=True), Index("ix_convs_public_groups", "visibility", "category"))

class ChatMsg(Base):
    __tablename__ = "chat_messages"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("cm"))
    conv_id: Mapped[str] = mapped_column(ForeignKey("convs.id"), index=True); sender: Mapped[str] = mapped_column(String(40))
    kind: Mapped[str] = mapped_column(String(12), default="text"); text: Mapped[str] = mapped_column(Text, default="")
    reply_to: Mapped[str | None] = mapped_column(String(40), nullable=True)
    reactions: Mapped[list] = mapped_column(JSON, default=list); starred_by: Mapped[list] = mapped_column(JSON, default=list)
    pinned: Mapped[bool] = mapped_column(Boolean, default=False); edited: Mapped[bool] = mapped_column(Boolean, default=False)
    deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
    expires_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); send_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    poll: Mapped[dict | None] = mapped_column(JSON, nullable=True); ref: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    opened_by: Mapped[list] = mapped_column(JSON, default=list)
    attachment: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # v4 kind=file {url,name,size,mime,kind}
    enc: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # v6 E2EE {v,nonce,box,senderKey} — opaque, never logged
    # P02/P18: {"fwd": how often it was passed on (a count, never by whom), "hist": the last 5 earlier texts [{t, at}]}; goes with the text (_no_meta)
    meta: Mapped[dict | None] = mapped_column(JSON(none_as_null=True), nullable=True)
    thread_root: Mapped[str | None] = mapped_column(String(40), nullable=True)   # R164 threads: the message this reply belongs under (groupThreads)
    topic: Mapped[str | None] = mapped_column(String(24), nullable=True)         # R164 topics inside one group (groupTopics)
    __table_args__ = (Index("ix_chat_messages_conv_at", "conv_id", "at"), Index("ix_chat_messages_meta_sender", "sender", postgresql_where=sql_text("meta IS NOT NULL")))

@event.listens_for(ChatMsg.deleted, "set")
def _no_meta(m, value, old, initiator):
    """Whoever takes a message away (its writer, a group admin, staff) takes its earlier texts too."""
    if value: m.meta = None

class Status(Base):
    __tablename__ = "statuses"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("st"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10)); text: Mapped[str] = mapped_column(String(300), default="")
    moji: Mapped[int | None] = mapped_column(Integer, nullable=True); bg: Mapped[str | None] = mapped_column(String(20), nullable=True)
    audience: Mapped[str] = mapped_column(String(10), default="friends"); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
    media: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # photo/video Moods: {url, kind, mime, durationSec}
    # Mood Circle: audience "selected" shows only to audience_ids; hide_ids never see it, whatever the audience.
    audience_ids: Mapped[list | None] = mapped_column(JSON, nullable=True); hide_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)

class MoodMute(Base):
    """I don't want to see `muted_id`'s Moods (they aren't told)."""
    __tablename__ = "mood_mutes"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    muted_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class StatusView(Base):
    """Who saw a Mood, and the VibeMoji they reacted with (one row per viewer)."""
    __tablename__ = "status_views"
    status_id: Mapped[str] = mapped_column(ForeignKey("statuses.id", ondelete="CASCADE"), primary_key=True)
    viewer_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms); moji: Mapped[int | None] = mapped_column(Integer, nullable=True)

class Echo(Base):
    """A 10-second voice reaction on a post."""
    __tablename__ = "echoes"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("ec"))
    post_id: Mapped[str] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), index=True); by: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    url: Mapped[str] = mapped_column(String(200)); duration_sec: Mapped[int] = mapped_column(Integer, default=0); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class TownBan(Base):
    __tablename__ = "town_bans"
    town_id: Mapped[str] = mapped_column(ForeignKey("towns.id"), primary_key=True); user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    by: Mapped[str] = mapped_column(String(40)); reason: Mapped[str] = mapped_column(String(200), default=""); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class Town(Base):
    __tablename__ = "towns"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("town"))
    name: Mapped[str] = mapped_column(String(80)); open: Mapped[bool] = mapped_column(Boolean, default=True)
    hue: Mapped[int] = mapped_column(Integer, default=200); about: Mapped[str] = mapped_column(String(500), default="")
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True); invite_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    suspended: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    # Hood Watch: house rules members accept on joining; approval = joining an open Hood needs a moderator's OK.
    rules: Mapped[str | None] = mapped_column(Text, nullable=True); approval: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

class TownJoinRequest(Base):
    __tablename__ = "town_join_requests"
    town_id: Mapped[str] = mapped_column(ForeignKey("towns.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    note: Mapped[str] = mapped_column(String(200), default=""); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class TownMember(Base):
    __tablename__ = "town_members"
    town_id: Mapped[str] = mapped_column(ForeignKey("towns.id"), primary_key=True); user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)
    role: Mapped[str] = mapped_column(String(12), default="member"); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class TownChannel(Base):
    __tablename__ = "town_channels"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("ch"))
    town_id: Mapped[str] = mapped_column(ForeignKey("towns.id"), index=True); name: Mapped[str] = mapped_column(String(40))

class TownMessage(Base):
    __tablename__ = "town_messages"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("tm"))
    channel_id: Mapped[str] = mapped_column(ForeignKey("town_channels.id"), index=True); sender: Mapped[str] = mapped_column(String(40))
    text: Mapped[str] = mapped_column(Text); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (Index("ix_town_messages_channel_at", "channel_id", "at"),)

class TownBoard(Base):
    __tablename__ = "town_board"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("tb"))
    town_id: Mapped[str] = mapped_column(ForeignKey("towns.id"), index=True); text: Mapped[str] = mapped_column(String(1000))
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


# ======================= v3: money (admin-switchable), store, ads =======================
class Plan(Base):
    """Subscription plan. prices = {ISO2: minor units}; currency per country comes from the country-pricing table."""
    __tablename__ = "plans"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("plan"))
    name: Mapped[str] = mapped_column(String(80)); perks: Mapped[list] = mapped_column(JSON, default=list)
    period: Mapped[str] = mapped_column(String(10), default="month"); prices: Mapped[dict] = mapped_column(JSON, default=dict)
    active: Mapped[bool] = mapped_column(Boolean, default=True); demo: Mapped[bool] = mapped_column(Boolean, default=False)
    sort: Mapped[int] = mapped_column(Integer, default=0); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class Product(Base):
    __tablename__ = "store_products"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("prd"))
    creator_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(120)); desc: Mapped[str] = mapped_column(Text, default="")
    price: Mapped[int] = mapped_column(Integer, default=0); currency: Mapped[str] = mapped_column(String(3), default="INR")  # minor units
    media_url: Mapped[str | None] = mapped_column(String(200), nullable=True); kind: Mapped[str] = mapped_column(String(10), default="digital")
    stock: Mapped[int | None] = mapped_column(Integer, nullable=True); active: Mapped[bool] = mapped_column(Boolean, default=True)
    demo: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    # HGV2-23: public sample (anyone) vs the paid file (owners only); when the creator declared the rights to sell it
    preview_url: Mapped[str | None] = mapped_column(String(200), nullable=True); rights_declared_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

class Order(Base):
    """A payment intent. Only a verified provider webhook moves status to paid (and records the platform fee)."""
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("ord"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(12))  # subscription|product|tip
    ref_id: Mapped[str] = mapped_column(String(40)); creator_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    amount: Mapped[int] = mapped_column(Integer); currency: Mapped[str] = mapped_column(String(3), default="INR")
    provider: Mapped[str] = mapped_column(String(12)); provider_ref: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    pay_url: Mapped[str | None] = mapped_column(String(300), nullable=True); test_mode: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(12), default="created"); fee: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str] = mapped_column(String(200), default=""); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
    paid_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    __table_args__ = (Index("ix_orders_ref", "ref_id"),      # the payments of one thing
                      Index("ix_orders_open_at", "at", postgresql_where=text("status IN ('created', 'creating', 'unknown')")))      # still open: asked by the sweep each minute

class Subscription(Base):
    __tablename__ = "subscriptions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("sub"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True); plan_id: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(12), default="active"); renews_at: Mapped[int] = mapped_column(BigInteger)
    order_id: Mapped[str] = mapped_column(String(40)); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    price: Mapped[int | None] = mapped_column(BigInteger, nullable=True)      # 27 Dec: what was agreed for a renewal, in paise; None: the plan's own price

class Ad(Base):
    """Admin-created ads only; always shown labelled \"Sponsored\"."""
    __tablename__ = "ads"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("ad"))
    title: Mapped[str] = mapped_column(String(80)); body: Mapped[str] = mapped_column(String(200), default="")
    cta: Mapped[str] = mapped_column(String(30), default="Learn more"); url: Mapped[str] = mapped_column(String(300))
    sponsor: Mapped[str] = mapped_column(String(80)); places: Mapped[list] = mapped_column(JSON, default=list)
    active: Mapped[bool] = mapped_column(Boolean, default=True); demo: Mapped[bool] = mapped_column(Boolean, default=False)
    impressions: Mapped[int] = mapped_column(Integer, default=0); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


# ======================= v4: uploads, promos, collections =======================
class UploadSession(Base):
    """Resumable upload (≤1 GB). Bytes go to media/uploads/<id>.part until complete."""
    __tablename__ = "upload_sessions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("up"))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    filename: Mapped[str] = mapped_column(String(200)); ext: Mapped[str] = mapped_column(String(10)); mime: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(10)); size: Mapped[int] = mapped_column(BigInteger); received: Mapped[int] = mapped_column(BigInteger, default=0)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True); duration_sec: Mapped[float | None] = mapped_column(Float, nullable=True)
    done: Mapped[bool] = mapped_column(Boolean, default=False); media_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class Promo(Base):
    """Our own brand promotions (admin controlled), labelled "From LoopVib"."""
    __tablename__ = "promos"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("promo"))
    title: Mapped[str] = mapped_column(String(120)); body: Mapped[str] = mapped_column(String(500), default="")
    kind: Mapped[str] = mapped_column(String(10), default="card"); media_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    url: Mapped[str | None] = mapped_column(String(300), nullable=True); cta: Mapped[str | None] = mapped_column(String(30), nullable=True)
    placement: Mapped[list] = mapped_column(JSON, default=list); target: Mapped[dict] = mapped_column(JSON, default=dict)
    start_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); end_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True); priority: Mapped[int] = mapped_column(Integer, default=0)
    by: Mapped[str] = mapped_column(String(120), default=""); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class Collection(Base):
    """Save Stack: named collections of posts."""
    __tablename__ = "collections"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("col"))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True); name: Mapped[str] = mapped_column(String(60))
    items: Mapped[list] = mapped_column(JSON, default=list); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


# ======================= v5: content hub (CMS), reviews, Speak Up =======================
class Page(Base):
    """Admin-managed content page. body = plain text with simple markdown. items: faq [{q,a}] | links [{label,url,platform}] | contacts [{label,value,type}]."""
    __tablename__ = "pages"
    slug: Mapped[str] = mapped_column(String(60), primary_key=True)
    module: Mapped[str] = mapped_column(String(8), default="both")  # glow|hush|both
    kind: Mapped[str] = mapped_column(String(8), default="page")  # page|faq|blog|news|guide|links
    title: Mapped[str] = mapped_column(String(160)); summary: Mapped[str] = mapped_column(String(400), default="")
    body: Mapped[str] = mapped_column(Text, default=""); cover_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    items_kind: Mapped[str | None] = mapped_column(String(10), nullable=True); items: Mapped[list] = mapped_column(JSON, default=list)
    published: Mapped[bool] = mapped_column(Boolean, default=False); order: Mapped[int] = mapped_column(Integer, default=0)
    version: Mapped[int] = mapped_column(Integer, default=1); updated_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    updated_by: Mapped[str] = mapped_column(String(120), default=""); created_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class PageVersion(Base):
    """Immutable snapshot of a page at each version (history + restore)."""
    __tablename__ = "page_versions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(60), index=True); version: Mapped[int] = mapped_column(Integer)
    snapshot: Mapped[dict] = mapped_column(JSON); by: Mapped[str] = mapped_column(String(120), default=""); note: Mapped[str] = mapped_column(String(200), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (UniqueConstraint("slug", "version", name="uq_page_version"),)

class Review(Base):
    """type vouch (target = user id) | product (Real Talk, target = product id). One per (type, author, target)."""
    __tablename__ = "reviews"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("rv"))
    type: Mapped[str] = mapped_column(String(8)); author_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    target_id: Mapped[str] = mapped_column(String(40), index=True); rating: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text, default=""); context: Mapped[str | None] = mapped_column(String(10), nullable=True)
    verified_purchase: Mapped[bool] = mapped_column(Boolean, default=False); status: Mapped[str] = mapped_column(String(8), default="visible")
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms); updated_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (UniqueConstraint("type", "author_id", "target_id", name="uq_review_once"),)

class Ticket(Base):
    """Speak Up report/ticket. priority urgent|high|normal; status open|reviewing|actioned|closed."""
    __tablename__ = "speakup_tickets"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("su"))
    code: Mapped[str] = mapped_column(String(12), unique=True); reporter_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    category: Mapped[str] = mapped_column(String(16)); target_type: Mapped[str] = mapped_column(String(10), default="none")
    target_id: Mapped[str | None] = mapped_column(String(60), nullable=True); details: Mapped[str] = mapped_column(Text, default="")
    evidence: Mapped[list] = mapped_column(JSON, default=list); priority: Mapped[str] = mapped_column(String(8), default="normal", index=True)
    status: Mapped[str] = mapped_column(String(10), default="open", index=True); history: Mapped[list] = mapped_column(JSON, default=list)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True); updated_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class StoreClaim(Base):
    """A free Stash product claimed by a user (no payment order) — lets free claimers write Real Talk."""
    __tablename__ = "store_claims"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True); product_id: Mapped[str] = mapped_column(String(40), primary_key=True, index=True)
    creator_id: Mapped[str] = mapped_column(String(40), index=True); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


# ======================= hardening: webhook replay protection, private chat media, membership indexes =======================
class WebhookEvent(Base):
    """Processed provider webhook events (replay protection). event_id = provider event id, else sha256 of the signed payload."""
    __tablename__ = "webhook_events"
    provider: Mapped[str] = mapped_column(String(12), primary_key=True); event_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class MediaGrant(Base):
    """A media file shared into a conversation. Files with grants (and not public) are served only to that conv's members."""
    __tablename__ = "media_grants"
    media_id: Mapped[str] = mapped_column(ForeignKey("media_files.id"), primary_key=True); conv_id: Mapped[str] = mapped_column(ForeignKey("convs.id"), primary_key=True, index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

# ---------- v6 realtime parity ----------
class MessageReceipt(Base):
    __tablename__ = "message_receipts"
    message_id: Mapped[str] = mapped_column(ForeignKey("chat_messages.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    delivered_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); read_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

class Call(Base):
    __tablename__ = "calls"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("call"))
    caller_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True); callee_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    media: Mapped[str] = mapped_column(String(8)); status: Mapped[str] = mapped_column(String(10), default="ringing", index=True)
    started_at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
    answered_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); ended_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

class PushToken(Base):
    __tablename__ = "push_tokens"
    token: Mapped[str] = mapped_column(String(300), primary_key=True); user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    platform: Mapped[str] = mapped_column(String(10)); provider: Mapped[str] = mapped_column(String(10)); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    session_id: Mapped[str | None] = mapped_column(String(40), nullable=True)   # the sign-in that registered it (session_end.py)

class PushSend(Base):
    __tablename__ = "push_sends"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(40), index=True); kind: Mapped[str] = mapped_column(String(20)); provider: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(10))  # sent|failed|skipped
    error: Mapped[str] = mapped_column(String(300), default=""); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class DeviceKey(Base):
    __tablename__ = "device_keys"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True); device_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    public_key: Mapped[str] = mapped_column(String(64)); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class SparkView(Base):
    __tablename__ = "spark_views"
    spark_id: Mapped[str] = mapped_column(ForeignKey("sparks.id", ondelete="CASCADE"), primary_key=True)
    viewer_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class FollowRequest(Base):
    __tablename__ = "follow_requests"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("flr"))
    from_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True); to_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(10), default="pending"); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

# Membership lookups on JSON member lists: GIN index on members::jsonb so `members @> '["uid"]'` is an index scan (Postgres).
from sqlalchemy import cast
from sqlalchemy.dialects.postgresql import JSONB
Index("ix_convs_members_gin", cast(Conv.members, JSONB), postgresql_using="gin")
Index("ix_chats_members_gin", cast(Chat.members, JSONB), postgresql_using="gin")
Index("ix_loops_members_gin", cast(Loop.members, JSONB), postgresql_using="gin")      # /bootstrap: the Loops a person joined

# R104 scale (vibeloop2; migration d5e7a9c1b3f4): trigram indexes for search. Expression indexes, so they are written as DDL here too
# (create_all builds test databases); Alembic's compare skips expression indexes. Skipped quietly where pg_trgm is missing.
from sqlalchemy import event, DDL
def _trgm(table, name: str, expr: str):
    event.listen(table, "after_create", DDL(
        f"DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm') THEN CREATE INDEX IF NOT EXISTS {name} ON {table.name} USING gin ({expr} gin_trgm_ops); END IF; END $$;"
    ).execute_if(dialect="postgresql"))
_trgm(User.__table__, "ix_users_handle_trgm", "lower(handle)"); _trgm(User.__table__, "ix_users_name_trgm", "lower(name)")
_trgm(Post.__table__, "ix_posts_text_trgm", "lower(text)"); _trgm(Town.__table__, "ix_towns_name_trgm", "lower(name)")
_trgm(Town.__table__, "ix_towns_about_trgm", "lower(about)"); _trgm(Loop.__table__, "ix_loops_title_trgm", "lower(title)")      # migration c4e6f8a0b2d5, with the next four
for _f in ("handle", "name"):
    event.listen(User.__table__, "after_create", DDL(f"CREATE INDEX IF NOT EXISTS ix_users_{_f}_start ON users (lower({_f}) text_pattern_ops)").execute_if(dialect="postgresql"))
    event.listen(User.__table__, "after_create", DDL(f"DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm') THEN CREATE INDEX IF NOT EXISTS ix_users_{_f}_verified_trgm ON users USING gin (lower({_f}) gin_trgm_ops) WHERE verified; END IF; END $$;").execute_if(dialect="postgresql"))
for _f in ("owner", "status"):   # Studio jobs (migration d6f8b0c2e4a5)
    event.listen(KV.__table__, "after_create", DDL(f"CREATE INDEX IF NOT EXISTS ix_kv_studiojob_{_f} ON kv ((value ->> '{_f}')) WHERE ns = 'studiojob'").execute_if(dialect="postgresql"))

event.listen(Notice.__table__, "after_create", DDL("CREATE INDEX IF NOT EXISTS ix_notices_campaign ON notices ((params ->> 'campaign'), read) WHERE kind = 'campaign'").execute_if(dialect="postgresql"))   # campaigns.py
# Rows of kv that belong to a person or a thing named inside the value: one partial index each, so one person's page never reads everybody's (kvutil.kv_by / kv_before).
KV_BY = (("assistantConv", "user"), ("enq", "from"), ("enq", "to"), ("collab", "partner"), ("duet", "of"), ("scoped_code", "issuer"), ("gifs", "owner"), ("gifs", "media"),
         ("gifs", "shared"), ("ctool", "author"), ("ctool", "from"), ("adMeasure", "keySha"), ("leadinv", "form"), ("org_invite", "userId"))
KV_MS = (("assistantConv", "at"), ("enq", "at"), ("premiere", "startAt"))
KV_PREFIX = ("acadone", "badgeReq", "config_hist", "hoodevent", "hoodrsvp", "hoodrules", "intapp", "leadinv", "mediaent", "org_invite", "r78grant", "r78winner")      # "everything of this person": the key starts with their id
# A u0000 escape (or half an emoji) anywhere in a value makes ->> and JSONB fail, and with an index the saving too: every backslash-u becomes /u first, which is always valid JSON.
KV_SAFE = r"CAST(replace(CAST(value AS TEXT), '\u', '/u') AS JSON)"
def kv_text(f: str) -> str: return f"({KV_SAFE} ->> '{f}')"
def kv_ms(f: str) -> str: return f"(CASE WHEN {kv_text(f)} ~ '^[0-9]{{1,18}}$' THEN CAST({kv_text(f)} AS BIGINT) END)"      # an old date text or 1.5 is simply not in it
KV_SEATS = f"(CASE WHEN left(key, 6) = 'seats:' THEN CAST({KV_SAFE} AS JSONB) END)"
def _kv_index(name: str, what: str): event.listen(KV.__table__, "after_create", DDL(f"CREATE INDEX IF NOT EXISTS {name} ON kv {what}").execute_if(dialect="postgresql"))
_kv_index("ix_kv_key_prefix", f"(ns, key varchar_pattern_ops) WHERE ns IN {KV_PREFIX}")
_kv_index("ix_kv_plans_seats", f"USING gin ({KV_SEATS}) WHERE ns = 'plans'")      # who has a seat on a plan
for _n, _f in KV_BY: _kv_index(f"ix_kv_{_n.lower()}_{_f.lower()}", f"({kv_text(_f)}) WHERE ns = '{_n}'")
for _n, _f in KV_MS: _kv_index(f"ix_kv_{_n.lower()}_{_f.lower()}", f"({kv_ms(_f)}) WHERE ns = '{_n}'")

def has_member(col, uid: str):
    """SQL filter: JSON member list contains uid (uses the GIN index above)."""
    return cast(col, JSONB).contains([uid])


# ---------- login safety (sessions, 2FA recovery codes, security events) ----------
class AuthSession(Base):
    """One row per sign-in. Access tokens carry its id (`sid`); revoking it ends that token on the next request."""
    __tablename__ = "auth_sessions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("ses"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    device_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    device_name: Mapped[str] = mapped_column(String(120), default="")
    ip: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    last_seen: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    revoked_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

class RecoveryCode(Base):
    __tablename__ = "recovery_codes"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("rcv"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    used_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

class SecurityEvent(Base):
    """User-visible account activity: sign-ins, new devices, 2FA changes, session revokes."""
    __tablename__ = "security_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
    kind: Mapped[str] = mapped_column(String(40)); detail: Mapped[str] = mapped_column(String(300), default="")
    ip: Mapped[str] = mapped_column(String(64), default="")


# ---------- trust & safety: appeals, spam flags, hash blocklist, incidents ----------
class Appeal(Base):
    __tablename__ = "appeals"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("apl"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(10))  # ban | post | media | restrict | campaign | creative (rejected ads, #176)
    target: Mapped[str] = mapped_column(String(80), default="")
    reason: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(12), default="open", index=True)  # open | upheld | reversed
    note: Mapped[str] = mapped_column(String(500), default="")
    decided_by: Mapped[str | None] = mapped_column(String(60), nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
    decided_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

class SpamFlag(Base):
    __tablename__ = "spam_flags"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(30)); detail: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[str] = mapped_column(String(12), default="open", index=True)  # open | cleared | actioned
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class BlockedHash(Base):
    """Exact SHA-256 of files that must never be stored or served (known abuse material lists, past takedowns)."""
    __tablename__ = "blocked_hashes"
    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    label: Mapped[str] = mapped_column(String(120), default=""); added_by: Mapped[str] = mapped_column(String(60), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class Incident(Base):
    __tablename__ = "incidents"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("inc"))
    severity: Mapped[str] = mapped_column(String(10), default="medium", index=True)  # low | medium | high | critical
    kind: Mapped[str] = mapped_column(String(30), default="manual")
    __table_args__ = (Index("ix_incidents_kind_status", "kind", "status"),)
    title: Mapped[str] = mapped_column(String(200)); detail: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(15), default="open", index=True)  # open | investigating | resolved
    user_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    timeline: Mapped[list] = mapped_column(JSON, default=list)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)
    resolved_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

# ---------- add-ons batch 1 ----------
class SparkQuestion(Base):
    """Daily Spark: one question per day (YYYY-MM-DD, UTC), set by staff or auto-picked from the pool."""
    __tablename__ = "spark_questions"
    day: Mapped[str] = mapped_column(String(10), primary_key=True); text: Mapped[str] = mapped_column(String(200))
    set_by: Mapped[str] = mapped_column(String(60), default=""); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class SparkAnswer(Base):
    __tablename__ = "spark_answers"
    __table_args__ = (UniqueConstraint("day", "user_id", name="uq_spark_answer_day_user"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("spa"))
    day: Mapped[str] = mapped_column(String(10), index=True); user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(String(280)); cheers: Mapped[list] = mapped_column(JSON, default=list); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class Capsule(Base):
    """Time Capsule: sealed until unlock_at; then visible to the owner (me) or friends."""
    __tablename__ = "capsules"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("cap"))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(80)); text: Mapped[str] = mapped_column(Text); media_url: Mapped[str | None] = mapped_column(String(200), nullable=True)
    audience: Mapped[str] = mapped_column(String(10), default="me"); unlock_at: Mapped[int] = mapped_column(BigInteger, index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class Kudos(Base):
    __tablename__ = "kudos"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("kd"))
    from_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True); to_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20)); note: Mapped[str] = mapped_column(String(140), default=""); at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class Pact(Base):
    """Hush Pacts: a shared checklist inside a conversation; every member can add and tick items."""
    __tablename__ = "pacts"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("pct"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); created_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(80)); items: Mapped[list] = mapped_column(JSON, default=list); due_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class Tab(Base):
    """Hush Tab: a shared expense in a conversation, split between members; settle-ups are recorded (no money moves)."""
    __tablename__ = "tabs"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("tab"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); paid_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(80)); amount: Mapped[int] = mapped_column(Integer)  # minor units (paise)
    currency: Mapped[str] = mapped_column(String(3), default="INR"); split: Mapped[dict] = mapped_column(JSON, default=dict)  # uid → share (minor units)
    settled: Mapped[list] = mapped_column(JSON, default=list); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class SafeArrival(Base):
    """Safe Arrival: 'I'll be home by X' — if not checked in by then, chosen watchers get an alert."""
    __tablename__ = "safe_arrivals"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("sa"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    note: Mapped[str] = mapped_column(String(120), default=""); watchers: Mapped[list] = mapped_column(JSON, default=list)
    due_at: Mapped[int] = mapped_column(BigInteger, index=True); status: Mapped[str] = mapped_column(String(10), default="active", index=True)  # active|arrived|alerted|cancelled
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms); closed_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

class StaffRole(Base):
    """Granular admin roles: the permission list each staff role holds (owner is implicit and not stored)."""
    __tablename__ = "staff_roles"
    role: Mapped[str] = mapped_column(String(20), primary_key=True)
    perms: Mapped[list] = mapped_column(JSON)
    updated_by: Mapped[str] = mapped_column(String(120)); updated_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


class GroupBan(Base):
    """R44 public groups: a person removed and kept out (no re-add, no join request) until an admin lifts it."""
    __tablename__ = "group_bans"
    conv_id: Mapped[str] = mapped_column(String(40), primary_key=True); user_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    by: Mapped[str] = mapped_column(String(40)); reason: Mapped[str] = mapped_column(String(200), default=""); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


class GameSession(Base):
    """R44 free mini-games inside a chat (original games only): turns and a version for every move, expiry."""
    __tablename__ = "game_sessions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("gm"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); game: Mapped[str] = mapped_column(String(30))
    players: Mapped[list] = mapped_column(JSON, default=list); state: Mapped[dict] = mapped_column(JSON, default=dict)
    turn: Mapped[str | None] = mapped_column(String(40), nullable=True); version: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(12), default="open"); created_by: Mapped[str] = mapped_column(String(40))
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True); expires_at: Mapped[int] = mapped_column(BigInteger, index=True)



class AiModel(Base):
    """R71 own small models (ai.py). One row per version; exactly one active per (name, mode)."""
    __tablename__ = "ai_models"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("aim"))
    name: Mapped[str] = mapped_column(String(40)); version: Mapped[int] = mapped_column(Integer); mode: Mapped[str] = mapped_column(String(6))
    status: Mapped[str] = mapped_column(String(10), default="candidate", server_default="candidate")
    blob: Mapped[bytes] = mapped_column(LargeBinary); sha256: Mapped[str] = mapped_column(String(64)); metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    trained_at: Mapped[int] = mapped_column(BigInteger, default=now_ms); trained_by: Mapped[str] = mapped_column(String(120), default="", server_default="")
    parent_version: Mapped[int | None] = mapped_column(Integer, nullable=True); note: Mapped[str] = mapped_column(String(300), default="", server_default="")
    __table_args__ = (UniqueConstraint("name", "version", name="uq_ai_models_name_version"), Index("ix_ai_models_name_status", "name", "status"),
                      Index("uq_ai_models_one_active", "name", "mode", unique=True, postgresql_where=text("status = 'active'"), sqlite_where=text("status = 'active'")))


# ---- R90 (vibeloop8): jobs marketplace, applications + interviews (call_links), credits wallet. All OFF by default.
class JobPost(Base):
    """A job someone offers. pay_text is free text: no money moves here."""
    __tablename__ = "job_posts"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("jb"))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    org_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    title: Mapped[str] = mapped_column(String(120)); body: Mapped[str] = mapped_column(Text, default="")
    place: Mapped[str | None] = mapped_column(String(120), nullable=True); district: Mapped[str | None] = mapped_column(String(90), nullable=True)
    pay_text: Mapped[str | None] = mapped_column(String(80), nullable=True); kind: Mapped[str] = mapped_column(String(16), default="full")
    status: Mapped[str] = mapped_column(String(12), default="draft", server_default="draft")
    created_at: Mapped[int] = mapped_column(BigInteger, default=now_ms); closed_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    __table_args__ = (Index("ix_job_posts_status_district", "status", "district"), Index("ix_job_posts_status_created", "status", "created_at"))

class JobApplication(Base):
    """One application. contact_enc is crypto_store-encrypted; only the applicant and the post's owner read it. Interviews reuse call_links."""
    __tablename__ = "job_applications"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("ja"))
    job_id: Mapped[str] = mapped_column(ForeignKey("job_posts.id", ondelete="CASCADE"), index=True)
    applicant_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    note: Mapped[str] = mapped_column(String(1000), default=""); contact_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    resume_media_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="sent", server_default="sent")
    interview_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); call_link_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (UniqueConstraint("job_id", "applicant_id", name="uq_job_applications_job_applicant"),)

class CreditEntry(Base):
    """Credits wallet: earned or granted only, never bought, never cashed out, never in ledger/journal. Append-only; balance = SUM(delta) >= 0."""
    __tablename__ = "credit_entries"
    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    delta: Mapped[int] = mapped_column(Integer); reason: Mapped[str] = mapped_column(String(40)); ref: Mapped[str | None] = mapped_column(String(60), nullable=True)
    by: Mapped[str] = mapped_column(String(40), default="system", server_default="system"); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (Index("ix_credit_entries_user_at", "user_id", "at"),
                      Index("uq_credit_entries_user_ref", "user_id", "ref", unique=True, postgresql_where=text("ref IS NOT NULL"), sqlite_where=text("ref IS NOT NULL")))


# ---------- indexes for what is asked all the time (migration a7d3f1b9c5e2): here together, each is one line ----------
Index("ix_post_reactions_post_key", PostReaction.post_id, PostReaction.key)      # every feed page counts the reactions of its posts
Index("ix_post_reactions_at", PostReaction.at, postgresql_using="brin")          # written in order of time, so the smallest kind of index is enough
Index("ix_notices_at", Notice.at, postgresql_using="brin")
Index("ix_spark_views_viewer_at", SparkView.viewer_id, SparkView.at)
Index("ix_chat_messages_send_at", ChatMsg.send_at, postgresql_where=text("send_at IS NOT NULL"))            # asked every 10 seconds: what is due
Index("ix_chat_messages_sender_at", ChatMsg.sender, ChatMsg.at)      # the spam check of every first message, the storage page
Index("ix_chat_messages_thread", ChatMsg.conv_id, ChatMsg.thread_root, ChatMsg.at, postgresql_where=text("thread_root IS NOT NULL"))      # R164: one thread, newest last
Index("ix_chat_messages_topic", ChatMsg.conv_id, ChatMsg.topic, ChatMsg.at, postgresql_where=text("topic IS NOT NULL"))      # R164: one topic of a group
Index("ix_chat_messages_expires_at", ChatMsg.expires_at, postgresql_where=text("expires_at IS NOT NULL"))
Index("ix_media_uses_ref_place", MediaUse.ref_id, MediaUse.place)
Index("ix_users_created_at", User.created_at)
Index("ix_orders_paid_at", Order.paid_at, postgresql_where=text("paid_at IS NOT NULL"))
Index("ix_subscriptions_order_id", Subscription.order_id)
Index("ix_subscriptions_status_renews", Subscription.status, Subscription.renews_at)
Index("ix_speakup_tickets_target_id", Ticket.target_id)

# Scale /search/all (vibeloop6; migration b8d0f2a4c6e9): trigram indexes on what search_all.py matches with LIKE '%q%'. Built after the
# whole metadata is created (some tables live in other modules); a table or pg_trgm that is missing is skipped.
SEARCH_ALL_TRGM = [("ix_sparks_text_trgm", "sparks", "lower(text)"), ("ix_convs_title_trgm", "convs", "lower(title)"),
    ("ix_live_events_title_trgm", "live_events", "lower(title)"), ("ix_job_posts_title_trgm", "job_posts", "lower(title)"),
    ("ix_job_posts_place_trgm", "job_posts", "lower(place)"), ("ix_ads_title_trgm", "ads", "lower(title)"), ("ix_ads_body_trgm", "ads", "lower(body)"),
    ("ix_advertisers_name_trgm", "advertisers", "lower(business_name)"), ("ix_advertisers_category_trgm", "advertisers", "lower(category)"),
    ("ix_store_products_title_trgm", "store_products", "lower(title)"), ("ix_store_products_desc_trgm", "store_products", 'lower("desc")'),
    ("ix_loop_posts_title_trgm", "loop_posts", "lower(title)"), ("ix_loop_posts_about_trgm", "loop_posts", "lower(about)"),
    ("ix_marketplace_briefs_title_trgm", "marketplace_briefs", "lower(title)"), ("ix_marketplace_briefs_body_trgm", "marketplace_briefs", "lower(body)")]
IS_FLICK, IS_AUDIO = "(posts.media_kind = 'video' OR posts.kind = 'motion')", "(posts.kind = 'audio' OR posts.media_kind = 'audio')"
Index("ix_posts_flick_at", Post.at, postgresql_where=text(IS_FLICK)); Index("ix_posts_audio_at", Post.at, postgresql_where=text(IS_AUDIO))
for _n, _t, _e in SEARCH_ALL_TRGM:
    event.listen(Base.metadata, "after_create", DDL(
        f"DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm') AND to_regclass('{_t}') IS NOT NULL THEN "
        f"CREATE INDEX IF NOT EXISTS {_n} ON {_t} USING gin ({_e} gin_trgm_ops); END IF; END $$;").execute_if(dialect="postgresql"))
